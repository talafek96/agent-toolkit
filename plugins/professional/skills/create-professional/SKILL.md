---
name: create-professional
description: "Turn a good working session (or a fresh idea) into a 'professional': a personal agent that lives in its own git repo (role, one skill per step, memory of the owner's taste, pitfalls, an independent checker), plus a shareable template repo of the same agent without the owner's data, so others can build their own. Distils the session's corrections into rules, creates both private GitHub repos, wires memory injection and template sync, and makes this session the agent's builder. Use whenever the user says 'make an agent/expert/helper/assistant/professional out of this', 'distill this session into a repo', 'I want a personal agent for X', 'make a template so others can use it', or describes doing the same kind of work with you again and again."
---

# Create a professional

A professional is a repo that *is* an agent: open Claude Code in it and it already knows its job, the
owner's taste, and every mistake it made before. Two repos are made together:

- **the personal repo** (`~/projects/<name>`, private): the owner's agent, with their data and memory;
- **the template** (`~/projects/<name>-template`, private GitHub template repo): the same agent for anyone,
  with placeholders, neutral wording and an `onboard` skill, kept in step by a sync script.

The session that creates them stays on as the **builder** (`supervise-professional`): it watches the
agent work, and every fix lands in both repos.

The bar is not a product's (no constitution, no Spec Kit, no test suite). It is: the owner likes the
result, and the same mistake never happens twice.

## 1. Gather before writing
1. **The session itself is the main source.** List what was done, in order, and every correction the owner
   gave, in their words. Corrections become `memory/feedback-*` rules; repeated steps become skills; traps
   become `PITFALLS.md`. If the session was compacted, read its transcript
   (`~/.claude/projects/<project-slug>/<session-id>.jsonl`) for the exact words.
2. **The owner's sibling professionals**, if any (look in `~/projects/` for `*-helper`, `*-assistant`
   repos with a matching `-template`): reuse their layout, hook, settings and conventions so all their
   agents feel the same. Read their `CLAUDE.md`, one `learn-from-feedback`, the `onboard` skill, the hook.
3. **The owner's stated ideology**, if they point you at one (talks, docs): follow it over these defaults.
4. **Existing plugins** that already do the mechanics (a tool-driving skill, memory plugins): the
   professional *uses* them via `.claude/settings.json`; it doesn't copy them.

Ask only what you can't find: the name (suggest `<domain>-helper`), and anything personal you'd otherwise
guess.

## 2. Decide the shape (keep it general)
A professional is an expert with judgment, not a museum of the session's one-off tools.
- **Skills: few and broad**, one per step of the work (start / do / check / learn), each written as how an
  expert thinks about it, with the session's lessons as principles and numbers. Not one skill per task
  the session happened to do.
- **Scripts: only chores that recur in every job** (talking to the app, exporting a preview, calling an
  API with the key from the keychain). One-off code is written fresh in `scratch/` each time. A script
  earns its place when the agent would otherwise rewrite it in most sessions.
- **References:** techniques and numbers that worked, read on demand.
- **An independent checker** (a subagent with a strict rubric) wherever results can be judged: the agent
  shouldn't be the only one grading its own work. This is how the loop closes without the owner.
- **Per-item notes** (one file per job/image/trip/exam) so the next session doesn't start over.

## 3. Build the personal repo
Layout and file templates: `references/anatomy.md`. In short:
```
CLAUDE.md                 role, workflow (skills in order), hard rules, where things live, two-repo rule, git
.claude/skills/<step>/    start · do · check · learn-from-feedback
.claude/agents/<critic>   independent checker
.claude/hooks/inject-memory.sh   SessionStart: MEMORY.md + every feedback-* (assets/inject-memory.sh)
.claude/rules/memory.md   repo-memory rule (PITFALLS.md by scope, private HANDOFF.md)
.claude/settings.json     hook, plugins (repo-memory, agent-context, any tool plugin), outputStyle
memory/                   MEMORY.md, user-<owner>.md, feedback-*.md (from the corrections)
PITFALLS.md  references/  scripts/  scripts/dev/sync_template.py + template-sync.json
<items>/                  per-job notes; .gitignore keeps the owner's media, scratch and HANDOFF out
```
- Lint `CLAUDE.md` with agent-context's `claude-md-standards` linter.
- Smoke-test every script on real input before committing (one real run each).
- Commit, then `gh repo create <owner>/<name> --private --source . --push`.

## 4. Build the template
Copy the tracked files except personal ones (owner profile, per-item notes, personal-only memory), then:
- `CLAUDE.md` / `README.md`: `{{OWNER_NAME}}`-style placeholders; "the photographer / the learner / the
  owner" instead of the name; a **First run** section (run `onboard` while the profile is a placeholder); an
  **Adapting to you** section (the shipped rules are `origin: template-default`; the owner's word wins; rewrite,
  don't pile up). README: create your own private repo with
  `gh repo create my-<name> --template <owner>/<name>-template --private --clone`, prerequisites, "say hi".
- `memory/user-<role>.md` as a placeholder with `status: placeholder`; every `feedback-*` rewritten with
  neutral evidence (no names, no quotes that identify anyone) and `origin: template-default`.
- `.claude/skills/onboard/SKILL.md`: template check, resume, silent tools check, a short interview in
  rounds, write the profile, fill placeholders, list missing tools, commit.
- The hook from `assets/inject-memory.sh` (template-origin warning + first-run notice).
- Grep for the owner's name, handles, paths, emails and the people in their work; must be empty.
- Commit, `gh repo create <owner>/<name>-template --private --source . --push`, then
  `gh repo edit <owner>/<name>-template --template`. Never make it public unless the owner asks.

## 5. Wire the sync
In the personal repo: copy `scripts/sync_template.py` (next to this file) to `scripts/dev/`, write
`scripts/dev/template-sync.json` (template path, excluded personal paths and prefixes, protected files) and a
git-ignored `scripts/dev/personal-terms.txt` (name, handles, emails, people in the work; a TAB + allow-regex
for legitimate mentions such as public repo URLs). Write the personal HEAD into the template's
`.template-sync`, run `python3 scripts/dev/sync_template.py --dry-run` until it's clean, commit both.

## 6. Hand over and become the builder
Tell the owner, briefly: what the agent does, its skills, what it already learned, both repo URLs, and how
to start it (`cd ~/projects/<name> && claude`). Ask them to open it and tell you the session's name (or
`/rename` it), then load `supervise-professional`.

If a lesson came from this session in another repo (a memory file there), point that repo at the new
professional instead of duplicating rules.
