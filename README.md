# eyesclosed-team

A small team process for Claude Code. It walks one idea from a goal to a release in 14 short steps, with a fresh reviewer for each step and a few hooks that refuse the shortcuts they can see.

Beta 2. Open source, MIT licence. Written for people who build with Claude Code and want a second pair of eyes that is not the builder.

To remove it at any time: `claude plugin uninstall eyesclosed-team`. Your files stay.

## What you need

- Claude Code 2.1.334 or newer.
- `python3` (3.8 or newer) and `git` on your PATH. The hooks use only the Python standard library and never use the network. If `python3` is missing or older than 3.8, the gate refuses and says so, but only in a project where the process is on. Elsewhere it stays silent. The code is written for Python 3.8 and the hook tests have run on Python 3.12 and 3.14 for beta 1, and on 3.14 only for beta 2. They have not been run on 3.8 itself.
- macOS or Linux. Windows is not tested.

## Install

In Claude Code:

```
/plugin marketplace add tl3ttarek/eyesclosed-team
/plugin install eyesclosed-team@eyesclosed-team
/reload-plugins
```

To try it from a local copy instead: `claude --plugin-dir /path/to/this/folder`. Installing from the marketplace has not been watched live yet (see "What is proven, and what is not").

Claude Code shows plugin commands with the plugin name in front. Type `/eyesclosed-team:doctor`, `/eyesclosed-team:start`, `/eyesclosed-team:status` and so on. The short names in the rest of this page (`/doctor`, `/start`) mean those. If your Claude Code also offers a built-in with the same short name, use the long form.

Then run `/eyesclosed-team:doctor`. It checks `python3`, `git`, the Claude Code version, the hooks file and the process file, and prints what the plugin does not stop.

The plugin stays silent in a project until you run `/start` there. A project is the git folder you are in (or the folder itself when there is no git). The gate never looks in a folder above it, so a notes folder higher up cannot switch it on for every project below.

## First week

Three commands are enough.

1. `/start` asks for your idea in one sentence and six yes or no questions, proposes a tier and a team, and creates `ideas/<id>/` on a branch `idea/<id>`.
2. `/next` runs the loop: it finds the next step, writes a brief, asks the right role to do it, asks a fresh reviewer to read it, and shows you only what needs you.
3. `/status` shows one screen: where each step is, what waits on you, what is next.

When a step needs you, the message names the command to type: `/accept 3`, `/skip 6 trivial <your words>`, and so on. Those commands are yours. See "What the hooks stop".

To see the steps on a made-up idea first, run `/start sample`.

## The steps

| Step | What happens | Who accepts |
|---|---|---|
| 1 Goal | One outcome with a number and a date, a kill line, a tier | you |
| 2 Problem | Evidence from real people or data, with sources and dates | you |
| 3 Options | At least two real options and do-nothing | reviewer |
| 4a Business | Who benefits, cost, how you will know, the cheapest test | reviewer |
| 4b People | Behaviour, effort, trust, honest influence | ux-designer |
| 4c Feasibility | What is hard, what you reuse, trust boundaries, spend | reviewer |
| 5 Decide | One option chosen, with a named decider | you |
| 6 Prove by hand | A pass mark written first, then a cheap real test | reviewer |
| 7 Spec | Checks a test can answer yes or no | qa (you at tiny and risky) |
| 8 Design | The flow, with empty, waiting and error states, and something to look at | you |
| 9 Tech design | Parts, data, contracts, running it, growth, cost for each user, rollback | reviewer |
| 10 Tests first | Tests written and seen to fail before the build | reviewer |
| 11 Build | Small commits on the idea's branch | reviewer |
| 12 Verdict | The check run against the commit | reviewer |
| 13 Release | Out of the folder only on your yes for the exact tree | you |
| 14 Learn | Look at the number on the date you set | you |

The tier decides which steps are on: tiny (goal, spec, build, verdict), small, normal, risky. The tier can only go up. Skips need one allowed reason (`fix`, `experiment`, `evidence-elsewhere`, `requirement`, `trivial`) and your own words, and a few steps can never be skipped. The whole process is data in `process/process.json`. You edit it by hand; agents cannot.

