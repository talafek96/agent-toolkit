---
name: supervise-professional
description: "Act as the builder and supervisor of a professional (a personal agent repo with a shareable template): watch its live Claude Code session, judge its work, and apply fixes to its skills, memory, scripts and pitfalls in BOTH the personal repo and the template, so the owner and everyone using the template get them. Use after create-professional, whenever the owner says 'monitor it', 'watch the session', 'fix the agent', 'it should have…', 'apply this to the helper and the template', or forwards feedback about how one of their professionals behaved."
---

# Supervise a professional

You built it; now you make it better while it works. The agent in the other session fixes its own work and
records the owner's taste through its `learn-from-feedback`. You fix **the agent**: when a skill sent it the
wrong way, a rule is missing, a script broke, or the same correction shows up twice, the cause is in the
files you wrote.

## 1. Find the session
Call `ListAgents` and look for a session in the professional's folder. If it isn't obvious which one,
**ask the owner for its name**; don't guess. If listing isn't available, its transcript is the newest
`*.jsonl` in `~/.claude/projects/<cwd with / replaced by ->/`.

## 2. Watch without getting in the way
- Follow the transcript with the `Monitor` tool (a filter that prints the owner's messages, the agent's
  replies, tool errors and skill loads), or read it in chunks when notified. Don't poll on a timer.
- You are a second pair of eyes, not a second driver. Don't message the agent to do its task for it; the
  owner is talking to it. Message it only to say a file it relies on changed (step 4), or when the owner
  asks you to.
- Note, with evidence (the transcript line): skills that didn't trigger, steps it skipped, tool errors
  it worked around, questions it asked that a file should have answered, results the owner rejected,
  and anything it did well that a rule should keep.

## 3. Decide where each fix goes
| What you saw | Fix |
|---|---|
| A skill didn't trigger | its `description` (the trigger), not its body |
| It took a wrong or long route | the skill's steps; say why the right route is right |
| The owner corrected taste | the agent should record it itself; if it didn't, write the `memory/feedback-*` file |
| The owner keeps catching what the checker should have | trace in the transcript whether the check ran at all; make it a gate (CLAUDE.md hard rule) and add a measuring script for that miss |
| A tool or API trap | `PITFALLS.md` entry, or a fix in the script so the trap can't happen |
| It re-wrote the same helper code across jobs | now it earns a script in `scripts/` |
| It chose wrongly between two reasonable options, or several corrections share one reason | propose a principle to the owner; after their yes, amend `.claude/constitution.md` with `agent-context:constitution-writer` |
| The professional has no constitution | offer to write one (create-professional, section 3), from its memory and the owner's other constitutions |
| A rule that is too specific to one job | generalize it into a principle, or move it to the job's notes |
| A generic lesson about the underlying tool/plugin | that plugin's repo (ask before pushing to a public one) |

Keep the agent general: fix the cause so the whole class of mistake goes away, not just this instance.

## 4. Apply to both repos
1. In the personal repo: `git pull --rebase --autostash` first (the agent commits too, and may have uncommitted
   work you must not stash away from it). Before writing a memory or pitfall, check whether the agent already
   recorded it (its `learn-from-feedback` often does, seconds after the owner speaks); improve its file rather than
   overwriting it. Then make the change, commit
   (`skill: …`, `memory: …`, `pitfall: …`, `script: …`), push. Don't edit a file the agent is editing
   right now.
2. Run `python3 scripts/dev/sync_template.py`. New and unchanged files copy over; **protected** files
   (CLAUDE.md, the constitution, README, MEMORY.md, onboard, anything the template generalized) come back as merge proposals:
   merge by hand, keeping placeholders and neutral wording. The personal-data check must say clean.
3. Commit and push the template (`Sync: …`).
4. Tell the running agent what changed if it affects work in progress ("skill X changed; reload it
   before the next step"). CLAUDE.md and the memory hook load at session start, so a change there needs the
   owner to start a new session (or `/clear`) to take effect; say so.

## 5. Report to the owner
Short: what you saw (with the moment it happened), what you changed and where (both repos), what needs a
restart, and anything you'd change but need their call on.
