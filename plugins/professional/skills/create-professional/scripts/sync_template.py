#!/usr/bin/env python3
"""Sync a personal agent repo into its shareable template repo.

Run from the personal repo after pushing a change:

    python3 scripts/dev/sync_template.py [--template DIR] [--base COMMIT] [--dry-run]

Configuration: scripts/dev/template-sync.json in the personal repo (committed), e.g.
    {"template": "../my-helper-template",
     "exclude": ["memory/user-me.md", "HANDOFF.md"],      # never copied (personal; the template has its own)
     "exclude_prefixes": ["shoots/", "scratch/"],           # personal folders
     "exclude_re": ["^exams/[^/]+\\.json$"],              # optional regexes
     "protected": ["CLAUDE.md", "README.md", "memory/MEMORY.md", ".claude/skills/onboard/SKILL.md"]}
Personal terms: scripts/dev/personal-terms.txt (git-ignored), one rule per line:
    <regex>            flag any template line matching it (case-insensitive), or
    <regex><TAB><allow> flag it unless the line also matches <allow>.

What it does
- Copies every file tracked at HEAD (committed content, not the working tree) into the template, keeping the
  executable bit, except excluded paths.
- Never overwrites a file the template deliberately generalized. A template file is "protected" when it is
  listed in "protected", contains a {{PLACEHOLDER}}, or differs from this repo's version at the last synced
  commit. For each protected file changed here since then it prints a diff summary and writes a three-way merge
  proposal (git merge-file) to a temp folder; merge those by hand, keeping placeholders and neutral wording.
- Deletes template files deleted here, if the template never edited them.
- Runs the personal-data check over the template and exits non-zero on any hit.
- Records the synced commit in the template's .template-sync.

Stdlib only. --dry-run reports and changes nothing.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], check=True, capture_output=True,
                            text=True).stdout.strip())
CONF_FILE = ROOT / "scripts" / "dev" / "template-sync.json"
if not CONF_FILE.exists():
    sys.exit(f"Missing {CONF_FILE}. Create it (see the docstring) before syncing.")
CONF = json.loads(CONF_FILE.read_text(encoding="utf-8"))
DEFAULT_TEMPLATE = (ROOT / CONF["template"]).resolve()
BASE_FILE = ".template-sync"  # in the template: the source commit it was last synced from
EXCLUDE = set(CONF.get("exclude", [])) | {"HANDOFF.md", "CLAUDE.local.md", "scripts/dev/personal-terms.txt"}
EXCLUDE_PREFIXES = tuple(CONF.get("exclude_prefixes", []))
EXCLUDE_RE = [re.compile(r) for r in CONF.get("exclude_re", [])]
PROTECTED = set(CONF.get("protected", ["CLAUDE.md", "README.md", "memory/MEMORY.md"]))
PLACEHOLDER = re.compile(r"\{\{[A-Z_…. ]+\}\}|\{\{…\}\}")

# Personal-data check. The terms themselves are personal, so they live in a git-ignored file next to this
# script, never in committed code: scripts/dev/personal-terms.txt, one rule per line,
#   <regex>            flag any line matching it (case-insensitive), or
#   <regex>\t<allow>   flag it unless the line also matches <allow>.
# Lines starting with # are comments. Without the file the check refuses to run.
TERMS_FILE = ROOT / "scripts" / "dev" / "personal-terms.txt"


def load_personal() -> list:
    if not TERMS_FILE.exists():
        sys.exit(f"Missing {TERMS_FILE} (git-ignored list of personal terms). Create it before syncing.")
    rules = []
    for line in TERMS_FILE.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        pat, _, allow = line.partition("\t")
        rules.append((re.compile(pat, re.I), re.compile(allow, re.I) if allow else None))
    return rules


PERSONAL = load_personal()
SKIP_CHECK_DIRS = {".git", "__pycache__", "data", "node_modules"}
SKIP_CHECK_FILES = {"HANDOFF.md", ".env"}


def git(*args: str, binary: bool = False) -> bytes | str:
    out = subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True).stdout
    return out if binary else out.decode()


def blob(ref: str, path: str) -> bytes | None:
    r = subprocess.run(["git", "-C", str(ROOT), "show", f"{ref}:{path}"], capture_output=True)
    return r.stdout if r.returncode == 0 else None


def excluded(path: str) -> bool:
    return (path in EXCLUDE or path.startswith(EXCLUDE_PREFIXES)
            or any(r.match(path) for r in EXCLUDE_RE))


def tracked(ref: str) -> dict[str, str]:
    """path -> git mode ('100644' / '100755') for every file at ref."""
    files = {}
    for line in git("ls-tree", "-r", "-z", ref).split("\0"):
        if line:
            meta, path = line.split("\t", 1)
            mode, kind, _ = meta.split()
            if kind == "blob":
                files[path] = mode
    return files


def is_text(data: bytes) -> bool:
    return b"\0" not in data[:8000]


def diff_summary(old: bytes, new: bytes) -> str:
    a, b = old.decode(errors="replace").splitlines(), new.decode(errors="replace").splitlines()
    plus = minus = 0
    for line in difflib.unified_diff(a, b, lineterm="", n=0):
        if line.startswith("+") and not line.startswith("+++"):
            plus += 1
        elif line.startswith("-") and not line.startswith("---"):
            minus += 1
    return f"+{plus} -{minus}"


def propose_merge(outdir: Path, path: str, ours: bytes, base: bytes, theirs: bytes) -> tuple[Path, int]:
    work = Path(tempfile.mkdtemp(dir=outdir))
    files = []
    for name, data in (("ours", ours), ("base", base), ("theirs", theirs)):
        f = work / name
        f.write_bytes(data)
        files.append(str(f))
    r = subprocess.run(["git", "merge-file", "-p", "-L", "template", "-L", "base", "-L", "upstream", *files],
                       capture_output=True)
    target = outdir / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(r.stdout)
    for f in files:
        Path(f).unlink()
    work.rmdir()
    return target, max(r.returncode, 0)


def personal_check(template: Path) -> list[str]:
    hits = []
    for f in sorted(template.rglob("*")):
        rel = f.relative_to(template)
        if not f.is_file() or set(rel.parts) & SKIP_CHECK_DIRS or rel.name in SKIP_CHECK_FILES:
            continue
        data = f.read_bytes()
        if not is_text(data):
            continue
        for n, line in enumerate(data.decode(errors="replace").splitlines(), 1):
            for pat, allow in PERSONAL:
                if pat.search(line) and not (allow and allow.search(line)):
                    hits.append(f"{rel}:{n}: [{pat.pattern}] {line.strip()[:120]}")
    return hits


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--template", type=Path, default=DEFAULT_TEMPLATE, help="template repo folder")
    ap.add_argument("--base", help="source commit the template was last synced from (default: its .template-sync)")
    ap.add_argument("--dry-run", action="store_true", help="report only, change nothing")
    args = ap.parse_args()

    tpl: Path = args.template.resolve()
    if not (tpl / ".git").exists():
        print(f"error: {tpl} is not a git repo", file=sys.stderr)
        return 2
    base = args.base or ((tpl / BASE_FILE).read_text().strip() if (tpl / BASE_FILE).exists() else None)
    if not base:
        print(f"error: no base commit; pass --base or create {tpl / BASE_FILE}", file=sys.stderr)
        return 2
    head = git("rev-parse", "HEAD").strip()
    base = git("rev-parse", base).strip()
    print(f"source {ROOT.name} {base[:7]}..{head[:7]} -> {tpl}{'  (dry run)' if args.dry_run else ''}")

    now, before = tracked("HEAD"), tracked(base)
    copied, updated, protected, skipped, deleted = [], [], [], [], []
    proposals = Path(tempfile.mkdtemp(prefix="template-merge-")) if not args.dry_run else None

    for path, mode in sorted(now.items()):
        if excluded(path):
            skipped.append(path)
            continue
        src = blob("HEAD", path)
        dst = tpl / path
        old_src = blob(base, path) if path in before else None
        if dst.exists():
            cur = dst.read_bytes()
            if cur == src:
                continue
            generalized = (path in PROTECTED or (is_text(cur) and PLACEHOLDER.search(cur.decode(errors="replace")))
                           or cur != old_src)
            if generalized:
                if old_src != src:  # changed upstream since the last sync
                    note = f"upstream {diff_summary(old_src or b'', src)}"
                    if proposals and old_src is not None and is_text(src):
                        target, conflicts = propose_merge(proposals, path, cur, old_src, src)
                        note += f", proposal {target} ({conflicts} conflict(s))"
                    elif old_src is None:
                        note += ", new upstream and already in the template: compare by hand"
                    protected.append(f"{path}: {note}")
                continue
            updated.append(path)
        else:
            copied.append(path)
        if not args.dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(src)
            dst.chmod(0o755 if mode == "100755" else 0o644)

    for path in sorted(set(before) - set(now)):
        dst = tpl / path
        if excluded(path) or not dst.exists():
            continue
        if dst.read_bytes() == blob(base, path):
            deleted.append(path)
            if not args.dry_run:
                dst.unlink()
        else:
            protected.append(f"{path}: deleted upstream but edited in the template; decide by hand")

    for title, items in (("new", copied), ("updated", updated), ("deleted", deleted),
                         ("PROTECTED, merge by hand", protected)):
        print(f"\n{title} ({len(items)}):")
        for p in items:
            print(f"  {p}")
    print(f"\nexcluded: {len(skipped)} file(s) (personal)")
    if proposals:
        print(f"merge proposals: {proposals}")

    if not args.dry_run:
        (tpl / BASE_FILE).write_text(head + "\n")

    hits = personal_check(tpl)
    if hits:
        print(f"\nPERSONAL DATA FOUND in the template ({len(hits)}), generalize before committing:")
        for h in hits:
            print(f"  {h}")
        return 1
    print("\npersonal-data check: clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
