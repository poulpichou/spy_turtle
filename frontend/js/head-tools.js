/* V49: inline head target, fixed-height D-pad replacement. */
(()=>{
 const card=document.querySelector('.head-control-card'),calibrate=document.getElementById('head-reset');if(!card||!calibrate)return;
 calibrate.textContent='↔';calibrate.title='Pan center offset';calibrate.setAttribute('aria-label','Pan center offset');
 calibrate.onclick=()=>{
  if(document.querySelector('.spy-head-calibration-modal'))return;
  const control=document.getElementById('pan-center-slider')?.closest('.admin-slider');if(!control)return;
  const parent=control.parentNode,next=control.nextSibling;
  const overlay=document.createElement('div');overlay.className='spy-grid-modal spy-head-calibration-modal';overlay.setAttribute('role','dialog');overlay.setAttribute('aria-modal','true');overlay.setAttribute('aria-label','Pan center calibration');
  const panel=document.createElement('div');panel.className='spy-grid-modal-panel';const heading=document.createElement('div');heading.className='spy-grid-modal-heading';heading.textContent='↔ Pan center calibration';
  const close=document.createElement('button');close.type='button';close.textContent='×';close.setAttribute('aria-label','Close');
  const dismiss=()=>{parent.insertBefore(control,next);overlay.remove()};close.onclick=dismiss;heading.append(close);panel.append(heading,control);overlay.append(panel);overlay.onclick=e=>{if(e.target===overlay)dismiss()};document.body.append(overlay);
  if(typeof panOffsetLoad==='function')panOffsetLoad();
 };
 let missile=document.getElementById('head-missile');if(!missile){missile=document.createElement('button');missile.id='head-missile';missile.type='button';missile.textContent='🚀';missile.title='Random robot sound';missile.setAttribute('aria-label','Random robot sound');missile.onclick=async()=>{
  if(missile.disabled||['turtle','thermal'].includes(localStorage.getItem('spy_grid_vision_mode')))return;
  const sounds=['robot1','robot2','robot3','robot4'];missile.disabled=true;
  try{await sendCommand('sound',sounds[Math.floor(Math.random()*sounds.length)])}catch(error){console.error('[HEAD SOUND]',error)}finally{missile.disabled=false}
 };}
 card.classList.add('head-xy-card');card.querySelector('.head-xy-layout')?.remove();card.querySelector('.head-xy-inline')?.remove();card.querySelector('#head-xy-open')?.remove();
 const layout=document.createElement('div');layout.className='head-xy-layout';layout.innerHTML='<div class="head-xy-left"><div id="head-xy-pad" class="head-xy-pad" tabindex="0" role="group" aria-label="Pan tilt target"><span class="head-xy-cross-h"></span><span class="head-xy-cross-v"></span><span id="head-xy-dot"></span></div><div class="head-xy-readout"><span id="head-xy-pan">P 0°</span><span id="head-xy-tilt">T 0°</span></div><div id="head-xy-status" class="head-xy-status" role="status"></div></div><div class="head-xy-shortcuts"></div>';
 card.querySelector('h2')?.insertAdjacentElement('afterend',layout);
 const buttons=layout.querySelector('.head-xy-shortcuts');for(const id of ['head-reset','head-center','head-road','head-missile']){const button=id==='head-missile'?missile:document.getElementById(id);if(button)buttons.append(button)}
 const pad=layout.querySelector('#head-xy-pad'),dot=layout.querySelector('#head-xy-dot'),panLabel=layout.querySelector('#head-xy-pan'),tiltLabel=layout.querySelector('#head-xy-tilt'),status=layout.querySelector('#head-xy-status');
 const clamp=(v,a,b)=>Math.max(a,Math.min(b,v)),limits={pan:[-75,75],tilt:[-60,60]};let pan=0,tilt=0,active=null,dirty=0,waiting=false,pending=false,lastSent=0,timer=null;
 function render(){dot.style.left=`${(pan+75)/150*100}%`;dot.style.top=`${(tilt+60)/120*100}%`;panLabel.textContent=`P ${Math.round(pan)}°`;tiltLabel.textContent=`T ${Math.round(tilt)}°`}
 async function send(){if(waiting){pending=true;return}waiting=true;lastSent=Date.now();const p=Math.round(pan),t=Math.round(tilt);
  status.textContent='…';try{await sendCommand('head','position',{pan:p,tilt:t});status.textContent='✓'}catch(error){status.textContent='! '+(error.message||'Command failed');console.error('[HEAD XY] command failed',error)}finally{waiting=false;if(pending){pending=false;send()}}
 }
 function schedule(now=false){if(timer){clearTimeout(timer);timer=null}const delay=now?0:Math.max(0,180-(Date.now()-lastSent));if(!delay)send();else timer=setTimeout(()=>{timer=null;send()},delay)}
 function point(e){const r=pad.getBoundingClientRect();if(!r.width||!r.height)return;pan=clamp((e.clientX-r.left)/r.width*150-75,-75,75);tilt=clamp((e.clientY-r.top)/r.height*120-60,-60,60);dirty++;render();schedule()}
 pad.addEventListener('pointerdown',e=>{if(active!==null)return;e.preventDefault();active=e.pointerId;try{pad.setPointerCapture(e.pointerId)}catch{}point(e)});
 pad.addEventListener('pointermove',e=>{if(active===e.pointerId){e.preventDefault();point(e)}});
 const finish=e=>{if(active!==e.pointerId)return;point(e);active=null;schedule(true)};pad.addEventListener('pointerup',finish);pad.addEventListener('pointercancel',e=>{if(active===e.pointerId){active=null;schedule(true)}});
 pad.addEventListener('keydown',e=>{const step=e.shiftKey?10:5;if(e.key==='ArrowLeft')pan=clamp(pan-step,-75,75);else if(e.key==='ArrowRight')pan=clamp(pan+step,-75,75);else if(e.key==='ArrowUp')tilt=clamp(tilt-step,-60,60);else if(e.key==='ArrowDown')tilt=clamp(tilt+step,-60,60);else return;e.preventDefault();dirty++;render();schedule(true)});
 async function load(){if(typeof transportMode!=='undefined'&&transportMode==='bluetooth')return;const v=dirty;try{const r=await fetch('/state',{cache:'no-store'});if(!r.ok)return;const data=await r.json();if(v!==dirty||active!==null||waiting)return;const p=data.servo?.pan?.target,t=data.servo?.tilt?.target;if(Number.isFinite(p)&&Number.isFinite(t)){pan=clamp(p,-75,75);tilt=clamp(t,-60,60);render()}}catch(error){console.warn('[HEAD XY] state',error)}}
 for(const id of ['head-center','head-road'])document.getElementById(id)?.addEventListener('click',()=>{dirty++;setTimeout(load,500)});
 document.addEventListener('transportchange',load);render();load();
})();
