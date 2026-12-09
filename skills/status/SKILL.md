---
name: status
description: "One screen, at most 25 lines, built by a script: each step's state, what waits on the person, what is next, open skips, spend, time box and refusals. Use when lost."
---

# /status

Run `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/gate.py" status` and show its output exactly as printed. Do not summarise or add to it. If it says there is no open idea, say so and suggest `/start`.
