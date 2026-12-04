/* V58: keep dynamically created controls synchronized with Idle mode. */
(()=>{'use strict';let idle=false;
 const ids=['forward','backward','left','right','stop','head-up','head-down','head-left','head-right','head-center','head-road','head-reset','head-missile','drive-turbo'];
 function apply(value){idle=!!value;window.spyTurtleIdle=idle;
  for(const id of ids){const el=document.getElementById(id);if(el)el.disabled=idle}
  const system=document.querySelector('.spy-system-tile');if(system){const main=system.querySelector('.spy-tile-main'),arrow=system.querySelector('.spy-tile-arrow');if(main)main.disabled=idle;if(arrow)arrow.disabled=false}
  const reset=document.querySelector('[data-admin-action="reset"]');if(reset)reset.disabled=idle;
  document.getElementById('drive-card')?.classList.toggle('spy-idle-manual',idle);
  document.querySelector('.head-control-card')?.classList.toggle('spy-idle-manual',idle);
  document.getElementById('drive-joystick')?.classList.toggle('spy-idle-disabled',idle);
  document.getElementById('head-xy-pad')?.classList.toggle('spy-idle-disabled',idle);
 }
 document.addEventListener('spyturtle:idle-ui',e=>apply(e.detail.idle));
 document.addEventListener('turtlepowerchange',e=>apply(e.detail.idle_mode));
 // A click listener in capture phase also guards synthetic clicks on dynamic tiles.
 document.addEventListener('click',e=>{if(!idle)return;const t=e.target.closest?.('button');if(!t)return;
  if(t.matches('.spy-system-tile .spy-tile-main,[data-admin-action="reset"]')){e.preventDefault();e.stopImmediatePropagation()}
 },true);
 window.spyTurtleIdle=false;
})();
