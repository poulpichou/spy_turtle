#!/usr/bin/env python3
import argparse,json,subprocess,time
from pathlib import Path
from vosk import Model,KaldiRecognizer,SetLogLevel

def main():
    p=argparse.ArgumentParser(description='Spy Turtle standalone Vosk STT benchmark')
    p.add_argument('--model',required=True);p.add_argument('--device',default='plughw:CARD=Device,DEV=0');p.add_argument('--seconds',type=float,default=12);p.add_argument('--rate',type=int,default=16000)
    a=p.parse_args();path=Path(a.model)
    if not path.is_dir():p.error(f'Model directory not found: {path}')
    SetLogLevel(-1);start=time.monotonic();model=Model(str(path));print(f'Model loaded in {time.monotonic()-start:.2f}s',flush=True)
    rec=KaldiRecognizer(model,a.rate);rec.SetWords(False)
    cmd=['arecord','-q','-D',a.device,'-f','S16_LE','-r',str(a.rate),'-c','1','-t','raw']
    print(f'Recording {a.seconds:g}s from {a.device}. Speak now...',flush=True)
    process=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    captured=0;target=int(a.seconds*a.rate)*2;started=time.monotonic();sentences=[]
    try:
        while captured<target:
            chunk=process.stdout.read(min(4000,target-captured))
            if not chunk:break
            captured+=len(chunk)
            if rec.AcceptWaveform(chunk):
                result=json.loads(rec.Result());txt=result.get('text','').strip()
                if txt:sentences.append(txt);print(f'[{time.monotonic()-started:.2f}s] {txt}',flush=True)
        result=json.loads(rec.FinalResult());txt=result.get('text','').strip()
        if txt:sentences.append(txt);print(f'[final] {txt}',flush=True)
    finally:
        if process.poll() is None:process.terminate()
        try:process.communicate(timeout=2)
        except subprocess.TimeoutExpired:process.kill();process.communicate()
    print(f'Captured {captured/2/a.rate:.1f}s; wall time {time.monotonic()-started:.2f}s; text: {" ".join(sentences)}')
    if captured==0:raise RuntimeError('No audio captured; ensure frontend Listen/Bluetooth Listen is off')
if __name__=='__main__':main()
