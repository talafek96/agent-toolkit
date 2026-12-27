---
name: create-professional
description: "Create a 'professional', in either of two modes: distil a good working session into one, or plan one from scratch together with the user (the builder interviews them about the job, their taste and their tools). A professional is a personal agent that lives in its own git repo (role, one skill per step, memory of the owner's taste, pitfalls, an independent checker), plus a shareable template repo of the same agent without the owner's data, so others can build their own. Creates both private GitHub repos, wires memory injection and template sync, and makes this session the agent's builder. Use whenever the user says 'make an agent/expert/helper/assistant/professional out of this', 'distill this session into a repo', 'I want a personal agent for X', 'let's plan/design an assistant that does Y', 'make a template so others can use it', or describes doing the same kind of work with you again and again."
---

# Create a professional

A professional is a repo that *is* an agent: open Claude Code in it and it already knows its job, the
owner's taste, and every mistake it made before. Two repos are made together:

- **the personal repo** (`~/projects/<name>`, private): the owner's agent, with their data and memory;
- **the template** (`~/projects/<name>-template`, private GitHub template repo): the same agent for anyone,
  with placeholders, neutral wording and an `onboard` skill, kept in step by a sync script.

The session that creates them stays on as the **builder** (`supervise-professional`): it watches the
agent work, and every fix lands in both repos.

The bar: the owner likes the result, and the same mistake never happens twice. That takes a **constitution**
(section 3), the few beliefs that settle a choice no rule foresaw. It doesn't take a product's machinery: no
Spec Kit and no test suite, unless the professional leads a software project (then see "When it leads a product").

## 0. Pick the mode
- **Distil:** the user just did the work with you and liked the result ("make an agent out of this"). The
  session is the main source; ask only what it doesn't answer.
- **Plan ahead:** the user knows they want a professional but hasn't done the work with you yet ("I want a
  personal agent for my taxes / my shoots / my exam prep"). You're designing with them: interview first
  (section 1b), build a lean first version, then learn the rest by watching it do real work
  (`supervise-professional`).
If it's unclear, ask which one in a sentence.

## 1. Gather before writing
1. **Distil mode: the session itself is the main source.** List what was done, in order, and every correction the owner
   gave, in their words. Corrections become `memory/feedback-*` rules; repeated steps become skills; traps
   become `PITFALLS.md`. If the session was compacted, read its transcript
   (`~/.claude/projects/<project-slug>/<session-id>.jsonl`) for the exact words.
2. **The owner's sibling professionals**, if any (look in `~/projects/` for `*-helper`, `*-assistant`
   repos with a matching `-template`): reuse their layout, hook, settings and conventions so all their
   agents feel the same. Read their `CLAUDE.md`, one `learn-from-feedback`, the `onboard` skill, the hook.
   **Read every constitution the owner already has**, in professionals and in products
   (`ls ~/projects/*/.claude/constitution.md ~/projects/*/.specify/memory/constitution.md`): beliefs that come back
   across them are the owner's own, and leaving one out is a mistake they will notice.
3. **The owner's stated ideology**, if they point you at one (talks, docs): follow it over these defaults.
4. **Existing plugins** that already do the mechanics (a tool-driving skill, memory plugins): the
   professional *uses* them via `.claude/settings.json`; it doesn't copy them.

Ask only what you can't find: the name (suggest `<domain>-helper`), and anything personal you'd otherwise
guess.

## 1b. Plan-ahead mode: the interview
Ask in short rounds (2-4 questions each, with defaults or examples in brackets so answering is quick), and let
each round build on the last. Stop when you could write the role, the steps and the first rules; the rest is
learned from use. Cover:
- **The job:** what it should do for them, how often, and what a finished result looks like (a file, a
  board, an edit, a message draft). Ask for a real recent example and what they'd have changed in it.
- **Good vs bad:** what "great" looks like to them, what they hate, past attempts (other tools, people) and
  why they fell short. These become the first `feedback-*` rules, marked as stated preferences.
