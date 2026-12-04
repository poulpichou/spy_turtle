"""Hands-free voice diagnostics: capture -> energy VAD -> Whisper -> Qwen -> Piper."""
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
DEBUG_DIR=ROOT/'logs'/'handsfree_audio'
LOCK=threading.RLock()
STOP=threading.Event()
THREAD=None
PROCESS=None
PROCESS_LOCK=threading.RLock()
STATE={'active':False,'phase':'idle','language':None,'question':'','answer':'','error':None,'capture_id':0,'last_audio':'','last_rms':0,'noise_rms':0,'threshold':0,'last_capture_seconds':0,'last_transcription':'','last_rejection':'','mode':'manual','listen_timeout':None,'last_timing':{}}
PROMPTS={'fr':'Spy Turtle, Oscar, Basile, Félix, Raspberry Pi, tortue, robot, hockey sur glace.','en':'Spy Turtle, Oscar, Basile, Felix, Raspberry Pi, turtle, robot, ice hockey.'}

def status():
    with LOCK:return dict(STATE)

def update(**fields):
    with LOCK:STATE.update(fields)

def stop():
    STOP.set();update(active=False,phase='stopping')
    log.info('[CHAT CONTROL] STOP requested: cancelling capture/transcription and playback')
    with PROCESS_LOCK:
        process=PROCESS
    if process and process.poll() is None:
        process.terminate()
        log.info(f'[CHAT CONTROL] terminated subprocess pid={process.pid}')
    robot=get_robot()
    if robot and robot.speaker:
        robot.speaker.stop()
        log.info('[CHAT CONTROL] speaker stopped')
    return status()

def start(language=None,timeout=None):
    global THREAD
    lang=language or tts.language()
    if timeout is not None and not 1<=float(timeout)<=60:raise ValueError('Timeout must be 1..60 seconds')
    if lang not in ('fr','en'):raise ValueError('Unsupported language')
    with LOCK:
        if THREAD and THREAD.is_alive():raise RuntimeError('Hands-free chatbot already active')
        binary=ROOT/'tools/whisper.cpp/build/bin/whisper-cli'
        model=ROOT/f'tools/whisper.cpp/models/ggml-{"base" if lang=="fr" else "tiny"}.bin'
        if not binary.is_file() or not model.is_file():raise RuntimeError('Whisper model missing; run scripts/setup_whisper_benchmark.sh')
        if not settings.MICROPHONE_ENABLED:raise RuntimeError('Microphone disabled')
        STOP.clear();STATE.update(active=True,phase='starting',language=lang,question='',answer='',error=None,capture_id=0,last_audio='',last_transcription='',last_rejection='',mode='auto' if timeout else 'manual',listen_timeout=timeout,last_timing={})
        THREAD=threading.Thread(target=worker,args=(lang,binary,model,timeout),name='handsfree-chat',daemon=True);THREAD.start()
    log.info(f'[CHAT VAD] started language={lang} device={settings.MICROPHONE_DEVICE} model={model.name} debug_audio={DEBUG_DIR}')
    return status()

def set_process(process):
    global PROCESS
    with PROCESS_LOCK:PROCESS=process

def clear_process(process):
    global PROCESS
    with PROCESS_LOCK:
        if PROCESS is process:PROCESS=None

def capture(capture_id,timeout=None):
    rate=16000;frame_bytes=960;preroll=deque(maxlen=10);frames=[];speaking=False;silent=0
    cmd=['arecord','-q','-D',settings.MICROPHONE_DEVICE,'-f','S16_LE','-r','16000','-c','1','-t','raw']
    process=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    set_process(process)
    started=time.monotonic();noise=180.0;peak=0;last_report=started;trigger=0;threshold=0;triggered_at=None;triggered_at=None
    log.info(f'[CHAT VAD #{capture_id}] capture start pid={process.pid}')
    try:
        while not STOP.is_set() and (speaking or time.monotonic()-started<(timeout or 25)):
            chunk=process.stdout.read(frame_bytes)
            if len(chunk)!=frame_bytes:raise RuntimeError(f'arecord ended unexpectedly: {process.stderr.read(300)!r}')
            level=audioop.rms(chunk,2);peak=max(peak,level);threshold=max(300,noise*3.0)
            if not speaking:
                if level>threshold:
                    speaking=True;trigger=level;triggered_at=time.monotonic();frames=list(preroll);frames.append(chunk);silent=0;update(phase='listening')
                    log.info(f'[CHAT VAD #{capture_id}] TRIGGER rms={level} threshold={threshold:.0f} noise={noise:.0f}')
                else:noise=0.98*noise+0.02*level;preroll.append(chunk)
            else:
                frames.append(chunk);silent=silent+1 if level<threshold*0.75 else 0
                if silent>=34 or len(frames)>=400:break
            if time.monotonic()-last_report>=3:
                update(last_rms=level,noise_rms=round(noise),threshold=round(threshold))
                log.info(f'[CHAT VAD #{capture_id}] heartbeat phase={"speech" if speaking else "waiting"} rms={level} noise={noise:.0f} threshold={threshold:.0f} peak={peak}')
                last_report=time.monotonic()
        duration=len(frames)*0.03
        update(last_capture_seconds=round(duration,2),last_rms=peak,noise_rms=round(noise),threshold=round(threshold))
        if not speaking:
            log.info(f'[CHAT VAD #{capture_id}] no trigger after {time.monotonic()-started:.1f}s peak={peak} noise={noise:.0f}');return None
        if len(frames)<14 or len(frames)-silent<12:
            log.warn(f'[CHAT VAD #{capture_id}] rejected short capture duration={duration:.2f}s active_frames={len(frames)-silent} peak={peak}')
            update(last_rejection='short capture');return None
        DEBUG_DIR.mkdir(parents=True,exist_ok=True)
        path=DEBUG_DIR/f'capture_{int(time.time())}_{capture_id:04d}.wav'
        with wave.open(str(path),'wb') as wav:
            wav.setnchannels(1);wav.setsampwidth(2);wav.setframerate(rate);wav.writeframes(b''.join(frames))
        update(last_audio=str(path))
        log.info(f'[CHAT VAD #{capture_id}] SAVED {path} duration={duration:.2f}s wait_for_voice={triggered_at-started:.2f}s trigger={trigger} peak={peak} trailing_silence={silent*0.03:.2f}s')
        for old in sorted(DEBUG_DIR.glob('capture_*.wav'),key=lambda p:p.stat().st_mtime)[:-20]:old.unlink(missing_ok=True)
        return path
    finally:
        if process.poll() is None:process.terminate()
        try:process.communicate(timeout=1)
        except subprocess.TimeoutExpired:process.kill();process.communicate()
        clear_process(process)

