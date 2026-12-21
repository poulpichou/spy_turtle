from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,Field
from robot.system.runtime import get_robot

router=APIRouter(prefix="/silent-sentinel",tags=["silent-sentinel"])
class Toggle(BaseModel):enabled:bool
class Config(BaseModel):
    interval:int|None=Field(default=None,ge=1,le=300)
    threshold:float|None=Field(default=None,ge=0.01,le=0.5)

def service():
    robot=get_robot()
    if not robot:raise HTTPException(503,"Robot unavailable")
    return robot.silent_sentinel

@router.get("/status")
def status():return service().status()

@router.post("/enable")
def enable(value:Toggle):
    try:return service().set_enabled(value.enabled)
    except RuntimeError as error:raise HTTPException(409,str(error)) from error

@router.post("/config")
def configure(value:Config):return service().configure(value.interval,value.threshold)