- **Inputs and tools:** where the material comes from (folders, apps, accounts, chats), which apps it must
  drive, what's already installed, which keys exist (by name only).
- **Beliefs:** when two good options conflict, which wins (fast or careful, its judgment or theirs)? What must
  never happen? Why? Their reasons go into the constitution in their words.
- **Boundaries:** what it may do alone vs ask first (sending, buying, deleting, publishing), privacy (whose
  data is in it), language.
- **Checking:** how they judge a result, so you can give the agent a checker with the same criteria.
- **Sharing:** should the template exist now, or later once the agent has learned something worth sharing?
Summarise the design back in a few lines (role, skills, rules, checker, tools) and get a yes before building.
Then build lean: broad skills, few rules, no scripts until a chore recurs. The first real job, watched by
you, will teach more than the interview.

## 2. Decide the shape (keep it general)
In both modes, a professional is an expert with judgment, not a museum of the session's one-off tools.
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
.claude/constitution.md   the beliefs behind it all, each with its why; imported by CLAUDE.md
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
- **Write the constitution with the `agent-context:constitution-writer` skill** (same marketplace). Load it; don't write
  one from memory. If it isn't installed, ask the owner to run `/plugin install agent-context@agent-toolkit`.
  - Give it as sources: the interview or session, the corrections, and the owner's other constitutions. Its rule holds
    here too: every principle and its reason come from the owner or the evidence, never from you.
  - Go through the owner's existing principles one by one: carry over, adapt, or leave out with a reason. Show that
    list with the draft, so nothing disappears silently.
  - Usually 4-8 short principles, ordered so the earlier one wins. Typical for a professional: the one thing that must
    never happen (non-negotiable), who decides what, ask before it hurts, show evidence before calling it done, fix
    the file rather than the prompt, simplicity.
  - The owner approves it before it is wired in: `Principles: @.claude/constitution.md` near the top of `CLAUDE.md`.
    Without that import the agent never sees it.
  - Run its `check_constitution.py`. Then move out of `CLAUDE.md` and memory whatever now has its home there.
- Lint `CLAUDE.md` with agent-context's `claude-md-standards` linter.
- Smoke-test every script on real input before committing (one real run each).
- Commit, then `gh repo create <owner>/<name> --private --source . --push`.

### When it leads a product
If the professional plans or manages a software project in its own repo, that product gets **its own constitution**, made
the same way, at `.specify/memory/constitution.md` when Spec Kit is used. Engineering beliefs belong there (fail fast,
never lose someone's work, simplicity, stability before features, tests as the contract): offer the ones the owner's
other products have, and take the owner's yes. When the professional's `CLAUDE.md` already imports the product's, don't
repeat a principle in both files.

## 4. Build the template
Copy the tracked files except personal ones (owner profile, per-item notes, personal-only memory), then:
- `CLAUDE.md` / `README.md`: `{{OWNER_NAME}}`-style placeholders; "the photographer / the learner / the
  owner" instead of the name; a **First run** section (run `onboard` while the profile is a placeholder); an
  **Adapting to you** section (the shipped rules are `origin: template-default`; the owner's word wins; rewrite,
  don't pile up). README: create your own private repo with
  `gh repo create my-<name> --template <owner>/<name>-template --private --clone`, prerequisites, "say hi".
- `.claude/constitution.md`: the same beliefs in neutral words, reasons included, minus anything only this owner would
  want. Say in `CLAUDE.md` → Adapting to you that these are starting defaults the new owner confirms.
- `memory/user-<role>.md` as a placeholder with `status: placeholder`; every `feedback-*` rewritten with
  neutral evidence (no names, no quotes that identify anyone) and `origin: template-default`.
- `.claude/skills/onboard/SKILL.md`: template check, resume, silent tools check, a short interview in
  rounds, write the profile, fill placeholders, go through the constitution's principles (keep, reword, drop), list missing tools, commit.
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
