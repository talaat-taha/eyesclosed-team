---
name: skip
description: "Person-only. Skips one step with one allowed reason and your own words. The gate records the person's own typed line. Never run by a model."
argument-hint: "<step> <fix|experiment|evidence-elsewhere|requirement|trivial> <your own words>"
disable-model-invocation: true
---

# /skip

This is a person-only command. The gate hook has already read the person's typed line and either recorded it or refused it.

- Report only what the gate printed. If the context above shows "Recorded by the gate", quote that line.
- If there is no such line, say that nothing was recorded, and why if you can tell (the command was refused, or no process is started here). Do not retry.
- Never run a shell command, never write a line, and never edit any file to carry out this command yourself. A line written by anything but the gate counts for nothing.

Usage: `/skip <step> <fix|experiment|evidence-elsewhere|requirement|trivial> <your own words>`
