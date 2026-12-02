/* V23: head calibration shortcut and playful sound action. */
(()=>{
 const card=document.querySelector('.head-control-card'),calibrate=document.getElementById('head-reset');
 if(!card||!calibrate)return;
 calibrate.textContent='↔';calibrate.title='Calibrate pan center';calibrate.setAttribute('aria-label','Calibrate pan center');
 calibrate.onclick=()=>{
  if(document.querySelector('.spy-head-calibration-modal'))return;
  const control=document.getElementById('pan-center-slider')?.closest('.admin-slider');
  if(!control)return;
  const parent=control.parentNode,next=control.nextSibling;
  const overlay=document.createElement('div');overlay.className='spy-grid-modal spy-head-calibration-modal';overlay.setAttribute('role','dialog');overlay.setAttribute('aria-modal','true');overlay.setAttribute('aria-label','Pan center calibration');
  const panel=document.createElement('div');panel.className='spy-grid-modal-panel';
  const heading=document.createElement('div');heading.className='spy-grid-modal-heading';heading.textContent='↔ Pan center calibration';
  const close=document.createElement('button');close.type='button';close.textContent='×';close.setAttribute('aria-label','Close');
  const dismiss=()=>{parent.insertBefore(control,next);overlay.remove()};
  close.onclick=dismiss;heading.append(close);panel.append(heading,control);
  overlay.append(panel);overlay.onclick=e=>{if(e.target===overlay)dismiss()};
  document.body.append(overlay);
  if(typeof panOffsetLoad==='function')panOffsetLoad();
 };
 const missile=document.createElement('button');missile.id='head-missile';missile.type='button';missile.textContent='🚀';missile.title='Play a random robot sound';missile.setAttribute('aria-label','Play a random robot sound');
 missile.onclick=async()=>{
  if(missile.disabled||localStorage.getItem('spy_grid_vision_mode')==='turtle'||localStorage.getItem('spy_grid_vision_mode')==='thermal')return;
  const sounds=['robot1','robot2','robot3','robot4'];
  missile.disabled=true;
  try{await sendCommand('sound',sounds[Math.floor(Math.random()*sounds.length)])}
  catch(error){if(typeof showCommandError==='function')showCommandError(error);else console.error(error)}
  finally{missile.disabled=false}
 };
 card.append(missile);
 const open=document.createElement('button');open.id='head-xy-open';open.type='button';open.textContent='⊞';open.title='2D head target (pan / tilt)';open.setAttribute('aria-label','Open 2D head control');card.append(open);
 open.onclick=()=>{
  if(document.getElementById('head-xy-modal'))return;
  const overlay=document.createElement('div');overlay.id='head-xy-modal';overlay.className='spy-head-xy-overlay';overlay.setAttribute('role','dialog');overlay.setAttribute('aria-modal','true');overlay.setAttribute('aria-label','Head pan and tilt target');
  overlay.innerHTML='<div class="spy-head-xy-panel"><div class="spy-head-xy-heading"><strong>Head target · PAN / TILT</strong><button type="button" id="head-xy-close" aria-label="Close">×</button></div><div id="head-xy-pad" class="spy-head-xy-pad" role="slider" tabindex="0" aria-label="Pan and tilt target"><span class="spy-head-xy-horizontal"></span><span class="spy-head-xy-vertical"></span><span id="head-xy-dot"></span><span class="spy-head-xy-up">UP</span><span class="spy-head-xy-down">DOWN</span><span class="spy-head-xy-left">LEFT</span><span class="spy-head-xy-right">RIGHT</span></div><div class="spy-head-xy-values"><span id="head-xy-pan">PAN 0°</span><span id="head-xy-tilt">TILT 0°</span></div><div class="spy-head-xy-actions"><button type="button" id="head-xy-center">◎ Center</button><button type="button" id="head-xy-road">↘ Road</button><button type="button" id="head-xy-calibrate">↔ Pan offset</button></div><div class="spy-head-xy-hint" id="head-xy-status">Drag to aim · target position</div></div>';
  document.body.append(overlay);
  const pad=overlay.querySelector('#head-xy-pad'),dot=overlay.querySelector('#head-xy-dot'),panLabel=overlay.querySelector('#head-xy-pan'),tiltLabel=overlay.querySelector('#head-xy-tilt'),status=overlay.querySelector('#head-xy-status');
  const clamp=(v,min,max)=>Math.max(min,Math.min(max,v));let pan=0,tilt=0,dragging=false,lastSent=0,timer=null,busy=false,queued=false,closed=false;
  function render(){dot.style.left=`${(pan+75)/150*100}%`;dot.style.top=`${(tilt+60)/120*100}%`;panLabel.textContent=`PAN ${Math.round(pan)}°`;tiltLabel.textContent=`TILT ${Math.round(tilt)}°`;pad.setAttribute('aria-valuetext',`Pan ${Math.round(pan)} degrees, tilt ${Math.round(tilt)} degrees`)}
  async function send(){if(closed||busy){queued=true;return}busy=true;lastSent=Date.now();try{await sendCommand('head','position',{pan:Math.round(pan),tilt:Math.round(tilt)});status.textContent='Target sent'}catch(error){status.textContent='Head: '+error.message}finally{busy=false;if(queued&&!closed){queued=false;send()}}}
  function schedule(immediate=false){if(timer){clearTimeout(timer);timer=null}const wait=immediate?0:Math.max(0,150-(Date.now()-lastSent));if(wait===0)send();else timer=setTimeout(()=>{timer=null;send()},wait)}
  function point(event){const rect=pad.getBoundingClientRect();pan=clamp(((event.clientX-rect.left)/rect.width)*150-75,-75,75);tilt=clamp(((event.clientY-rect.top)/rect.height)*120-60,-60,60);render();schedule()}
  pad.onpointerdown=e=>{e.preventDefault();dragging=true;pad.setPointerCapture(e.pointerId);point(e)};
  pad.onpointermove=e=>{if(dragging){e.preventDefault();point(e)}};
  pad.onpointerup=e=>{if(dragging){dragging=false;point(e);schedule(true)}};
  pad.onpointercancel=()=>{dragging=false};
  pad.onkeydown=e=>{const step=e.shiftKey?10:5;if(e.key==='ArrowLeft')pan=clamp(pan-step,-75,75);else if(e.key==='ArrowRight')pan=clamp(pan+step,-75,75);else if(e.key==='ArrowUp')tilt=clamp(tilt-step,-60,60);else if(e.key==='ArrowDown')tilt=clamp(tilt+step,-60,60);else return;e.preventDefault();render();schedule(true)};
  const close=()=>{closed=true;if(timer)clearTimeout(timer);overlay.remove()};overlay.querySelector('#head-xy-close').onclick=close;overlay.onclick=e=>{if(e.target===overlay)close()};
  overlay.querySelector('#head-xy-center').onclick=()=>{document.getElementById('head-center')?.click();pan=0;tilt=0;render();status.textContent='Center requested'};
  overlay.querySelector('#head-xy-road').onclick=()=>{document.getElementById('head-road')?.click();pan=0;tilt=30;render();status.textContent='Road requested'};
  overlay.querySelector('#head-xy-calibrate').onclick=()=>{close();calibrate.click()};
  async function load(){if(typeof transportMode!=='undefined'&&transportMode==='bluetooth'){status.textContent='Drag to aim · Bluetooth';return}try{const response=await fetch('/state',{cache:'no-store'});if(!response.ok)throw Error('status unavailable');const data=await response.json();const p=data.servo?.pan?.target,t=data.servo?.tilt?.target;if(Number.isFinite(p)&&Number.isFinite(t)){pan=clamp(p,-75,75);tilt=clamp(t,-60,60);render()}}catch(error){status.textContent='Target not synced · drag to aim'}}
  render();load();
 };
})();
