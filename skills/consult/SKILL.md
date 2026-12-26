---
name: consult
description: "Asks one role a question through a file and logs it. Use when an owner needs another discipline's answer (for example the engineer asks the tech lead). Advice only in this beta."
argument-hint: "<role> <question>"
---

# /consult <role> <question>

1. Write the question to `ideas/<id>/consults/<n>-<from>-<to>.md` (one question, the paths it needs).
2. Spawn the consulted role with the Agent tool (`eyesclosed-team:<role>`), brief = that file.
3. The reply goes to `ideas/<id>/consults/<n>-reply.md`. Add one CONSULT line to `ideas/<id>/log.md`.
4. A reviewer is never consulted before review ("will this pass?"). The reviewer's only channel is its PASS or FAIL line.
