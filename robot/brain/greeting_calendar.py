"""Annual calendar customizations for recognized-person greetings."""
import json
import random
import unicodedata
from datetime import date
from pathlib import Path

CONFIG=Path(__file__).resolve().parents[1]/"config"
BIRTHDAY={
    "fr":{
        "soon":["C'est bientôt ton anniversaire !","Tu dois avoir hâte de fêter ton anniversaire !","J'espère que tu vas avoir de super cadeaux pour ton anniversaire !"],
        "celebrate":["Bon anniversaire !","Je te souhaite un super anniversaire !","Joyeux anniversaire !"],
        "after":["Bon anniversaire, encore une fois !","J'espère que tu as passé un super anniversaire !","J'espère que tu as eu de belles surprises pour ton anniversaire !"],
        "name_day":["Bonne fête !","Aujourd'hui, c'est ta fête !","Je te souhaite une très bonne fête !"]},
    "en":{
        "soon":["Your birthday is coming up soon!","You must be excited about your birthday!","I hope you get some amazing birthday presents!"],
        "celebrate":["Happy birthday!","Wishing you an amazing birthday!","Have a fantastic birthday!"],
        "after":["Happy birthday again!","I hope you had an amazing birthday!","I hope you had some lovely birthday surprises!"],
        "name_day":["Happy name day!","It's your name day today!","Wishing you a wonderful name day!"]}
}

def _normalize(name):
    return "".join(c for c in unicodedata.normalize("NFKD",name.casefold().strip()) if not unicodedata.combining(c))

def _birthday_delta(today,birth):
    candidates=[date(year,birth.month,birth.day) for year in (today.year-1,today.year,today.year+1)]
    return min(((today-day).days for day in candidates),key=abs)

def calendar_greeting(name,language,today=None):
    today=today or date.today()
    lang=language if language in BIRTHDAY else "en"
    phrases=BIRTHDAY[lang];result=[]
    people=json.loads((CONFIG/"people.json").read_text(encoding="utf-8"))
    person=people.get(_normalize(name))
    if person and person.get("birth_date"):
        delta=_birthday_delta(today,date.fromisoformat(person["birth_date"]))
        if -7<=delta<=-2:result.append(random.choice(phrases["soon"]))
        elif -1<=delta<=0:result.append(random.choice(phrases["celebrate"]))
        elif 1<=delta<=7:result.append(random.choice(phrases["after"]))
    if person and today.strftime("%m-%d")==person.get("name_day"):result.append(random.choice(phrases["name_day"]))
    events=json.loads((CONFIG/"calendar_events.json").read_text(encoding="utf-8"))
    for event in events.values():
        if today.strftime("%m-%d") in event["dates"]:result.append(random.choice(event[lang]))
    return " ".join(result)
