#!/usr/bin/env python3
"""Compare whisper.cpp models, custom prompts and shorter utterances on identical WAV audio."""
import argparse,subprocess,time,wave,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
DEFAULT_PROMPTS={'fr':'Spy Turtle, Oscar, Basile, Félix, Raspberry Pi, tortue, robot, hockey sur glace.','en':'Spy Turtle, Oscar, Basile, Felix, Raspberry Pi, turtle, robot, ice hockey.'}
def execute(command):
    start=time.perf_counter();result=subprocess.run(command,capture_output=True,text=True);elapsed=time.perf_counter()-start
    if result.returncode:raise RuntimeError(f"{' '.join(map(str,command))}\n{result.stderr[-1500:]}")
    return elapsed,result.stdout.strip()
def record(path,seconds,device):
    print(f'Recording {seconds}s from {device} -> {path}',flush=True)
    execute(['arecord','-q','-D',device,'-f','S16_LE','-r','16000','-c','1','-d',str(seconds),'-t','wav',str(path)])
def duration(path):
    with wave.open(str(path),'rb') as f:return f.getnframes()/f.getframerate()
def chunks(path,seconds,dest):
    output=[]
    with wave.open(str(path),'rb') as source:
        rate=source.getframerate();width=source.getsampwidth();channels=source.getnchannels()
        if rate!=16000 or width!=2 or channels!=1:raise ValueError('Expected mono 16kHz 16-bit WAV')
        size=int(seconds*rate);i=0
        while True:
            data=source.readframes(size)
            if not data:break
            if len(data)<int(rate*width*0.8):break
            part=dest/f'part_{i:02d}.wav';i+=1
            with wave.open(str(part),'wb') as out:
                out.setnchannels(channels);out.setsampwidth(width);out.setframerate(rate);out.writeframes(data)
            output.append(part)
    return output
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--seconds',type=int,default=12);ap.add_argument('--device',default='plughw:CARD=Device,DEV=0')
    ap.add_argument('--language',choices=['fr','en','auto'],default='fr');ap.add_argument('--wav',type=Path)
    ap.add_argument('--models',nargs='+',choices=['tiny','base','small'],default=['tiny','base'])
    ap.add_argument('--chunk-seconds',type=float,default=5.0,help='Compare short fixed chunks (not VAD)')
    ap.add_argument('--prompt',default=None,help='Custom prompt; default Spy Turtle names')
    args=ap.parse_args();binary=ROOT/'tools/whisper.cpp/build/bin/whisper-cli';modeldir=ROOT/'tools/whisper.cpp/models'
    if not binary.is_file():raise SystemExit('Missing whisper-cli; run scripts/setup_whisper_benchmark.sh')
    path=args.wav or ROOT/'benchmark_audio.wav'
    if not args.wav:record(path,args.seconds,args.device)
    if not path.is_file():raise SystemExit(f'WAV missing: {path}')
    prompt=args.prompt if args.prompt is not None else DEFAULT_PROMPTS.get(args.language,DEFAULT_PROMPTS['en'])
    print(f'WAV: {path} ({duration(path):.1f}s); language={args.language}; prompt={prompt!r}',flush=True)
    with tempfile.TemporaryDirectory(prefix='spy_whisper_') as temp:
        parts=chunks(path,args.chunk_seconds,Path(temp)) if args.chunk_seconds>0 else []
        for model in args.models:
            modelpath=modeldir/f'ggml-{model}.bin'
            if not modelpath.is_file():print(f'SKIP {model}: missing {modelpath}');continue
            for label,files,use_prompt in [('full/no prompt',[path],False),('full/prompt',[path],True),('short/prompt',parts,True)]:
                if not files:continue
                print(f'\n===== {model.upper()} / {args.language} / {label} =====',flush=True)
                total=0
                for part in files:
                    cmd=[str(binary),'-m',str(modelpath),'-f',str(part),'-l',args.language,'-nt','-np']
                    if use_prompt and prompt:cmd+=['--prompt',prompt]
                    try:elapsed,out=execute(cmd)
                    except RuntimeError as error:print(f'ERROR: {error}');break
                    total+=elapsed;print(f'[{part.name} {duration(part):.1f}s / {elapsed:.2f}s] {out or "(empty)"}')
                print(f'Total inference: {total:.2f}s')
if __name__=='__main__':main()
