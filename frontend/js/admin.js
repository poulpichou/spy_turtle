/* V58 idle controls */
// [SHELL DIAG PATCH]
const adminResult=document.getElementById("admin-result");
(function(){
    const restart=document.querySelector('[data-admin-action="restart"]');
    if(!restart)return;
    const reset=document.createElement("button");reset.type="button";reset.textContent="Reset Turtle";reset.dataset.adminAction="reset";restart.before(reset);
    const headReset=document.getElementById("head-reset");
    if(headReset)headReset.onclick=()=>document.getElementById("head-center")?.click();
    reset.onclick=async()=>{
        if(reset.disabled)return;
        reset.disabled=true;if(headReset)headReset.disabled=true;
        try{
            const data=transportMode==="bluetooth"?await bluetoothAdminRequest("turtle_reset"):await (async()=>{
                const response=await fetch("/admin/turtle/reset",{method:"POST"});const data=await response.json();
                if(!response.ok)throw Error(data.detail||'HTTP '+response.status);return data;
            })();
            if(data.state==='restarting'){
                adminResult.textContent='GPIO restarting...';
                let finished=false;
                for(let i=0;i<35;i++){
                    await new Promise(resolve=>setTimeout(resolve,1000));
                    const state=transportMode==="bluetooth"?await bluetoothAdminRequest("turtle_reset_status"):await (async()=>{
                        const check=await fetch('/admin/turtle/reset/status');if(!check.ok)throw Error('GPIO restart status unavailable');return check.json();
                    })();
                    if(state.state==='ready'){adminResult.textContent='GPIO server restarted successfully';document.dispatchEvent(new Event('spyturtle:turtle-reset'));finished=true;break}
                    if(state.state==='failed')throw Error(state.error||'GPIO restart failed');
                }
                if(!finished)throw Error('GPIO restart status timed out');
            }else{adminResult.textContent=data.ok?'Turtle reset completed':'Reset failed: '+JSON.stringify(data);if(data.ok)document.dispatchEvent(new Event('spyturtle:turtle-reset'))}
        }catch(error){adminResult.textContent="Reset failed: "+error.message}
        finally{reset.disabled=false;if(headReset)headReset.disabled=false}
    };
})();
const motorCorrectionToggle=document.getElementById('motor-correction-toggle'),motorCorrectionStatus=document.getElementById('motor-correction-status');
async function loadMotorCorrection(){
    if(!motorCorrectionToggle)return;
    try{
        const state=await adminGet('/admin/motors/correction');
        motorCorrectionToggle.checked=!!state.enabled;motorCorrectionToggle.disabled=!state.available;
        motorCorrectionStatus.textContent=state.available?(state.enabled?'Correction ON':'Correction OFF · encoders ready'):(state.reason||'Encoders unavailable · check GPIO wiring and settings');
    }catch(error){motorCorrectionToggle.disabled=true;motorCorrectionStatus.textContent='Correction unavailable: '+error.message}
}
if(motorCorrectionToggle)motorCorrectionToggle.onchange=async()=>{
    motorCorrectionToggle.disabled=true;
    try{
        const state=await adminPost('/admin/motors/correction',{enabled:motorCorrectionToggle.checked});
        motorCorrectionToggle.checked=!!state.enabled;adminResult.textContent='Trajectory correction '+(state.enabled?'enabled':'disabled');
    }catch(error){adminResult.textContent='Motor correction: '+error.message}
    finally{await loadMotorCorrection()}
};
document.addEventListener('transportchange',loadMotorCorrection);
document.querySelector('[data-view="admin"]')?.addEventListener('click',loadMotorCorrection);
loadMotorCorrection();
const volumeSlider=document.getElementById("volume-slider"),volumeValue=document.getElementById("volume-value");
const microSlider=document.getElementById("micro-slider"),microValue=document.getElementById("micro-value");const driveSpeedSlider=document.getElementById("drive-speed-slider"),driveSpeedValue=document.getElementById("drive-speed-value");const cameraFpsSlider=document.getElementById("camera-fps-slider"),cameraFpsValue=document.getElementById("camera-fps-value");
const idleToggle=document.getElementById("idle-toggle");
const powerButtons={back_screen:document.getElementById("back-screen-toggle"),eyes:document.getElementById("eyes-toggle"),shell_light:document.getElementById("shell-light-toggle")};
const powerSelects={back_screen:"shell-select",eyes:"face-select",shell_light:"led-select"};
const localFeatureButtons={animation:{button:document.getElementById("animation-toggle"),select:"animation-select",card:".animation-card",storage:"spy_turtle_animation_enabled"},sound:{button:document.getElementById("sound-toggle"),select:"sound-select",card:".sound-card",storage:"spy_turtle_sound_enabled"}};
const idleDirectionalIds=["forward","backward","left","right","stop","head-up","head-down","head-left","head-right","head-center"];
const idleControlIds=["photo-button","listen-button","record-message","screen-message-button","head-road","head-reset","head-missile","drive-turbo"];
let runtimePower={idle_mode:false,back_screen:true,eyes:true,shell_light:true,microphone_sensitivity:60};
let localFeatures={animation:localStorage.getItem(localFeatureButtons.animation.storage)!=="false",sound:localStorage.getItem(localFeatureButtons.sound.storage)!=="false"};
let wifiTimer=null;