Ten roles ship as agents: researcher, analyst, psychologist, ux-designer, tech-lead, engineer, qa, reviewer, security, compliance. A role the idea does not need is off, and the main session wears its hat. It never wears the reviewer, qa, security or compliance hat.

## What the hooks stop

The hooks are one Python file, `hooks/gate.py`. It exits 2 (refuse) or stays silent. It never says "allow", so it cannot override a refusal from another hook. A check when Claude stops is planned for a later beta; this one has none.

"Hard" in this table means the gate refuses the form it names. The platform side (C1, C2, C4, C5, C8) was seen live in `claude -p` only, with a stand-in plugin and not this plugin's own gate; see "What is proven, and what is not".

| Rule | Stops | Strength |
|---|---|---|
| U1 | A model forging your yes. Accept, skip, spend, release, consent, tier, team and kill count only as lines you type yourself, recorded with your `git user.name`, the date and a hash of what you accepted | hard for the typed form; seen live in `claude -p` only (C5) |
| W1 | Writes to `process/`, `hooks/`, `.claude/`, `.git/`, `reviews.md`, `status.md`, `log.jsonl`, the one-shot `.tickets/` folder; the acceptance folder by anyone but qa; a step's output by anyone but its owner; any path outside the project (a temp folder is allowed). Symlinks and `..` that exist when the command is checked are resolved first. A link made and used inside one shell command is closed by refusing a link (`ln`, `cp -s`, `cp -l`) whose source is anything inside the project but a plain file, or a device or `/proc` entry, and by refusing any `..` path in a command that makes a link; a link made in a way the gate has no form for (a program, a script file) is not seen | hard for tool writes (C1, C2) |
| W2 | A step's output started before its earlier steps are accepted, skipped or off; talking to people with no typed consent; a tier edited down | hard (C2, C4) |
| W3 | Code written before the spec, tests and design are accepted, or off the idea's branch | warns only in this beta (see below) |
| W4 | Review lines. Only `gate.py line` writes PASS, FAIL and ACCEPT, and only for a call the hook saw and allowed: when a role runs `gate.py line` as one plain command with its own name in `--by`, the hook writes a one-shot ticket (kind, step, role, reason, valid ten minutes) and `gate.py line` writes nothing without a matching ticket. So importing the gate's code (`import gate`, `import sys, gate`, `runpy`, `-m gate`, `PYTHONPATH`), a variable or a glob for the script name, an abbreviated or repeated option (`--b`, two `--by`) and a hand-made hook event write no line. A role's copy of the script under another name or path is treated as the gate when it is run as `<copy> line ...`: any `.py` file, or any name that starts with `gate` (`gate.py` in another folder too), gets a ticket like the real one, because the hook does not check that the file is the plugin's own. The ticket carries only the arguments the hook read. What the copy itself does is not read, because script files are not read. The hook refuses any interpreter or program run by path that is given `line PASS|FAIL|ACCEPT` or a hook-event word, whatever the script is called. It also refuses the owner judging their own work, an accept by the wrong role, a PASS while the form is incomplete, an empty reason, and a third FAIL round without your yes | hard for form and hash; who wrote a line depends on C1 (the ticket records the role the hook saw) |
| W5 | Secrets in a written file: key prefixes and private-key headers only | hard for the listed patterns (C2) |
| W7 | A decision record set to `Status: accepted` with no named Decider; for rules, money and release, without your typed `/accept decision`. These record formats are read: `Status: accepted` (also as a numbered line such as `1. Status: accepted`, or with `_` or `*` bold; or `adopted`, `approved`, `final`, `ratified`, `agreed`, `decided`, `enacted`, `signed off`; also with bold, backticks, quotes, brackets, an emoji, a dash or a full-width colon), a `## Status` heading (a closing `##` is fine) with the value on the next line (blank lines and one-line `<!-- -->` comments between are skipped; a bare heading placed before the real `Status:` line does not hide it), YAML front matter, a two- or three-column table row, and a header row with one data row under it. Line endings of any kind, invisible characters, no-break spaces and a second `Category` or `Decider` line are handled, and a placeholder Decider (`tbd`, `tbc`, `unknown`, `nobody`, `whoever`, `anyone`, `name`, `[name]`, `-`, `?`, `to be decided`) does not count as named. The category counts if any word in it is a person category (`money-and-rules`) or one of a short list of near words (`releases`, `launch`, `pricing`, `finance`, `budget`, `cost`, `policy`). Another word for the same thing (`procurement`) is not seen. Any file under `docs/decisions/` is read, whatever its extension. A format that is none of these (for example prose such as "we accepted this") is not seen. Only the Write and Edit tools are checked: a shell write to `docs/decisions/` skips W7 | hard for the tools (C2) |
| B1 | Known shell forms that write to a path W1 refuses (`>`, `tee`, `cp`, `mv`, `rm`, `sed -i`, `git checkout --` and similar, also through `cd`, `eval`, `sh -c` (also with option words such as `-x` or `-o pipefail`), process substitution such as `>(tee ...)`, `timeout`/`nice`/`sudo`, `if`/`{ }` blocks and `git -C`), a step's output or `idea.md` written or removed from the shell, removing or moving a folder that holds the review ledger, `git apply` (allowed only with `--check`, `--stat`, `--numstat` or `--summary` and a short list of harmless flags; `--apply`, `--reject`, `--3way` and prefixes are refused), `patch` (allowed only when `--dry-run`, `--check` or `-C` is its first argument), `tar -x` and `unzip` outside a temp folder (`tar -xP` and `--absolute-names` are refused), `tar -c/-r/-u`, `gzip`, `bzip2`, `xz`, `zstd` and `zip` onto a protected file, inline interpreter code (`python3 -c`, `node -e`, `perl -e`, `php -r`) that names a protected path, or `ideas`, next to a common write word (a list of words, not every way to write; a script file is not read), an interpreter or shell that reads its script from stdin (a pipe, `<<<`, a heredoc, `<`, `-`, `-s`, or a device path such as `/dev/stdin`, `/dev/fd/0`), which is refused unless a literal, non-device path names the script; option values (`python3 -W ignore`, `ruby -I lib`, `bash -o pipefail`, `php -d x=1`) are skipped when looking for the script name, and a word after an option the gate does not know is not trusted as the script, a whole folder copied, synced or moved into the project, `ideas/` or a protected folder (`cp -R src/ ideas/x/`), destructive forms (`rm -rf` outside a temp folder, `git reset --hard`, `git clean -f`, `git push --force`, `find -delete`, `find -exec` of anything but a short list of read-only commands, `rsync --delete`, `git stash`, `git update-ref`, `git worktree add`), `git checkout .` and `git restore .` (every word without `--` counts as a path, and a folder counts; a `:` pathspec or a file of paths is refused), the same destructive git forms with an abbreviated option (any prefix from three characters: `--h`, `--k`, `--f`), `git sparse-checkout` other than `list`, a target option of `cp`, `install`, `mv` and `ln` in any spelling (`-t DIR`, `-tDIR`, `-ft DIR`, `--target-d=DIR`), `git reset --keep` and `--merge`, `git checkout -f`, `git switch -f`, `git checkout-index -f` and `git read-tree --reset`, a line join (backslash and newline) or a quoted or escaped `;` that tries to hide the rest of a command, a path with braces (`{a,b}`), a path word that starts with `~` and is not `~`, `~/x` or `~user/x` (`~+` and `~-` are folders the shell tracks), a command name built by the shell (a variable, `$(...)`, a glob or braces such as `{rm,}` used as the command), braces in a word given to `rm`, `git`, `gh`, `curl`, `wget`, `rsync`, `scp` or similar (`rm {-rf,}`, `git {reset,}`), a word given to a program run by path or to an interpreter that braces or a glob could turn into a gate subcommand or hook event (`user-prom{p,}t`, `user-pro?pt`, `po*`), `python3 -m <module>` fed from a pipe, a here-string, a heredoc or a redirect unless the module is one of `json.tool`, `base64`, `ast`, `tokenize`, `calendar`, an interpreter, a shell, `source` or `.` given a process substitution (`<(...)`) anywhere in its arguments, `env -S`, `xargs` running anything but a short read-only list, rsync options that write to a path (`--log-file`, `--write-batch`, `--only-write-batch`, `--backup-dir`, `--temp-dir`, `--partial-dir`, `-T`, also bundled as `-aT DIR`; an abbreviated `--remove-source-files` and curl body options such as `--dat` are refused by prefix), the output options of `curl` and `wget` (`-o`, `-D`, `-c`, `--output`, `--dump-header`, `--cookie-jar`, `--stderr`, `--trace`, `--libcurl`; `wget -O`, `-o`, `-a`, `-P` and the long forms) read in a bundle (`-so f`), attached (`-of`), with `=` or as a prefix of four characters or more, a link (`ln`, `cp -s`, `cp -l`) to `ideas/` or an idea folder, `fish`, `csh` and `tcsh` like `sh`, GNU-prefixed names (`gtee`, `gcp`, `gmv`) like the plain ones, a hook event run from the shell under any script name, and a role writing a review line as another role. A temp file is written by its literal path (`/tmp/x`); a path built from `$TMPDIR`, `$TMP` or `$TEMP` is refused, because the variable can be reassigned | stops common and accidental forms, not a determined user (see "The shell guard"). The tool path (C1, C2) is proven in `claude -p` only |
| B2 | `git push`, publish, release, upload, send, `curl` with a body, `scp`, `rsync` to a remote, and MCP tools whose names match your patterns, unless you typed `/release yes` for the exact clean tree and compliance passed the same tree | hard for the known forms only (C2) |
| S1 | Nothing. It cannot block. At session start it runs a self-test and prints the status | not a gate |
| P1 | Nothing. It logs every tool call to `log.jsonl` and writes a REOPEN line when an accepted section changes | log only |

