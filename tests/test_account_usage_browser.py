"""Actual shared controls, delayed replies and narrow layouts; fake readings only."""
import json
import os
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
from playwright.sync_api import sync_playwright, expect
from aiify.panel import static_asset


@pytest.fixture(scope='module')
def browser():
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='msedge',headless=True)
        yield browser
        browser.close()


def reading(account,used=70):
    return {'provider':'codex','account':account,'windows':[
        {'kind':'five_hour','used':used,'remaining':100-used},
        {'kind':'seven_day','used':80,'remaining':20}], 'checked_at':1900000000}


def launch_page(browser, *, fail_save=False):
    page=browser.new_page(viewport={'width':1280,'height':720});errors=[];held=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    def route(r):
        path=urlparse(r.request.url).path
        if path=='/':return r.fulfill(body='<div id="pick" style="width:520px"></div><script type="module">'+
            "import {launchControls} from '/launch-controls.js'; window.changes=[];window.picker=launchControls(document.querySelector('#pick'),"
            +"{label:'Batch',values:{account:'a'},options:{provider:'codex',models:['exact-model'],efforts:['high'],usage_url:'/usage',accounts:{choices:[{id:'a',name:'Account A'},{id:'b',name:'Account B'}]}},"
            +"save:async change=>{changes.push(change);"+("throw Error('Save refused');" if fail_save else "return {account:'b',...change};")+"}});</script>",content_type='text/html')
        if path=='/launch-controls.js':return r.fulfill(path=str(static_asset('launch-controls.js')),content_type='text/javascript')
        if path=='/usage':
            account=parse_qs(urlparse(r.request.url).query)['account'][0]
            if account=='a' and not fail_save:held.append(r);return
            return r.fulfill(json=reading(account,20 if account=='a' else 70))
        r.fulfill(status=404)
    page.route('http://usage.test/**',route);page.goto('http://usage.test/')
    return page,held,errors


def test_old_account_reply_cannot_replace_new_selection(browser):
    page,held,errors=launch_page(browser)
    try:
        page.wait_for_function("document.querySelector('[data-account-usage]')!==null")
        page.get_by_role('combobox',name='Batch: Account',exact=True).select_option('b')
        expect(page.locator('[data-account-usage]')).to_contain_text('Account B · 5h: 70% used (30% left)')
        assert len(held)==1
        held[0].fulfill(json=reading('a',1))
        page.wait_for_timeout(50)
        expect(page.locator('[data-account-usage]')).to_contain_text('Account B · 5h: 70% used (30% left)')
        assert page.locator('[data-account-usage]').evaluate('(n)=>n.scrollWidth<=n.clientWidth+1')
        assert page.evaluate('changes')==[{'account':'b'}] and not errors
    finally:page.close()


def test_failed_account_save_restores_selection_and_its_usage(browser):
    page,held,errors=launch_page(browser,fail_save=True)
    try:
        expect(page.locator('[data-account-usage]')).to_contain_text('Account A · 5h: 20% used (80% left)')
        page.get_by_role('combobox',name='Batch: Account',exact=True).select_option('b')
        expect(page.get_by_role('combobox',name='Batch: Account',exact=True)).to_have_value('a')
        expect(page.locator('[data-account-usage]')).to_contain_text('Account A · 5h: 20% used (80% left)')
        assert not errors
    finally:page.close()