const bluetoothAdminActions={
    "/admin/turtle/restart":"restart","/admin/system/reboot":"reboot","/admin/system/shutdown":"shutdown",
    "/admin/network/degraded":"ble_vision_degraded","/admin/wifi/authorize-current":"wifi_authorize_current","/admin/wifi":"wifi_add","/admin/wifi/connect":"wifi_connect","/admin/wifi/delete":"wifi_delete","/admin/https/local-ip":"https_add_current_ip",
    "/admin/audio/volume":"volume_set","/admin/power/component":"power_component","/admin/power/idle":"idle",
    "/admin/audio/microphone-sensitivity":"microphone_sensitivity","/admin/leds/brightness":"led_brightness_set",
    "/admin/motors/speed":"motor_speed_set","/admin/motors/correction":"motor_correction_set",
    "/vision/enable":"vision_enable","/vision/interval":"vision_interval"
};
async function adminPost(path,body){
    if(transportMode==="bluetooth")return bluetoothAdminRequest(bluetoothAdminActions[path],body||{});
    const response=await fetch(path,{method:"POST",headers:{"Content-Type":"application/json"},body:body?JSON.stringify(body):null});
    const text=await response.text(),data=text?JSON.parse(text):{ok:response.ok,message:"Command sent"};
    if(!response.ok)throw Error(data.detail||`HTTP ${response.status}`);
    return data;
}
async function adminGet(path){
    if(transportMode==="bluetooth"){
        if(path==="/admin/network/degraded")return bluetoothAdminRequest("ble_vision_status");
        if(path==="/admin/wifi")return bluetoothAdminRequest("wifi_status");
        if(path==="/admin/audio/volume")return bluetoothAdminRequest("volume_get");
        if(path==="/admin/power")return bluetoothAdminRequest("power_get");
        if(path==="/admin/leds/brightness")return bluetoothAdminRequest("led_brightness_get");
        if(path==="/admin/motors/speed")return bluetoothAdminRequest("motor_speed_get");
        if(path==="/admin/motors/correction")return bluetoothAdminRequest("motor_correction_get");
        throw new Error(`Unsupported Bluetooth admin GET: ${path}`);
    }
    const response=await fetch(path,{cache:"no-store"});
    const text=await response.text(),data=text?JSON.parse(text):{};
    if(!response.ok)throw Error(data.detail||`HTTP ${response.status}`);
    return data;
}
const ledBrightnessSlider=document.getElementById("led-brightness-slider"),ledBrightnessValue=document.getElementById("led-brightness-value");
function showLedBrightness(value){if(ledBrightnessValue)ledBrightnessValue.textContent=`${value}%`}
async function loadLedBrightness(){try{const data=await adminGet("/admin/leds/brightness");ledBrightnessSlider.value=data.brightness;showLedBrightness(data.brightness)}catch(error){console.warn("[LED BRIGHTNESS]",error)}}
if(ledBrightnessSlider){
    ledBrightnessSlider.oninput=()=>showLedBrightness(ledBrightnessSlider.value);
    ledBrightnessSlider.onchange=async()=>{try{const data=await adminPost("/admin/leds/brightness",{brightness:Number(ledBrightnessSlider.value)});showLedBrightness(data.brightness);adminResult.textContent=`LED intensity: ${data.brightness}%`}catch(error){adminResult.textContent=error.message}};
}
function showVolume(value){volumeValue.textContent=`${value}%`}
function showMicro(value){microValue.textContent=`${value}%`}function showDriveSpeed(value){driveSpeedValue.textContent=`${value}%`;window.spySyncDriveSpeed?.(value)}function showCameraFps(value){cameraFpsValue.textContent=`${value} fps`}
function setSelectDisabled(id,disabled){
    const select=document.getElementById(id);if(!select)return;
    select.disabled=disabled;
    select.closest(".compact-select")?.classList.toggle("disabled",disabled);
}
function applyLocalFeature(name){
    const config=localFeatureButtons[name],enabled=localFeatures[name],idle=runtimePower.idle_mode;
    config.button.classList.toggle("active",enabled&&!idle);
    config.button.classList.toggle("off",!enabled||idle);
    config.button.disabled=idle;
    document.querySelector(config.card)?.classList.toggle("feature-disabled",!enabled||idle);
    setSelectDisabled(config.select,!enabled||idle);
}
function toggleLocalFeature(name){
    if(runtimePower.idle_mode)return;
    localFeatures[name]=!localFeatures[name];
    localStorage.setItem(localFeatureButtons[name].storage,String(localFeatures[name]));
    applyLocalFeature(name);
}
function applyPowerFeature(name,button){
    const enabled=!!runtimePower[name],idle=runtimePower.idle_mode,disabled=!enabled||idle;
    button.classList.toggle("active",enabled&&!idle);
    button.classList.toggle("off",disabled);
    button.disabled=idle;
    button.closest(".right-control")?.classList.toggle("feature-disabled",disabled);
    setSelectDisabled(powerSelects[name],disabled);
}
function applyPowerState(state){
    runtimePower={...runtimePower,...state};
    idleToggle.classList.toggle("active",runtimePower.idle_mode);
    const idleLabel=idleToggle.querySelector("span");if(idleLabel)idleLabel.textContent="Idle";

    for(const [name,button] of Object.entries(powerButtons))applyPowerFeature(name,button);
    document.dispatchEvent(new CustomEvent("turtlepowerchange",{detail:{...runtimePower}}));
    idleDirectionalIds.forEach(id=>{const button=document.getElementById(id);if(button)button.disabled=runtimePower.idle_mode});
    idleControlIds.forEach(id=>{const element=document.getElementById(id);if(element)element.disabled=runtimePower.idle_mode});
    document.dispatchEvent(new CustomEvent("spyturtle:idle-ui",{detail:{idle:!!runtimePower.idle_mode}}));
    applyLocalFeature("animation");applyLocalFeature("sound");
    microSlider.value=runtimePower.microphone_sensitivity??60;showMicro(microSlider.value);
    if(typeof setDashboardIdle==="function")setDashboardIdle(runtimePower.idle_mode);
    if(runtimePower.idle_mode){stopCameraRefresh();stopThermal()}
    else if(typeof activeView!=="undefined"){
        if(activeView==="camera")startCameraRefresh();
        else if(activeView==="thermal"&&!thermalTimer)startThermal();
    }
    scheduleWifi();
}
async function loadPower(){try{applyPowerState(await adminGet("/admin/power"))}catch(error){console.error("[POWER]",error)}}
async function loadVolume(){try{const data=await adminGet("/admin/audio/volume");volumeSlider.value=data.volume;showVolume(data.volume)}catch(error){console.error("[VOLUME]",error)}}async function loadDriveSpeed(){try{const data=await adminGet("/admin/motors/speed");driveSpeedSlider.value=data.speed;showDriveSpeed(data.speed)}catch(error){console.error("[MOTOR SPEED]",error)}}function loadCameraFps(){const fps=getCameraFps();cameraFpsSlider.value=fps;showCameraFps(fps)}

