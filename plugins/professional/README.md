# professional

You worked a task with Claude, corrected it until you liked the result, and you'll do this kind of work
again. This plugin turns that session into a **professional**: an agent that lives in its own repo and
already knows the job, your taste and every mistake it made before.

## What you get
- **`create-professional`**: distils the session into two private GitHub repos:
  - **yours**: a `CLAUDE.md` with its role and workflow, a few broad skills (start, do, check, learn), an
    independent checker subagent, `memory/` with your corrections as rules (loaded every session),
    `PITFALLS.md`, per-job notes;
  - **a template** of the same agent for anyone: placeholders, neutral wording, an `onboard` interview,
    your rules shipped as overridable defaults.
  A sync script carries every generic improvement from yours to the template and refuses to ship your
  personal data.
- **`supervise-professional`**: the creating session becomes the agent's builder. You open the agent in its
  own session; the builder watches it work, and when a skill misfires or you give feedback about the agent,
  it fixes the cause in both repos.

## The idea
Point the flashlight, remember in the repo, close the loop: the agent's context comes from files, every
correction becomes a committed file, and a checker lets it verify its own work before you see it. Not a
product: no constitution or test suite. The bar is "I like the result", and the same mistake never twice.

## Requirements
- `git` and the GitHub CLI (`gh auth login`) to create the private repos.
- Works best with `repo-memory` and `agent-context` from this marketplace (the professional enables them).
