---
name: review
description: "Spawns a fresh reviewer (or the named reviewer role) for one step and shows its PASS or FAIL line as written. Use when an owner says a step is done."
argument-hint: "<step>"
---

# /review <step>

1. Run `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/gate.py" rubric <step>` to see the owner, the reviewers and the accepter.
2. For each required reviewer role that is on (the reviewer role stands in when a named role is off), write a short brief (`${CLAUDE_PLUGIN_ROOT}/templates/brief.md`, reviewer form: step id, output path, rubric command, the paths its table lists for this step, the standard among them, "write one PASS or FAIL line and nothing else") and spawn that role as a fresh subagent: `eyesclosed-team:<role>`. Never a fork: a fork inherits the builder's context.
3. Never put the owner's summary, argument or hoped result in a reviewer brief.
4. Show each PASS or FAIL exactly as the gate wrote it. On FAIL, hand the line to the owner for a revision (two rounds at most).
5. If the accepter is a role (reviewer, qa), ask it to write its ACCEPT line once every PASS is in. If the accepter is the person, first show the summary in `${CLAUDE_PLUGIN_ROOT}/skills/next/refs/before-you-accept.md`, then name the command: `/accept <step>`.