document.querySelectorAll('[data-admin-action="restart"],[data-admin-action="reboot"],[data-admin-action="shutdown"]').forEach(button=>button.onclick=async()=>{
    const action=button.dataset.adminAction,labels={restart:"restart Spy Turtle",reboot:"reboot the Raspberry Pi",shutdown:"shut down the Raspberry Pi"};
    if(!confirm(`Really ${labels[action]}?`))return;
    try{adminResult.textContent=(await adminPost(action==="restart"?"/admin/turtle/restart":`/admin/system/${action}`)).message}
    catch(error){adminResult.textContent=["restart","reboot","shutdown"].includes(action)?"Command sent":error.message}
});
volumeSlider.oninput=()=>showVolume(volumeSlider.value);
volumeSlider.onchange=async()=>{try{const data=await adminPost("/admin/audio/volume",{volume:Number(volumeSlider.value)});showVolume(data.volume);adminResult.textContent=data.message}catch(error){adminResult.textContent=error.message}};
microSlider.oninput=()=>showMicro(microSlider.value);
microSlider.onchange=async()=>{try{const data=await adminPost("/admin/audio/microphone-sensitivity",{sensitivity:Number(microSlider.value)});applyPowerState(data);adminResult.textContent="Micro sensitivity saved"}catch(error){adminResult.textContent=error.message}};driveSpeedSlider.oninput=()=>showDriveSpeed(driveSpeedSlider.value);driveSpeedSlider.onchange=async()=>{try{const data=await adminPost("/admin/motors/speed",{speed:Number(driveSpeedSlider.value)});driveSpeedSlider.value=data.speed;showDriveSpeed(data.speed);adminResult.textContent=data.message}catch(error){adminResult.textContent=error.message}};cameraFpsSlider.oninput=()=>showCameraFps(cameraFpsSlider.value);cameraFpsSlider.onchange=()=>{const fps=setCameraFps(cameraFpsSlider.value);showCameraFps(fps);adminResult.textContent=`Camera refresh set to ${fps} fps`};
idleToggle.onclick=async()=>{try{
    const data=await adminPost("/admin/power/idle",{enabled:!runtimePower.idle_mode});applyPowerState(data);
    adminResult.textContent=data.idle_mode?"Idle mode enabled.":"Idle mode disabled.";
}catch(error){adminResult.textContent=error.message}};
for(const [name,button] of Object.entries(powerButtons))button.onclick=async()=>{try{const data=await adminPost("/admin/power/component",{component:name,enabled:!runtimePower[name]});applyPowerState(data)}catch(error){adminResult.textContent=error.message}};
localFeatureButtons.animation.button.onclick=()=>toggleLocalFeature("animation");
localFeatureButtons.sound.button.onclick=()=>toggleLocalFeature("sound");
document.querySelectorAll(".center-tab").forEach(tab=>tab.addEventListener("click",()=>{if(runtimePower.idle_mode)setTimeout(()=>{stopCameraRefresh();stopThermal()},0)}));