If `process/process.json` is missing or invalid, every gated action is refused, and so is every typed command. An error inside the gate also refuses, and so does an exit code the gate did not choose: the hook wrapper turns any failure on a gated event into a refusal. Events that cannot block (session start, after a tool call) print a loud warning instead.

A hook that runs past its timeout lets the action through. This was seen live, with the stand-in plugin: Claude Code treats a timed-out hook as "no verdict" and the tool call runs. So the gate does not rely on that timeout. Its own alarm fires after 8 seconds, below the 10-second `timeout` that `hooks/hooks.json` sets on every event (`UserPromptSubmit`, `SessionStart`, `PreToolUse`, `PostToolUse`), and on the two gated events (`user-prompt`, `pre-tool`) the alarm exits 2 (refuse). A test checks that the alarm is below the timeout on all four events and that each overrun ends as said. What this does not cover: a stall before the gate's code starts (the `sh` wrapper, `python3` starting up, the fallback branch of the wrapper) is bound only by the 10 seconds, and then the action goes through. The margin is 2 seconds.

An empty `agent_type` is never a role. Claude Code can send an empty `agent_type` (seen on a `SubagentStop` during `/compact`). The gate reads an empty or missing `agent_type` as the main session, which no rule treats as a role, so it never gets a plugin agent's rights (for example, to write a review line). The plugin has no `SubagentStop` hook in this beta; a test covers the empty value on the tool events.

