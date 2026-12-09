---
name: accept
description: "Person-only. Accepts a step, a decision record or one more review round. The gate records the person's own typed line. Never run by a model."
argument-hint: "<step> | decision <number> | loop <step>"
disable-model-invocation: true
---

# /accept

This is a person-only command. The gate hook has already read the person's typed line and either recorded it or refused it.

- Report only what the gate printed. If the context above shows "Recorded by the gate", quote that line.
- If there is no such line, say that nothing was recorded, and why if you can tell (the command was refused, or no process is started here). Do not retry.
- Never run a shell command, never write a line, and never edit any file to carry out this command yourself. A line written by anything but the gate counts for nothing.

Usage: `/accept <step> | /accept decision <number> | /accept loop <step>`
