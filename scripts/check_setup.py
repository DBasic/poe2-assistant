"""What is not filled in or installed yet. Prints one issue per line; nothing when the project is ready.

Runs at session start (poe2_status.py), so the agent can tell the user. Skill `setup` fixes the issues.

Usage:
  py scripts/check_setup.py
  py scripts/check_setup.py --codex   # only check the two project hooks via Codex app-server
  py scripts/check_setup.py --enable-codex   # after consent, trust this project and its two status commands
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from importlib.util import find_spec
from pathlib import Path

import pob2
from config import BUILD, CFG, CLIENT_LOG, CONFIG, CONFIG_ERROR, ROOT, USER

TEMPLATE = ROOT / "templates" / "user" / "config.json"
BRAIN = ROOT / "soft" / "poe2brain"
ENDGAME_LEVEL = 65  # below it the class may have no Ascendancy yet and the main skill still changes


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def programs() -> list[str]:
    out = [f"Python package {name} is missing (stash and troop screenshots)" for name, mod in
           (("numpy", "numpy"), ("opencv-python-headless", "cv2")) if not find_spec(mod)]
    if not shutil.which("uv"):
        out.append("uv is missing (runs poe2brain)")
    setup = (ROOT / "setup.ps1").read_text(encoding="utf-8-sig")
    head = BRAIN / ".git" / "HEAD"
    if not head.exists():
        out.append("soft/poe2brain is missing (game data, prices)")
    else:
        pinned = re.search(r"\$BrainCommit = '(\w+)'", setup)
        now = head.read_text(encoding="utf-8").strip()  # a commit = checked out by setup.ps1; "ref: ..." = the user's own clone
        if not now.startswith("ref:") and pinned and now != pinned[1]:
            out.append("soft/poe2brain is not the version this project was tested with")
    if not pob2.EXE.exists():
        out.append("soft/pob4agents is missing (PoB, trade, crafting)")
    else:
        pinned = re.search(r"\$Pob2Version = '([\d.]+)'", setup)
        if pinned and pob2.call("version")["version"] != pinned[1]:
            out.append("soft/pob4agents is not the version this project was tested with")
        if not pob2.TREE.exists():
            out.append("the PoB engine of pob4agents is missing")
    if not (ROOT / ".claude" / "skills" / "setup" / "SKILL.md").exists():
        out.append(".claude/skills is missing (Claude Code sees no project skills)")
    return [f"{i}: run setup.ps1" for i in out]


def profile(snap: dict) -> list[str]:
    out = [f"config.json has no field `{k}` (new in the template): add it" for k in load(TEMPLATE) if k not in CFG]
    url = CFG.get("profile_url") or ""
    name = re.match(r"https://poe\.ninja/poe2/profile/[^/]+/[^/]+/character/([^/?#]+)", url)
    if not url:
        out.append("profile_url is empty: no poe.ninja link, so no gear, skills or stats")
    elif not name:
        out.append("profile_url is not a poe.ninja character link (.../poe2/profile/<account>/<league>/character/<name>)")
    if not CLIENT_LOG.exists():
        out.append("Client.txt not found: set game_dir in config.json (level, zone, passives come from it)")
    if not snap:
        out.append("no character snapshot yet: refresh from poe.ninja")
    elif name and name[1].lower() != snap["character"]["name"].lower():
        out.append(f"the snapshot is of {snap['character']['name']}, profile_url of {name[1]}: refresh from poe.ninja")
    elif CLIENT_LOG.exists():
        from update_snapshot import newer_character

        if other := newer_character(CLIENT_LOG.read_text(encoding="utf-8", errors="replace"), snap["character"]["name"]):
            out.append(f"Client.txt is shared by all characters and its last level-up is of {other}, not {snap['character']['name']}: "
                       "zone, act and passives from the log may be theirs; ask who is played now")
    stash = load(USER / "character" / "stash.json")
    if not (stash.get("currency") or {}).get("items") and not stash.get("stash"):
        out.append("stash.json is empty: ask for a Currency Tab screenshot when advice needs resources or a budget")
    return out


def build(snap: dict) -> list[str]:
    if not CFG.get("active_build"):
        return ["no active build: passives, gear priorities and /advice have nothing to follow"]
    where = f"builds/{BUILD.name}"
    info = load(BUILD / "build.json")
    if not info:
        return [f"{where}/build.json is missing"]
    out = [f"{where}/build.json: `{k}` is empty" for k in ("name", "ascendancy", "core_skills", "stages") if not info.get(k)]
    for st in info.get("stages") or []:
        label = f"acts {st['acts']}" if st.get("acts") else f"endgame stage {st.get('doc') or st.get('planner') or '?'}"
        if st.get("planner") and not any((BUILD / "planner").glob(st["planner"])):
            out.append(f"{where}, {label}: no planner file '{st['planner']}'")
        if st.get("doc"):
            doc = BUILD / st["doc"]
            if not doc.exists():
                out.append(f"{where}, {label}: the document is missing")
            elif not re.search(r"^\| Слот \|", doc.read_text(encoding="utf-8"), re.M):
                out.append(f"{where}, {label}: no gear-priority table «| Слот |»")
        elif not st.get("acts"):
            out.append(f"{where}, {label}: no `doc`, so gear is judged by general priorities")
    char = snap.get("character") or {}
    if int(char.get("level") or 0) >= ENDGAME_LEVEL:
        if info.get("ascendancy") and char["class"] != info["ascendancy"]:
            out.append(f"{where} is for {info['ascendancy']}, the character is {char['class']}")
        core = info.get("core_skills") or []
        if core and not {s.get("name") for s in snap.get("skills") or []} & set(core):
            out.append(f"{where}: none of core_skills {core} is on the character: wrong name or another build")
    if (nxt := CFG.get("next_build")) and not (USER / "builds" / nxt / "build.json").exists():
        out.append(f"next_build: builds/{nxt}/build.json is missing")
    return out


def check() -> list[str]:
    if CONFIG_ERROR:
        return [f"config.json is not valid JSON ({CONFIG_ERROR}): fix it first, nothing personal is read"]
    if not CONFIG.exists():
        return ["the project is not set up on this PC"]
    snap = load(USER / "character" / "snapshot.json")
    return programs() + profile(snap) + build(snap)


async def codex_hooks(enable: bool) -> None:
    import asyncio
    import pob_calc

    pob_calc.limit_load()
    cli = shutil.which("codex")
    if not cli:
        raise RuntimeError("Codex CLI not found on PATH")
    proc = await asyncio.create_subprocess_exec(cli, "app-server", cwd=ROOT,
                                                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)
    try:
        async def request(method, params):
            msg = {"method": method, "params": params, "id": 1}
            proc.stdin.write((json.dumps(msg) + "\n").encode())
            while line := await proc.stdout.readline():
                reply = json.loads(line)
                if reply.get("id") == 1:
                    if "error" in reply:
                        raise RuntimeError(reply["error"])
                    return reply["result"]
            raise RuntimeError("Codex closed the connection")

        await request("initialize", {"clientInfo": {"name": "poe2", "version": "1"},
                                     "capabilities": {"experimentalApi": True}})
        proc.stdin.write(b'{"method":"initialized"}\n')
        path = ROOT / ".codex" / "hooks.json"
        commands = {"sessionStart": "py scripts/poe2_status.py",
                    "userPromptSubmit": "py scripts/poe2_status.py --if-stale"}

        async def project_hooks():
            result = await request("hooks/list", {"cwds": [str(ROOT)]})
            return [h for h in result["data"][0]["hooks"]
                    if h.get("sourcePath") and Path(h["sourcePath"]) == path]

        async def update(key, value):
            await request("config/batchWrite", {"edits": [
                {"keyPath": key, "value": value, "mergeStrategy": "upsert"}]})

        hooks = await project_hooks()
        if enable:
            expected = {k[0].upper() + k[1:]: [{"hooks": [{"type": "command", "command": v, "timeout": 15}]}]
                        for k, v in commands.items()}
            if load(path) != {"hooks": expected} or (not hooks and set(path.parent.iterdir()) != {path}):
                raise RuntimeError("Review unexpected project settings before granting trust")
        if enable and not hooks:
            await update("projects", {str(ROOT): {"trust_level": "trusted"}})
            hooks = await project_hooks()
        if len(hooks) != 2 or {h["eventName"]: h["command"] for h in hooks} != commands:
            raise RuntimeError("Check project trust and .codex/hooks.json")
        pending = {h["key"]: {"trusted_hash": h["currentHash"], "enabled": True} for h in hooks
                   if not h["enabled"] or h["trustStatus"] != "trusted"}
        if pending:
            if not enable:
                raise RuntimeError("Project hooks need permission")
            await update("hooks.state", pending)
    finally:
        proc.stdin.close()
        try:
            await asyncio.wait_for(proc.wait(), 2)
        except TimeoutError:
            proc.kill()
            await proc.wait()


if __name__ == "__main__":
    if "--codex" in sys.argv or "--enable-codex" in sys.argv:
        import asyncio

        try:
            enable = "--enable-codex" in sys.argv
            asyncio.run(asyncio.wait_for(codex_hooks(enable), 10))
            if enable:
                asyncio.run(asyncio.wait_for(codex_hooks(False), 10))
        except TimeoutError:
            sys.exit("Codex hook check timed out")
        except (OSError, RuntimeError, ValueError, KeyError, IndexError) as e:
            sys.exit(f"Codex hook check failed: {e}")
    else:
        print("\n".join(check()), end="")
