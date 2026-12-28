"""Vault docs consistency check. Prints one issue per line; nothing and exit 0 when clean.

Usage:
  py scripts/check_docs.py
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

from config import CLIENT_LOG

ROOT = Path(__file__).resolve().parent.parent
UNCOMMITTED_MAX = timedelta(hours=12)
PATCH_CHECK_MAX = timedelta(days=3)


def git_files(*patterns: str) -> list[str]:
    out = subprocess.run(
        ["git", "-c", "core.quotepath=off", "ls-files", "-co", "--exclude-standard", "--", *patterns],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout
    # templates/ holds copies of personal notes: their links count only in user/
    return [p for p in out.splitlines() if (ROOT / p).exists() and not p.startswith("templates/")]


def user_files(pattern: str) -> list[str]:
    """Personal files: `user/` is ignored by this repo, so git does not list them."""
    return [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "user").glob(pattern))]


def mentions(text: str, name: str) -> bool:
    return re.search(rf"(?<![\w.-]){re.escape(name)}(?![\w-])", text) is not None


def frontmatter(text: str, key: str) -> str | None:
    m = re.match(r"---\n(.*?)\n---", text, re.S)
    k = m and re.search(rf'^{key}:\s*"?([\d-]+)', m.group(1), re.M)
    return k.group(1) if k else None


def max_act_reached() -> tuple[int, datetime] | None:
    """Highest campaign act entered and when it was first entered (Client.txt)."""
    if not CLIENT_LOG.exists():
        return None
    from update_snapshot import SNAPSHOT, log_acts, own_log

    if not SNAPSHOT.exists():
        return None
    name = json.loads(SNAPSHOT.read_text(encoding="utf-8"))["character"]["name"]

    best: tuple[int, datetime] | None = None
    for t, act in log_acts(own_log(CLIENT_LOG.read_text(encoding="utf-8", errors="replace"), name)):
        if best is None or act > best[0]:
            best = (act, t)
    return best


def check() -> list[str]:
    issues: list[str] = []
    docs = git_files("*.md") + user_files("**/*.md")
    texts = {p: (ROOT / p).read_text(encoding="utf-8") for p in docs}
    tree = texts.get("docs/structure.md", "")
    stem_counts = Counter(Path(p).stem for p in docs)
    rel_stems = {p[:-3] for p in docs}

    # 1. wikilinks resolve (and aren't ambiguous across folders); shared notes do not depend on personal ones
    personal = {Path(p).stem for p in docs if p.startswith("user/")} - {Path(p).stem for p in docs if not p.startswith("user/")}
    for p, t in texts.items():
        for target in re.findall(r"\[\[([^\]|#]+)", t):
            tgt = target.strip().rstrip("\\").removesuffix(".md")
            if not p.startswith("user/") and (tgt.startswith("user/") or tgt in personal):
                issues.append(f"{p}: links to the personal note [[{target}]]: shared notes must work without user/")
            if "/" in tgt:
                if tgt not in rel_stems:
                    issues.append(f"{p}: broken link [[{target}]]")
            else:
                if tgt not in stem_counts:
                    issues.append(f"{p}: broken link [[{target}]]")
                elif stem_counts[tgt] > 1:
                    issues.append(f"{p}: ambiguous link [[{target}]] (use full path)")

    # 2. every shared file is listed in the docs/structure.md tree; every personal note is linked from my-build.md
    for p in git_files("*.md", "scripts/*.py", "scripts/*.js"):
        name = Path(p).name
        if not mentions(tree, name):
            issues.append(f"docs/structure.md: tree does not list {p}")
    if my_build := texts.get("user/my-build.md"):
        links = set(re.findall(r"\[\[([^\]|#]+)", my_build))
        for p in user_files("**/*.md"):
            if p != "user/my-build.md" and not {p[:-3], Path(p).stem} & links:
                issues.append(f"user/my-build.md: no link to [[{p[:-3] if stem_counts[Path(p).stem] > 1 else Path(p).stem}]]")

    # 3. frontmatter `updated` on notes
    for p, t in texts.items():
        if p not in ("README.md", "AGENTS.md") and not p.startswith(".agents/") and not frontmatter(t, "updated"):
            issues.append(f"{p}: no frontmatter `updated`")

    # 4. uncommitted changes left for too long
    for repo in (ROOT, ROOT / "user"):
        if not (repo / ".git").exists():
            continue
        status = subprocess.run(
            ["git", "-c", "core.quotepath=off", "status", "--porcelain", "-uall"], cwd=repo, capture_output=True, text=True, encoding="utf-8"
        ).stdout
        paths = [repo / line[3:].strip('"') for line in status.splitlines()]
        mtimes = [datetime.fromtimestamp(f.stat().st_mtime) for f in paths if f.exists()]
        if mtimes and datetime.now() - min(mtimes) > UNCOMMITTED_MAX:
            issues.append(f"git{' (user/)' if repo != ROOT else ''}: {len(paths)} uncommitted file(s), oldest change {min(mtimes):%Y-%m-%d %H:%M}: commit them")

    # 5. hotfix check is recent
    checked = frontmatter(texts.get("patches/1.0.md", ""), "checked")
    if checked and date.today() - date.fromisoformat(checked) > PATCH_CHECK_MAX:
        issues.append(f"patches/1.0.md: hotfixes last checked {checked}: check recent 1.0.x hotfixes")

    # 6. Atlas page: sources committed after the page text
    src = "artifacts/atlas/index.src.html"
    if (ROOT / src).exists():
        from build_atlas_page import SOURCES

        def committed(p: str) -> float:
            # an uncommitted edit counts as newest, so the check fires before the commit, not in the next session
            if subprocess.run(["git", "status", "--porcelain", "--", p], cwd=ROOT, capture_output=True, text=True).stdout.strip():
                return float("inf")
            out = subprocess.run(["git", "log", "-1", "--format=%ct", "--", p], cwd=ROOT, capture_output=True, text=True).stdout
            return int(out.strip() or 0)

        newer = [p for p in SOURCES if committed(p) > committed(src)]
        if newer:
            issues.append(f"{src}: older than {', '.join(newer)}: carry their changes to the page, rebuild, update the artifact")

    # 7. campaign checklist: unticked items in acts already passed
    reached = max_act_reached()
    checklist = texts.get("user/character/campaign-checklist.md", "")
    if reached:
        for head, body in re.findall(r"^## (Acts? [^\n]*)\n(.*?)(?=^## |\Z)", checklist, re.M | re.S):
            acts = [int(n) for n in re.findall(r"\d+", head)]
            open_items = len(re.findall(r"^- \[ \]", body, re.M))
            if acts and max(acts) < reached[0] and open_items:
                issues.append(
                    f"user/character/campaign-checklist.md: {open_items} unticked item(s) in '{head}' (now Act {reached[0]}): "
                    "reward missed or box not ticked; ask the user"
                )

    # 8. manual note navigation & ToC style (reference: mechanics/temple-of-atziri.md)
    for p, t in texts.items():
        if p in ("README.md", "AGENTS.md") or p.startswith(".agents/"):
            continue
        fm = re.match(r"---\n(.*?)\n---", t, re.S)
        if fm and "auto-generated" in fm.group(1):
            continue
        if re.search(r"^##\s+Зміст\b", t, re.M):
            issues.append(f"{p}: use `> [!summary] Зміст` callout instead of `## Зміст` (see mechanics/temple-of-atziri.md)")
        for nav in re.findall(r"^Навігація:.*$", t, re.M):
            links = re.findall(r"\[\[([^\]]+)\]\]", nav)
            visible = re.sub(r"\[\[(?:[^|\]]+\|)?([^\]]+)\]\]", r"\1", nav)
            if len(links) > 4 or len(visible) > 85:
                issues.append(
                    f"{p}: `Навігація:` line too long ({len(links)} links, {len(visible)} visible chars) — "
                    "keep <=4 links and <=85 chars (see mechanics/temple-of-atziri.md)"
                )
    return issues


def main() -> None:
    issues = check()
    for i in issues:
        print(i)
    sys.exit(1 if issues else 0)


if __name__ == "__main__":
    main()
