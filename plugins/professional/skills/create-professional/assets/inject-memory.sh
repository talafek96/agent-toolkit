#!/usr/bin/env bash
# Template copy: replace __AGENT__ (repo name, no "-template") and __OWNER_FILE__ (e.g. user-photographer.md).
# In the PERSONAL repo, delete the template-origin and first-run blocks.
# Inject __AGENT__'s memory at SessionStart (startup/resume/clear/compact).
# Only MEMORY.md + feedback-* are injected; user-/project-/reference-* files are read on demand via the index.
# PITFALLS.md headings and HANDOFF.md come from the repo-memory plugin (see .claude/rules/memory.md).
# Also warns when this checkout is still the shared template, and when onboarding hasn't run yet.
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
MEM="$REPO/memory"

ORIGIN="$(git -C "$REPO" remote get-url origin 2>/dev/null || true)"
case "$ORIGIN" in
  *__AGENT__-template*)
    echo "<__AGENT__-warning>"
    echo "WARNING: this checkout's git origin is the SHARED TEMPLATE ($ORIGIN), not the owner's own repo."
    echo "Tell them first: create their own private repo from it (README -> 1), or point origin at one:"
    echo "  git remote set-url origin <url-of-your-new-repo>"
    echo "Do not commit personal work or memory to this template checkout."
    echo "</__AGENT__-warning>"
    echo
    ;;
esac

[ -d "$MEM" ] || exit 0

if [ ! -f "$MEM/__OWNER_FILE__" ] || grep -q '^  status: placeholder' "$MEM/__OWNER_FILE__"; then
  echo "<__AGENT__-first-run>"
  echo "memory/__OWNER_FILE__ is still the placeholder: run the \`onboard\` skill before anything else."
  echo "</__AGENT__-first-run>"
  echo
fi

echo "<__AGENT__-memory>"
echo "Durable memory for this repo. feedback-* rules marked origin: template-default are starting defaults from"
echo "another person; the owner's word overrides them (CLAUDE.md -> Adapting to you)."
echo
[ -f "$MEM/MEMORY.md" ] && cat "$MEM/MEMORY.md"
echo
echo "## Standing behavioural rules (full text)"
for f in "$MEM"/feedback-*.md; do
  [ -f "$f" ] || continue
  echo
  echo "### $(basename "$f" .md)"
  awk 'BEGIN{fm=0} /^---$/{fm++; next} fm>=2 || fm==0' "$f"
done
echo "</__AGENT__-memory>"
