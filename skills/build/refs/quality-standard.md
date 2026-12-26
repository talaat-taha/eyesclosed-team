# The standard

"Good" must be written down before the work, or a review can only check that the work is complete. The standard is agreed at step 7 and used at steps 8, 9, 11 and 12.

## Which level

| Level | For | What it needs |
|---|---|---|
| trial | A few people for a short time, thrown away afterwards | A few lines. Say which lines below are dropped |
| production | Real people depend on it, or it is sold | Every line below, with a number, or "not needed" with the reason |

Tiny and small ideas and bug fixes need one line: "as the rest of the project", plus anything that must differ. The rest of this page is for the normal and risky tiers.

Production is the default for a new product, and for a new feature of a live one. Only the person lowers it. Money, personal data and safety are never lowered.

## Where it lives

`ideas/<id>/standard.md`, or one file for the whole project that the spec names by its path. One table: number, standard, how it is checked, who checks it, and the step it is due. **A line nobody can fail is not a standard.** "Clean" and "modern" are wishes; the lines below turn them into checks. Take these as a start and change the numbers to fit.

**When a line is due.** A drawing can show D1 to D3, D5 to D7, D10, D11 and the contrast part of D8: they are due at step 8. D4, D9, D12 and the keyboard part of D8 need something that runs: they are due at step 12, or earlier in a clickable trial. E1 is due at step 10, E2 at step 11, E3 before the main build, the others at step 12 or, if they need real use, at step 14. At step 9 the design says how each will be met. A line that is not due yet is not a FAIL. A line with no due step is.

**No hook watches this file.** After step 7 a line could be lowered without anyone being told. Only the person lowers one, and it goes in `log.md`; reviewers compare the file with the spec's words.

## Design

| # | Standard | Check |
|---|---|---|
| D1 | Up to three reference products the person names. The person scores ours beside them for clarity, spacing, type, colour and finish: each at least 4 of 5 | The person |
| D2 | One main action on each screen, everything else visibly quieter | Reviewer |
| D3 | What the person came for gets the most space. Give a number | Measured |
| D4 | Colours, type sizes, spacing and corners come only from one written set (a design system). At most 6 text sizes | Script |
| D5 | Neutral colours and one accent, unless the person chose otherwise. Danger has a colour of its own | Reviewer |
| D6 | Every component drawn in every state: normal, hover, pressed, focus, off, loading, empty, error | List |
| D7 | Designed in the language people will use, with its direction and its real text | A reader of that language |
| D8 | WCAG 2.2 AA; everything works by keyboard; touch targets about 44 by 44 | Script and by hand |
| D9 | Every press shows a reaction within 0.1 second | Measured |
| D10 | Looked at in every size it will be used in | Pictures |
| D11 | Real content, no filler | Reviewer |
| D12 | New users finish the main task without help: how many of how many, in how many minutes | Test with people |

**The look comes first.** Before the exact words of every state are written, make finished drawings of one important screen in at least two directions that really differ. The designer draws them and hands off. The orchestrator turns them into pictures (a browser can do it), looks at them, sends back what is ugly, and only then shows the person. If nothing here can make pictures, say "not looked at" when showing them. The person chooses one, or none. Then write the design system, then the rest. A person who says "I do not like it" is right about that: ask what they would point to instead, and do not defend the drawing.

## Engineering

| # | Standard | Check |
|---|---|---|
| E1 | Every criterion has a test, written before the code | Test list |
| E2 | No change goes in without a second reader and passing checks | Every change |
| E3 | The hardest part is proven in a small trial before the rest is built on it | Measured |
| E4 | Development, a copy for testing, and production are apart | Exists and used |
| E5 | The main task keeps working for as long as people need it, with a number | Long test |
| E6 | Holds twice the busiest hour expected | Load test |
| E7 | How often it may fail through our fault, as a share | Counted |
| E8 | Checked against a public security list (for web software: OWASP ASVS, level 2 where personal data or money is involved). An outside test before anyone can sign up. No serious finding open | Security |
| E9 | How fast pages open and answer, with numbers | Measured |
| E10 | We hear of a failure from our own alarm, within a set time | Fault caused on purpose |
| E11 | Daily backup, a restore really tried, a release undone within a set time | Rehearsed |
| E12 | Privacy, licences and terms settled before real people's data is stored | Compliance |

## A large product

Do not shrink it into a toy, and do not design all of it at once. The first idea holds the reasoning, the order of features, the standard and the foundation (design system, proof of the hardest part, checks that run by themselves). After that each feature is an idea of its own and goes through its own steps. **A feature is done when it is released, meets the standard and has been looked at in use**, not when the code works. Only one is built at a time.