function showLocalRobotIp(){
    const input=document.getElementById("network-probe-ip");if(!input)return;
    try{input.value=new URL(spyLocalUrl).hostname}catch(error){console.warn("[NETWORK] Local IP",error)}
}
showLocalRobotIp();
function setupWifiUI(){
    const row=document.querySelector(".wifi-row");if(!row)return;
    const nickname=document.createElement("input");nickname.id="wifi-nickname";nickname.placeholder="Nickname";row.prepend(nickname);
    const list=document.createElement("div");list.id="wifi-networks";list.className="wifi-networks";row.before(list);
    document.getElementById("wifi-add").onclick=addWifi;
    document.getElementById("wifi-authorize-current").onclick=async()=>{try{const data=await adminPost("/admin/wifi/authorize-current",{});adminResult.textContent=data.message;await loadWifi()}catch(error){adminResult.textContent=error.message}};

}
async function addWifi(){
    const nickname=document.getElementById("wifi-nickname").value.trim(),ssid=document.getElementById("wifi-ssid").value.trim(),password=document.getElementById("wifi-password").value;
    if(!ssid||!password){adminResult.textContent="SSID and password are required";return}
    try{
        const data=await adminPost("/admin/wifi",{nickname,ssid,password});
        adminResult.textContent=data.message;document.getElementById("wifi-password").value="";
        await loadWifi();
    }catch(error){adminResult.textContent=`Wi-Fi: ${error.message}`;setTimeout(loadWifi,3000)}
}
function renderWifi(data){
    setWifiTransportName(data.current?.nickname||data.current?.ssid||"Offline");
    const list=document.getElementById("wifi-networks");if(!list)return;
    list.replaceChildren();const title=document.createElement("div");title.className="wifi-title";title.textContent="Known networks";list.appendChild(title);
    if(!data.networks?.length){const empty=document.createElement("div");empty.className="wifi-empty";empty.textContent="No saved Wi-Fi networks";list.appendChild(empty);return}
    for(const network of data.networks){
        const item=document.createElement("div");item.className=`wifi-network${network.active?" active":""}`;
        const info=document.createElement("div");info.className="wifi-network-info";const label=document.createElement("strong");label.textContent=network.nickname;const ssid=document.createElement("span");ssid.textContent=network.ssid;info.append(label,ssid);
        const actions=document.createElement("div");actions.className="wifi-network-actions";
        const connect=document.createElement("button");connect.textContent=network.active?"Connected":"Connect";connect.disabled=network.active;connect.onclick=async()=>{try{adminResult.textContent=(await adminPost("/admin/wifi/connect",{ssid:network.ssid})).message;setTimeout(loadWifi,2500)}catch(error){adminResult.textContent=error.message}};
        const remove=document.createElement("button");remove.textContent="Delete";remove.className="danger";remove.onclick=async()=>{if(!confirm(`Forget ${network.nickname}?`))return;try{adminResult.textContent=(await adminPost("/admin/wifi/delete",{ssid:network.ssid})).message;await loadWifi()}catch(error){adminResult.textContent=error.message}};
        actions.append(connect,remove);item.append(info,actions);list.appendChild(item);
    }
}
async function loadWifi(){try{renderWifi(await adminGet("/admin/wifi"))}catch(error){console.error("[WIFI]",error)}scheduleWifi()}
function scheduleWifi(){if(wifiTimer)clearTimeout(wifiTimer);wifiTimer=setTimeout(loadWifi,runtimePower.idle_mode?30000:15000)}

