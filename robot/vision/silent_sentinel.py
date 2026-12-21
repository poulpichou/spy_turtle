"""Independent, local motion snapshots; no speech, actuator or face-recognition calls."""
from datetime import datetime
from io import BytesIO
from pathlib import Path
from threading import RLock,Thread
import time
import numpy as np
from PIL import Image,ImageFilter
from robot.utils.logger import log

PHOTOS=Path(__file__).resolve().parents[2]/"photos"
MAX_PHOTOS=100

def analysis_image(jpeg):
    with Image.open(BytesIO(jpeg)) as image:
        return np.asarray(image.convert("L").resize((320,180)).filter(ImageFilter.GaussianBlur(1.2)),dtype=np.int16)

def change_fraction(previous,reference):
    diff=reference-previous
    # Ignore approximately uniform exposure shifts; retain local movement.
    diff=diff-np.median(diff)
    return float(np.mean(np.abs(diff)>=20))

class SilentSentinel:
    def __init__(self,camera,photos=PHOTOS,interval=10,threshold=0.05):
        self.camera=camera;self.photos=Path(photos);self.lock=RLock()
        self.interval=interval;self.threshold=threshold;self.enabled=False;self.closed=False
        self.count=0;self.score=None;self.reason="off";self.error=None
        self.reference=None;self.due=0;self.generation=0;self.worker=None

    def status(self):
        with self.lock:
            return {"enabled":self.enabled,"interval":self.interval,"threshold":self.threshold,"count":self.count,"limit":MAX_PHOTOS,"score":self.score,"reason":self.reason,"error":self.error}

    def configure(self,interval=None,threshold=None):
        with self.lock:
            if interval is not None and not 1<=interval<=300:raise ValueError("Interval must be 1–300 seconds")
            if threshold is not None and not 0.01<=threshold<=0.5:raise ValueError("Threshold must be 0.01–0.5")
            if interval is not None:self.interval=interval;self.due=time.monotonic()+interval if self.reference is not None else 0
            if threshold is not None:self.threshold=threshold
            return self.status()

    def set_enabled(self,enabled,reason="off"):
        with self.lock:
            if enabled:
                if self.closed or self.camera is None or not getattr(self.camera,"enabled",True):raise RuntimeError("Camera unavailable or Idle mode active")
                if self.enabled:return self.status()
                self.generation+=1;self.enabled=True;self.count=0;self.score=None;self.reference=None;self.due=0;self.error=None;self.reason="active"
                log.info(f"[SILENT SENTINEL] ON interval={self.interval}s threshold={self.threshold:.2f}")
            elif self.enabled:
                self.generation+=1;self.enabled=False;self.reference=None;self.reason=reason
                log.info(f"[SILENT SENTINEL] OFF reason={reason} count={self.count}")
            return self.status()

    def tick(self):
        with self.lock:
            if not self.enabled or self.closed or time.monotonic()<self.due or (self.worker and self.worker.is_alive()):return
            self.due=time.monotonic()+self.interval
            self.worker=Thread(target=self._capture,args=(self.generation,),daemon=True,name="silent-sentinel")
            self.worker.start()

    def _capture(self,generation):
        try:
            jpeg=self.camera.get_frame();captured=datetime.now();reference=analysis_image(jpeg)
            with self.lock:
                if not self.enabled or self.generation!=generation:return
                previous=self.reference;self.reference=reference;self.due=time.monotonic()+self.interval
                if previous is None:
                    log.info("[SILENT SENTINEL] reference initialized");return
                self.score=change_fraction(previous,reference)
                log.info(f"[SILENT SENTINEL] compare changed={self.score:.3f} threshold={self.threshold:.3f} count={self.count}")
                if self.score<self.threshold:return
                folder=self.photos/captured.strftime("sentinelle_%y%m%d")
                folder.mkdir(parents=True,exist_ok=True)
                path=folder/captured.strftime("%H%M%S_%f.jpg")
                with path.open("xb") as file:file.write(jpeg)
                self.count+=1
                log.info(f"[SILENT SENTINEL] saved {folder.name}/{path.name} count={self.count}/{MAX_PHOTOS}")
                if self.count>=MAX_PHOTOS:self.set_enabled(False,"photo-limit")
        except Exception as error:
            with self.lock:
                if self.generation==generation and self.enabled:
                    self.error=str(error);log.warn(f"[SILENT SENTINEL] {error}");self.set_enabled(False,"error")

    def close(self):
        with self.lock:
            self.closed=True;self.set_enabled(False,"robot-reset");worker=self.worker
        if worker:
            worker.join(timeout=5)
            if worker.is_alive():raise RuntimeError("Silent Sentinel camera capture still running")
