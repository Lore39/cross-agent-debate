---
name: debate-plan
description: Start an on-demand cross-agent debate on a plan or architecture right now, even when automatic debate mode is off. Use for /debate-plan.
argument-hint: [plan or topic]
---

# /debate-plan

1. Take the plan from the user's words after the command. If there is none, use the plan or architecture currently being discussed; if there is no plan yet, draft one first from the user's request.
2. Call `debate_plan(proposal=<plan, in the user's language>, context=<user request and constraints>, files=<relevant existing files>, project_dir=<absolute workspace path>)`.
3. Follow the **Debate protocol** and show the **Verdict card** from the `debate` skill (load it if it is not loaded yet).
4. Do not start implementing unless the user asked for it.