document.addEventListener("transportchange",async()=>{await Promise.allSettled([loadPower(),loadVolume(),loadDriveSpeed(),loadLedBrightness(),loadWifi()]);loadCameraFps()});
(async()=>{setupWifiUI();applyLocalFeature("animation");applyLocalFeature("sound");await Promise.allSettled([loadVolume(),loadPower(),loadDriveSpeed(),loadLedBrightness(),loadWifi()]);loadCameraFps()})();

// Face recognition and log display controls (Wi-Fi + BLE).
const faceEnabled=document.getElementById("face-enabled"),faceInterval=document.getElementById("face-interval-slider"),facePerformance=document.getElementById("face-performance");
async function refreshFaceStatus(){
    try{
        const data=transportMode==="bluetooth"?await bluetoothAdminRequest("vision_status"):await (async()=>{const response=await fetch("/vision/status",{cache:"no-store"});if(!response.ok)throw Error(`HTTP ${response.status}`);return response.json()})();faceEnabled.checked=!!data.enabled;faceInterval.value=String(data.interval||2);
        facePerformance.textContent=`Faces: ${data.faces?.length||0} · References: ${data.references||0} · Last: ${data.last_ms??"--"} ms · Avg: ${data.avg_ms??"--"} ms · Max: ${data.max_ms??"--"} ms · Errors: ${data.errors||0}${data.last_error?" · "+data.last_error:""}`;
    }catch(error){facePerformance.textContent=`Face status: ${error.message}`}
}
faceEnabled.onchange=async()=>{try{await adminPost("/vision/enable",{enabled:faceEnabled.checked});await refreshFaceStatus()}catch(error){adminResult.textContent=error.message;await refreshFaceStatus()}};
faceInterval.onchange=async()=>{try{await adminPost("/vision/interval",{interval:Number(faceInterval.value)});await refreshFaceStatus()}catch(error){adminResult.textContent=error.message}};
setInterval(()=>{if(document.getElementById("admin-view").classList.contains("active"))refreshFaceStatus()},2000);
refreshFaceStatus();

