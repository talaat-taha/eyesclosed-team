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

Reviewer form: step id, output path, "run rubric", "write one PASS or FAIL line with gate.py line, and nothing else".
