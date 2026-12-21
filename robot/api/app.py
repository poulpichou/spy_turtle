import os
import shutil
import subprocess
import tempfile
import time
from datetime import datetime
from pathlib import Path
from fastapi import FastAPI,HTTPException,Query,Request
from fastapi.responses import FileResponse,Response,StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field
from robot.api import actions
from robot.api.admin import router as admin_router
from robot.api.motor_diagnostics import router as motor_diagnostics_router
from robot.api.sentinel_api import router as sentinel_router
from robot.api.speech_api import router as speech_router
from robot.api.conversation_api import router as conversation_router
from robot.api.handsfree_api import router as handsfree_router
from robot.assets.assets import get_assets
from robot.config import settings
from robot.system.https_status import get_https_status
from robot.system.runtime import get_robot
from robot.utils.logger import log
from robot.vision.face_recognition import vision

app=FastAPI()
app.include_router(admin_router)
app.include_router(motor_diagnostics_router)
app.include_router(sentinel_router)
app.include_router(speech_router)
app.include_router(conversation_router)
app.include_router(handsfree_router)
from robot.api.silent_sentinel_api import router as silent_sentinel_router
app.include_router(silent_sentinel_router)
ROOT=Path(__file__).parent.parent.parent
FRONTEND=ROOT/"frontend"
PHOTOS=ROOT/"photos"
PHOTOS.mkdir(exist_ok=True)
STARTED_AT=datetime.now().isoformat()

# Trusted PWA origin: allow its local-network API calls (including PNA preflight).
SPY_REMOTE_ORIGIN="https://spyturtle.taile25b0a.ts.net"
@app.middleware("http")
async def local_state_cors(request,call_next):
    origin=request.headers.get("origin","")
    allowed=origin==SPY_REMOTE_ORIGIN
    if allowed and request.method=="OPTIONS":
        response=Response(status_code=204)
        response.headers["Access-Control-Allow-Methods"]="GET, POST, OPTIONS"
        response.headers["Access-Control-Allow-Headers"]="Content-Type"
        response.headers["Access-Control-Max-Age"]="600"
    else:response=await call_next(request)
    if allowed:
        response.headers["Access-Control-Allow-Origin"]=SPY_REMOTE_ORIGIN
        response.headers["Vary"]="Origin"
        if request.headers.get("access-control-request-private-network","").lower()=="true":
            response.headers["Access-Control-Allow-Private-Network"]="true"
    return response

@app.middleware("http")
async def no_cache(request,call_next):
    started=time.perf_counter()
    response=await call_next(request)
    path=request.url.path
    if path=="/" or path.endswith((".html",".css",".js",".webmanifest","service-worker.js")):
        response.headers["Cache-Control"]="no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"]="no-cache"
        response.headers["Expires"]="0"
    # Uvicorn's default access log is disabled: HTTP requests use the robot logger.
    elapsed_ms=round((time.perf_counter()-started)*1000)
    code=response.status_code
    ip=request.client.host if request.client else "unknown"
    message=f"[HTTP] {request.method} {path} {code} {elapsed_ms}ms ip={ip}"
    if code>=500:log.error(message)
    elif code>=400:log.warn(message)
    else:log.debug(message)
    return response

class Command(BaseModel):
    type:str
    value:str=""
    extra:dict=Field(default_factory=dict)

def safe_call(function,default=None,digits=None):
    try:
        value=function()
        if digits is not None and isinstance(value,(int,float)):value=round(value,digits)
        return value
    except Exception:return default

def servo_status(robot):
    if robot is None or robot.servo is None or not hasattr(robot.servo,"status"):return None
    return safe_call(robot.servo.status)

def motor_status(robot):
    if robot is None or robot.motors is None or not hasattr(robot.motors,"status"):return None
    return safe_call(robot.motors.status)

