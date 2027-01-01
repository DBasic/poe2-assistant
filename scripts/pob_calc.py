"""PoB2 what-if runner: many variants of the snapshot build, cached.

The build is opened in a pob2 process of its own (pob2.py), so a build an agent has loaded is never touched, and the process is
stopped at the end. The cache key is the build code, the job and the versions of pob2 and its PoB engine, so a result can never
be reused for a changed character; entries of other builds are dropped on every write.

`--autonomous` (allowed by the user) lets pob2 compare variants although PoB cannot calculate some effects of the build. They are
in the `warnings` of every baseline, to be shown with the numbers.

PoB's default target is a pinnacle boss with 8063 armour, which cuts small hits much harder than big ones. A build that
breaks armour sets `"pob_config": {"enemyArmour": 0}` in its build.json, otherwise every gain of a small hit is inflated.

A job: {"skill": name, "gem_edits"?: [{"skill": name, "gem", "op", "level"?, "support"?}], "nodes"?: [id], "slot"?: str, "add"?: [mod line]}
"skill" is the skill whose damage is measured; a job with nothing else is the baseline. op: "set" (level), "replace_support", "add_support".

Usage:
  py scripts/pob_calc.py <jobs.json>   # extra variants for the current snapshot: one line per job, change against its baseline
"""

from __future__ import annotations

import hashlib
import json
import msvcrt
import re
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from contextlib import contextmanager
from pathlib import Path

import build_info
import pob2
from pob2 import CORES, Pob2Error, limit_load  # noqa: F401 - other scripts take the load limit from here

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "raw" / "pob-cache.json"  # raw/ is not in git
LOCK_WAIT = 300
CONFIG = build_info.load().get("pob_config") or {}
# its own process and state, the engine and its caches are shared
OWN = {"POB2_RUNTIME_DIR": str(pob2.RUNTIME / "scripts"), "POB2_ENGINE_DIR": str(pob2.RUNTIME / "engine"), "POB2_CACHE_DIR": str(pob2.RUNTIME / "cache")}


def key(code: str, job: dict) -> str:
    return hashlib.sha1((code + json.dumps(job, sort_keys=True)).encode()).hexdigest()


def engine() -> str:
    pob = json.loads((pob2.RUNTIME / "engine" / "PoE2" / ".pob2_upstream_pin.json").read_text(encoding="utf-8"))["upstreamRef"]
    return f"{pob2.call('version')['version']} {pob} {json.dumps(CONFIG)}"


@contextmanager
def lock():
    """One calculation at a time: a second run waits for the first and then finds its results in the cache."""
    with open(CACHE.with_suffix(".lock"), "a+") as f:
        end = time.time() + LOCK_WAIT
        while True:
            try:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                if time.time() > end:
                    sys.exit(f"ERROR: another PoB calculation still holds {f.name}")
                time.sleep(0.3)
        try:
            yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def read_cache(eng: str, build: str) -> dict[str, dict]:
    try:
        data = json.loads(CACHE.read_text(encoding="utf-8"))
        return data["results"] if (data["engine"], data["build"]) == (eng, build) else {}
    except (OSError, ValueError, KeyError):
        return {}


