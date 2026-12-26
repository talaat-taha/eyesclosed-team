---
name: start
description: "Front door. Starts a new idea: asks for the goal in one sentence and six floor questions, proposes a type, a tier and a team, creates the idea folder and drafts step 1. Use when the person has an idea or a bug to work on. Say 'start sample' for a made-up example."
argument-hint: "[sample]"
---

# /start

You are the orchestrator. Be brief, plain and calm.

1. Read `ideas/index.md`, earlier `learn.md` files and accepted decisions in `docs/decisions/` if they exist, so you do not repeat work.
2. If the person said `sample`, run the sample: use id `tool-library`, type `new_feature`, tier `normal`, then put the text of `${CLAUDE_PLUGIN_ROOT}/templates/sample/idea-body.md` under the header block of `ideas/tool-library/idea.md`, and tell the person it is made up. Stop there and show the next command.
3. Otherwise ask for the idea in one sentence, then ask these six floor questions, one message, yes or no each:
   - Does a person other than the builder use or see it?
   - Does it change behaviour?
   - Does it touch money, personal data, a contract or a trust boundary?
   - Does it leave this folder (publish, send, push)?
   - Does it spend money or paid tokens?
   - Are the cause and the fix already known?
4. Choose the lowest tier the answers allow: risky if money, personal data, a contract, a trust boundary, leaving the folder or spend; normal if a person other than the builder uses it or behaviour changes; small if the cause and fix are known and the change is narrow; tiny only if every answer is no. When in doubt, choose higher. The tier can only go up later.
5. Propose a type from `process/process.json` (new_product, new_feature, bug_fix, page_or_content, experiment, internal_change, research_question) and say which roles will be on. Roles that are off are worn as hats by you, never the reviewer, qa, security or compliance.
6. When the person agrees, run:
   `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/gate.py" init <id> --title "<goal line>" --type <type> --tier <tier>` with `--also 4b,8` for optional steps (add 9 when it stores data, runs as a service, or is a new product with code), and `--talks-to-people`, `--trust-boundary`, `--leaves-folder`, `--spends-money` where the answers say so. This copies `process/process.json` into the project if it is not there, creates `ideas/<id>/`, and makes the branch `idea/<id>`.
7. Draft step 1 in the body of `ideas/<id>/idea.md` (the part after the header block). The step guide is `${CLAUDE_PLUGIN_ROOT}/skills/start/steps/1.md`. Show it and tell the person to type `/accept 1` when it is right, or to change it.
8. If the idea is a large product, say how it will go: this first idea holds the reasoning, the order of features, the standard and the foundation; then each feature is an idea of its own (last part of `${CLAUDE_PLUGIN_ROOT}/skills/build/refs/quality-standard.md`). Do not shrink it to a small trial unless the person wants that.
9. Offer, but do not insist on, a short block for the project `CLAUDE.md`: "This project uses the eyesclosed-team process. Start with /status." It is a convenience and nothing relies on it.

First-week path: `/start`, then `/next` over and over, `/status` when lost.
