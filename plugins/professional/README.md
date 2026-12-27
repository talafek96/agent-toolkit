# professional

A **professional** is an agent that lives in its own repo and already knows the job, your taste and every
mistake it made before. This plugin makes one with you, in either of two ways:

- **Distil a session:** you worked a task with Claude, corrected it until you liked the result, and you'll do
  this kind of work again. The session becomes the professional.
- **Plan one ahead:** you know you want a professional for some kind of work. The builder interviews you
  (the job, what good and bad look like, your tools, what it may do alone, how you judge a result), builds a
  lean first version, and learns the rest by watching it do real work.

## What you get
- **`create-professional`**: distils a session, or interviews you to plan one, then creates two private
  GitHub repos:
  - **yours**: a short constitution (the beliefs behind its choices, each with your reason, written with
    `constitution-writer` and approved by you), a `CLAUDE.md` with its role and workflow, a few broad skills (start, do, check, learn), an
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
correction becomes a committed file, and a checker lets it verify its own work before you see it. A
constitution settles what no rule foresaw. Not a product, so no test suite. The bar is "I like the result", and the same mistake never twice.

## Requirements
- `git` and the GitHub CLI (`gh auth login`) to create the private repos.
- `agent-context` from this marketplace, for its `constitution-writer` and `CLAUDE.md` linter:
  `/plugin install agent-context@agent-toolkit`.
- Works best with `repo-memory` too. The professional enables both.
