/* Independent Silent Sentinel control; authoritative state lives on the robot. */
(()=>{
'use strict';
const button=document.getElementById('silent-sentinel-toggle');
if(!button)return;
const tile=button.closest('.spy-tile');
let state=null,busy=false,requestVersion=0;
const section=document.createElement('section');section.className='admin-section';
section.innerHTML='<h3>Silent Sentinel</h3><div class="admin-slider"><label for="silent-interval">Snapshot interval (seconds)</label><input id="silent-interval" type="number" min="1" max="300" step="1" value="10"></div><div class="admin-slider"><label for="silent-threshold">Minimum changed area (%)</label><input id="silent-threshold" type="number" min="1" max="50" step="1" value="5"></div><button id="silent-save" type="button">Apply</button><div id="silent-status" role="status">Connecting…</div>';
document.getElementById('automation-section')?.after(section);
const interval=section.querySelector('#silent-interval'),threshold=section.querySelector('#silent-threshold'),save=section.querySelector('#silent-save'),status=section.querySelector('#silent-status');
let dirty=false;
interval.oninput=threshold.oninput=()=>{dirty=true};
async function request(action,body){
 if(typeof transportMode!=='undefined'&&transportMode==='bluetooth'){
  const d=await bluetoothAdminRequest('silent_sentinel_'+action,body||{});if(d.ok===false)throw Error(d.error||'Bluetooth error');return d;
 }
 const r=await fetch('/silent-sentinel/'+action,{method:body===undefined?'GET':'POST',headers:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store'});
 const d=await r.json();if(!r.ok)throw Error(d.detail||r.status);return d;
}
function render(error=''){
 const on=!!state?.enabled;
 button.setAttribute('aria-pressed',String(on));tile.dataset.gridVisualState=on?'on':'off';
 button.disabled=busy||!state;save.disabled=busy||!state;
 button.title=error||('Silent Sentinel '+(on?'ON':'OFF')+' · '+(state?.count??0)+'/100');
 status.textContent=error||((on?'ON':'OFF')+' · '+(state?.count??0)+'/100 · '+(state?.reason||'')+(state?.score!=null?' · Change '+(state.score*100).toFixed(1)+'%':'')+(state?.error?' · '+state.error:''));
 if(state&&!dirty){interval.value=state.interval;threshold.value=Math.round(state.threshold*100)}
}
async function refresh(){
 if(busy)return;const v=++requestVersion;
 try{const d=await request('status');if(v!==requestVersion||busy)return;state=d;render()}
 catch(e){if(v!==requestVersion||busy)return;state=null;render(e.message)}
}
async function update(action,body){
 if(busy)return;busy=true;requestVersion++;render();
 try{state=await request(action,body);if(action==='config')dirty=false;render()}
 catch(e){console.warn('[SILENT SENTINEL]',e);render(e.message);alert('Silent Sentinel: '+e.message)}
 finally{busy=false;render();refresh()}
}
window.spySilentSentinel={toggle:()=>{if(state)update('enable',{enabled:!state.enabled})}};
save.onclick=()=>{if(!interval.reportValidity()||!threshold.reportValidity())return;update('config',{interval:Number(interval.value),threshold:Number(threshold.value)/100})};
setInterval(refresh,3000);refresh();
})();
