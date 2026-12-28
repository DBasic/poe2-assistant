"""Put loot filters and in-game planner files of the active and the next build into the game's folder in Documents.

Filters are symlinked, so an edit in user/builds/ works in the game at once. Windows allows symlinks only to administrators
(or in Developer Mode): one UAC prompt; refused -> the filter is copied. Planners are copied.
Only planners from the current stage of build.json on are needed; a build without stages gets all of its planners.
A file of the same name that the game folder already has is never replaced without --replace: it may hold the user's own edits.

Usage:
  py scripts/link_game_files.py                       # add what is missing, report what differs
  py scripts/link_game_files.py --check               # only report
  py scripts/link_game_files.py "<file name>" ...     # add these files even when their stage is over
  py scripts/link_game_files.py --replace "<name>"    # overwrite this one, only after the user agreed
Exit 1 = something is still not in the game folder or differs.
"""

from __future__ import annotations

import ctypes
import json
import os
import shutil
import subprocess
import sys
from ctypes import wintypes
from pathlib import Path
from typing import NamedTuple

import build_info
from config import CFG, USER

NO_PRIVILEGE = 1314  # ERROR_PRIVILEGE_NOT_HELD


class Item(NamedTuple):
    src: Path
    dst: Path


def game_docs() -> Path:
    """Documents\\My Games\\Path of Exile 2; asks Windows, because Documents may live in OneDrive or on another disk."""
    buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
    if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf):  # 5 = CSIDL_PERSONAL
        raise OSError("Windows did not return the Documents folder")
    return Path(buf.value) / "My Games" / "Path of Exile 2"


def needed_planners(folder: Path, now: dict | None) -> set[Path]:
    stages = build_info.load(folder).get("stages") or []
    if not stages:
        return set((folder / "planner").glob("*.build"))
    ahead = stages[stages.index(now):] if now in stages else stages
    found = (next(iter(sorted((folder / "planner").glob(s["planner"]))), None) for s in ahead if s.get("planner"))
    return {p for p in found if p}


def items(docs: Path, now: dict | None, names: list[str]) -> list[Item]:
    """Files that must be in the game folder, plus those the user named. The active build wins on equal names."""
    out: dict[Path, Item] = {}
    for build in dict.fromkeys(b for b in (CFG.get("active_build"), CFG.get("next_build")) if b):
        folder = USER / "builds" / build
        planners = needed_planners(folder, now if folder == build_info.BUILD else None)
        for src in sorted(folder.glob("filters/*.filter")) + sorted(folder.glob("planner/*.build")):
            if src.suffix == ".build" and src not in planners and src.name not in names:
                continue
            dst = docs / src.name if src.suffix == ".filter" else docs / "BuildPlanner" / src.name
            out.setdefault(dst, Item(src, dst))
    return list(out.values())


def problem(it: Item) -> str | None:
    """None = fine; "missing"; anything else = the game folder has another file of this name."""
    if not it.dst.exists():
        return "missing"  # a dead symlink too: it holds nothing
    if it.dst.samefile(it.src) or it.dst.read_bytes() == it.src.read_bytes():
        return None
    if it.dst.is_symlink():
        return f"is a link to another file: {it.dst.resolve()}"
    newer = "the game's copy" if it.dst.stat().st_mtime > it.src.stat().st_mtime else "the build folder's file"
    return f"differs, newer: {newer}"


def copy(it: Item) -> None:
    it.dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = it.dst.with_name(it.dst.name + ".tmp")
    shutil.copy2(it.src, tmp)
    tmp.replace(it.dst)  # replaces a link itself, never the file it points to


def link(it: Item) -> None:
    """The new link takes the name only when it exists: a refused right leaves the old file in place."""
    tmp = it.dst.with_name(it.dst.name + ".tmp")
    tmp.unlink(missing_ok=True)
    os.symlink(it.src, tmp)
    os.replace(tmp, it.dst)


def link_as_admin(todo: list[Item]) -> None:
    """One UAC prompt for all links. Paths are passed as they are: the administrator may be another Windows user."""
    pairs = json.dumps([[str(it.src), str(it.dst)] for it in todo]).encode().hex()
    args = subprocess.list2cmdline([str(Path(__file__).resolve()), "--make-links", pairs]).replace("'", "''")
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    f"Start-Process -FilePath '{sys.executable}' -ArgumentList '{args}' -Verb RunAs -Wait -WindowStyle Hidden"],
                   capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)


def put(todo: list[Item]) -> None:
    filters = [it for it in todo if it.src.suffix == ".filter"]
    for it in todo:
        if it not in filters:
            copy(it)
            print(f"copied: {it.dst}")
    refused = []
    for it in filters:
        try:
            link(it)
        except OSError as e:
            if e.winerror != NO_PRIVILEGE:
                raise
            refused.append(it)
    if refused:
        print("Windows asks for administrator rights to link the filters (one prompt)", flush=True)
        link_as_admin(refused)
    for it in filters:
        if it.dst.exists() and it.dst.samefile(it.src):
            print(f"linked: {it.dst}")
        else:
            copy(it)
            print(f"copied, not linked (no administrator rights): {it.dst}: after every change of the filter run "
                  f"`link_game_files.py --replace \"{it.src.name}\"`")


def status_line(now: dict | None) -> str | None:
    """Session-start line; None when all is in place or the game was never started on this PC."""
    docs = game_docs()
    if not docs.is_dir():
        return None
    bad = [f"{it.src.name}: {p}" for it in items(docs, now, []) if (p := problem(it))]
    return "Game files (filters, planners) to bring into the game, see AGENTS.md: " + " | ".join(bad) if bad else None


def current_stage() -> dict | None:
    """The stage played now; None = unknown (no snapshot yet), so every stage counts."""
    from poe2_status import parse_state

    try:
        st = parse_state()
        snap = json.loads((USER / "character" / "snapshot.json").read_text(encoding="utf-8"))
        return build_info.stage(snap, st["act"], bool(st["endgame"]))
    except (OSError, KeyError, ValueError):
        return None


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    if args[:1] == ["--make-links"]:
        for src, dst in json.loads(bytes.fromhex(args[1])):
            link(Item(Path(src), Path(dst)))
        return
    names = [a for a in args if not a.startswith("--")]
    if unknown := {a for a in args if a.startswith("--")} - {"--check", "--replace"}:
        sys.exit(f"ERROR: unknown option {', '.join(sorted(unknown))}")
    if "--replace" in args and not names:
        sys.exit("ERROR: --replace needs the file name")
    docs = game_docs()
    if not docs.is_dir():
        sys.exit(f"ERROR: no folder {docs}: start the game once, it creates the folder")
    todo = items(docs, current_stage(), names)
    if lost := set(names) - {it.src.name for it in todo}:
        sys.exit(f"ERROR: not in filters/ or planner/ of the active or next build: {', '.join(sorted(lost))}")
    if names:
        todo = [it for it in todo if it.src.name in names]
    if "--check" not in args:
        put([it for it in todo if (p := problem(it)) and (p == "missing" or "--replace" in args)])
    left = [(it, p) for it in todo if (p := problem(it))]
    for it, p in left:
        print(f"NOT DONE: {it.src.name}: {p}")
    if left:
        sys.exit(1)
    print(f"{len(todo)} file(s) in place in {docs}")


if __name__ == "__main__":
    main()