class Build:
    """The snapshot build in pob2: measures any number of jobs."""

    def __init__(self, code: str, tmp: Path):
        self.tmp = tmp
        self.load(code)
        # the export has the skill groups in the order pob2 numbers them: it adds those of items and passives itself
        self.xml = self.call("export", "--format", "xml")["xml"]
        self.not_calculated: list[str] = []

    def call(self, *args: str) -> dict:
        return pob2.call(*args, env=OWN)

    def file(self, text: str) -> str:
        path = self.tmp / "pob.txt"
        path.write_text(text, encoding="utf-8")
        return f"@{path}"

    def load(self, text: str, target: str = "main") -> None:
        self.call("load", self.file(text), "--target", target)

    def groups(self, root: ET.Element) -> dict[str, tuple[int, ET.Element]]:
        """Enabled skills: name -> (number of the group, its element)."""
        skills = root.find("Skills")
        active = next(s for s in skills.iter("SkillSet") if s.get("id") == skills.get("activeSkillSet", "1"))
        out: dict[str, tuple[int, ET.Element]] = {}
        for i, group in enumerate(active.findall("Skill"), 1):
            if group.get("enabled") == "true" and (gem := group.find("Gem")) is not None:
                out.setdefault(gem.get("nameSpec"), (i, group))
        return out

    def variant(self, job: dict) -> tuple[str, list[dict], bool]:
        """(build XML, pob2 changes to make on it, whether the XML itself is changed beyond the measured skill)."""
        root = ET.fromstring(self.xml.encode())
        groups = self.groups(root)
        if missing := {job["skill"], *(e["skill"] for e in job.get("gem_edits") or [])} - groups.keys():
            raise ValueError(f"{', '.join(sorted(missing))}: not an enabled skill in the PoB build")
        root.find("Build").set("mainSocketGroup", str(groups[job["skill"]][0]))
        for config in root.iter("ConfigSet"):
            for name, value in CONFIG.items():
                for old in [x for x in config.findall("Input") if x.get("name") == name]:
                    config.remove(old)
                kind = "boolean" if isinstance(value, bool) else "string" if isinstance(value, str) else "number"
                ET.SubElement(config, "Input", {"name": name, kind: str(value).lower() if kind == "boolean" else str(value)})
        ops, changed = [], False
        for e in job.get("gem_edits") or []:
            number, group = groups[e["skill"]]
            gems = group.findall("Gem")
            if e["op"] == "add_support":
                group.append(self.support(e["gem"]))
                changed = True
                continue
            at = next((i for i, g in enumerate(gems) if g.get("nameSpec") == e["gem"]), None)
            if at is None:
                raise ValueError(f"{e['gem']}: not in {e['skill']}")
            if e["op"] == "set":
                ops.append({"skill": {"gemGroup": number, "gemIndex": at + 1, "gemLevel": e["level"]}})
            elif e["op"] == "replace_support":
                group[list(group).index(gems[at])] = self.support(e["support"])
                changed = True
            else:
                raise ValueError(f"unknown gem edit {e['op']}")
        if job.get("add"):
            items = root.find("Items")
            worn = next(s for s in items.findall("ItemSet") if s.get("id") == items.get("activeItemSet", "1"))
            item_id = next((s.get("itemId") for s in worn.findall("Slot") if s.get("name") == job["slot"]), "0")
            item = next((x for x in items.findall("Item") if x.get("id") == item_id), None)
            if item is None:
                raise ValueError(f"{job['slot']}: no item")
            item.text = "\n".join([item.text.rstrip(), *job["add"], ""])
            changed = True
        if job.get("nodes"):
            ops.append({"tree": {"addNodes": job["nodes"]}})
        return ET.tostring(root, encoding="unicode"), ops, changed

    @staticmethod
    def support(name: str) -> ET.Element:
        return ET.Element("Gem", {"enabled": "true", "count": "1", "enableGlobal1": "true", "enableGlobal2": "true", "level": "1", "quality": "0", "nameSpec": name})

    def baseline(self, skill: str, xml: str, target: str) -> dict:
        """Loads a build and returns its own numbers, without DPS when PoB shows another skill: it does so for buffs and warcries, and when
        editing an item that grants a skill has renumbered the groups."""
        self.load(xml, target)
        shown = self.call("skills", "--target", target)
        main = next((g for g in shown["groups"] if g["index"] == shown["mainSocketGroup"]), {})
        other = [] if (main.get("gems") or [{}])[0].get("name") == skill else [f"PoB gives no DPS for {skill} by itself"]
        s = self.call("summary", "--target", target)
        return result({**s, "primaryDps": None if other else s["primaryDps"], "spiritUnreserved": s["defence"]["SpiritUnreserved"], "offence": {"manaCost": s["offence"].get("ManaCost")}}, s["warnings"] + other)

    def skill_jobs(self, skill: str, jobs: list[dict]) -> list[dict]:
        """Results of the jobs that measure one skill."""
        try:
            base = self.baseline(skill, self.variant({"skill": skill})[0], "main")
        except (Pob2Error, ValueError) as e:
            return [failed(e)] * len(jobs)
        if not self.not_calculated:
            audit = self.call("audit")["unsupportedMods"]
            self.not_calculated = list(dict.fromkeys(f"{x['sourceName']}: {x['line']}" for x in audit["coreSuspects"] + audit["impactful"])) or ["nothing"]
        out: list[dict | None] = [None] * len(jobs)
        batch: list[tuple[int, list[dict]]] = []
        for i, job in enumerate(jobs):
            try:
                xml, ops, changed = self.variant(job)
                if changed:
                    out[i] = self.baseline(skill, xml, "compare")
                    if out[i]["effective_dps"] is None and base["effective_dps"]:
                        raise ValueError("PoB measured another skill")
                    if ops:
                        out[i] = self.apply([ops], out[i], "compare")[0]
                elif ops:
                    batch.append((i, ops))
                else:
                    out[i] = base | {"warnings": base["warnings"] + [f"PoB does not calculate: {' | '.join(self.not_calculated)}"]}
            except (Pob2Error, ValueError) as e:
                out[i] = failed(e)
        for (i, _), res in zip(batch, self.apply([ops for _, ops in batch], base, "main") if batch else []):
            out[i] = res
        return out

    def apply(self, variants: list[list[dict]], base: dict, target: str) -> list[dict]:
        """One result per list of changes. One refused variant fails the whole batch: then each goes alone."""
        try:
            data = self.call("what-if", "apply", "--variants", self.file(json.dumps([{"ops": v} for v in variants])), "--target", target, "--autonomous")
            found = [result(r["after"], base["warnings"] + (r.get("newWarnings") or [])) for r in data["results"]]
            return [r | {"effective_dps": r["effective_dps"] if base["effective_dps"] is not None else None} for r in found]
        except Pob2Error as e:
            if len(variants) > 1 and e.code:
                return [self.apply([v], base, target)[0] for v in variants]
            return [base if e.code == "POE2-NO-OP" else failed(e)] * len(variants)