// Admin organized controls V2
const faceIntervalValue=document.getElementById("face-interval-value");
const logLevelChoices=[...document.querySelectorAll('input[name="log-level-choice"]')];
function syncLogChoices(){const level=localStorage.getItem("spy_log_level")||"INFO";logLevelChoices.forEach(input=>input.checked=input.value===level)}
function syncFaceInterval(){faceIntervalValue.textContent=`${faceInterval.value} s`;faceInterval.disabled=!faceEnabled.checked}
const previousFaceRefresh=refreshFaceStatus;
refreshFaceStatus=async function(){await previousFaceRefresh();syncFaceInterval()};
faceInterval.addEventListener("input",()=>{faceIntervalValue.textContent=`${faceInterval.value} s`});
faceInterval.addEventListener("change",syncFaceInterval);
faceEnabled.addEventListener("change",()=>setTimeout(syncFaceInterval,0));
logLevelChoices.forEach(input=>input.addEventListener("change",()=>{if(input.checked)localStorage.setItem("spy_log_level",input.value)}));
syncLogChoices();syncFaceInterval();

// Bluetooth video bandwidth profile, shared between Wi-Fi and BLE admin transports.
const degradedToggle=document.getElementById("degraded-network-toggle"),degradedStatus=document.getElementById("degraded-network-status");
async function loadDegradedNetwork(){
    if(!degradedToggle)return;
    try{const data=await adminGet("/admin/network/degraded");degradedToggle.checked=!!data.degraded;degradedStatus.textContent=data.degraded?"Degraded · 320×180 · JPEG 15 · max 1 fps":"Normal · 640×360 · JPEG 25"}
    catch(error){degradedStatus.textContent="Profile unavailable: "+error.message}
}
if(degradedToggle)degradedToggle.onchange=async()=>{
    degradedToggle.disabled=true;
    try{const data=await adminPost("/admin/network/degraded",{enabled:degradedToggle.checked});degradedStatus.textContent=data.degraded?"Degraded · 320×180 · JPEG 15 · max 1 fps":"Normal · 640×360 · JPEG 25"}
    catch(error){adminResult.textContent=error.message;await loadDegradedNetwork()}
    finally{degradedToggle.disabled=false}
};
document.addEventListener("transportchange",loadDegradedNetwork);loadDegradedNetwork();

