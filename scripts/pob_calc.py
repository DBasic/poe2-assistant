"""PoB2 what-if runner: many variants of the snapshot build in parallel, cached.

Each worker is a separate poe2brain process with its own PoB engine and the build in memory: no shared slot, no shared
daemon (it serializes parallel calls). The cache key is the build code, the job, the poe2brain commit and the date, so a
result can never be reused for a changed character; entries of other builds are dropped on every write.

PoB's default target is a pinnacle boss with 8063 armour, which cuts small hits much harder than big ones. A build that
breaks armour sets `"pob_config": {"enemyArmour": 0}` in its build.json, otherwise every gain of a small hit is inflated.

A job: {"skill": name, "gem_edits"?: [{"skill": name, "gem", "op", "level"?, "support"?}], "nodes"?: [id], "slot"?: str, "add"?: [mod line]}
"skill" is the skill whose damage is measured; a job with nothing else is the baseline.

Usage:
  py scripts/pob_calc.py <jobs.json>   # extra variants for the current snapshot: one line per job, change against its baseline
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import msvcrt
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date
from pathlib import Path

import build_info

ROOT = Path(__file__).resolve().parent.parent
BRAIN = ROOT / "soft" / "poe2brain"
CACHE = ROOT / "raw" / "pob-cache.json"  # raw/ is not in git
CORES = 2  # the user plays on this PC: heavy scripts never get more logical cores than this
WORKERS = CORES
KEEP = ("effective_dps", "total_ehp", "life", "mana_cost", "attributes_met", "spirit_unreserved")
LOCK_WAIT = 300
CONFIG = build_info.load().get("pob_config") or {}


def limit_load() -> None:
    """Idle priority and the last CORES logical cores, for this process and everything it starts. Priority alone is not enough."""
    k32 = ctypes.WinDLL("kernel32")
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    me = ctypes.c_void_p(k32.GetCurrentProcess())
    mask = ((1 << CORES) - 1) << max(0, os.cpu_count() - CORES)
    if not (k32.SetPriorityClass(me, subprocess.IDLE_PRIORITY_CLASS) and k32.SetProcessAffinityMask(me, ctypes.c_size_t(mask))):
        sys.exit("ERROR: cannot limit the CPU load")


def key(code: str, job: dict) -> str:
    return hashlib.sha1((code + json.dumps(job, sort_keys=True)).encode()).hexdigest()


def engine() -> str:
    head = subprocess.run(["git", "-C", str(BRAIN), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    return f"{head} {date.today()} {json.dumps(CONFIG)}"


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


def spawn(code: str, jobs: list[dict]) -> list[dict]:
    env = {**os.environ, "POE2BRAIN_POB_AUTO_DAEMON": "0", "PYTHONIOENCODING": "utf-8"}
    env.pop("POE2BRAIN_POB_SOCKET", None)
    r = subprocess.run([str(BRAIN / ".venv" / "Scripts" / "python.exe"), str(Path(__file__).resolve()), "--worker"], cwd=BRAIN, env=env,
                       input=json.dumps({"code": code, "jobs": jobs}), capture_output=True, text=True, encoding="utf-8",
                       creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW)
    out = [json.loads(line[4:]) for line in r.stdout.splitlines() if line.startswith("RES ")]
    why = (r.stderr.strip().splitlines() or ["no output"])[-1][:200]
    return out + [{"error": f"worker stopped: {why}"}] * (len(jobs) - len(out))


def run(code: str, jobs: list[dict]) -> list[dict]:
    """Results in job order: KEEP stats, or {"error": text}. A crashed worker is never cached; a refused variant is (same input, same refusal)."""
    build = hashlib.sha1(code.encode()).hexdigest()
    CACHE.parent.mkdir(exist_ok=True)
    limit_load()
    with lock():
        eng = engine()
        cache = read_cache(eng, build)
        todo = list({k: j for j in jobs if (k := key(code, j)) not in cache}.items())
        fresh = {}
        if todo:
            n = min(WORKERS, len(todo))
            parts = [todo[i::n] for i in range(n)]
            with ThreadPoolExecutor(n) as pool:
                for part, res in zip(parts, pool.map(lambda p: spawn(code, [j for _, j in p]), parts)):
                    fresh.update({k: r for (k, _), r in zip(part, res)})
            cache.update({k: r for k, r in fresh.items() if not r.get("error", "").startswith("worker stopped")})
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


def worker() -> None:
    sys.path.insert(0, str(BRAIN / "src"))
    from poe2brain.cli.pob_executors import get_build_service

    sys.stdin.reconfigure(encoding="utf-8")
    task = json.loads(sys.stdin.read())
    svc = get_build_service()
    stats = svc.load_build(task["code"], slot="advice").model_dump(mode="json")
    groups = {name: int(i) for i, name in stats["skill_groups"].items()}
    slots: set[int] = set()  # skill groups that already have their own slot
    for job in task["jobs"]:
        try:
            if missing := {job["skill"], *(e["skill"] for e in job.get("gem_edits") or [])} - groups.keys():
                raise ValueError(f"{', '.join(sorted(missing))}: not an enabled skill in the PoB build")
            group = groups[job["skill"]]
            edits = [{**{k: v for k, v in e.items() if k != "skill"}, "skill_group": groups[e["skill"]]} for e in job.get("gem_edits") or []]
            change = dict(alloc_node_ids=job.get("nodes"), edit_slot=job.get("slot"), add_mod_lines=job.get("add"), set_config=CONFIG, level=stats["level"])
            if edits:
                rep = svc.what_if(slot="advice", main_skill_group=group, gem_edits=edits, **change)
            else:  # what_if has a ten times faster mode with the same numbers, but only when it need not switch the skill: one slot per skill
                if group not in slots:
                    svc.load_build(task["code"], slot=f"advice{group}")
                    svc.what_if(slot=f"advice{group}", main_skill_group=group, apply=True)
                    slots.add(group)
                rep = svc.what_if(slot=f"advice{group}", **change)
            rep = rep.model_dump(mode="json")
            after = rep["after_stats"]
            # "level is already 99": the level is always passed, so at the cap this says nothing
            res = {k: after.get(k) for k in KEEP} | {"warnings": [w for w in rep["warnings"] if not w.startswith("NO-OP: Character level")]}
            # by name: editing an item that grants a skill renumbers the groups
            if {int(i): n for i, n in after["skill_groups"].items()}.get(after["calculated_skill_group"]) != job["skill"]:
                res = {"error": "PoB measured another skill"}
        except Exception as e:  # one bad variant must not lose the others
            res = {"error": f"{type(e).__name__}: {e}"[:300].replace("\n", " ")}
        print("RES " + json.dumps(res), flush=True)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["--worker"]:
        worker()
        return
    if len(sys.argv) != 2:
        sys.exit("usage: py scripts/pob_calc.py <jobs.json>")
    code = json.loads((ROOT / "user" / "character" / "snapshot.json").read_text(encoding="utf-8"))["pob_code"]
    jobs = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    res = run(code, jobs + [{"skill": j["skill"]} for j in jobs])
    for job, new, old in zip(jobs, res, res[len(jobs):]):
        what = json.dumps({k: v for k, v in job.items() if k != "skill"}, ensure_ascii=False)
        print(f"{job['skill']} {what}: " + (new.get("error") or old.get("error") or
              f"DPS {pct(new['effective_dps'], old['effective_dps'])}%, EHP {pct(new['total_ehp'], old['total_ehp'])}%, "
              f"mana {old['mana_cost']} -> {new['mana_cost']}, attributes {'ok' if new['attributes_met'] else 'NOT MET'}"
              + (f", {'; '.join(new['warnings'])}" if new["warnings"] else "")))


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as e:  # a new player: say which file is not there yet instead of a traceback
        sys.exit(f"ERROR: {e}. What is not filled in yet: py scripts/check_setup.py")
