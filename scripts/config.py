"""Where the personal data lives. `user/` is not in this repo: config.json, character/, user/builds/<build>/.

user/config.json:
  profile_url   poe.ninja page of the character
  trade_account account name with its #number, for the user's own trade lots
  game_dir      Path of Exile 2 folder; empty = found through Steam
  experience    how well the user knows the game: beginner = explain terms
  active_build  folder name in user/builds/
  next_build    folder of the build the user plans to switch to, if any
  sell_min_ex   lowest price in Exalted worth a trade: a cheaper item goes to the vendor; not a number = 5
"""

from __future__ import annotations

import json
import re
import sys
import winreg
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
USER = ROOT / "user"
CONFIG = USER / "config.json"

# Windows gives pipes its ANSI code page; agents and hooks talk UTF-8 (Cyrillic prompts, build rules)
for stream in (sys.stdin, sys.stdout):
    stream.reconfigure(encoding="utf-8")


def find_game_dir() -> Path | None:
    """The game folder in any Steam library."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            steam = Path(winreg.QueryValueEx(k, "SteamPath")[0])
        vdf = (steam / "steamapps" / "libraryfolders.vdf").read_text(encoding="utf-8")
    except OSError:
        return None
    libs = [Path(p.replace("\\\\", "\\")) for p in re.findall(r'"path"\s+"([^"]+)"', vdf)]
    dirs = [lib / "steamapps" / "common" / "Path of Exile 2" for lib in libs]
    return next((d for d in dirs if d.is_dir()), None)


CONFIG_ERROR = ""  # reported by check_setup.py: a broken file must not kill the session-start hook
try:
    CFG: dict = json.loads(CONFIG.read_text(encoding="utf-8")) if CONFIG.exists() else {}
except ValueError as e:
    CFG, CONFIG_ERROR = {}, str(e)
GAME_DIR = Path(CFG["game_dir"]) if CFG.get("game_dir") else find_game_dir()
CLIENT_LOG = (GAME_DIR or USER / "game-not-found") / "logs" / "Client.txt"
_min = CFG.get("sell_min_ex")
SELL_MIN_EX = float(_min) if type(_min) in (int, float) else 5.0
BUILD = USER / "builds" / (CFG.get("active_build") or "no-active-build")


def progress() -> str:
    """Text of progress.md with the user's decisions and script marks (`skip-passive: <id>`); empty when there is no file yet."""
    file = USER / "character" / "progress.md"
    return file.read_text(encoding="utf-8") if file.exists() else ""
