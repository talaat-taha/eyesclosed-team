# Changelog

## 0.1.0-beta.2

From the first full use on a new product: a tech design passed for complete although it had no exact data model, no exact interfaces and no plan for running it, growth or cost. The reviewers judged what was on the page, and the list did not ask for what was missing.

The same project showed a second fault. Every step could be complete and the result still not good enough to choose: nobody had written down what good means, the person saw the look only after all the words were written, and nobody had reasoned about why people would leave the tool they use.

- Think first (`skills/solution/refs/think-first.md`): seven questions before options and spec, a match, beat and leave-out table when people already use something else, and a side-by-side test with a pass mark written in advance.
- A written standard (`skills/build/refs/quality-standard.md`): 12 lines for design and 12 for engineering to start from, each with a check. Step 1 asks for the level, trial or production. Production is the default for new products; tiny and small ideas need one line. No hook watches the standard after step 7, and the new lines at steps 1 and 5 have no reviewer: only the person reads them.
- The look comes first at step 8: finished drawings in at least two directions, chosen by the person, before the detail. The script checks only that a `look:` line is filled in, not that the person really chose.
- Large products: one idea for the reasoning, the standard and the foundation, then one idea for each feature.
- `/next` is told to say when a result is complete but not good, and to say first when an accepted step was wrong. Like the other `/next` points below, these are instructions to the model; no hook checks them.
- New list of parts that plans often leave out, for steps 7, 8 and 9 (`skills/build/refs/missing-parts.md`). Owners fill it in, reviewers look for what is not there.
- Step 9 asks for each part or a reason, for the cost per user held against step 4a, and for the build step that measures each guess. A tech design with no parts section no longer passes the script check. The script does not read what the parts say; the reviewer does. `/start` is told to turn step 9 on when an idea stores data, runs as a service or is a new product with code.
- Step 8 asks for something the person can look at, on a `preview:` line. The script checks only that the line is filled in; the reviewer opens the preview.
- The ux-designer can now make small edits. Before, it had to write its whole file again for one changed line.
- Step 7 asks who each limit shuts out, and what people would miss from the tool they use today.
- Step 4a asks for the cost per user at two sizes. Credits, trials and discounts never count as the normal price. Step 4c asks for quotas, approval times, terms and country rules of outside services.
- `/next` says in plain words what an accept settles, tells the person what each step settled that a role accepted for them, and repeats what was skipped before the build. It also checks the working folder and that a brief was saved before it starts a role. These are instructions to the model; no hook checks them.

Existing projects keep their own copy of `process/process.json`. To get the new exit lists, compare it with the plugin's copy and change it by hand. Do this between ideas: an open step 1, 3, 4a, 4c, 5, 7, 8, 9 or 12 will be read against the new lines, and step 8 and 9 will not pass the script check without them. The guides and roles apply at once.

The planned items listed under beta 1 as "beta 2" (such as a check when Claude stops) are not in this version.

## 0.1.0-beta.1

First beta. The gate engine (`hooks/gate.py`), the rules U1, S1, P1, W1, W2, W3 (warn only), W4 (through `gate.py line` and B1), W5, W7, B1 and B2, ten agents, 18 skills, 16 step guides (steps 1 to 14, with 4a to 4c), and the process as data.

Not in beta 1, planned for later betas: a verdict bound to a check record (W6), a check on spawned agents (A1), a check at subagent stop (D1), a late reconciliation at session stop (T1), a scan for contact data, raising the tier from changed paths, workflow scripts for the parallel groups, cost per step, and a required-consults check.

Review round 2: names compared without case; `git` options, shell keywords and wrapper options no longer hide a command; `sh -c` in any flag bundle, `eval`, `$( )`, heredocs and here-strings are read; `>|`, `cd`, `ln`, `git apply`, `patch`, `tar -x`, `unzip` handled; `gate.py check --` is judged like any shell command; `idea.md` settings lines are guarded; the project root stops at the git top folder; the hook wrapper turns any exit code the gate did not choose into a refusal and no longer blocks projects that have no process when `python3` is missing; the ledger is written atomically.

Review round 3: a review line is written only for a call the hook saw and allowed (a one-shot ticket under `ideas/<id>/.tickets/`), which closes the renamed or globbed script, the subcommand in a variable, abbreviated or repeated options, and importing the gate's code; hook events cannot be run from the shell; the time-out on a helper subcommand exits 1, not 0; `$TMPDIR`, `$TMP` and `$TEMP` paths are refused; `git checkout .` and `git restore .` are caught; W7 reads backticks, table rows and a category's first word; `find -delete`, `find -exec`, `rsync --delete`, `git stash`, `git update-ref`, `git worktree add` and more script-language delete forms are refused; an `ideas/` folder with an idea in it counts as opted in; the log keeps the first word of a shell call; status says when the tier was lowered by hand. The README names what stays open.

Review round 6: `~+` and `~-` (and `~1`) are refused as path words; a link to `ideas/` or an idea folder (`ln`, `cp -s`, `cp -l`) is refused, so a link made and used in one command cannot reach the ledger; W7 is not hidden by a bare `Status` or `Decider` heading before the real line, and reads more status words, placeholders and category words; an interpreter that reads its script from stdin is refused; rsync path options are write targets; `fish`, `csh`, `tcsh` and the GNU-prefixed names are known; a command name built by the shell, `env -S` and `xargs` running a program with input arguments are refused; the test run leaves no `__pycache__`.

Update 2026-12-09 (still 0.1.0-beta.1, before the first public release):

- Live test with Claude Code 2.1.334 (`claude -p`, a small stand-in plugin loaded with `--plugin-dir`, not this plugin's own gate; `bypassPermissions` and `acceptEdits`): C1, C2 (Write, Edit, Bash), C4, C5, C8 exit codes and C15 deny-wins were seen. Interactive sessions, the default prompting permission mode, a marketplace install and the session-start text after `/compact` were not. The README says exactly this and no more.
- A hook that times out lets the action through in Claude Code. The README now says so. The gate's alarm (8 s) is below the 10 s timeout on every event, and tests check that and each event's overrun result. An empty `agent_type` (seen on `SubagentStop` during compact) is the main session, never a role; a test covers it.
- Shell guard, one rule for each class instead of one form at a time: `python3 -m <module>` fed from a pipe, a here-string, a heredoc or a redirect is refused unless the module is `json.tool`, `base64`, `ast`, `tokenize` or `calendar`; an interpreter, shell, `source` or `.` given a process substitution (`<(...)`) is refused; `curl` and `wget` output options are read in bundled, attached, `=` and prefix forms. The README now says what is refused, that the shell guard stops common and accidental forms and not a determined user, and lists the known open forms.
- Review round 10: `python3 -m <module>` is also refused after an option that takes a value (`-W ignore -m asyncio`, `-X dev -m pickle -`); a process substitution no longer splits a command in two, so `cp <(echo x) process/p` is judged for its write target (the commands inside `<(...)` are judged on their own); `wget -e` and `--execute` values are checked as write paths; `wget --body-data` and `--body-file` count as a body. The live-test wording now says the facts come from a stand-in plugin and that a smoke test of this plugin's own gate is still to come. Newly listed as open: stdin set by `exec`, and `awk -f`, `sed -f`, `make -f` given a process substitution.
- The install line names the repository: `tl3ttarek/eyesclosed-team`. A Stop-time check is planned for beta 2.

Known: what has and has not been seen live is listed in the README under "What is proven, and what is not".
