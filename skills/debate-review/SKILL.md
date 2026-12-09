---
name: debate-review
description: Start an immediate cross-agent code review of the current git diff, even when automatic debate mode is off. Use for /debate-review.
argument-hint: [what the change is about]
---

# /debate-review

1. Run `git diff HEAD` in the workspace and `git status --porcelain` to find new untracked files. If the repo has no commit yet (or is not a git repo), leave `git_diff` empty and list the changed files in `files`. If there are no changes, say so and stop.
2. Call `debate_code(summary=<what changed and why, plus the user's words after the command>, git_diff=<the diff>, files=<new untracked files, no secrets>, project_dir=<absolute workspace path>)`. Lockfiles, binaries, build output and secret files are dropped from the diff automatically.
3. Follow the **Debate protocol** and show the **Verdict card** from the `debate` skill (load it if it is not loaded yet).
4. Fix the agreed issues only if the user asks.
