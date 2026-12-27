# agent-toolkit

Plugins for making a repo work well with coding agents. Installable as a
[Claude Code plugin marketplace](https://docs.claude.com/en/docs/claude-code/plugin-marketplaces).

| Plugin | Skills inside | What it does |
|---|---|---|
| `agent-context` | `claude-md-standards`, `constitution-writer` | Quality for the files the agent reads every session. **claude-md-standards** writes, lints and reviews `CLAUDE.md` / `AGENTS.md`, keeping only what the agent wouldn't do untold (ships a linter). **constitution-writer** writes or reviews a project constitution: a few general principles, each with its why. In an existing repo it asks the people who built it instead of guessing the reasons, routes every specific rule to the right file, and wires the result into `CLAUDE.md`. |
| `repo-memory` | `memory-setup` (once per repo) and `prune-pitfalls` (now and then), both started by hand | Shared lessons, kept where they're found: a `PITFALLS.md` in any folder, next to the code it's about. Hooks show the agent only the **headings** in scope (the root file at session start; a folder's file, and its parents', when the agent reads or edits there), once per session; it opens an entry when a heading is relevant. A rule teaches where an entry goes (the nearest folder containing every place the mistake can be made) and how to write a heading that's found. Includes a checker, and `prune-pitfalls`: deletes entries a check now guards or whose code is gone, merges duplicates, moves misplaced entries, with evidence for each, and commits only after you approve. Setup also offers a private, git-ignored `HANDOFF.md`: a progress snapshot (now, next, open decisions, careful) rewritten each session, loaded at session start, with a 40-line budget the hook enforces the way auto memory caps `MEMORY.md`. Personal preferences go in git-ignored `CLAUDE.local.md`. |
| `orchestrate` | `orchestrate` | Lead a feature as the senior engineer: understand the design, brief cheaper subagents with how / what / why, review every deliverable against the design, and report at checkpoints. Raises to you only what truly needs you. Start it with `/orchestrate <feature or spec>`. |
| `statusline` | `setup` (started by hand) | A four-row status line: session and tasks; project, branch and git status; model, thinking and context used; cost estimate, time, edits and rate limits, then the transcript path. Plugins can't set a status line themselves, so `/statusline:setup` copies the script next to your settings and points `statusLine` at the copy. It asks before replacing a status line you already have. Run it again after an update to get the new version. Personal: install it at **user** scope. |
| `vidscribe` | `vidscribe` | Lets Claude "watch" a screen recording: speech in any language, or a mix such as Hebrew with English terms, becomes one fluent word-timed transcript from local whisper.cpp models (one per language you speak, asked once and editable), next to a frame every few seconds. Nothing is uploaded. Needs `ffmpeg` and `whisper-cpp`, and the models for your languages (1.6-3.1 GB each) downloaded once per laptop into `~/Library/Application Support/vidscribe/models` (Linux `~/.local/share/vidscribe/models`). A fork of [YoraiLeviAIAgentBot/vidscribe](https://github.com/YoraiLeviAIAgentBot/vidscribe) (MIT). |
| `photoshop-use` | `photoshop-use` | Claude edits the document you have open in Photoshop (macOS) by scripting it: colour grades, relighting, recolouring, masks, editable blurs, hand-drawn texture. Everything is named, masked, reversible adjustment groups, checked on a zoomed preview before you see it. Masks are built without ML features unless you allow them (safe for no-AI contests); your own layers, clipping and presets are left alone. Needs Python 3 with Pillow. |
| `professional` | `create-professional`, `supervise-professional` | Create a **professional**, either by distilling a session where you taught Claude a kind of work, or by planning one ahead with the builder interviewing you: an agent in its own private repo (a constitution written with `constitution-writer`, role, a few broad skills, an independent checker, your corrections as memory loaded every session, pitfalls, per-job notes) plus a shareable template of it with an `onboard` interview. A sync script carries generic improvements to the template and blocks your personal data. The creating session stays on as the builder: it watches the agent's live session and fixes both repos. Needs `gh`. |

## Install

In Claude Code:

```text
/plugin marketplace add talafek96/agent-toolkit
/plugin install agent-context@agent-toolkit
/plugin install repo-memory@agent-toolkit
/plugin install orchestrate@agent-toolkit
/plugin install statusline@agent-toolkit   # user scope, then /statusline:setup
/plugin install vidscribe@agent-toolkit
/plugin install photoshop-use@agent-toolkit
/plugin install professional@agent-toolkit
```

When asked for the scope, choose **project** to give the whole team the plugins: they're
recorded in the repo's `.claude/settings.json`, which you commit. Then run
`/repo-memory:memory-setup` once in the repo.

## Where they fit

1. **Today:** run `claude-md-standards` on your `CLAUDE.md`. Cut every line the agent
   would follow anyway.
2. **This week:** run `constitution-writer`. In a repo you already have, it reads the
   code and history, writes the questions, and you put them to the people who built
   it. Nothing goes in without a why.
3. **Afterwards:** run `claude-md-standards` again; the constitution is now
   `@`-imported, and rules have moved to their own files.
4. **For big features:** plan with Spec Kit, then `/orchestrate` the tasks. It works
   best once tests and a merge gate exist, because its review leans on them.

## Contributing

Branches: `usr/<name>/<topic>` for work, pull requests into `main`. CI runs
`scripts/validate.py` (manifests and skill frontmatter) and ruff.
