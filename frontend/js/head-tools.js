/* V48: in-card absolute head target, existing shortcuts preserved. */
(()=>{
 const card=document.querySelector('.head-control-card'),calibrate=document.getElementById('head-reset');
 if(!card||!calibrate)return;
 calibrate.textContent='↔';calibrate.title='Calibrate pan center';calibrate.setAttribute('aria-label','Calibrate pan center');
 calibrate.onclick=()=>{
  if(document.querySelector('.spy-head-calibration-modal'))return;
  const control=document.getElementById('pan-center-slider')?.closest('.admin-slider');if(!control)return;
  const parent=control.parentNode,next=control.nextSibling;
  const overlay=document.createElement('div');overlay.className='spy-grid-modal spy-head-calibration-modal';overlay.setAttribute('role','dialog');overlay.setAttribute('aria-modal','true');overlay.setAttribute('aria-label','Pan center calibration');
  const panel=document.createElement('div');panel.className='spy-grid-modal-panel';
  const heading=document.createElement('div');heading.className='spy-grid-modal-heading';heading.textContent='↔ Pan center calibration';
  const close=document.createElement('button');close.type='button';close.textContent='×';close.setAttribute('aria-label','Close');
  const dismiss=()=>{parent.insertBefore(control,next);overlay.remove()};
  close.onclick=dismiss;heading.append(close);panel.append(heading,control);overlay.append(panel);overlay.onclick=e=>{if(e.target===overlay)dismiss()};document.body.append(overlay);
  if(typeof panOffsetLoad==='function')panOffsetLoad();
 };
 const missile=document.createElement('button');missile.id='head-missile';missile.type='button';missile.textContent='🚀';missile.title='Play a random robot sound';missile.setAttribute('aria-label','Play a random robot sound');
 missile.onclick=async()=>{
  if(missile.disabled||localStorage.getItem('spy_grid_vision_mode')==='turtle'||localStorage.getItem('spy_grid_vision_mode')==='thermal')return;
  const sounds=['robot1','robot2','robot3','robot4'];missile.disabled=true;
  try{await sendCommand('sound',sounds[Math.floor(Math.random()*sounds.length)])}
  catch(error){if(typeof showCommandError==='function')showCommandError(error);else console.error(error)}
  finally{missile.disabled=false}
 };card.append(missile);
 // Keep the legacy directional buttons in the DOM for compatibility, but replace their layout with the 2D pad.
 card.classList.add('head-xy-card');
 const grid=document.createElement('div');grid.className='head-xy-inline';
 grid.innerHTML='<div id="head-xy-pad" class="head-xy-pad" tabindex="0" role="group" aria-label="Head target, pan and tilt"><span class="head-xy-cross-h"></span><span class="head-xy-cross-v"></span><span id="head-xy-dot"></span></div><div class="head-xy-readout"><span id="head-xy-pan">P 0°</span><span id="head-xy-tilt">T 0°</span></div><div id="head-xy-status" class="head-xy-status" aria-live="polite"></div>';
 const heading=card.querySelector('h2');heading?.insertAdjacentElement('afterend',grid);
 const pad=grid.querySelector('#head-xy-pad'),dot=grid.querySelector('#head-xy-dot'),panLabel=grid.querySelector('#head-xy-pan'),tiltLabel=grid.querySelector('#head-xy-tilt'),status=grid.querySelector('#head-xy-status');
 const limits={pan:[-75,75],tilt:[-60,60]};const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
 let pan=0,tilt=0,dragId=null,busy=false,queued=false,timer=null,lastSent=0,revision=0;
 function render(){dot.style.left=`${(pan-limits.pan[0])/(limits.pan[1]-limits.pan[0])*100}%`;dot.style.top=`${(tilt-limits.tilt[0])/(limits.tilt[1]-limits.tilt[0])*100}%`;panLabel.textContent=`P ${Math.round(pan)}°`;tiltLabel.textContent=`T ${Math.round(tilt)}°`;pad.setAttribute('aria-label',`Head target pan ${Math.round(pan)} degrees tilt ${Math.round(tilt)} degrees`)}
 async function send(){if(busy){queued=true;return}busy=true;lastSent=Date.now();const p=Math.round(pan),t=Math.round(tilt);try{await sendCommand('head','position',{pan:p,tilt:t});status.textContent=''}catch(error){status.textContent='Error: '+error.message;console.warn('[HEAD XY]',error)}finally{busy=false;if(queued){queued=false;send()}}}
 function schedule(immediate=false){if(timer){clearTimeout(timer);timer=null}const wait=immediate?0:Math.max(0,180-(Date.now()-lastSent));if(wait===0)send();else timer=setTimeout(()=>{timer=null;send()},wait)}
 function point(e){const r=pad.getBoundingClientRect();if(!r.width||!r.height)return;pan=clamp(limits.pan[0]+(e.clientX-r.left)/r.width*(limits.pan[1]-limits.pan[0]),...limits.pan);tilt=clamp(limits.tilt[0]+(e.clientY-r.top)/r.height*(limits.tilt[1]-limits.tilt[0]),...limits.tilt);revision++;render();schedule()}
 pad.addEventListener('pointerdown',e=>{if(dragId!==null)return;e.preventDefault();dragId=e.pointerId;pad.setPointerCapture(e.pointerId);point(e)});
 pad.addEventListener('pointermove',e=>{if(dragId===e.pointerId){e.preventDefault();point(e)}});
 pad.addEventListener('pointerup',e=>{if(dragId===e.pointerId){point(e);dragId=null;schedule(true)}});
 pad.addEventListener('pointercancel',e=>{if(dragId===e.pointerId){dragId=null;schedule(true)}});
 pad.addEventListener('lostpointercapture',()=>{if(dragId!==null){dragId=null;schedule(true)}});
 pad.addEventListener('keydown',e=>{const step=e.shiftKey?10:5;if(e.key==='ArrowLeft')pan=clamp(pan-step,...limits.pan);else if(e.key==='ArrowRight')pan=clamp(pan+step,...limits.pan);else if(e.key==='ArrowUp')tilt=clamp(tilt-step,...limits.tilt);else if(e.key==='ArrowDown')tilt=clamp(tilt+step,...limits.tilt);else return;e.preventDefault();revision++;render();schedule(true)});
 async function load(){if(typeof transportMode!=='undefined'&&transportMode==='bluetooth')return;const started=revision;try{const response=await fetch('/state',{cache:'no-store'});if(!response.ok)return;const data=await response.json();if(started!==revision||dragId!==null)return;const p=data.servo?.pan?.target,t=data.servo?.tilt?.target;if(Number.isFinite(p)&&Number.isFinite(t)){pan=clamp(p,...limits.pan);tilt=clamp(t,...limits.tilt);render()}}catch(error){console.warn('[HEAD XY] status unavailable',error)}}
 // Existing Center/Road buttons remain operational. Resync target after their command completes.
 for(const id of ['head-center','head-road']){const button=document.getElementById(id);button?.addEventListener('click',()=>{revision++;setTimeout(load,450)})}
 document.addEventListener('transportchange',load);render();load();
})();