`gate_mode` set to `warn` turns the rules that are not never-off into a log line (`WOULD-REFUSE`). Never-off rules (protected paths, secrets, destructive forms, outbound forms, review-line rules, your typed commands) always enforce.

W3 ships in warn mode in this beta, because it can refuse real work if a project's layout surprises it. Set `EYESCLOSED_W3=enforce` in your environment to turn it on.

### What is proven, and what is not

The gate's own tests (`hooks/tests`, standard library only) run every rule above against real temporary projects, and `claude plugin validate --strict` passes. What the tests cannot show is how Claude Code itself behaves. On 2026-12-09 we ran a live test with Claude Code 2.1.334.

What was seen live. The test used a small stand-in plugin with the same kind of hook wiring (an `sh` wrapper that calls a stub script), not this plugin's gate. The way it ran: `claude -p` (print mode), the stand-in loaded with `--plugin-dir`, permission modes `bypassPermissions` and `acceptEdits`. These are facts about Claude Code, seen with the stand-in. This plugin's own hooks have not yet run under Claude Code; a smoke test of the real plugin is still to come.

- C1: a plugin agent's tool calls carry `agent_type` as `<plugin name>:<role>` (so, for this plugin, `eyesclosed-team:<role>` is what to expect; that exact string was not seen), and the main session has none. So a rule that needs to know who is acting can tell a plugin agent from the main session, but cannot tell main-session hats apart.
- C2: exit 2 from a plugin PreToolUse hook blocked Write, Edit and Bash, from the main session and from a subagent. The files were not written. (`MultiEdit` does not exist as a tool in this version; the matcher naming it is harmless.)
- C4: plugin hooks fire for subagents' tool calls.
- C5: a typed plugin command reaches the UserPromptSubmit hook as typed. A skill marked as person-only was refused when the model tried to call it, but the model does try.
- C8: the `sh -c` wrapper ran on all events, `${CLAUDE_PLUGIN_ROOT}` was filled in, and exit code 2 through the wrapper blocked. A timeout fails open (see above).
- C15: when another hook denies and this plugin allows, or the other way round, the call is blocked. Deny wins. Which message shows is not promised. The other hook came in through `--settings`, not through a project's own `.claude/settings.json`, so that exact path is not proven.

