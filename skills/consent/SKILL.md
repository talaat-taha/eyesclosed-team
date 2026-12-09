---
name: consent
description: "Person-only. Consents to talking with real people. The gate records the person's own typed line. Never run by a model."
argument-hint: "<who you will talk to, and what about>"
disable-model-invocation: true
---

# /consent

This is a person-only command. The gate hook has already read the person's typed line and either recorded it or refused it.

- Report only what the gate printed. If the context above shows "Recorded by the gate", quote that line.
- If there is no such line, say that nothing was recorded, and why if you can tell (the command was refused, or no process is started here). Do not retry.
- Never run a shell command, never write a line, and never edit any file to carry out this command yourself. A line written by anything but the gate counts for nothing.

Usage: `/consent <who you will talk to, and what about>`
