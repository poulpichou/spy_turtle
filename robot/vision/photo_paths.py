"""Only allow normal photos and one level of dated Sentinel galleries."""
from pathlib import Path
import re

PATTERN=re.compile(r"sentinelle_[0-9]{6}")
EXTENSIONS={".jpg",".jpeg",".png"}

def photo_path(root,name):
    root=Path(root).resolve();parts=name.split("/")
    if len(parts) not in (1,2) or any(p in ("",".","..") or "\\" in p for p in parts):raise ValueError("Invalid photo name")
    if len(parts)==2 and not PATTERN.fullmatch(parts[0]):raise ValueError("Invalid photo folder")
    path=root.joinpath(*parts)
    if path.suffix.lower() not in EXTENSIONS or path.resolve()!=path:raise ValueError("Invalid photo path")
    if not path.is_file():raise FileNotFoundError(name)
    return path

def list_photos(root):
    root=Path(root)
    if not root.is_dir():return []
    folders=[root,*[p for p in root.iterdir() if PATTERN.fullmatch(p.name) and p.is_dir() and not p.is_symlink()]]
    entries=[p for f in folders for p in f.iterdir() if p.is_file() and not p.is_symlink() and p.suffix.lower() in EXTENSIONS]
    return [p.relative_to(root).as_posix() for p in sorted(entries,key=lambda p:p.stat().st_mtime,reverse=True)]