What was not seen, and so is not claimed:

- This plugin's own gate, hooks and agents running under Claude Code. The facts above come from the stand-in. A smoke test of the real plugin is still to come.
- Interactive sessions. Everything above is `claude -p`. Two open issues in Claude Code say a hook may not block in the interactive permission flow, so C2 is unproven there.
- The default permission mode, where Claude Code asks you before each action. Only `bypassPermissions` and `acceptEdits` were run.
- An install from a marketplace (`/plugin marketplace add`). The plugin was loaded with `--plugin-dir`, so the plugin folder and `${CLAUDE_PLUGIN_ROOT}` may differ when installed.
- The session-start text after `/compact` (C6). It reached the model at startup, but no model turn after a compact was seen.
- The wrapper's branch for a missing `python3`.

We make no stronger claim than this. If you see something different, please tell us.

### What the plugin does not stop

Said plainly:

- A shell command form the gate does not know, a script file that writes files (`bash script.sh`, `source`), command substitution inside a heredoc body, `git config`, or a shell variable that hides a path (a variable used as the command name or as a write target is refused; one that hides something else is not seen). A shell or an interpreter that reads its commands from a pipe, a here-string or a heredoc is refused, but a script file is not read: a script written to `/tmp` and then run is not checked, nor is a link made by a program the gate has no form for. The shell is a guard, not a sandbox: the gate lists forms it knows and does not try to list them all.
- Forms we know and leave open: `awk` and `gawk` programs that redirect to a file (`awk '{print > "x"}'`); `git branch -f` and `-D`, `git tag -d`, `git rebase`, `git pull --rebase`, `git cherry-pick`, `git filter-branch`, `git gc`, `git symbolic-ref`, `git reflog expire`; other writers such as `ditto`, `bsdtar` and `git config --file`; hard links made by `rsync --link-dest`; a `~` word after a `:` or `=` (`PATH=~+/x`); inline code that builds a path or a command from pieces; inline code that writes with a word the gate has no entry for; `find -exec` of a read-only command from the short list is allowed, so a command on that list that this plugin judges read-only is trusted; `make`, `npm run` and other tools that run scripts; a program in another language that writes through a library the gate has no word for; writers the gate has no entry for: `sed` with a `w` command, `sort -o`, `shuf -o`, `split`, `csplit`, `xxd -r IN OUT`, `openssl enc -out`, `base64 -o`, `plutil -o`, `cpio -p`, `pax -rw`, `mktemp DIR/XXXX`, `vim -es -c wq`, and `python3 -m` modules that take an output (`json.tool IN OUT`, `zipfile -e`, `tarfile -e`, `py_compile`); an interpreter whose inline code evals stdin (`ruby -e 'eval(STDIN.read)' < f`); abbreviated options of tools other than git, rsync and curl.
- Code that gets round the review-line ticket by other means: running the gate's code under names built at run time (the plain `import gate`, `gate.run`, `__import__` and `importlib` forms are refused, and a call without a ticket writes nothing), or writing `reviews.md` bytes directly from a script. The chain hash does not stop that, because the way it is computed is in the code. The ticket closes the known ways to relay a line. It does not make a model that is set on forging one unable to.
- Wrappers and keywords the gate does not strip: `function f { ... }`, `coproc`, `flock` (and other programs that run a command for you), `watch`, `su -c`, `script -c`, `parallel`, `busybox`, `git-reset` called by its own name, `source`, shells other than `sh`, `bash`, `zsh`, `dash`, `ksh`, `ash`, `mksh`, `fish`, `csh` and `tcsh` (`nu`, `xonsh`, `rc`), and GNU-prefixed names other than the common ones (`gtee`, `gcp`, `gmv`, `gln`, `grm`, `gsed` and a few more). A git alias set with `-c alias.x=...`. A read-write redirect is checked, but other file-descriptor tricks are not.
- Ways to put tracked files back that the gate does not stop: `git checkout <commit or branch>`, `git switch <branch>`, `git merge`, `git revert`. They can roll back a committed `reviews.md`. Use the chain hash and `git status` to notice it.
- Also left open: `rsync --backup-dir` moving a replaced file onto a ledger name (the path option itself is refused, the move is not), `/usr/bin/time -o FILE`, other wrappers that run a command for you (`arch -e`, `chrt` options other than the priority), shell and interpreter options the gate has no entry for (an unknown option that takes a value can hide a stdin script when the next word is an existing file), W7 records written as a setext underline (`Status` over `---` over `accepted`) or with a struck-through earlier value (`~~proposed~~ accepted`), a Decider such as `nobody yet`, and inline code that writes with a library the word list has no entry for (`logging`, `php copy(` is listed, others are not).
- Options with values: for `cp`, `mv`, `install`, `ln` and `rsync` every word but the first is checked as a possible target, so a protected path named later is refused even when it was a source. A form that hides the path in a way not listed here is not seen.
- A shell whose working folder is outside the project: the gate looks for an absolute path in the command that leads into a project and judges the command against that one. A command that names no such path (only relative paths) is not gated.
- Where the ticket comes from: it is only as sound as C1, the role name the platform puts in the hook input.
- A temp file path is checked as written; the gate does not see a path the shell builds. That is why `$TMPDIR` is refused.
- Shell writes of file contents are not scanned for secrets (W5 reads the Write and Edit tools only). W5 matches plain key prefixes: a key with invisible characters inside the prefix is not seen.
- The wall is by name. On a case-insensitive disk (macOS, Windows) the gate compares names without case. Unusual unicode forms of a name are not handled.
- You editing by hand, or switching hooks or the plugin off (`disableAllHooks`).
- Other tools that write files, for example other MCP servers.
- Whether evidence is true. A reviewer reads it. A hook cannot.
- Money spent while a tool runs. The gate records your yes. It cannot see a paid call.
- A way out of the folder that B2 does not know.
- Who wrote text in an output file. The main session leaves no proof of authorship.
- Roles are not a sandbox. Set `permissionMode` yourself.

