import ast
import re
import unittest
from datetime import date
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PIL import Image,ImageDraw
from robot.brain.people import registry,greeting
from robot.brain.greeting_calendar import calendar_greeting
from robot.vision.silent_sentinel import SilentSentinel,analysis_image,change_fraction
from robot.vision.photo_paths import list_photos,photo_path

def frame(box=False,brightness=70):
    im=Image.new("RGB",(640,360),(brightness,)*3)
    if box:ImageDraw.Draw(im).rectangle((80,60,420,270),fill=(230,230,230))
    out=BytesIO();im.save(out,"JPEG");return out.getvalue()

class Camera:
    enabled=True
    def __init__(self):self.data=frame()
    def get_frame(self):return self.data

class Updates(unittest.TestCase):
    def test_registry(self):
        people=registry()
        self.assertEqual(len(people),13)
        self.assertEqual(sum(p["category"]=="occasional" for p in people.values()),8)
        for name,p in people.items():
            self.assertTrue(p["recognition_enabled"])
            for lang in ("fr","en"):
                self.assertEqual(len(p["greetings"][lang]),6)
                self.assertNotIn("{name}",greeting(name,lang,[]))
        self.assertEqual(calendar_greeting("mamie_anne","fr",date(2026,5,5)),"")
        self.assertTrue(calendar_greeting("mamie_anne","fr",date(2026,12,25)))
        self.assertTrue(calendar_greeting("papa","fr",date(2026,12,9)))
    def test_emoji_catalog_matches_registry(self):
        catalog=(Path(__file__).resolve().parents[1]/"frontend/js/vision-thoughts.js").read_text(encoding="utf-8")
        for name,person in registry().items():
            match=re.search(r"^\s*"+re.escape(name)+r":(\[[^\n]*?\]),?$",catalog,re.MULTILINE)
            self.assertIsNotNone(match,name)
            self.assertEqual(ast.literal_eval(match.group(1)),person["icons"],name)
            self.assertEqual(len(set(person["icons"])),len(person["icons"]),name)
    def test_change(self):
        base=analysis_image(frame())
        self.assertEqual(change_fraction(base,base),0)
        self.assertEqual(change_fraction(base,analysis_image(frame(brightness=100))),0)
        self.assertGreater(change_fraction(base,analysis_image(frame(True))),0.05)
    def test_capture_cap_swap_and_restart(self):
        with TemporaryDirectory() as temp:
            c=Camera();s=SilentSentinel(c,temp)
            s.set_enabled(True)
            s._capture(s.generation);self.assertEqual(s.count,0)
            c.data=frame(True);s._capture(s.generation);self.assertEqual(s.count,1)
            name=list_photos(temp)[0]
            self.assertEqual(photo_path(temp,name).read_bytes(),c.data)
            s._capture(s.generation);self.assertEqual(s.count,1)
            s.count=99;c.data=frame();s._capture(s.generation)
            self.assertEqual(s.count,100);self.assertFalse(s.enabled)
            self.assertEqual(s.reason,"photo-limit")
            s.set_enabled(True);self.assertEqual(s.count,0)
            s._capture(s.generation);self.assertEqual(s.count,0)
            old=s.generation;s.set_enabled(False);s._capture(old)
            self.assertEqual(s.count,0)
            with self.assertRaises(ValueError):photo_path(temp,"../secret.jpg")
    def test_config(self):
        s=SilentSentinel(Camera())
        self.assertEqual(s.configure(5,.1)["interval"],5)
        with self.assertRaises(ValueError):s.configure(0)
        s.camera.enabled=False
        with self.assertRaises(RuntimeError):s.set_enabled(True)
if __name__=="__main__":unittest.main()
