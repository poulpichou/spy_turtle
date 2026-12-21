# People and Silent Sentinel
## People
- `robot/config/people.json`: stable folder IDs, permanent/occasional category, enabled flag, names, bilingual greetings, facts and icon themes. Existing personal dates remain unchanged; unknown dates are omitted.
- `robot/assets/faces/<id>/`: private source photos, ignored by Git. The recognition cache is invalidated automatically by changed image paths, sizes or timestamps. Changing `recognition_enabled` filters the references at the next recognition load. There is no Admin people picker yet.
- `frontend/js/vision-thoughts.js`: Turtle View emoji catalog; each registered person's array must match `people.json` (including all existing and newly added emojis). The regression test checks this consistency; display names are separate from stable recognition IDs.
- Greeting sentences are selected locally in Sentinel, with existing calendar greetings appended.
## Silent Sentinel
- Explicit separate control (camera icon, yellow active outline); starts OFF. No speech, actuator commands or identity analysis from this module; existing automation remains independently controlled.
- Capture RGB JPEG immediately, then after the configurable interval (default 10s); compare consecutive downscaled greyscale images (320×180, blurred). Subtract median brightness shift; calculate fraction of pixels changing by at least 20/255 intensity. Default minimum fraction 5%. Camera movement/sudden lighting changes may trigger captures.
- On a match, save only the current original JPEG. Advance the reference even when no photo is saved.
- Photos in `photos/sentinelle_YYMMDD/`, visible in existing gallery (HTTP and Bluetooth). Not committed to Git. Limit exactly 100 saved images per activation; reaching limit switches OFF. No automatic deletion. OFF, Idle or reset clears reference, reactivation starts a new count. Configure interval and threshold in Admin → Silent Sentinel (runtime settings reset on robot restart).
- API: GET /silent-sentinel/status; POST /silent-sentinel/enable {"enabled":true}; POST /silent-sentinel/config {"interval":10,"threshold":0.05}. BLE equivalents supported.
- Logs: grep -h '\[SILENT SENTINEL\]' logs/turtle.log* | tail -30