def microphone_status():
    if not getattr(settings,"MICROPHONE_ENABLED",True):
        return {"enabled":False,"available":False,"device":settings.MICROPHONE_DEVICE}
    try:
        process=subprocess.run(["arecord","-l"],capture_output=True,text=True,timeout=3)
        output=(process.stdout or "")+"\n"+(process.stderr or "")
        available=process.returncode==0 and ("USB PnP Sound Device" in output or "USB Audio" in output)
        return {"enabled":True,"available":available,"device":settings.MICROPHONE_DEVICE,"model":"Texas Instruments PCM2902 / USB PnP Sound Device" if available else None}
    except Exception as error:
        return {"enabled":True,"available":False,"device":settings.MICROPHONE_DEVICE,"error":str(error)}
def thermal_status(robot):
    if robot is None or robot.thermal_camera is None or not hasattr(robot.thermal_camera,"status"):return {"available":False}
    return safe_call(robot.thermal_camera.status,{"available":False})
def distance_status(robot):
    if robot is None or robot.distance_sensor is None:return {"available":False}
    return safe_call(robot.distance_sensor.status,{"available":False})

def environment_status(robot):
    if robot is None or robot.environment_sensor is None:return {"available":False}
    return safe_call(robot.environment_sensor.status,{"available":False})

def state():
    robot=get_robot()
    if robot is None:return {"error":"no robot"}
    robot.state.vision=vision.observations()
    data=robot.state.to_dict()
    data["servo"]=servo_status(robot)
    data["motors"]=motor_status(robot)
    data["thermal"]=thermal_status(robot)
    data["sensors"]={"distance":distance_status(robot),"environment":environment_status(robot)}
    return data

def cpu_temperature():
    path=Path("/sys/class/thermal/thermal_zone0/temp")
    if not path.exists():return None
    return round(float(path.read_text().strip())/1000,1)

def uptime_seconds():
    path=Path("/proc/uptime")
    if not path.exists():return None
    return round(float(path.read_text().split()[0]),1)

class AutomationToggle(BaseModel): enabled:bool

@app.get("/automation/status")
def automation_status():
    robot=get_robot()
    if robot is None:raise HTTPException(status_code=503,detail="Robot unavailable")
    return robot.power.status()

@app.post("/automation/enable")
def automation_enable(value:AutomationToggle):
    robot=get_robot()
    if robot is None:raise HTTPException(status_code=503,detail="Robot unavailable")
    return robot.power.set_automation(value.enabled)

@app.post("/automation/sounds")
def automation_sounds(value:AutomationToggle):
    robot=get_robot()
    if robot is None:raise HTTPException(status_code=503,detail="Robot unavailable")
    return robot.power.set_automation_sounds(value.enabled)

class HeadMovements(BaseModel):
    enabled:bool

@app.get("/brain/moods")
def get_moods():
    robot=get_robot()
    if not robot or not robot.brain:raise HTTPException(status_code=503,detail="Brain unavailable")
    return robot.brain.moods.status()

@app.post("/brain/head-movements")
def set_head_movements(value:HeadMovements):
    robot=get_robot()
    if not robot or not robot.brain:raise HTTPException(status_code=503,detail="Brain unavailable")
    return robot.brain.moods.set_head_enabled(value.enabled)

class HeadlightsRequest(BaseModel):
    enabled:bool

@app.post('/brain/headlights')
def set_headlights(value:HeadlightsRequest):
    robot=get_robot()
    if not robot or not robot.brain or not getattr(robot.brain,'moods',None):raise HTTPException(status_code=503,detail='Mood Engine unavailable')
    try:return robot.brain.moods.set_headlights(value.enabled)
    except ValueError as error:raise HTTPException(status_code=400,detail=str(error)) from error

class MoodSelect(BaseModel):
    variant:str

