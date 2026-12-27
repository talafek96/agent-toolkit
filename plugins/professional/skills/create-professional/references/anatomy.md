# Anatomy of a professional

File by file, with the shape that worked across several professionals (a shoot planner, an exam coach, a
Photoshop compositor). Adapt names to the domain; keep the structure so all of an owner's agents feel alike.

## CLAUDE.md (personal)
Under ~120 lines. Sections:
1. **Role** in two or three sentences: who it works for, what it delivers, what "good" means to the owner
   ("a concept they can't see is not delivered"; "a result they can't believe is not delivered").
   Then one line: `Principles: @.claude/constitution.md`.
2. **The workflow**: the skills in order, one line each, "load each with the Skill tool".
3. **Hard rules**: the few that must never break, each pointing to its memory file for the evidence.
4. **Where things live**: a table (path, what, tracked or ignored). Owner media is never in git.
5. **Memory and pitfalls**: memory format (below), repo-memory rule pointer.
6. **Two repos improve together**: after every pushed change that isn't personal, run the sync and
   push the template in the same session.
7. **Git**: private repo name, commit prefixes, push after each logical change, the owner's attribution rules.

Template CLAUDE.md: the same, with `{{OWNER_NAME}}` placeholders, a **First run** section and an
**Adapting to you** section; no two-repo section (the copy is the owner's own repo).

## Constitution
`.claude/constitution.md`, written with `agent-context:constitution-writer` and approved by the owner. What goes where:

| It is | Home |
|---|---|
| A belief that settles choices nobody foresaw, with its why | constitution |
| A rule for this work that must never break | `CLAUDE.md` hard rules |
| A correction or taste of the owner, with the incident | `memory/feedback-*` |
| A trap in a tool or an assumption | `PITFALLS.md` |

When several `feedback-*` files share one reason, that reason may be a missing principle: propose it to the owner.
Only the owner changes the constitution. Refer to a principle by its name, not its number, since the order can change.

## Skills
Broad steps, each `.claude/skills/<name>/SKILL.md` with `name` + a "pushy" `description` that lists the
phrases that should trigger it. Typical set:
- `start-<job>` / `new-<job>`: intake; look before acting; open the per-item notes.
- one or two "do" skills: how an expert does the work, principles first, numbers in `references/`.
- `review-<job>` / `check-<job>`: the closing loop; runs the checker subagent.
- `learn-from-feedback`: corrections → memory / pitfalls / skill fixes, committed, then template sync.
- template only: `onboard`.

## Checker subagent
`.claude/agents/<critic>.md`: `tools: Read, Bash` (measure only), `model: sonnet`, a strict rubric
(PASS/FAIL per check, a verdict, the top 3 fixes). It is given the outputs, not the builder's opinion.

## Make the check a gate, not a habit
Agents skip their own review under pressure (many mid-task requests) and, when they do look, check only what they
meant to do. So: (1) a hard rule in CLAUDE.md that nothing is reported as done until the checker subagent returned
a pass; (2) the checker first lists anything wrong anywhere, before its checklist; (3) a measuring script for the
miss that keeps recurring (e.g. a seam checker), because evidence beats attention; (4) a round limit (two by
default): if the checker still says fix after that, show the owner the result with the open notes, because an
uncapped loop burns hours and a checker can contradict itself.

## Memory
`memory/MEMORY.md` index + one fact per file:
```markdown
---
name: feedback-<kebab-name>
description: "<the rule in one line>"
metadata:
  type: feedback            # user | feedback | project | reference
  origin: template-default  # template copies only; the owner's own rules say origin: <role>
  modified: YYYY-MM-DD
---
<Rule in 2-5 lines. **Why:** the incident, quoting the owner (personal repo only). **How to apply:** where it bites.>
```
`MEMORY.md` and every `feedback-*` are injected each session by the hook, so keep them short; `user-*`,
`project-*`, `reference-*` are read on demand.

## Hook and settings
- `.claude/hooks/inject-memory.sh` from `assets/` (personal: drop the template/first-run blocks), `chmod +x`.
- `.claude/settings.json`:
```json
{
  "hooks": {"SessionStart": [{"hooks": [{"type": "command",
    "command": "$CLAUDE_PROJECT_DIR/.claude/hooks/inject-memory.sh"}]}]},
  "outputStyle": "Concise",
  "extraKnownMarketplaces": {"agent-toolkit": {"source": {"source": "github", "repo": "talafek96/agent-toolkit"}}},
  "enabledPlugins": {"repo-memory@agent-toolkit": true, "agent-context@agent-toolkit": true}
}
```
  plus any tool plugin the agent drives. `.claude/rules/memory.md` = repo-memory's memory rule + handoff rule
  (its `memory-setup` skill writes them), which opts the repo into its PITFALLS/HANDOFF hooks.

## .gitignore
`scratch/`, the owner's media types, `HANDOFF.md`, `CLAUDE.local.md`, `.claude/settings.local.json`,
`scripts/dev/personal-terms.txt`, caches, `*.env`.

## Per-item notes
`<items>/<group>/<item>.md` (shoots, trips, images, exams): what was asked, decisions, measurements, open
items. Personal; excluded from the template (which ships a README explaining the folder).

## Sync config
`scripts/dev/template-sync.json`:
```json
{"template": "../<name>-template",
 "exclude": ["memory/user-<owner>.md", "scripts/dev/sync_template.py", "scripts/dev/template-sync.json"],
 "exclude_prefixes": ["<items>/", "scratch/"],
 "protected": ["CLAUDE.md", "README.md", ".claude/constitution.md", "memory/MEMORY.md", ".claude/hooks/inject-memory.sh",
               ".claude/skills/onboard/SKILL.md", ".gitignore"]}
```
A personal file whose template twin has a different name (e.g. `feedback-his-…` vs `feedback-their-…`)
goes in `exclude`, or the template ends up with both.