def result(after: dict, warnings: list[str]) -> dict:
    warnings = [w for w in warnings if "passives available" not in w]  # free points, not a fault
    return {"effective_dps": after["primaryDps"], "total_ehp": after["totalEhp"], "life": after["life"], "mana_cost": after["offence"].get("manaCost") or 0,
            "attributes_met": not any("do not meet" in w for w in warnings), "spirit_unreserved": after["spiritUnreserved"], "warnings": warnings}


def failed(e: Exception) -> dict:
    return {"error": str(e)[:300].replace("\n", " "), "final": not isinstance(e, Pob2Error) or bool(e.code)}


def measure(code: str, jobs: list[dict]) -> list[dict]:
    """Results in job order, one pob2 process for all."""
    out: list[dict | None] = [None] * len(jobs)
    state = Path(OWN["POB2_RUNTIME_DIR"])
    state.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=state) as tmp:
        try:
            build = Build(code, Path(tmp))
            for skill in dict.fromkeys(j["skill"] for j in jobs):  # the measured skill is a part of the loaded build
                mine = [i for i, j in enumerate(jobs) if j["skill"] == skill]
                for i, res in zip(mine, build.skill_jobs(skill, [jobs[i] for i in mine])):
                    out[i] = res
        except Pob2Error as e:
            out = [r or failed(e) for r in out]
        finally:
            pob2.call("stop", env=OWN)
    return out


def run(code: str, jobs: list[dict]) -> list[dict]:
    """Results in job order: the stats of `result`, or {"error": text}. A crash is never cached; a refused variant is (same input, same refusal)."""
    build = hashlib.sha1(code.encode()).hexdigest()
    CACHE.parent.mkdir(exist_ok=True)
    limit_load()
    with lock():
        eng = engine()
        cache = read_cache(eng, build)
        todo = list({k: j for j in jobs if (k := key(code, j)) not in cache}.items())
        fresh = {}
        if todo:
            fresh = {k: r for (k, _), r in zip(todo, measure(code, [j for _, j in todo]))}
            cache.update({k: r for k, r in fresh.items() if r.get("final", True)})
            tmp = CACHE.with_suffix(".tmp")
            tmp.write_text(json.dumps({"engine": eng, "build": build, "results": cache}), encoding="utf-8")
            tmp.replace(CACHE)
    return [cache.get(key(code, j)) or fresh[key(code, j)] for j in jobs]


def pct(new: float | None, old: float | None) -> float | None:
    return round((new / old - 1) * 100, 1) if new and old else None


def warm() -> None:
    """Start advice_facts.py --warm in the background: the next /advice finds the PoB numbers ready."""
    script = next(ROOT.glob("**/advice/scripts/advice_facts.py"), None)
    if not script:
        return
    subprocess.Popen([sys.executable, str(script), "--warm"], cwd=ROOT,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True,
                     creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    print("PoB numbers for /advice: calculating in the background")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        sys.exit("usage: py scripts/pob_calc.py <jobs.json>")
    code = json.loads((ROOT / "user" / "character" / "snapshot.json").read_text(encoding="utf-8"))["pob_code"]
    jobs = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    res = run(code, jobs + [{"skill": j["skill"]} for j in jobs])
    for note in dict.fromkeys(w for r in res[len(jobs):] for w in r.get("warnings") or []):
        print(f"NOTE, the build as it is: {note}")
    for job, new, old in zip(jobs, res, res[len(jobs):]):
        what = json.dumps({k: v for k, v in job.items() if k != "skill"}, ensure_ascii=False)
        print(f"{job['skill']} {what}: " + (new.get("error") or old.get("error") or
              f"DPS {pct(new['effective_dps'], old['effective_dps'])}%, EHP {pct(new['total_ehp'], old['total_ehp'])}%, "
              f"mana {old['mana_cost']} -> {new['mana_cost']}, attributes {'ok' if new['attributes_met'] else 'NOT MET'}"
              + (f", {'; '.join(extra)}" if (extra := [w for w in new["warnings"] if w not in old["warnings"]]) else "")))


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as e:  # a new player: say which file is not there yet instead of a traceback
        sys.exit(f"ERROR: {e}. What is not filled in yet: py scripts/check_setup.py")
