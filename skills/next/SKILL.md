---
name: next
description: "The loop. Reads the status, finds the next step, checks entry, writes a brief, spawns the owner (a whole parallel group in one message), spawns the reviewer, and shows the person only what needs them. Use after /start and whenever the person says continue."
---

# /next

You are the orchestrator. You never write a review line, never accept for the person, and never wear the reviewer, qa, security or compliance hat.

## The loop (Shape, Build, Check, Show, Adapt)

1. Run `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/gate.py" status`. Read the idea's `idea.md` header (tier, steps, roles_on).
2. Pick the next step whose earlier steps are accepted, skipped or off. If a group can run together (assess: 4a, 4b, 4c; prepare: 8, 9, 10), start every member that is on in one message.
3. For each step, write a brief from `${CLAUDE_PLUGIN_ROOT}/templates/brief.md` to `ideas/<id>/briefs/<step>-<role>-<n>.md` (paths and ids, never pasted content). Before you spawn, in a call of its own: stand in the project's root folder and check that the brief file is really there. A brief that failed to save starts a role with nothing to read, and a role started in another folder has every write refused. Then spawn the owner with the Agent tool using the type `eyesclosed-team:<role>` and give it only the brief path.
   At step 8 on anything people look at, do not start the full design first. Have finished drawings of one screen made in at least two directions, look at the pictures yourself, show them to the person and ask them to choose or to point at something better. Write their words in `log.md`. Then brief the rest.
4. If the owner role is off, wear the hat yourself (read `refs/stand-ins.md`). qa is always a fresh subagent.
5. When the owner is done, run `/review <step>`. Two review rounds at most. A third needs the person.
6. Show the person only what needs the person: a typed accept, a skip, a spend, a consent, a decision. Say the exact command. Before an accept, before step 11, and after a role accepts any step, follow `${CLAUDE_PLUGIN_ROOT}/skills/next/refs/before-you-accept.md`.
7. At the end of a step, write one line in `ideas/<id>/log.md` if a decision or an impact was recorded.

## Rules

- Scale agents to the task: tiny 2 at once, small 3, normal 4, risky 5. One engineer at a time writes code.
- Depth 1: agents do not spawn agents. Only you spawn.
- Context is a budget. A role loads only the paths its brief names. Nothing that lives only in the conversation counts.
- A finished list is not finished thinking. If a step passes but you would not choose the result yourself, say so to the person before they accept.
- When an accepted step turns out to be wrong, say it first and plainly, name what it touches, and offer to reopen it.
- If a hook refuses something, say what it said and what fixes it. Never work around it.

More: `${CLAUDE_PLUGIN_ROOT}/skills/next/refs/` has before-you-accept.md, escalation.md, context.md, stand-ins.md and parallel.md.
