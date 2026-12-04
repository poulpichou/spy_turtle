from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,Field
from robot.speech import tts

router=APIRouter(prefix="/speech",tags=["speech"])
class LanguageRequest(BaseModel):language:str
class VoiceRequest(BaseModel):language:str;voice:str
class SayRequest(BaseModel):
    text:str=Field(min_length=1,max_length=500)
    language:str|None=None
    followup:bool=True # Only /speech/say; chatbot answers never trigger via this endpoint

@router.get("/settings")
def get_settings():return tts.status()

@router.post("/language")
def set_language(value:LanguageRequest):
    try:tts.set_language(value.language);return tts.status()
    except ValueError as error:raise HTTPException(status_code=400,detail=str(error)) from error

@router.post("/voice")
def set_voice(value:VoiceRequest):
    try:return tts.set_voice(value.language,value.voice)
    except ValueError as error:raise HTTPException(status_code=400,detail=str(error)) from error

@router.post("/say")
def say(value:SayRequest):
    try:
        result=tts.say(value.text,language=value.language)
        if value.followup:
            from robot.speech import handsfree
            import threading,time
            def activate_after_audio():
                robot=__import__('robot.system.runtime',fromlist=['get_robot']).get_robot()
                if not robot or not robot.speaker:return
                deadline=time.monotonic()+90
                while time.monotonic()<deadline:
                    with robot.speaker.lock:
                        playing=robot.speaker.process is not None and robot.speaker.process.poll() is None
                    if not playing:break
                    time.sleep(0.1)
                time.sleep(0.4)
                if handsfree.status()['active']:return
                try:
                    handsfree.start(value.language,timeout=5)
                except (ValueError,RuntimeError) as error:
                    from robot.utils.logger import log
                    log.warn(f'[CHAT FOLLOWUP] skipped: {error}')
            threading.Thread(target=activate_after_audio,daemon=True,name='chat-followup-activation').start()
        return result
    except ValueError as error:raise HTTPException(status_code=400,detail=str(error)) from error
    except Exception as error:raise HTTPException(status_code=503,detail=str(error)) from error

class TuningRequest(BaseModel):
    pitch:float
    speed:float

@router.post("/tuning")
def set_tuning(value:TuningRequest):
    try:return tts.set_tuning(value.pitch,value.speed)
    except ValueError as error:raise HTTPException(status_code=400,detail=str(error)) from error
