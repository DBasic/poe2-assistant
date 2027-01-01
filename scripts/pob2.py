"""The only place that starts pob2 (pob4agents: PoB without a window, trade, crafting).

pob2 keeps the build in a background process, 1-2 GB while it lives: it ends after IDLE seconds without a command or by `stop`.
It starts from here with the load limit of this script. Everything stays in soft/pob4agents/runtime, nothing goes to the user profile.

Usage:
  py scripts/pob2.py <pob2 arguments>   # e.g. load @build.txt | summary --json | craft odds ... --json | stop
"""

from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent / "soft" / "pob4agents"
EXE = HOME / "bin" / "pob2.exe"
RUNTIME = HOME / "runtime"
TREE = RUNTIME / "engine" / "PoE2" / "TreeData" / "1_0" / "tree.lua"
CORES = 2  # the user plays on this PC: heavy scripts never get more logical cores than this
IDLE = 300
ENV = {"POB2_RUNTIME_DIR": str(RUNTIME), "POB2_LANG": "en", "POB2_DAEMON_IDLE_SEC": str(IDLE)}


class Pob2Error(RuntimeError):
    """pob2 refused the command; `code` is its own error code, empty when there was no answer at all."""

    def __init__(self, code: str, text: str, data: dict | None = None):
        super().__init__(text)
        self.code, self.data = code, data or {}


def limit_load() -> None:
    """Idle priority and the last CORES logical cores, for this process and everything it starts. Priority alone is not enough."""
    k32 = ctypes.WinDLL("kernel32")
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    me = ctypes.c_void_p(k32.GetCurrentProcess())
    mask = ((1 << CORES) - 1) << max(0, os.cpu_count() - CORES)
    if not (k32.SetPriorityClass(me, subprocess.IDLE_PRIORITY_CLASS) and k32.SetProcessAffinityMask(me, ctypes.c_size_t(mask))):
        sys.exit("ERROR: cannot limit the CPU load")


def call(*args: str, env: dict[str, str] | None = None) -> dict:
    """The JSON answer of one command."""
    if not EXE.exists():
        raise FileNotFoundError(f"{EXE} is missing: run setup.ps1")
    r = subprocess.run([str(EXE), *args, "--json"], env={**os.environ, **ENV, **(env or {})}, stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, encoding="utf-8", creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        data = json.loads(r.stdout)
    except ValueError:
        raise Pob2Error("", (r.stderr or r.stdout).strip()[-300:] or f"pob2 exit code {r.returncode}") from None
    if not data.get("ok"):
        raise Pob2Error(data.get("code") or "", str(data.get("error"))[:300], data)
    return data


if __name__ == "__main__":
    limit_load()
    if not EXE.exists():
        sys.exit(f"ERROR: {EXE} is missing: run setup.ps1")
    sys.exit(subprocess.run([str(EXE), *sys.argv[1:]], env={**os.environ, **ENV}).returncode)
