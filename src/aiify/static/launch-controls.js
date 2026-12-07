/* Shared native-runner pickers. No model calls, sockets, provider switching or globals. */
export function launchControls(host,{values={},options={},save,onError=()=>{},label='Agent',count=true,account=true}={}){
  let current={...values},pending=Promise.resolve(),disposed=false,lastError=null,usageVersion=0,usageTimer=null;
  const controls={};host.replaceChildren();host.style.display='flex';host.style.flexWrap='wrap';host.style.gap='6px';host.style.alignItems='center';
  function picker(key,title,choices,defaultLabel){
    const wrap=document.createElement('label'),select=document.createElement('select');
    wrap.append(title+' ',select);select.setAttribute('aria-label',label+': '+title);select.title=label+': '+title;
    const rows=new Map([...(options.provider==='claude'&&key!=='account'?[]:[['',defaultLabel]]),...choices.map(c=>typeof c==='string'?[c,c]:[c.id,c.name])]);
    if(current[key]&&!rows.has(current[key]))rows.set(current[key],current[key]);
    for(const [value,text] of rows)select.add(new Option(text,value));select.value=current[key]||'';
    select.onchange=()=>{
      const value=select.value;select.disabled=true;
      if(key==='account'){usageVersion++;if(usageText){usageText.textContent='Saving account…';usageButton.disabled=true;}}
      pending=pending.then(async()=>{if(disposed)return;try{
        const accepted=await save({[key]:value});if(disposed)return;
        current={...current,...(accepted||{[key]:value})};lastError=null;
      }catch(error){lastError=error;if(!disposed){select.value=current[key]||'';onError(error);}}
      finally{if(!disposed){select.disabled=false;if(key==='account')refreshUsage();}}});
    };controls[key]=select;host.append(wrap);return select;
  }
  picker('model','Model',options.models||[],'Provider default');
  picker('effort','Effort',options.efforts||[],'Default effort');
  if(account){const control=picker('account','Account',options.accounts?.choices||[],options.accounts?.label||'Current login');
    if(options.accounts?.label&&!options.accounts.choices?.length)control.disabled=true;}
  if(count){const wrap=document.createElement('label'),input=document.createElement('input');input.type='number';input.min='1';input.max='20';input.value=current.agents||1;input.style.width='4em';input.setAttribute('aria-label',label+': Agents');wrap.append('Agents ',input);host.append(wrap);controls.agents=input;
    input.onchange=()=>{const value=Number(input.value);input.disabled=true;pending=pending.then(async()=>{if(disposed)return;try{
      if(!Number.isInteger(value)||value<1||value>20)throw Error('Choose 1–20 agents.');
      current={...current,...(await save({agents:value})||{agents:value})};lastError=null;
    }catch(error){lastError=error;if(!disposed){input.value=current.agents||1;onError(error);}}finally{if(!disposed)input.disabled=false;}});};
  }
  let usageText=null,usageButton=null;
  async function refreshUsage(){
    if(disposed||!usageText)return;
    clearTimeout(usageTimer);const version=++usageVersion,selected=current.account||'',provider=options.provider||'codex';
    const name=(options.accounts?.choices||[]).find(c=>c.id===selected)?.name||options.accounts?.label||'Current login';
    usageText.textContent=name+' · Checking usage…';usageButton.disabled=true;
    try{
      const url=new URL(options.usage_url,location.href);url.searchParams.set('provider',provider);url.searchParams.set('account',selected);
      const response=await fetch(url,{signal:AbortSignal.timeout(30000)}),data=await response.json();
      if(disposed||version!==usageVersion)return;
      if(!response.ok||data.provider!==provider||data.account!==selected)throw Error('Usage could not be matched to this account.');
      const windows=data.windows||[];
      const text=kind=>{const w=windows.find(w=>w.kind===kind);
        if(!w)return 'not reported';if(w.expired||(w.resets_at&&Date.parse(w.resets_at)<=Date.now()))return 'awaiting reset update';
        return w.used==null?'not reported':`${w.used}% used (${w.remaining}% left)`;};
      usageText.textContent=name+' · 5h: '+text('five_hour')+' · Weekly: '+text('seven_day')+
        windows.filter(w=>!['five_hour','seven_day'].includes(w.kind)&&w.used!=null).map(w=>' · '+w.label+': '+w.used+'% used').join('')+
        (data.checked_at?' · checked '+new Date(data.checked_at*1000).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'}):'')+
        (data.error?' · '+data.error:'');
      usageText.title=windows.map(w=>`${w.label}: ${w.resets_at?'resets '+new Date(w.resets_at).toLocaleString():'reset not reported'}`).join('\n');
    }catch(error){if(!disposed&&version===usageVersion)usageText.textContent=name+' · Usage unavailable. Try Refresh usage.';}
    finally{if(!disposed&&version===usageVersion){usageButton.disabled=false;usageTimer=setTimeout(()=>{
      if(host.isConnected&&document.visibilityState!=='hidden')refreshUsage();
    },60000);}}
  }
  if(account&&options.usage_url){
    const row=document.createElement('div');row.style.cssText='flex-basis:100%;display:flex;gap:6px;align-items:center;flex-wrap:wrap;font-size:12px';
    row.dataset.accountUsage='';usageText=document.createElement('span');usageText.setAttribute('role','status');
    usageButton=document.createElement('button');usageButton.type='button';usageButton.textContent='Refresh usage';
    usageButton.setAttribute('aria-label',label+': Refresh usage');usageButton.title='Account readings update at most once per minute.';
    usageButton.onclick=refreshUsage;row.append(usageText,usageButton);host.append(row);refreshUsage();
  }
  return {controls,flush:async()=>{let captured;do{captured=pending;await captured;}while(captured!==pending);if(lastError)throw lastError;},values:()=>({...current}),dispose:()=>{disposed=true;usageVersion++;clearTimeout(usageTimer);}};
}