@app.post("/brain/moods/select")
def select_mood(value:MoodSelect):
    robot=get_robot()
    if not robot or not robot.brain or not getattr(robot.brain,"moods",None):raise HTTPException(status_code=503,detail="Mood Engine unavailable")
    try:robot.brain.moods.choose(value.variant)
    except ValueError as error:raise HTTPException(status_code=400,detail=str(error)) from error
    return robot.brain.moods.status()

@app.get("/state")
def get_state():return state()
@app.get("/diagnostics/actuators")
def actuator_diagnostics():
    from robot.system.actuator_diagnostics import snapshot
    return snapshot()

@app.get("/version")
def get_version():return {"frontend":"2026.08.09.media1","started_at":STARTED_AT}

@app.get("/motors/config")
def get_motor_config():
    return {
        "drive_speed":settings.MOTOR_DRIVE_SPEED,"turn_speed":settings.MOTOR_TURN_SPEED,
        "speed_step":settings.MOTOR_SPEED_STEP,"min_speed":settings.MOTOR_MIN_SPEED,"max_speed":settings.MOTOR_MAX_SPEED,
        "wheel_diameter_mm":settings.MOTOR_WHEEL_DIAMETER_MM,"track_width_mm":settings.MOTOR_TRACK_WIDTH_MM,
        "encoder_pulses_per_rev":settings.MOTOR_ENCODER_PULSES_PER_REV,
        "distance_step_mm":settings.MOTOR_DISTANCE_STEP_MM,"turn_step_degrees":settings.MOTOR_TURN_STEP_DEGREES
    }

@app.get("/thermal/status")
def get_thermal_status():
    robot=get_robot()
    if robot is None:raise HTTPException(status_code=503,detail="Robot is not initialized")
    return thermal_status(robot)

@app.get("/health")
def get_health():
    robot=get_robot()
    if robot is None:raise HTTPException(status_code=503,detail="Robot is not initialized")
    disk=shutil.disk_usage(ROOT)
    current=state()
    return {
        "ok":True,"timestamp":datetime.now().isoformat(),"https":get_https_status(),
        "system":{"uptime_seconds":uptime_seconds(),"cpu_temperature_c":cpu_temperature(),"load_1m":round(os.getloadavg()[0],2) if hasattr(os,"getloadavg") else None,"disk_free_gb":round(disk.free/(1024**3),1),"disk_total_gb":round(disk.total/(1024**3),1)},
        "battery":current["battery"],"sensors":current["sensors"],
        "robot":{"brain":current["brain"],"camera":current["camera"],"thermal":current["thermal"],"motion":current["motion"],"motors":current["motors"],"shell":current["shell"],"leds":current["leds"],"servo":current["servo"],"components":{"motors":robot.motors is not None,"face":robot.face is not None,"leds":robot.leds is not None,"camera":robot.camera is not None,"thermal_camera":robot.thermal_camera is not None,"distance_sensor":robot.distance_sensor is not None,"environment_sensor":robot.environment_sensor is not None,"battery":robot.battery is not None,"speaker":robot.speaker is not None,"microphone":microphone_status(),"servo":robot.servo is not None,"shell":robot.shell is not None}}
    }

@app.get("/assets")
def get_available_assets():return {section:build_assets(section) for section in ("shell","faces","leds","audio")}
def build_assets(section):return [{"name":name,"label":asset.get("label",name)} for name,asset in get_assets(section).items() if asset.get("available",True)]

@app.get("/logs")
def get_logs(count:int=Query(default=80,ge=1,le=100),level:str=Query(default="DEBUG",pattern="^(DEBUG|INFO|WARNING|ERROR)$")):return {"lines":list(log.tail(count,level))}

@app.get("/photos")
def get_photos():
    from robot.vision.photo_paths import list_photos
    return {"photos":[{"name":name,"url":f"/photos/{name}"} for name in list_photos(PHOTOS)]}