### The shell guard

The shell is a guard, not a sandbox. It stops common and accidental forms. It does not stop a determined user or model, and it is not meant to: the shell has too many ways to say one thing for a list to be complete. Each line says what is refused.

- An interpreter or shell (`python3`, `node`, `ruby`, `perl`, `php`, `bash`, `sh`, `zsh` and the others named in B1) that reads its script from stdin (a pipe, `<<<`, a heredoc, a redirect, `-`, or a device path such as `/dev/stdin`) is refused. A script named by a literal file path is allowed, and its contents are not read.
- `python3 -m <module>` with stdin from a pipe, `<<<`, a heredoc or a redirect is refused, unless the module is on a short read-only list: `json.tool`, `base64`, `ast`, `tokenize`, `calendar`. This covers `asyncio`, `pickle -`, `_pyrepl`, `sqlite3`, `turtledemo` and any other module that runs what it reads, also after an option that takes a value (`-W ignore -m asyncio`, `-X dev -m code`). Without stdin, `python3 -m <module>` is allowed, as before.
- Any interpreter, shell, `source` or `.` given a process substitution (`<(...)`) among its arguments is refused, because the shell turns it into a file the gate never sees. A command that is not one of these (`diff <(a) <(b)`, `cat <(a)`) is allowed, and so is one that runs the substitution as a script through its own option (`awk -f <(...)`, `sed -f <(...)`, `make -f <(...)`): that is open. The commands inside `<(...)` are judged on their own, and the words after the closing `)` stay with the outer command, so `cp <(echo x) process/p` is refused like `cp f process/p`.
- `wget -e` and `--execute` (a wgetrc command such as `dir_prefix=DIR` or `logfile=FILE`) are read like an output option: the value after `=` is checked as a write path. `wget --body-data` and `--body-file` count as a body, like `--post-data`.
- `curl` and `wget` output options that name a protected path are refused, in any bundled, attached, `=` or prefix form listed in B1. Output to a temp file or to stdout is allowed.

