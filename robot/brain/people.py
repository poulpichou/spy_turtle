"""Recognized-person metadata; the photo folder name is the stable identity."""
import json
import random
import unicodedata
from pathlib import Path

CONFIG=Path(__file__).resolve().parents[1]/"config"/"people.json"

def normalize(name):
    return "".join(c for c in unicodedata.normalize("NFKD",name.casefold().strip()) if not unicodedata.combining(c))

def registry():
    return json.loads(CONFIG.read_text(encoding="utf-8"))

def greeting(name,language,default_phrases):
    person=registry().get(normalize(name),{})
    display=random.choice(person.get("names") or [name.replace("_"," ")])
    phrases=person.get("greetings",{}).get(language) or default_phrases
    return random.choice(phrases).format(name=display)