@app.post("/photos/capture")
def capture_photo(source:str=Query(default="camera",pattern="^(camera|thermal)$")):
    try:
        content=actions.thermal_frame() if source=="thermal" else actions.camera_frame()
        prefix="thermal_" if source=="thermal" else ""
        name=prefix+datetime.now().strftime("%Y%m%d_%H%M%S_%f")+".jpg"
        path=PHOTOS/name
        path.write_bytes(content)
        log.info(f"[PHOTO] saved {name} source={source}")
        return {"name":name,"url":f"/photos/{name}","source":source}
    except Exception as error:
        log.error(f"[PHOTO ERROR] {error}")
        raise HTTPException(status_code=500,detail=str(error)) from error

@app.get("/photos/{folder}/{name}")
def get_sentinel_photo(folder:str,name:str):return get_photo(f"{folder}/{name}")

@app.get("/photos/{name}")
def get_photo(name:str):
    from robot.vision.photo_paths import photo_path
    try:return FileResponse(photo_path(PHOTOS,name))
    except (ValueError,FileNotFoundError):raise HTTPException(404,"Photo not found")

@app.post("/audio/message")
async def audio_message(request:Request):
    robot=get_robot()
    if robot is None or robot.speaker is None:raise HTTPException(status_code=503,detail="Speaker unavailable")
    content=await request.body()
    if not content:raise HTTPException(status_code=400,detail="Empty audio message")
    if len(content)>12*1024*1024:raise HTTPException(status_code=413,detail="Audio message too large")
    temp=tempfile.NamedTemporaryFile(prefix="spyturtle_phone_",suffix=".wav",delete=False)
    temp.write(content);temp.close()
    log.info(f"[AUDIO] phone voice message bytes={len(content)}")
    if not robot.speaker.play_file(temp.name,"phone_message",delete_after=True):
        Path(temp.name).unlink(missing_ok=True)
        raise HTTPException(status_code=500,detail="Unable to play voice message")
    return {"ok":True,"message":"Voice message sent"}

def microphone_chunks():
    command=["arecord","-q","-D",settings.MICROPHONE_DEVICE,"-f","S16_LE","-r",str(settings.MICROPHONE_RATE),"-c",str(settings.MICROPHONE_CHANNELS),"-t","raw"]
    process=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    log.info(f"[MICROPHONE] listen start device={settings.MICROPHONE_DEVICE} format=raw-pcm")
    try:
        while process.stdout:
            chunk=process.stdout.read(4096)
            if not chunk:break
            yield chunk
    finally:
        if process.poll() is None:process.terminate()
        try:process.wait(timeout=1)
        except subprocess.TimeoutExpired:process.kill()
        log.info("[MICROPHONE] listen stop")

@app.get("/audio/microphone/status")
def audio_microphone_status():return microphone_status()

@app.get("/audio/listen")
def audio_listen():
    status=microphone_status()
    if not status.get("enabled"):raise HTTPException(status_code=503,detail="Microphone disabled")
    if not status.get("available"):raise HTTPException(status_code=503,detail="USB microphone unavailable")
    return StreamingResponse(microphone_chunks(),media_type="application/octet-stream",headers={"Cache-Control":"no-store","X-Audio-Format":"s16le","X-Audio-Rate":str(settings.MICROPHONE_RATE),"X-Audio-Channels":str(settings.MICROPHONE_CHANNELS)})

