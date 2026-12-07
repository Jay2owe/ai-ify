"""No-provider-call account attribution, protocol and switching regressions."""
import concurrent.futures
import json
import os
from pathlib import Path
import sys
import time

import pytest
from aiify import account_usage as usage, native


def limits(used=25, reset=2000000000):
    return {'rateLimits': {'limitId':'codex',
        'primary': {'usedPercent':used,'windowDurationMins':300,'resetsAt':reset},
        'secondary': {'usedPercent':80,'windowDurationMins':10080,'resetsAt':reset}}}


@pytest.fixture
def accounts(tmp_path, monkeypatch):
    usage._cache.clear(); usage._locks.clear()
    homes = {}
    for name in ('a', 'b'):
        path=tmp_path/name;path.mkdir();(path/'auth.json').write_text(json.dumps({'tokens':{'account_id':name}}))
        homes[name]=path
    monkeypatch.setattr(native,'codex_environment',lambda account: {'CODEX_HOME':str(homes[account])})
    calls=[]
    def probe(env):
        calls.append(env['CODEX_HOME']);return limits(10 if env['CODEX_HOME'].endswith('a') else 70)
    monkeypatch.setattr(usage,'_codex_limits',probe)
    return homes,calls


def test_exact_windows_and_main_bucket_only():
    rows=usage.parse_limits(limits(),100)
    assert [(r['kind'],r['used'],r['remaining']) for r in rows]==[('five_hour',25,75),('seven_day',80,20)]
    value=limits();value['rateLimits']['primary']['windowDurationMins']=15
    assert usage.parse_limits(value,100)[0]['kind']=='15_minutes'
    value['rateLimits']['limitId']='other-model'
    assert usage.parse_limits(value,100)==[]
    assert usage.parse_limits({'rateLimitsByLimitId':{'codex':limits(12)['rateLimits']},'rateLimits':limits(99)['rateLimits']},100)[0]['used']==12


@pytest.mark.parametrize('value',[None,{},[],{'rateLimits':'bad'},{'rateLimitsByLimitId':{'codex':'bad'}}])
def test_malformed_provider_reply_is_not_a_quota(value):
    assert usage.parse_limits(value,100)==[]


@pytest.mark.parametrize('value',[float('nan'),float('inf'),-1,101,True,'30'])
def test_bad_percent_does_not_become_a_number(value):
    data=limits(value)
    assert [w['kind'] for w in usage.parse_limits(data,100)]==['seven_day']


def test_each_selected_account_has_its_own_reading_and_cached_copy(accounts):
    homes,calls=accounts
    a=usage.account_usage('codex','a');b=usage.account_usage('codex','b')
    assert a['windows'][0]['used']==10 and b['windows'][0]['used']==70
    a['windows'][0]['used']=999
    assert usage.account_usage('codex','a')['windows'][0]['used']==10
    assert calls==[str(homes['a']),str(homes['b'])]


def test_relogin_invalidates_old_account_reading(accounts):
    homes,calls=accounts
    usage.account_usage('codex','a')
    (homes['a']/'auth.json').write_text(json.dumps({'tokens':{'account_id':'replacement'}}))
    usage.account_usage('codex','a')
    assert len(calls)==2


def test_changed_account_during_query_cannot_publish_numbers(accounts,monkeypatch):
    homes,_=accounts
    def probe(env):
        (homes['a']/'auth.json').write_text(json.dumps({'tokens':{'account_id':'changed'}}))
        return limits()
    monkeypatch.setattr(usage,'_codex_limits',probe)
    result=usage.account_usage('codex','a')
    assert result['windows']==[] and result['error']


def test_error_never_exposes_credentials_or_falls_back(accounts,monkeypatch):
    def fail(env): raise RuntimeError('sensitive-access-token')
    monkeypatch.setattr(usage,'_codex_limits',fail)
    result=usage.account_usage('codex','b')
    assert result['account']=='b' and not result['windows'] and result['error']
    assert 'sensitive' not in json.dumps(result)


def test_cache_does_not_invent_full_allowance_after_reset(accounts,monkeypatch):
    stamp=[1000.0];monkeypatch.setattr(usage.time,'time',lambda:stamp[0])
    monkeypatch.setattr(usage,'_codex_limits',lambda env:limits(reset=1010))
    assert usage.account_usage('codex','a')['windows'][0]['used']==25
    stamp[0]=1020
    row=usage.account_usage('codex','a')['windows'][0]
    assert row['expired'] and row['used'] is None and row['remaining'] is None


def test_simultaneous_readers_share_one_probe(accounts,monkeypatch):
    calls=[]
    def slow(env):calls.append(1);time.sleep(.03);return limits()
    monkeypatch.setattr(usage,'_codex_limits',slow)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda _:usage.account_usage('codex','a'),range(2)))
    assert len(calls)==1 and all(r['windows'] for r in results)


def test_rpc_reader_uses_only_account_methods_and_no_model(tmp_path):
    log=tmp_path/'requests.jsonl'
    code="""import json,sys
for line in sys.stdin:
 value=json.loads(line)
 with open(sys.argv[1],'a') as out: out.write(json.dumps(value)+'\\n')
 if 'id' not in value: continue
 result={'account':{'type':'chatgpt'}} if value['method']=='account/read' else json.loads(sys.argv[2]) if value['method']=='account/rateLimits/read' else {}
 print(json.dumps({'id':value['id'],'result':result}),flush=True)
"""
    data=usage._codex_limits(os.environ.copy(),timeout=10,
        argv=[sys.executable,'-u','-c',code,str(log),json.dumps(limits())])
    assert data==limits()
    methods=[json.loads(line)['method'] for line in log.read_text().splitlines()]
    assert methods==['initialize','initialized','account/read','account/rateLimits/read']


def test_unidentified_claude_login_cannot_reuse_another_account_cache(monkeypatch):
    monkeypatch.setattr(usage,'_claude_key',lambda:None)
    result=usage.account_usage('claude','')
    assert result['windows']==[] and result['checked_at'] is None and result['error']