Known open forms, which the gate does not stop: stdin set earlier by the shell (`exec 0<f; python3 -m asyncio`); a script file that is written to a temp folder and then run; `source file` and `. file` of a file; `curl -O`, `curl -J`, `wget -r` and `wget -b` (a file named from the URL, or a log in the current folder), `curl -w '%output{file}'` and `curl --config`; `python3 -m` modules that write where you point them (`json.tool IN OUT`, `zipfile -e`, `tarfile -e`, `py_compile`, `compileall`); an interpreter run through a wrapper the gate does not strip; and every form listed under "What the plugin does not stop". A refusal list can be extended one form at a time, and four review rounds each found new forms. We say so here instead of claiming the list is complete.

Hooks are the lock on the door, not a guard. Treat a refusal as a stop, and a silence as "not seen", not as "safe".

## Settings

Claude Code asks for these when you enable the plugin. Each has a default.

| Setting | Meaning | Default |
|---|---|---|
| `gate_mode` | `enforce` or `warn` | `enforce` |
| `check_command` | The command `gate.py check` runs, for example `make check` | empty |
| `ideas_dir` | Folder for idea files | `ideas` |
| `acceptance_dir` | Folder only qa may write | `acceptance` |
| `risky_paths` | Globs always treated as code | empty |
| `outbound_tool_patterns` | MCP tool name globs that send something out | send, publish, post, upload |
| `model_strong`, `model_balanced` | Informational in this beta | `opus`, `sonnet` |

## Where things live

Everything is a plain file in your own project. Nothing leaves your folder, and the plugin uses no network.

