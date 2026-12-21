import os
import time
from collections import deque
from datetime import datetime,timezone
from io import BytesIO
from pathlib import Path
from threading import Lock, Thread

from robot.utils.logger import log
from robot.vision.face_selection import FaceSelection

ROOT=Path(__file__).resolve().parents[1]/'assets'

class FaceVision:
    def __init__(self,selection=None):
        self.lock=Lock();self.enabled=False;self.interval=2;self.busy=False;self.last_start=0
        self.faces=[];self.recent={};self.last_frame_at=None;self._logged_detected=set();self.stats=deque(maxlen=100);self.errors=0;self.last_error=None
        self.detector=None;self.recognizer=None;self.all_references=[];self.references=[]
        self.selection=selection if selection is not None else FaceSelection();self.selection_version=0
    def occasional_status(self):
        with self.lock:return self.selection.status()
    def person_enabled(self,name):
        with self.lock:return self.selection.allows(name)
    def configure_occasional(self,enabled,person=None):
        with self.lock:
            if self.selection.configure(enabled,person):
                self.references=self.selection.filter(self.all_references);self.selection_version+=1
                self.recent={name:t for name,t in self.recent.items() if self.selection.allows(name)}
                self.faces=[f if self.selection.allows(f["name"]) else {**f,"name":"unknown"} for f in self.faces]
                self._logged_detected={name for name in self._logged_detected if self.selection.allows(name)}
                log.info(f"[FACE SELECTION] enabled={self.selection.enabled} person={person or 'all'} value={enabled} active_references={len(self.references)}/{len(self.all_references)}")
            return self.selection.status()
    def observations(self):
        with self.lock:return self._observations_locked()
    def _observations_locked(self):
        now=time.time()
        self.recent={name:t for name,t in self.recent.items() if now-t<60}
        current=[f.copy() for f in self.faces] if self.enabled and self.last_frame_at is not None and now-self.last_frame_at<6 else []
        recent=[{'name':name,'last_detected_at':datetime.fromtimestamp(t,timezone.utc).isoformat().replace('+00:00','Z')} for name,t in sorted(self.recent.items(),key=lambda item:item[1],reverse=True)]
        return {'detected_current':current,'detected_recent':recent}
    def status(self):
        with self.lock:
            durations=list(self.stats);obs=self._observations_locked()
            return {'enabled':self.enabled,'interval':self.interval,'faces':obs['detected_current'],**obs,'busy':self.busy,'references':len(self.references),'errors':self.errors,'last_error':self.last_error,'last_ms':round(durations[-1],1) if durations else None,'avg_ms':round(sum(durations)/len(durations),1) if durations else None,'max_ms':round(max(durations),1) if durations else None}
    def enable(self,enabled):
        if not enabled:
            with self.lock:self.enabled=False;self.faces=[];self.recent.clear();self.last_frame_at=None;self._logged_detected.clear()
            log.info('[FACE] recognition disabled');return self.status()
        with self.lock:
            if self.enabled:return self.status_unlocked()
        self._load()
        with self.lock:self.enabled=True
        log.info(f'[FACE] recognition enabled interval={self.interval}s references={len(self.references)}')
        return self.status()
    def status_unlocked(self):
        obs=self._observations_locked()
        return {'enabled':self.enabled,'interval':self.interval,'faces':obs['detected_current'],**obs,'busy':self.busy,'references':len(self.references),'errors':self.errors,'last_error':self.last_error}
    def configure(self,interval):
        if interval not in (1,2,3,4,5):raise ValueError('Interval must be 1..5 seconds')
        with self.lock:self.interval=interval
        log.info(f'[FACE] interval set to {interval}s')
        return self.status()
    def _load(self):
        import cv2
        t=time.perf_counter();models=ROOT/'models'
        detector=cv2.FaceDetectorYN.create(str(models/'face_detection_yunet_2023mar.onnx'),'',(320,320))
        recognizer=cv2.FaceRecognizerSF.create(str(models/'face_recognition_sface_2021dec.onnx'),'')
        from robot.tools.vision_cache import load_or_build
        refs,skipped,cache_hit=load_or_build(detector,recognizer,[models/'face_detection_yunet_2023mar.onnx',models/'face_recognition_sface_2021dec.onnx'],ROOT/'faces')
        log.info('[FACE] embeddings cache='+('hit' if cache_hit else 'rebuilt'))
        with self.lock:
            self.detector=detector;self.recognizer=recognizer;self.all_references=refs;self.references=self.selection.filter(refs)
        log.info(f'[FACE] models loaded in {(time.perf_counter()-t)*1000:.0f}ms; references={len(refs)} skipped={skipped}')
    def submit(self,jpeg):
        now=time.monotonic()
        with self.lock:
            if not self.enabled or self.busy or now-self.last_start<self.interval:return
            self.busy=True;self.last_start=now
        Thread(target=self._process,args=(jpeg,),daemon=True,name='face-vision').start()
    def _process(self,jpeg):
        import cv2
        import numpy as np
        t=time.perf_counter()
        try:
            with self.lock:references=self.references;version=self.selection_version
            tc=time.perf_counter();img=cv2.imdecode(np.frombuffer(jpeg,dtype=np.uint8),cv2.IMREAD_COLOR)
            if img is None:raise ValueError('Cannot decode camera JPEG')
            capture_ms=(time.perf_counter()-tc)*1000
            td=time.perf_counter();height,width=img.shape[:2];self.detector.setInputSize((width,height));_,detected=self.detector.detect(img)
            detection_ms=(time.perf_counter()-td)*1000;tr=time.perf_counter();result=[]
            for face in [] if detected is None else detected:
                x,y,w,h=[float(v) for v in face[:4]];name='unknown';best=0.0
                feature=self.recognizer.feature(self.recognizer.alignCrop(img,face))
                for person,ref in references:
                    score=float(self.recognizer.match(feature,ref,cv2.FaceRecognizerSF_FR_COSINE))
                    if score>best:best=score;name=person
                if best<0.45:name='unknown'
                result.append({'x':max(0,x/width),'y':max(0,y/height),'w':min(1,w/width),'h':min(1,h/height),'name':name})
            recognition_ms=(time.perf_counter()-tr)*1000;total_ms=(time.perf_counter()-t)*1000
            with self.lock:
                if version!=self.selection_version:return # A newer selection invalidates this frame.
                detected_names={face['name'] for face in result if face['name']!='unknown'}
                new_names=detected_names-self._logged_detected if self.enabled else set()
                self._logged_detected=detected_names if self.enabled else set()
                if self.enabled:
                    self.faces=result;self.last_frame_at=time.time()
                    for face in result:
                        if face['name']!='unknown':self.recent[face['name']]=self.last_frame_at
                    self._observations_locked()
                self.stats.append(total_ms);self.last_error=None
            log.debug(f'[FACE] decode={capture_ms:.0f}ms detect={detection_ms:.0f}ms recognition={recognition_ms:.0f}ms faces={len(result)} names={[r["name"] for r in result]}')
            log.debug(f'[FACE] cycle={total_ms:.0f}ms faces={len(result)} interval={self.interval}s')
            for name in sorted(new_names):log.info(f'[FACE] detected person: {name}')
        except Exception as error:
            with self.lock:self.errors+=1;self.last_error=str(error);self.faces=[];self.last_frame_at=None;self._logged_detected.clear()
            log.error(f'[FACE] cycle error: {error}')
        finally:
            with self.lock:self.busy=False

vision=FaceVision()