def transcribe(path,lang,binary,model,capture_id):
    cmd=[str(binary),'-m',str(model),'-f',str(path),'-l',lang,'-nt','-np','-t','2','--prompt',PROMPTS[lang]]
    started=time.monotonic();log.info(f'[CHAT STT #{capture_id}] start file={path.name} model={model.name}')
    process=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    set_process(process)
    try:
        stdout,stderr=process.communicate(timeout=100)
    except subprocess.TimeoutExpired:
        process.kill();process.communicate();raise
    finally:clear_process(process)
    result=subprocess.CompletedProcess(cmd,process.returncode,stdout,stderr)
    log.info(f'[CHAT STT #{capture_id}] done elapsed={time.monotonic()-started:.2f}s exit={result.returncode} stdout={result.stdout.strip()[:600]!r} stderr_tail={result.stderr[-350:]!r}')
    if STOP.is_set():return ''
    if result.returncode:raise RuntimeError('Whisper failed: '+result.stderr[-300:])
    return result.stdout.strip()[:settings.CHAT_MAX_INPUT_CHARS]

def wait_for_playback():
    robot=get_robot()
    if not robot or not robot.speaker:return
    deadline=time.monotonic()+90
    while not STOP.is_set() and time.monotonic()<deadline:
        with robot.speaker.lock:
            process=robot.speaker.process;running=process is not None and process.poll() is None
        if not running:break
        STOP.wait(0.1)
    STOP.wait(1.5) # Do not immediately capture the tail of our own speaker output.

def worker(lang,binary,model,timeout=None):
    last_activity=time.monotonic();capture_id=0;previous_question=''
    try:
        while not STOP.is_set() and time.monotonic()-last_activity<300:
            capture_id+=1;update(phase='waiting',capture_id=capture_id,question='',answer='',last_transcription='',last_rejection='')
            turn_start=time.monotonic();path=capture(capture_id,timeout);capture_s=time.monotonic()-turn_start
            if STOP.is_set():break
            if path is None:
                if timeout is not None:
                    log.info(f'[CHAT FOLLOWUP] silence timeout={timeout}s -> auto stop');break
                continue
            update(phase='transcribing')
            stt_start=time.monotonic();question=transcribe(path,lang,binary,model,capture_id);stt_s=time.monotonic()-stt_start
            update(last_transcription=question)
            if STOP.is_set():break
            if not question:
                update(last_rejection='empty transcription');log.warn(f'[CHAT STT #{capture_id}] rejected empty transcription');continue
            if question.casefold().strip(' .!?')==previous_question.casefold().strip(' .!?'):
                update(last_rejection='identical consecutive transcription')
                log.warn(f'[CHAT STT #{capture_id}] rejected repeated transcription {question!r} (audio={path.name})');continue
            previous_question=question;last_activity=time.monotonic();update(phase='thinking',question=question,answer='')
            log.info(f'[CHAT LLM #{capture_id}] START question={question!r} audio={path.name}')
            started=time.monotonic();result=conversation.ask(question,lang);llm_s=time.monotonic()-started;llm_s=time.monotonic()-started
            log.info(f'[CHAT LLM #{capture_id}] DONE elapsed={time.monotonic()-started:.2f}s answer={result["answer"]!r}')
            if STOP.is_set():break
            update(phase='speaking',answer=result['answer'])
            log.info(f'[CHAT TTS #{capture_id}] START');started=time.monotonic()
            tts.say(result['answer'],language=lang);tts_prepare_s=time.monotonic()-started;tts_prepare_s=time.monotonic()-started
            if STOP.is_set():
                robot=get_robot()
                if robot and robot.speaker:robot.speaker.stop()
                break
            wait_for_playback()
            playback_s=time.monotonic()-started-tts_prepare_s
            timing={'capture':round(capture_s,2),'stt':round(stt_s,2),'llm':round(llm_s,2),'tts_prepare':round(tts_prepare_s,2),'playback_and_guard':round(playback_s,2),'total':round(time.monotonic()-turn_start,2)}
            update(last_timing=timing)
            log.info(f'[CHAT PIPELINE #{capture_id}] '+ ' '.join(f'{k}={v:.2f}s' for k,v in timing.items()))
            log.info(f'[CHAT TTS #{capture_id}] DONE elapsed={time.monotonic()-started:.2f}s')
    except Exception as error:
        log.error(f'[CHAT VOICE] {type(error).__name__}: {error}');update(error=f'{type(error).__name__}: {error}',phase='error')
    finally:
        update(active=False,phase='idle' if not status()['error'] else 'error');log.info('[CHAT VAD] worker stopped')