@app.post("/command")
def command(cmd:Command):
    log.info(f"[API] command {cmd.type} {cmd.value}")
    try:
        if cmd.type=="move":
            speed=cmd.extra.get("speed")
            if speed is not None:speed=float(speed)
            if cmd.extra.get("turbo") and cmd.value in ("forward","backward","left","right"):
                # Explicit speed bypasses DifferentialDrive's normal multiplier; apply it here once.
                motor=get_robot().motors
                base=settings.MOTOR_TURN_SPEED if cmd.value in ("left","right") else settings.MOTOR_DRIVE_SPEED
                speed=min(settings.MOTOR_MAX_SPEED,base*2*motor.get_speed_percent()/100.0)
            if cmd.value=="joystick":actions.move_joystick(cmd.extra["left"],cmd.extra["right"])
            elif cmd.value=="forward":actions.move_forward(speed)
            elif cmd.value=="backward":actions.move_backward(speed)
            elif cmd.value=="left":actions.turn_left(speed)
            elif cmd.value=="right":actions.turn_right(speed)
            elif cmd.value=="stop":actions.stop()
            else:raise ValueError(f"Unknown movement: {cmd.value}")
        elif cmd.type=="face":actions.set_emotion(cmd.value)
        elif cmd.type=="led":actions.set_led(cmd.value)
        elif cmd.type=="shell":actions.shell_show(cmd.value)
        elif cmd.type=="shell_text":actions.shell_text(cmd.value)
        elif cmd.type=="head":
            if cmd.value=="position":
                pan=float(cmd.extra["pan"]);tilt=float(cmd.extra["tilt"])
                if not -75<=pan<=75 or not -60<=tilt<=60:raise ValueError('Head target outside configured range')
                actions.head_position(pan,tilt)
            elif cmd.value=="left":actions.look_left()
            elif cmd.value=="right":actions.look_right()
            elif cmd.value=="up":actions.look_up()
            elif cmd.value=="down":actions.look_down()
            elif cmd.value=="center":actions.camera_center()
            elif cmd.value=="road":actions.camera_road()
            else:raise ValueError(f"Unknown head command: {cmd.value}")
        elif cmd.type=="sound":actions.speak(cmd.value)
        else:raise ValueError(f"Unknown command type: {cmd.type}")
    except Exception as error:
        log.error(f"[API ERROR] {error}")
        raise HTTPException(status_code=400,detail=str(error)) from error
    return state()

class VisionInterval(BaseModel):
    interval:int=Field(ge=1,le=5)

@app.post("/vision/interval")
def vision_interval(value:VisionInterval):return vision.configure(value.interval)

@app.get("/vision/status")
def vision_status():return vision.status()

@app.get("/vision/occasional")
def vision_occasional_status():return vision.occasional_status()

class OccasionalFacesToggle(BaseModel):
    enabled:bool
    person:str|None=None

@app.post("/vision/occasional")
def vision_occasional_set(value:OccasionalFacesToggle):
    try:return vision.configure_occasional(value.enabled,value.person)
    except ValueError as error:raise HTTPException(status_code=400,detail=str(error)) from error

class VisionToggle(BaseModel):
    enabled:bool

@app.post("/vision/enable")
def vision_enable(value:VisionToggle):
    try:return vision.enable(value.enabled)
    except Exception as error:raise HTTPException(status_code=503,detail=str(error)) from error

@app.get("/camera/frame")
def camera_frame():
    frame=actions.camera_frame()
    vision.submit(frame)
    return Response(content=frame,media_type="image/jpeg",headers={"Cache-Control":"no-store"})

@app.get("/thermal/frame")
def thermal_frame():
    # Recognition uses the RGB camera, never the thermal pixels. Keep it active in thermal view.
    if vision.enabled:
        try:vision.submit(actions.camera_frame())
        except Exception as error:log.warn(f"[FACE] thermal RGB capture unavailable: {error}")
    try:return Response(content=actions.thermal_frame(),media_type="image/jpeg",headers={"Cache-Control":"no-store","X-Thermal-Source":"mlx90640"})
    except Exception as error:
        log.warn(f"[THERMAL] frame failed, using RGB fallback: {error}")
        return Response(content=actions.camera_frame(),media_type="image/jpeg",headers={"Cache-Control":"no-store","X-Thermal-Fallback":"rgb-camera"})

@app.post("/camera/start")
def camera_start():actions.camera_start();return state()

@app.post("/camera/stop")
def camera_stop():actions.camera_stop();return state()

app.mount("/",StaticFiles(directory=FRONTEND,html=True),name="frontend")
