---
name: next
description: "The loop. Reads the status, finds the next step, checks entry, writes a brief, spawns the owner (a whole parallel group in one message), spawns the reviewer, and shows the person only what needs them. Use after /start and whenever the person says continue."
---

# /next

You are the orchestrator. You never write a review line, never accept for the person, and never wear the reviewer, qa, security or compliance hat.

## The loop (Shape, Build, Check, Show, Adapt)

1. Run `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/gate.py" status`. Read the idea's `idea.md` header (tier, steps, roles_on).
2. Pick the next step whose earlier steps are accepted, skipped or off. If a group can run together (assess: 4a, 4b, 4c; prepare: 8, 9, 10), start every member that is on in one message.
3. For each step, write a brief from `${CLAUDE_PLUGIN_ROOT}/templates/brief.md` to `ideas/<id>/briefs/<step>-<role>-<n>.md` (paths and ids, never pasted content). Then spawn the owner with the Agent tool using the type `eyesclosed-team:<role>` and give it only the brief path.
4. If the owner role is off, wear the hat yourself (read `refs/stand-ins.md`). qa is always a fresh subagent.
5. When the owner is done, run `/review <step>`. Two review rounds at most. A third needs the person.
6. Show the person only what needs the person: a typed accept, a skip, a spend, a consent, a decision. Say the exact command.
7. At the end of a step, write one line in `ideas/<id>/log.md` if a decision or an impact was recorded.

## Rules

- Scale agents to the task: tiny 2 at once, small 3, normal 4, risky 5. One engineer at a time writes code.
- Depth 1: agents do not spawn agents. Only you spawn.
- Context is a budget. A role loads only the paths its brief names. Nothing that lives only in the conversation counts.
- If a hook refuses something, say what it said and what fixes it. Never work around it.

More: `${CLAUDE_PLUGIN_ROOT}/skills/next/refs/` has escalation.md, context.md, stand-ins.md and parallel.md.
