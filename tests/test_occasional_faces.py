import json
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from robot.brain.people import registry
from robot.vision.face_selection import FaceSelection
from robot.vision.face_recognition import FaceVision

class OccasionalFacesTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"recognition_people.json"
        self.selection=FaceSelection(self.path)
        self.vision=FaceVision(self.selection);self.vision.enabled=True
        self.vision.all_references=[(key,object()) for key in registry()]
        self.vision.references=self.selection.filter(self.vision.all_references)
    def names(self):return {name for name,_ in self.vision.references}
    def test_individual_and_master_persist(self):
        self.assertEqual(len(self.names()),13)
        self.vision.configure_occasional(False,"mamie_anne")
        self.assertEqual(len(self.names()),12)
        self.vision.configure_occasional(False)
        self.assertEqual(self.names(),{"papa","maman","oscar","basile","felix"})
        restored=FaceSelection(self.path)
        self.assertFalse(restored.enabled);self.assertFalse(restored.selected["mamie_anne"])
        self.vision.configure_occasional(True)
        self.assertEqual(len(self.names()),12);self.assertNotIn("mamie_anne",self.names())
        self.vision.configure_occasional(True,"mamie_anne")
        self.assertEqual(len(self.names()),13);self.assertEqual(len(self.vision.all_references),13)
    def test_current_and_recent(self):
        self.vision.faces=[{"name":"papy_eric"},{"name":"papa"}]
        self.vision.recent={"papy_eric":time.time(),"papa":time.time()};self.vision.last_frame_at=time.time()
        self.vision._logged_detected={"papy_eric","papa"}
        self.vision.configure_occasional(False,"papy_eric")
        obs=self.vision.observations()
        self.assertEqual([face["name"] for face in obs["detected_current"]],["unknown","papa"])
        self.assertEqual([face["name"] for face in obs["detected_recent"]],["papa"])
        self.assertEqual(self.vision._logged_detected,{"papa"})
    def test_validation_and_alias(self):
        for key in ("papa","nonexistent"):
            with self.assertRaises(ValueError):self.vision.configure_occasional(False,key)
        with self.assertRaises(ValueError):self.vision.configure_occasional("false")
        self.assertFalse(self.path.exists())
        self.assertEqual(self.selection.filter([("tonton_flav",1)]),[("tonton_flavien",1)])
        self.vision.configure_occasional(False,"tonton_flavien")
        self.assertEqual(self.selection.filter([("tonton_flav",1)]),[])
    def test_selection_change_during_frame(self):
        self.vision.all_references=[("mamie_anne",1)]
        self.vision.references=self.selection.filter(self.vision.all_references)
        self.vision.busy=True
        self.vision.detector=SimpleNamespace(setInputSize=lambda _:None,detect=lambda _:(None,[[0,0,1,1]]))
        def match(*args):
            self.vision.configure_occasional(False,"mamie_anne")
            return 1.
        self.vision.recognizer=SimpleNamespace(alignCrop=lambda *args:None,feature=lambda _:None,match=match)
        cv2=SimpleNamespace(imdecode=lambda *args:np.zeros((2,2,3)),IMREAD_COLOR=1,FaceRecognizerSF_FR_COSINE=0)
        with patch.dict("sys.modules",{"cv2":cv2}):self.vision._process(b"x")
        self.assertEqual(self.vision.faces,[]);self.assertEqual(self.vision.recent,{})
        self.assertFalse(self.vision.busy);self.assertEqual(self.vision.errors,0)
    def test_ble_payload(self):
        data={"ok":True,**self.vision.occasional_status()}
        self.assertEqual(len(data["people"]),8)
        self.assertLess(len(json.dumps(data,separators=(",",":")).encode()),512)
    def test_save_failure_keeps_state(self):
        with patch("robot.vision.face_selection.os.replace",side_effect=OSError("disk")):
            with self.assertRaises(OSError):self.vision.configure_occasional(False)
        self.assertTrue(self.selection.enabled);self.assertEqual(len(self.names()),13)
if __name__=="__main__":unittest.main()
