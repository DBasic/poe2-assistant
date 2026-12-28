"""Build artifacts/atlas/index.html from index.src.html, inlining icons as data: URIs.
The page is the same for every player: nothing about a character goes into it.

Placeholders in the source:
  {{i:<item name>}}  official icon from data/stash-icons (name as in static.json)
  {{f:<file>}}       file from artifacts/atlas/icons/ (poe2db webp)
  {{d:<file>}}       text of a file from artifacts/atlas/ as is (genesis.json: Genesis Tree graph from the game files)
"""
import base64
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "artifacts" / "atlas"
STASH = ROOT / "data" / "stash-icons"
# vault docs the page text is taken from: check_docs.py warns when one is committed after index.src.html
SOURCES = ["mechanics/atlas-and-maps.md", "guides/atlas-fubgun.md", "mechanics/conquerors-league.md", "mechanics/genesis-tree.md", "mechanics/delirium.md", "mechanics/map-encounters.md", "patches/1.0.md"]
MIME = {".png": "image/png", ".webp": "image/webp"}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Cyrillic paths and names, the pipe is ANSI
    static = json.loads((STASH / "static.json").read_text(encoding="utf-8"))
    by_name = {e["text"]: e["image"] for g in static["result"] for e in g["entries"] if "image" in e}

    def img(path: Path, title: str) -> str:
        b64 = base64.b64encode(path.read_bytes()).decode()
        return f'<img class="ic" src="data:{MIME[path.suffix]};base64,{b64}" alt="" title="{title}">'

    def repl(m: re.Match) -> str:
        kind, arg = m.group(1), m.group(2)
        if kind == "d":
            return (PAGE / arg).read_text(encoding="utf-8")
        if kind == "i":
            rel = by_name[arg]  # KeyError = unknown item name: fail loudly
            return img(STASH / "img" / (hashlib.sha1(rel.encode("utf-8")).hexdigest()[:12] + Path(rel).suffix), arg)
        return img(PAGE / "icons" / arg, Path(arg).stem)

    html, n = re.subn(r"\{\{([ifd]):([^}]+)\}\}", repl, (PAGE / "index.src.html").read_text(encoding="utf-8"))
    (PAGE / "index.html").write_text(html, encoding="utf-8")
    print(f"{n} placeholders -> {PAGE / 'index.html'} ({len(html)} bytes)")


if __name__ == "__main__":
    main()
