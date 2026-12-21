"""Persistent Admin selection; reference photos and embedding cache stay untouched."""
import json
import os
from pathlib import Path
from robot.brain.people import normalize,registry
from robot.utils.logger import log

def identity(name):
    name=normalize(name)
    return "tonton_flavien" if name=="tonton_flav" else name

class FaceSelection:
    def __init__(self,path=None,people=None):
        self.path=Path(path) if path is not None else Path.home()/".config"/"spy_turtle"/"recognition_people.json"
        self.people=people if people is not None else registry()
        self.occasional={key:person for key,person in self.people.items() if person.get("category")=="occasional"}
        self.enabled=True;self.selected={key:bool(person.get("recognition_enabled",True)) for key,person in self.occasional.items()}
        try:
            data=json.loads(self.path.read_text(encoding="utf-8"))
            if type(data.get("enabled")) is bool:self.enabled=data["enabled"]
            for key,value in data.get("selected",{}).items():
                if key in self.selected and type(value) is bool:self.selected[key]=value
        except FileNotFoundError:pass
        except (OSError,ValueError,TypeError,AttributeError) as error:log.warn(f"[FACE SELECTION] Cannot read preferences: {error}")
    def allows(self,name):
        key=identity(name)
        if key in self.occasional:return self.enabled and self.selected[key]
        return bool(self.people.get(key,{}).get("recognition_enabled",True))
    def filter(self,references):return [(identity(name),ref) for name,ref in references if self.allows(name)]
    def status(self):
        return {"enabled":self.enabled,"people":[[key,person.get("long_name",key),self.selected[key]] for key,person in self.occasional.items()]}
    def configure(self,enabled,person=None):
        if type(enabled) is not bool:raise ValueError("enabled must be a boolean")
        if person is not None and (not isinstance(person,str) or person not in self.occasional):raise ValueError("Unknown occasional person")
        master=self.enabled if person is not None else enabled
        selected=dict(self.selected)
        if person is not None:selected[person]=enabled
        if master==self.enabled and selected==self.selected:return False
        self.path.parent.mkdir(parents=True,exist_ok=True);tmp=self.path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps({"enabled":master,"selected":selected},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
            os.replace(tmp,self.path)
        finally:tmp.unlink(missing_ok=True)
        self.enabled=master;self.selected=selected
        return True
