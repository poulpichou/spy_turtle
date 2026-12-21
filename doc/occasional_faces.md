# Occasional faces
Admin > Controls > Enable occasional faces controls the eight occasional identities from `robot/config/people.json`. The switch hides the list when off; individual selections are retained. Permanent people are not affected. Preferences apply immediately via Wi-Fi REST or BLE and are persisted in `~/.config/spy_turtle/recognition_people.json`, not in Git. All reference embeddings stay cached; only active references are compared. The legacy folder name `tonton_flav` is accepted as `tonton_flavien`.
- GET `/vision/occasional`: global enable flag and rows `[id, long_name, selected]`.
- POST `/vision/occasional`: `{"enabled":false}` or `{"person":"mamie_anne","enabled":false}`.
- BLE actions: `vision_occasional_status`, `vision_occasional_set`.
- Diagnostics: `[FACE SELECTION]` reports active/total reference count; `/vision/status` reports active reference count and timing. No photos or embeddings are deleted.
- Test: `python -m unittest discover -s tests -p test_occasional_faces.py`.