const panOffsetSlider=document.getElementById('pan-center-slider'),panOffsetLabel=document.getElementById('pan-center-value'),panOffsetZero=document.getElementById('pan-center-zero');
function panOffsetShow(v){panOffsetLabel.textContent=(Number(v)>0?'+':'')+Number(v)+'°'}
async function panOffsetLoad(){
 if(transportMode==='bluetooth'){panOffsetSlider.disabled=true;panOffsetZero.disabled=true;return}
 try{
  const r=await fetch('/admin/servos/pan-center'),d=await r.json();if(!r.ok)throw Error(d.detail||r.status);
  panOffsetSlider.value=d.offset;panOffsetShow(d.offset);panOffsetSlider.disabled=false;panOffsetZero.disabled=false
 }catch(e){panOffsetSlider.disabled=true;panOffsetZero.disabled=true;console.warn('[PAN OFFSET]',e)}
}
async function panOffsetSave(v){
 panOffsetSlider.disabled=true;panOffsetZero.disabled=true;
 try{
  const r=await fetch('/admin/servos/pan-center',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({offset:Number(v)})}),d=await r.json();
  if(!r.ok)throw Error(d.detail||r.status);panOffsetSlider.value=d.offset;panOffsetShow(d.offset)
 }catch(e){alert('Pan offset: '+e.message)}
 finally{panOffsetLoad()}
}
panOffsetSlider.oninput=()=>panOffsetShow(panOffsetSlider.value);
panOffsetSlider.onchange=()=>panOffsetSave(panOffsetSlider.value);
panOffsetZero.onclick=()=>panOffsetSave(0);
document.addEventListener('transportchange',panOffsetLoad);
document.querySelector('[data-view="admin"]')?.addEventListener('click',panOffsetLoad);
panOffsetLoad();


// Occasional face selection is stored by the robot, independently of the main face toggle.
(()=>{
    const toggle=document.getElementById("occasional-faces-toggle"),list=document.getElementById("occasional-faces-list"),status=document.getElementById("occasional-faces-status");
    if(!toggle||!list||!status)return;
    let state=null,reading=false,saving=false,revision=0;const inputs=new Map();
    async function request(body){
        if(transportMode==="bluetooth")return bluetoothAdminRequest(body?"vision_occasional_set":"vision_occasional_status",body||{});
        const response=await fetch("/vision/occasional",body?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)}:{cache:"no-store"});
        if(!response.ok)throw Error(`HTTP ${response.status}`);return response.json();
    }
    function render(data){
        state=data;toggle.checked=data.enabled;toggle.disabled=saving;toggle.setAttribute("aria-expanded",String(data.enabled));list.hidden=!data.enabled;
        const ids=data.people.map(([id])=>id);
        if(ids.join("|")!==Array.from(inputs.keys()).join("|")){
            inputs.clear();list.replaceChildren();
            for(const [id,name] of data.people){
                const label=document.createElement("label"),input=document.createElement("input");input.type="checkbox";input.onchange=()=>save({person:id,enabled:input.checked});
                label.append(input,document.createTextNode(name));list.append(label);inputs.set(id,input);
            }
        }
        for(const [id,,selected] of data.people){const input=inputs.get(id);input.checked=selected;input.disabled=saving}
        const count=data.people.filter(([, ,selected])=>selected).length;status.textContent=data.enabled?`${count}/${data.people.length} selected`:"Occasional faces disabled";
    }
    async function refresh(){
        if(reading||saving)return;reading=true;const version=revision;
        try{const data=await request();if(version===revision&&!saving)render(data)}
        catch(error){if(version===revision&&!saving){toggle.disabled=true;for(const input of inputs.values())input.disabled=true;status.textContent="Face selection: "+error.message}}
        finally{reading=false}
    }
    async function save(body){
        if(saving||!state)return;saving=true;revision++;toggle.disabled=true;for(const input of inputs.values())input.disabled=true;
        try{state=await request(body);saving=false;render(state);await refreshFaceStatus()}
        catch(error){saving=false;render(state);toggle.disabled=true;for(const input of inputs.values())input.disabled=true;status.textContent="Save failed: "+error.message;setTimeout(refresh,1000)}
    }
    toggle.onchange=()=>save({enabled:toggle.checked});
    setInterval(()=>{if(document.getElementById("admin-view").classList.contains("active"))refresh()},3000);refresh();
})();
