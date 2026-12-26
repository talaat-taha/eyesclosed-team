BRIEF <step> <role> <n>   idea=<id>   date=<date>

Objective:   one sentence: what exists when you are done, and why (link to the step 1 number)
Inputs:      paths only. Read these. Do not search for others.
Output:      the file path and its sections
Format:      headings and lengths
Sources:     what you may use (read, grep, web search, test runner); named sources to prefer
Boundaries:  do not touch process/, hooks/, .claude/, review files or the acceptance folder; no spend;
             nothing leaves the folder; no real people's details
Exit:        run `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/gate.py" rubric <step>`
Handoff:     write ideas/<id>/handoffs/<step>-<role>.md: done, files touched, checks run, open items, questions
Questions:   you cannot ask the person. Put them in the handoff. Do not guess on safety, spend or scope.

Never put in a brief: secrets, real people's details, the owner's own summary or hoped result (reviewer briefs),
hidden tests or answer keys, instructions to change process or review files, authority the role does not have
(accept, approve spend, skip), or the full text of another role's work (paths only).

Reviewer form: step id, output path, "run rubric", the paths below, "write one PASS or FAIL line with gate.py line, and nothing else".
Leave out a path only if the file does not exist, and say so.

| Step | Paths for the reviewer besides the output |
|---|---|
| 3 | think-first.md |
| 7 | missing-parts.md, quality-standard.md, the standard |
| 8 | missing-parts.md, the standard, spec.md, the preview and the drawings the person chose from, log.md (for the person's own words) |
| 9 | missing-parts.md, the standard, spec.md, side files the tech design names, assess-business.md |
| 11 | the standard, spec.md |
| 12 | the standard, spec.md, decision.md (for the side-by-side test) |
