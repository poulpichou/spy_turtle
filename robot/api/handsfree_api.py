from fastapi import APIRouter,HTTPException
from pydantic import BaseModel
from robot.speech import handsfree
router=APIRouter(prefix='/conversation/handsfree',tags=['conversation'])
class StartRequest(BaseModel):language:str|None=None
@router.get('/status')
def status():return handsfree.status()
@router.post('/start')
def start(value:StartRequest):
    try:return handsfree.start(value.language)
    except ValueError as error:raise HTTPException(status_code=400,detail=str(error)) from error
    except RuntimeError as error:raise HTTPException(status_code=409,detail=str(error)) from error
@router.post('/stop')
def stop():return handsfree.stop()
