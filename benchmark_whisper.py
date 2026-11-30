#!/usr/bin/env python3
"""Benchmark whisper.cpp tiny/base on identical microphone recordings."""
import argparse,subprocess,time,wave,shutil
from pathlib import Path

ROOT=Path(__file__).resolve().parent

def run(cmd):
    start=time.perf_counter();p=subprocess.run(cmd,text=True,capture_output=True);elapsed=time.perf_counter()-start
    if p.returncode:raise RuntimeError(f"Command failed ({p.returncode}): {' '.join(map(str,cmd))}\n{p.stderr[-3000:]}")
    return elapsed,p.stdout,p.stderr

def record(path,seconds,device):
    print(f"Recording {seconds}s from {device} -> {path}",flush=True)
    cmd=['arecord','-q','-D',device,'-f','S16_LE','-r','16000','-c','1','-d',str(seconds),'-t','wav',str(path)]
    run(cmd)
    with wave.open(str(path),'rb') as w:print(f"WAV: {w.getnchannels()}ch {w.getframerate()}Hz {w.getnframes()/w.getframerate():.1f}s",flush=True)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--seconds',type=int,default=12);ap.add_argument('--device',default='plughw:CARD=Device,DEV=0');ap.add_argument('--language',choices=['fr','en','auto'],default='fr');ap.add_argument('--wav',type=Path);ap.add_argument('--models',nargs='+',default=['tiny','base'],choices=['tiny','base']);args=ap.parse_args()
    binary=ROOT/'tools/whisper.cpp/build/bin/whisper-cli';models=ROOT/'tools/whisper.cpp/models'
    if not binary.is_file():raise SystemExit('Missing whisper-cli. Run scripts/setup_whisper_benchmark.sh first.')
    path=args.wav or ROOT/'benchmark_audio.wav'
    if not args.wav:record(path,args.seconds,args.device)
    if not path.is_file():raise SystemExit(f'WAV missing: {path}')
    for model in args.models:
        modelpath=models/f'ggml-{model}.bin'
        if not modelpath.is_file():print(f'SKIP {model}: missing {modelpath}');continue
        cmd=[str(binary),'-m',str(modelpath),'-f',str(path),'-l',args.language,'-nt','-np']
        print(f'\n===== {model.upper()} / {args.language} =====',flush=True)
        elapsed,out,err=run(cmd)
        print(out.strip() or '(empty transcription)')
        print(f'Elapsed: {elapsed:.2f}s; audio duration: {args.seconds if not args.wav else "existing WAV"}')
        if err.strip():print('Diagnostics:',err[-900:])
if __name__=='__main__':main()
