"""Optional BLE vision streamer. One JPEG at a time; notifications are best-effort."""
import asyncio
from io import BytesIO
from pathlib import Path
from time import perf_counter
from PIL import Image
from robot.system.runtime import get_robot
from robot.vision.face_recognition import vision
from robot.config import settings
from robot.utils.logger import log

class VisionStreamer:
    def __init__(self,server,service_uuid,char_uuid,chunk=60,interval=0.018):
        self.server=server;self.service_uuid=service_uuid;self.char_uuid=char_uuid
        self.chunk=int(chunk);self.interval=interval;self.task=None;self.serial=0;self.degraded=False;self.last_frame=0;self.errors=0
        if not 1<=self.chunk<=240:raise ValueError("BLE vision chunk must be 1..240")
        log.info(f"[BLE VISION CONFIG] chunk={self.chunk} interval_ms={self.interval*1000:.1f} size={settings.BLUETOOTH_VISION_WIDTH}x{settings.BLUETOOTH_VISION_HEIGHT} quality={settings.BLUETOOTH_VISION_QUALITY}")
    def profile(self):
        return {"width":settings.BLUETOOTH_VISION_DEGRADED_WIDTH if self.degraded else settings.BLUETOOTH_VISION_WIDTH,"height":settings.BLUETOOTH_VISION_DEGRADED_HEIGHT if self.degraded else settings.BLUETOOTH_VISION_HEIGHT,"quality":settings.BLUETOOTH_VISION_DEGRADED_QUALITY if self.degraded else settings.BLUETOOTH_VISION_QUALITY,"interval":settings.BLUETOOTH_VISION_DEGRADED_INTERVAL if self.degraded else self.interval,"fps":settings.BLUETOOTH_VISION_DEGRADED_FPS if self.degraded else 0}
    def status(self):return {"ok":True,"degraded":self.degraded,"profile":self.profile(),"errors":self.errors}
    def set_degraded(self,enabled):
        self.degraded=bool(enabled);log.info(f"[BLE VISION] profile={'degraded' if self.degraded else 'normal'} {self.profile()}");return self.status()
    def request(self,data):
        if data==b"X":
            if self.task and not self.task.done():self.task.cancel()
            return
        photo=None
        if data.startswith(b"P"):
            photo=data[1:].decode("utf-8")
            if not photo or len(photo)>100 or not photo.lower().endswith((".jpg",".jpeg")):raise ValueError("Invalid photo name")
            from robot.vision.photo_paths import photo_path
            photo_path(Path(__file__).resolve().parents[3]/"photos",photo)
        elif data not in (b"N",b"T"):raise ValueError("Unknown BLE vision request")
        if self.task and not self.task.done():return # No queue of old frames.
        self.task=asyncio.create_task(self._stream(thermal=data==b"T",photo=photo))
    @staticmethod
    def _capture(thermal=False,photo=None,profile=None):
        t0=perf_counter()
        robot=get_robot()
        if robot is None:raise RuntimeError("Robot unavailable")
        if photo:
            from robot.vision.photo_paths import photo_path
            path=photo_path(Path(__file__).resolve().parents[3]/"photos",photo)
            raw=path.read_bytes()
        elif thermal:
            if robot.thermal_camera is None:raise RuntimeError("Thermal camera unavailable")
            raw=robot.thermal_camera.get_frame()
        else:
            if robot.camera is None:raise RuntimeError("Camera unavailable")
            raw=robot.camera.get_frame()
            vision.submit(raw) # Submit original camera JPEG before BLE downsampling.
        t1=perf_counter()
        profile=profile or {"width":settings.BLUETOOTH_VISION_WIDTH,"height":settings.BLUETOOTH_VISION_HEIGHT,"quality":settings.BLUETOOTH_VISION_QUALITY}
        with Image.open(BytesIO(raw)) as image:
            image.thumbnail((profile["width"] if not photo else settings.BLUETOOTH_VISION_WIDTH,profile["height"] if not photo else settings.BLUETOOTH_VISION_HEIGHT))
            buf=BytesIO()
            image.convert("RGB").save(buf,format="JPEG",quality=profile["quality"] if not photo else settings.BLUETOOTH_VISION_QUALITY,optimize=True)
            jpeg=buf.getvalue()
        t2=perf_counter()
        return jpeg,(t1-t0)*1000,(t2-t1)*1000,len(raw)
    async def _notify(self,data):
        # Bless sends the characteristic's current value when update_value is called.
        characteristic=self.server.get_characteristic(self.char_uuid)
        characteristic.value=bytearray(data)
        result=self.server.update_value(self.service_uuid,self.char_uuid)
        if asyncio.iscoroutine(result):await result
    async def _stream(self,thermal=False,photo=None):
        start=perf_counter();stage="capture";chunks=0;notify_ms=0.0;sleep_ms=0.0
        try:
            profile=self.profile();mode="degraded" if self.degraded else "normal"
            if not photo and profile["fps"]:
                wait=max(0,self.last_frame+1/profile["fps"]-perf_counter())
                if wait:await asyncio.sleep(wait)
            jpeg,capture_ms,encode_ms,raw_bytes=await asyncio.to_thread(self._capture,thermal,photo,profile)
            prepared=perf_counter();stage="send"
            if len(jpeg)>65535:raise RuntimeError("BLE JPEG too large")
            self.serial=(self.serial+1)&65535;serial=self.serial.to_bytes(2,"little")
            t=perf_counter()
            await self._notify(b"H"+serial+len(jpeg).to_bytes(4,"little"))
            notify_ms+=(perf_counter()-t)*1000
            t=perf_counter();await asyncio.sleep(profile["interval"]);sleep_ms+=(perf_counter()-t)*1000
            for offset in range(0,len(jpeg),self.chunk):
                t=perf_counter()
                await self._notify(b"D"+serial+offset.to_bytes(2,"little")+jpeg[offset:offset+self.chunk])
                notify_ms+=(perf_counter()-t)*1000;chunks+=1
                t=perf_counter();await asyncio.sleep(self.interval);sleep_ms+=(perf_counter()-t)*1000
            end=perf_counter();self.last_frame=end
            log.debug(f"[BLE VISION] source={'thermal' if thermal else 'camera'} frame={self.serial} bytes={len(jpeg)}")
            log.debug(f"[BLE PERF] profile={mode} frame={self.serial} jpeg={len(jpeg)} raw={raw_bytes} chunks={chunks} chunk_size={self.chunk} interval_ms={self.interval*1000:.1f} capture_ms={capture_ms:.1f} encode_ms={encode_ms:.1f} prep_ms={(prepared-start)*1000:.1f} notify_ms={notify_ms:.1f} sleep_ms={sleep_ms:.1f} send_ms={(end-prepared)*1000:.1f} total_ms={(end-start)*1000:.1f}")
        except asyncio.CancelledError:
            log.debug(f"[BLE PERF] cancelled stage={stage} chunks={chunks} elapsed_ms={(perf_counter()-start)*1000:.1f}")
            raise
        except Exception as error:
            self.errors+=1
            log.error(f"[BLE VISION ERROR] stage={stage} chunks={chunks} elapsed_ms={(perf_counter()-start)*1000:.1f} {error}")
