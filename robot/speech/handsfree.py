"""Opt-in local microphone -> VAD -> whisper.cpp -> conversation -> Piper loop."""
import audioop
import subprocess
import tempfile
import threading
import time
import wave
from collections import deque
from pathlib import Path
from robot.config import settings
from robot.utils.logger import log
from robot.brain import conversation
from robot.speech import tts
from robot.system.runtime import get_robot

ROOT=Path(__file__).resolve().parents[2]
LOCK=threading.RLock()
STOP=threading.Event()
THREAD=None
STATE={'active':False,'phase':'idle','language':None,'question':'','answer':'','error':None}
PROMPTS={'fr':'Spy Turtle, Oscar, Basile, Félix, Raspberry Pi, tortue, robot, hockey sur glace.','en':'Spy Turtle, Oscar, Basile, Felix, Raspberry Pi, turtle, robot, ice hockey.'}

def status():
    with LOCK:return dict(STATE)

def update(**fields):
    with LOCK:STATE.update(fields)

def stop():
    STOP.set()
    update(active=False,phase='stopping')
    return status()

def start(language=None):
    global THREAD
    lang=language or tts.language()
    if lang not in ('fr','en'):raise ValueError('Unsupported language')
    with LOCK:
        if THREAD and THREAD.is_alive():raise RuntimeError('Hands-free chatbot already active')
        binary=ROOT/'tools/whisper.cpp/build/bin/whisper-cli'
        model=ROOT/f'tools/whisper.cpp/models/ggml-{"base" if lang=="fr" else "tiny"}.bin'
        if not binary.is_file() or not model.is_file():raise RuntimeError('Whisper model missing; run scripts/setup_whisper_benchmark.sh')
        if not settings.MICROPHONE_ENABLED:raise RuntimeError('Microphone disabled')
        STOP.clear();STATE.update(active=True,phase='starting',language=lang,question='',answer='',error=None)
        THREAD=threading.Thread(target=worker,args=(lang,binary,model),name='handsfree-chat',daemon=True)
        THREAD.start()
    return status()

def capture():
    """Simple adaptive energy VAD; 30 ms frames, 0.3 s preroll, 1.0 s end silence."""
    rate=16000;frame_bytes=960;preroll=deque(maxlen=10);frames=[];speaking=False;silent=0
    cmd=['arecord','-q','-D',settings.MICROPHONE_DEVICE,'-f','S16_LE','-r','16000','-c','1','-t','raw']
    process=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    started=time.monotonic();noise=180.0
    try:
        while not STOP.is_set() and time.monotonic()-started<25:
            chunk=process.stdout.read(frame_bytes)
            if len(chunk)!=frame_bytes:raise RuntimeError('Microphone capture ended unexpectedly')
            level=audioop.rms(chunk,2)
            threshold=max(300,noise*3.0)
            if not speaking:
                if level>threshold:
                    speaking=True;frames=list(preroll);frames.append(chunk);silent=0;update(phase='listening')
                else:
                    noise=0.98*noise+0.02*level;preroll.append(chunk)
            else:
                frames.append(chunk)
                silent=silent+1 if level<threshold*0.75 else 0
                if silent>=34 or len(frames)>=400:break
        if not speaking or len(frames)<14:return None
        if len(frames)-silent<12:return None
        with tempfile.NamedTemporaryFile(prefix='spy_chat_',suffix='.wav',delete=False) as f:path=Path(f.name)
        with wave.open(str(path),'wb') as wav:
            wav.setnchannels(1);wav.setsampwidth(2);wav.setframerate(rate);wav.writeframes(b''.join(frames))
        return path
    finally:
        if process.poll() is None:process.terminate()
        try:process.communicate(timeout=1)
        except subprocess.TimeoutExpired:process.kill();process.communicate()

def transcribe(path,lang,binary,model):
    cmd=[str(binary),'-m',str(model),'-f',str(path),'-l',lang,'-nt','-np','--prompt',PROMPTS[lang]]
    result=subprocess.run(cmd,capture_output=True,text=True,timeout=100)
    if result.returncode:raise RuntimeError('Whisper failed: '+result.stderr[-300:])
    return result.stdout.strip()[:settings.CHAT_MAX_INPUT_CHARS]

def wait_for_playback():
    robot=get_robot()
    if not robot or not robot.speaker:return
    deadline=time.monotonic()+90
    while not STOP.is_set() and time.monotonic()<deadline:
        with robot.speaker.lock:
            process=robot.speaker.process
            running=process is not None and process.poll() is None
        if not running:break
        STOP.wait(0.1)
    STOP.wait(0.4)

def worker(lang,binary,model):
    last_activity=time.monotonic()
    try:
        while not STOP.is_set() and time.monotonic()-last_activity<300:
            update(phase='waiting')
            path=capture()
            if STOP.is_set():break
            if path is None:continue
            try:
                update(phase='transcribing')
                question=transcribe(path,lang,binary,model)
            finally:path.unlink(missing_ok=True)
            if STOP.is_set():break
            if not question:continue
            last_activity=time.monotonic();update(phase='thinking',question=question)
            log.info(f'[CHAT VOICE] {lang}: {question}')
            result=conversation.ask(question,lang)
            if STOP.is_set():break
            update(phase='speaking',answer=result['answer'])
            tts.say(result['answer'],language=lang)
            wait_for_playback()
    except Exception as error:
        log.error(f'[CHAT VOICE] {type(error).__name__}: {error}')
        update(error=f'{type(error).__name__}: {error}',phase='error')
    finally:
        update(active=False,phase='idle' if not status()['error'] else 'error')
