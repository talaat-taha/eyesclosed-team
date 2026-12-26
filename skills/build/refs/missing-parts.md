# Missing parts

This list finds what is not there. Whether what is there is good enough is in `${CLAUDE_PLUGIN_ROOT}/skills/build/refs/quality-standard.md`.

A plan can read well and still leave out whole subjects. Reviewers judge what is on the page, so nobody notices what is not. Owners fill in the table of their step. Reviewers check it. Naming a part is not enough: a product name is not a data model. One entry for each part: where it is written, or "not needed" with the reason. "Later" is an answer only with the step or the date it is due.

## Before the spec is accepted (step 7)

| Part | Question |
|---|---|
| Who is shut out | Which device, browser, platform, country, language or group size does this choice exclude? Evidence, or "guess"? |
| What people use today | If this replaces a tool: what does it do that they would miss? Each: in this version, later, or never |

## Before the screens are accepted (step 8)

| Part | Question |
|---|---|
| Something to look at | A picture, a clickable page or sample output, drawn from the written design. Drawing it finds faults that reading does not: text cut off, a line through words, a box too small on a phone |
| What is not drawn | Name the screens and states the preview leaves out |

## Before the tech design is accepted (step 9)

| Part | Question |
|---|---|
| Data | Every table or file: fields, types, keys, links, what goes when something is deleted, how it changes later |
| Interfaces | For each call or event: exact input, output, errors, who may call it |
| Running it | Where it runs, how far that is from the users, who watches it, alarms, releases, backup and a restore that was tried |
| Load | How many at the same moment, not only how many in all. What breaks first |
| Outside limits | Daily quotas, approval times, terms of use and country rules of every service it leans on |
| Growth | What must be added at 10 times and at 50 times the first size. Not built now, only named |
| Cost per user | At the first size and at the target size, for a light and a heavy user, against the price |
| Costly-to-change choices | Choices that are cheap today and expensive once real data exists, for example one person or a team for each account |
| Unproven | Every number that is a guess, and the build step that measures it |

**Cost rules.** Compare with the cost used at step 4a, or with the goal of step 1 if 4a is off or skipped. If it no longer holds, the person hears it before anything else, with what would fix it. Free credits, trials and discounts are never the normal price: show the cost with and without them, when they end, and what they do not pay for (often traffic, support and other companies' services).

## Sizes

Tiny and small ideas: a line for each part that applies is enough. Do not pad. A script on one machine needs no growth plan; say so and move on.
