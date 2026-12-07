"""Account-bound subscription readings; no model turn or global profile switch.

Codex uses account/rateLimits/read in its selected native auth home. Claude uses
the existing /usage reader. Credentials and raw provider errors never leave here.
Protocol: https://learn.chatgpt.com/docs/app-server#auth-endpoints
"""
from __future__ import annotations
import copy
import hashlib
import json
import math
import os
import queue
import subprocess
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

_cache = {}
_locks = {}
_guard = threading.Lock()
TTL = 60


def parse_limits(result, now):
    if not isinstance(result, dict): return []
    pools = result.get('rateLimitsByLimitId') or {}
    pool = pools.get('codex') if isinstance(pools, dict) else None
    if pool is None:
        pool = result.get('rateLimits') or {}
        if not isinstance(pool, dict): return []
        if pool.get('limitId') not in (None, 'codex'):
            return []
    if not isinstance(pool, dict): return []
    windows = []
    for name in ('primary', 'secondary'):
        raw = pool.get(name)
        if not isinstance(raw, dict):
            continue
        used, minutes, reset = raw.get('usedPercent'), raw.get('windowDurationMins'), raw.get('resetsAt')
        if (type(used) not in (int, float) or not math.isfinite(used) or not 0 <= used <= 100
                or type(minutes) is not int or minutes <= 0
                or (reset is not None and (type(reset) not in (int, float) or not math.isfinite(reset)))):
            continue
        kind = {300: 'five_hour', 10080: 'seven_day'}.get(minutes, str(minutes) + '_minutes')
        label = {300: '5 hours', 10080: 'Weekly'}.get(minutes, str(minutes) + ' minutes')
        expired = reset is not None and reset <= now
        windows.append({'kind': kind, 'label': label, 'used': None if expired else used,
            'remaining': None if expired else round(100-used, 1), 'expired': expired,
            'resets_at': datetime.fromtimestamp(reset, timezone.utc).isoformat() if reset else None,
            'seen': now})
    return windows


def _auth_key(env):
    from .usage import codex_home
    path = Path(env.get('CODEX_HOME') or codex_home())/'auth.json'
    try:
        raw = path.read_bytes(); data = json.loads(raw)
        account = (data.get('tokens') or {}).get('account_id')
        return hashlib.sha256(str(account).encode() if account else raw).hexdigest()
    except (OSError, ValueError, TypeError):
        return 'unavailable'


def _claude_key():
    path = Path(os.environ.get('CLAUDE_CONFIG_DIR') or Path.home()/'.claude')/'.credentials.json'
    try: return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError: return None


def _codex_limits(env, timeout=20, argv=None):
    from .native import _launcher
    from .engine import kill_tree, work_dir
    command = argv or [*_launcher(), 'app-server', '--stdio']
    replies = queue.Queue(); started = time.monotonic()
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(command, cwd=work_dir('_account-usage'), env=env,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errors, text=True,
            encoding='utf-8', errors='replace', creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        def reader():
            for line in process.stdout:
                try:
                    value = json.loads(line)
                    if isinstance(value, dict): replies.put(value)
                except ValueError: pass
            replies.put({'closed': True})
        thread = threading.Thread(target=reader, daemon=True); thread.start()
        def send(value):
            process.stdin.write(json.dumps(value)+'\n'); process.stdin.flush()
        def request(identity, method, params=None):
            send({'id': identity, 'method': method, **({'params': params} if params is not None else {})})
            while True:
                left = timeout-(time.monotonic()-started)
                if left <= 0: raise TimeoutError('Usage check timed out.')
                try: value = replies.get(timeout=left)
                except queue.Empty: raise TimeoutError('Usage check timed out.') from None
                if value.get('closed'): raise RuntimeError('Usage reader closed.')
                if value.get('id') == identity:
                    if 'error' in value: raise RuntimeError('Usage is unavailable; check this account login.')
                    result = value.get('result')
                    if not isinstance(result, dict): raise ValueError('Invalid usage reply.')
                    return result
        try:
            request(1, 'initialize', {'clientInfo': {'name': 'aiify-account-usage', 'version': '1'}})
            send({'method': 'initialized', 'params': {}})
            account = request(2, 'account/read', {'refreshToken': False}).get('account')
            if not isinstance(account, dict) or account.get('type') != 'chatgpt':
                raise RuntimeError('A signed-in ChatGPT subscription is required.')
            return request(3, 'account/rateLimits/read')
        finally:
            if process.poll() is None: kill_tree(process.pid)
            try: process.wait(timeout=5)
            except subprocess.TimeoutExpired: process.kill(); process.wait(timeout=5)
            process.stdin.close(); thread.join(timeout=1); process.stdout.close()


def account_usage(provider='codex', account=''):
    """A cached reading for exactly this selected account, never a fallback account."""
    from .native import codex_environment, validate_account
    from .engine import work_dir
    validate_account(account)
    if provider not in ('codex', 'claude') or (provider == 'claude' and account):
        raise ValueError('Choose a supported provider and account.')
    result = {'provider': provider, 'account': account, 'windows': [], 'checked_at': None,
              'error': None, 'source': 'Codex account limits' if provider == 'codex' else 'Claude /usage'}
    try:
        env = codex_environment(account) if provider == 'codex' else None
        identity = _auth_key(env) if env is not None else _claude_key()
        if provider == 'claude' and identity is None:
            result['error'] = 'Account-specific usage is not available for this Claude login.'
            return result
        key = (provider, account, identity)
        with _guard:
            lock = _locks.setdefault((provider, account), threading.Lock())
        with lock:
            with _guard: cached = _cache.get(key)
            if cached and identity is not None and time.time()-cached[0] < TTL:
                snapshot = copy.deepcopy(cached[1])
                for window in snapshot['windows']:
                    if window.get('resets_at') and datetime.fromisoformat(window['resets_at']).timestamp() <= time.time():
                        window.update(expired=True, used=None, remaining=None)
                return snapshot
            if provider == 'codex':
                raw = _codex_limits(env)
                if _auth_key(env) != identity: raise RuntimeError('Account changed during usage check.')
                windows = parse_limits(raw, time.time())
            else:
                import asyncio
                from .usage import check_claude_usage
                rows = asyncio.run(check_claude_usage(work_dir('_account-usage'), timeout=20))
                if _claude_key() != identity: raise RuntimeError('Claude login changed during usage check.')
                windows = []
                for row in rows:
                    w = row.to_dict(time.time())
                    w.update(label={'five_hour':'5 hours', 'seven_day':'Weekly'}.get(row.kind, w['label']),
                             seen=row.seen, remaining=None if w['used'] is None else round(100-w['used'], 1))
                    if w['expired']: w.update(used=None, remaining=None)
                    windows.append(w)
            result.update(windows=windows, checked_at=time.time())
            if not windows: result['error'] = 'This account has not reported subscription usage.'
            with _guard:
                _cache[key] = (time.time(), copy.deepcopy(result))
                if len(_cache) > 64:
                    oldest = min(_cache, key=lambda k: _cache[k][0]); _cache.pop(oldest, None)
            return result
    except Exception:
        result['error'] = 'Usage unavailable for this account; check its login or try again shortly.'
        if 'key' in locals():
            with _guard: _cache[key] = (time.time(), copy.deepcopy(result))
        return result
