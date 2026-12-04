/* V58 idle controls */
/* V56: compact XY / original D-pad toggle, calibrated targets, softened movement. */
(()=>{
 const card=document.querySelector('.head-control-card'),calibrate=document.getElementById('head-reset');if(!card||!calibrate)return;
 const heading=card.querySelector('h2'),legacyRow=card.querySelector('.button-row');
 // Track the actual Movement card height so right and left cards always align.
 const movement=document.querySelector('#left-panel .dpad-card')||document.querySelector('#left-panel .movement-card');
 function syncHeadHeight(){if(!movement)return;const h=movement.getBoundingClientRect().height;if(h>70)card.style.setProperty('--spy-head-height',`${h}px`)}
 syncHeadHeight();
 if(movement&&typeof ResizeObserver!=='undefined')new ResizeObserver(syncHeadHeight).observe(movement);
 window.addEventListener('resize',syncHeadHeight);

 const originals=['head-up','head-down','head-left','head-right','head-center','head-road'];
 const slots=new Map(originals.map(id=>{const el=document.getElementById(id);const mark=document.createComment(id);el?.parentNode?.insertBefore(mark,el);return [id,mark]}));
 const old=card.querySelector('.head-xy-layout');if(old){for(const id of ['head-reset','head-center','head-road','head-missile']){const el=old.querySelector('#'+id);if(el)card.append(el)}old.remove()}card.querySelector('.head-xy-inline')?.remove();card.querySelector('#head-xy-open')?.remove();
 const toggle=document.createElement('button');toggle.id='head-mode-toggle';toggle.type='button';toggle.textContent='✣';toggle.title='Switch to original head D-pad';toggle.setAttribute('aria-label',toggle.title);
 const readout=document.createElement('span');readout.id='head-xy-readout';readout.textContent=' P 0° .T 0°';
 heading?.prepend(toggle);heading?.append(readout);
 const layout=document.createElement('div');layout.className='head-xy-layout';layout.innerHTML='<div class="head-xy-pad" id="head-xy-pad" tabindex="0" role="group" aria-label="Pan and tilt position"><span class="head-xy-cross-h"></span><span class="head-xy-cross-v"></span><span id="head-xy-dot"></span><span id="head-xy-status" role="status"></span></div><div class="head-xy-shortcuts"></div>';
 heading?.insertAdjacentElement('afterend',layout);
 const tools=layout.querySelector('.head-xy-shortcuts'),pad=layout.querySelector('#head-xy-pad'),dot=layout.querySelector('#head-xy-dot'),status=layout.querySelector('#head-xy-status');
 let missile=document.getElementById('head-missile');if(!missile){missile=document.createElement('button');missile.id='head-missile';missile.type='button';missile.textContent='🚀';missile.title='Random robot sound';missile.onclick=null}
 const media=document.querySelector('#right-panel .media-card');if(media){const listen=document.getElementById('listen-button');if(listen)listen.after(missile);else media.append(missile)}
 const restore=()=>{for(const id of originals){const mark=slots.get(id),el=document.getElementById(id);if(mark?.parentNode&&el)mark.after(el)}let presets=legacyRow?.querySelector('.head-presets');if(!presets&&legacyRow){presets=document.createElement('span');presets.className='head-presets';legacyRow.insertBefore(presets,document.getElementById('head-right'))}for(const id of ['head-center','head-road']){const el=document.getElementById(id);if(el&&presets)presets.append(el)}};
 const place=()=>{tools.prepend(toggle);for(const id of ['head-reset','head-center','head-road']){const el=document.getElementById(id);if(el)tools.append(el)}};
 calibrate.textContent='↔';calibrate.title='PAN / TILT center offsets';calibrate.setAttribute('aria-label',calibrate.title);
 calibrate.onclick=async()=>{if(window.spyTurtleIdle)return;
  if(document.querySelector('.spy-head-calibration-modal'))return;
  const panControl=document.getElementById('pan-center-slider')?.closest('.admin-slider');if(!panControl)return;
  const parent=panControl.parentNode,next=panControl.nextSibling;
  const overlay=document.createElement('div');overlay.className='spy-grid-modal spy-head-calibration-modal';overlay.setAttribute('role','dialog');overlay.setAttribute('aria-modal','true');overlay.setAttribute('aria-label','PAN and TILT offsets');
  const panel=document.createElement('div');panel.className='spy-grid-modal-panel';panel.innerHTML='<div class="spy-grid-modal-heading"><strong>↔ Head center offsets</strong><button type="button" id="head-offset-close" aria-label="Close">×</button></div>';
  panel.append(panControl);
  const tiltControl=document.createElement('div');tiltControl.className='admin-slider';tiltControl.innerHTML='<label for="head-tilt-offset">Tilt center offset <strong id="head-tilt-value">0°</strong></label><input id="head-tilt-offset" type="range" min="-20" max="20" step="1" value="0"><button type="button" id="head-tilt-zero" style="width:auto;padding:0 12px">Reset offset</button>';
  panel.append(tiltControl);overlay.append(panel);document.body.append(overlay);
  const dismiss=()=>{parent.insertBefore(panControl,next);overlay.remove();loadOffsets()};panel.querySelector('#head-offset-close').onclick=dismiss;overlay.onclick=e=>{if(e.target===overlay)dismiss()};
  if(typeof panOffsetLoad==='function')panOffsetLoad();
  const slider=panel.querySelector('#head-tilt-offset'),value=panel.querySelector('#head-tilt-value'),zero=panel.querySelector('#head-tilt-zero');
  slider.disabled=true;zero.disabled=true;
  if(typeof transportMode!=='undefined'&&transportMode==='bluetooth'){value.textContent='Wi-Fi only';return}
  try{const r=await fetch('/admin/servos/offsets',{cache:'no-store'}),d=await r.json();if(!r.ok)throw Error(d.detail||r.status);slider.value=d.tilt;value.textContent=d.tilt+'°';slider.disabled=false;zero.disabled=false;offsetPan=Number(d.pan)||0;offsetTilt=Number(d.tilt)||0}catch(e){value.textContent='Unavailable';console.error('[HEAD OFFSET]',e)}
  slider.oninput=()=>{value.textContent=slider.value+'°'};
  const save=async v=>{slider.disabled=true;zero.disabled=true;try{const r=await fetch('/admin/servos/tilt-center',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({offset:Number(v)})}),d=await r.json();if(!r.ok)throw Error(d.detail||r.status);slider.value=d.offset;value.textContent=d.offset+'°';offsetTilt=Number(d.offset)||0;epoch++;setTimeout(load,350)}catch(e){alert('Tilt offset: '+e.message)}finally{slider.disabled=false;zero.disabled=false}};
  slider.onchange=()=>save(slider.value);zero.onclick=()=>save(0);
 };
 const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));let pan=0,tilt=0,cmdPan=0,cmdTilt=0,offsetPan=0,offsetTilt=0,active=null,requesting=false,epoch=0,interval=null,lastRequest=0,mode='xy',presetPending=false;
 function render(){dot.style.left=`${(pan+75)/150*100}%`;dot.style.top=`${(tilt+60)/120*100}%`;readout.textContent=` P ${Math.round(pan)}° .T ${Math.round(tilt)}°`}
 function statusText(s){status.textContent=s;status.title=s}
 let inFlight=false,queued=null,sendTimer=null;
 function transmit(){
  if(mode!=='xy'||presetPending||window.spyTurtleIdle)return;
  queued={pan:Math.round(pan),tilt:Math.round(tilt),version:epoch};
  if(inFlight)return;
  const run=async()=>{
   if(inFlight||!queued)return;
   const target=queued;queued=null;inFlight=true;
   try{await sendCommand('head','position',{pan:target.pan,tilt:target.tilt});if(target.version===epoch)statusText('')}
   catch(e){statusText('!');console.error('[HEAD XY]',e)}
   finally{inFlight=false;if(queued&&mode==='xy'&&!presetPending)run()}
  };run();
 }
 function queueSend(delay=0){if(sendTimer!==null)clearTimeout(sendTimer);sendTimer=setTimeout(()=>{sendTimer=null;transmit()},delay)}
 function point(e){if(window.spyTurtleIdle)return;const r=pad.getBoundingClientRect();if(!r.width||!r.height)return;pan=clamp((e.clientX-r.left)/r.width*150-75,-75,75);tilt=clamp((e.clientY-r.top)/r.height*120-60,-60,60);epoch++;render()}
 pad.addEventListener('pointerdown',e=>{if(active!==null||window.spyTurtleIdle)return;e.preventDefault();active=e.pointerId;try{pad.setPointerCapture(e.pointerId)}catch{}point(e)});
 pad.addEventListener('pointermove',e=>{if(active===e.pointerId){e.preventDefault();point(e)}});
 pad.addEventListener('pointerup',e=>{if(active===e.pointerId){point(e);active=null;queueSend()}});
 pad.addEventListener('pointercancel',e=>{if(active===e.pointerId){active=null;queueSend()}});
 pad.addEventListener('keydown',e=>{if(window.spyTurtleIdle){e.preventDefault();return}const n=e.shiftKey?10:5;if(e.key==='ArrowLeft')pan=clamp(pan-n,-75,75);else if(e.key==='ArrowRight')pan=clamp(pan+n,-75,75);else if(e.key==='ArrowUp')tilt=clamp(tilt-n,-60,60);else if(e.key==='ArrowDown')tilt=clamp(tilt+n,-60,60);else return;e.preventDefault();epoch++;render();queueSend(120)});
 async function loadOffsets(){if(typeof transportMode!=='undefined'&&transportMode==='bluetooth')return;try{const r=await fetch('/admin/servos/offsets',{cache:'no-store'});if(r.ok){const d=await r.json();offsetPan=Number(d.pan)||0;offsetTilt=Number(d.tilt)||0}}catch(e){console.warn('[HEAD OFFSETS]',e)}}
 async function load(){if(typeof transportMode!=='undefined'&&transportMode==='bluetooth')return;const version=epoch;try{await loadOffsets();const r=await fetch('/state',{cache:'no-store'});if(!r.ok)return;const d=await r.json();if(version!==epoch||active!==null||requesting)return;const p=d.servo?.pan?.target,t=d.servo?.tilt?.target;if(Number.isFinite(p)&&Number.isFinite(t)){pan=cmdPan=clamp(p-offsetPan,-75,75);tilt=cmdTilt=clamp(t-offsetTilt,-60,60);render()}}catch(e){console.warn('[HEAD XY STATE]',e)}}
 const setMode=v=>{epoch++;if(sendTimer!==null){clearTimeout(sendTimer);sendTimer=null}queued=null;presetPending=v==='dpad';mode=v;card.classList.toggle('head-xy-card',v==='xy');card.classList.toggle('head-dpad-card',v==='dpad');layout.hidden=v!=='xy';readout.hidden=false;if(v==='dpad'){restore();card.append(toggle,calibrate);toggle.textContent='⊞';toggle.title='Switch to XY head pad'}else{place();toggle.textContent='✣';toggle.title='Switch to original D-pad';load()}toggle.setAttribute('aria-label',toggle.title);localStorage.setItem('spy_head_mode',v)};
 toggle.onclick=()=>setMode(mode==='xy'?'dpad':'xy');
 // Presets are expressed in calibrated coordinates, not physical servo angles.
 for(const [id,p,t] of [['head-center',0,0],['head-road',0,30]])document.getElementById(id)?.addEventListener('click',()=>{
  epoch++;if(sendTimer!==null){clearTimeout(sendTimer);sendTimer=null}queued=null;presetPending=true;pan=cmdPan=p;tilt=cmdTilt=t;render();
  // The existing click handler sends the physical center/road command.
  // Hold the XY sender briefly so an old queued target cannot override it.
  setTimeout(()=>{presetPending=false;load()},650);
 });
 document.addEventListener('spyturtle:turtle-reset',()=>{
  epoch++;if(sendTimer!==null){clearTimeout(sendTimer);sendTimer=null}queued=null;active=null;presetPending=false;
  pan=cmdPan=0;tilt=cmdTilt=0;render();statusText('');
 });
 document.addEventListener('spyturtle:idle-ui',e=>{const idle=!!e.detail.idle;if(idle){epoch++;if(sendTimer!==null){clearTimeout(sendTimer);sendTimer=null}queued=null;active=null}pad.classList.toggle('spy-idle-disabled',idle);for(const id of ['head-reset','head-center','head-road']){const b=document.getElementById(id);if(b)b.disabled=idle}});
 document.addEventListener('transportchange',load);
 setMode(localStorage.getItem('spy_head_mode')==='dpad'?'dpad':'xy');render();load();
})();