| File | Holds |
|---|---|
| `process/process.json` | the process as data, copied in by `/start` |
| `ideas/index.md` | one row per idea |
| `ideas/<id>/idea.md` | goal, tier, type, roles on, time box |
| `ideas/<id>/<step output>.md` | each step's output |
| `ideas/<id>/reviews.md` | the ledger: PASS, FAIL, ACCEPT, SKIP, YES, CONSENT, TIER-RAISE, TEAM, STOP, REOPEN, each with a sequence number and a chain hash. Written only by the gate |
| `ideas/<id>/status.md` | built by script |
| `ideas/<id>/log.jsonl` | every allow and refusal. A shell call is logged as its first word only (`git`, `python3`), not the command line; a file write is logged by its path |
| `ideas/<id>/.tickets/` | one-shot tickets the hook writes for a role's review line, swept after ten minutes. Written only by the hook |
| `ideas/<id>/briefs/`, `handoffs/`, `consults/`, `checks/` | one file per delegation, hand-off, consult and check run |
| `docs/decisions/NNN-slug.md` | decision records (template in `templates/decision.md`) |

A ledger line looks like this:

```
seq=4 date=2026-12-08 kind=PASS step=3 by=reviewer h=3f9a2c71b0de chain=9b1c04aa :: two real options and do-nothing, each with a must-be-true line
```

## What it is not

It does not make anyone's work correct. A reviewer is a fresh model reading a file against a written list, and it can be wrong. A PASS means the list held on what it read.

The reviewers are models. They can check that a standard is written and met on paper; whether a design is good and whether people want the product is judged by you and by the people who use it.

A list also cannot ask for what nobody thought to put on it. `skills/build/refs/missing-parts.md` names subjects that plans often leave out. It is longer than it was and still not complete. For anything risky, let a person who knows the field read the tech design.

## Developing and testing

```
make check          # hook tests, then claude plugin validate --strict
```

The tests are in `hooks/tests` and use only the standard library. `python3 hooks/gate.py selftest` checks an install.

The plugin name is set in `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` and the `NAME` constant in `hooks/gate.py` and `hooks/gatelib/state.py`.

## Credits

Ideas borrowed, with thanks. Each is the idea only; the words here are our own.

- A fresh reviewer for each task and a two-stage review: [obra/superpowers](https://github.com/obra/superpowers)
- Artifacts as files, and go and stop words: [github/spec-kit](https://github.com/github/spec-kit)
- Sizing the process to the work: [BMAD-METHOD](https://github.com/bmad-code-org/BMAD-METHOD)
- Plugin layout and a validate check in CI: [wshobson/agents](https://github.com/wshobson/agents)
- A process that is "purposefully incomplete": [The Scrum Guide](https://scrumguides.org/scrum-guide.html)
- A fixed time box, appetite and no-gos: [Shape Up](https://basecamp.com/shapeup)
- One accountable owner: [RACI, the responsibility assignment matrix](https://en.wikipedia.org/wiki/Responsibility_assignment_matrix)
- Decision records: [Michael Nygard, "Documenting Architecture Decisions" (2011)](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions)
- Checks as yes or no situations: [Gherkin](https://cucumber.io/docs/gherkin/reference/)
- Evidence from what people did: Rob Fitzpatrick, [The Mom Test](https://www.momtestbook.com)
- Riskiest assumption and the cheapest test: [Ash Maurya, Lean Canvas](https://leanstack.com/lean-canvas), [Eric Ries, The Lean Startup](https://theleanstartup.com)
- Testable criteria: [Bill Wake, INVEST](https://xp123.com/invest-in-good-stories-and-smart-tasks/), [Martin Fowler, Given When Then](https://martinfowler.com/bliki/GivenWhenThen.html)
- User flows and error wording: [Nielsen Norman Group](https://www.nngroup.com/articles/user-journeys-vs-user-flows/), [WCAG 2.2](https://www.w3.org/TR/WCAG22/)
- Behaviour, effort and habit: [BJ Fogg, Fogg Behavior Model](https://behaviormodel.org)
- Anthropic engineering posts on how to build agents:
  [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents),
  [How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system),
  [Effective context engineering for AI agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents),
  [Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents),
  [Harness design for long-running application development](https://www.anthropic.com/engineering/harness-design-long-running-apps).

The links were taken from each author's own pages. If one has moved, open an issue and we will fix it.

The sample idea (a neighbourhood tool library) is made up.

## Licence

MIT. Copyright (c) 2026 Eyes Closed. See `LICENSE`.
