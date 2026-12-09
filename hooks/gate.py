#!/usr/bin/env python3
"""eyesclosed-team gate: one entry point for every hook event and the helper subcommands.

Hook events: user-prompt, session-start, pre-tool, post-tool.
Subcommands: init, line, status, hash, rubric, check, selftest.

Fail closed: on a gated event (user-prompt, pre-tool) any error, a hang, a bad input or a bad process
file ends in exit 2 (refuse). Events that cannot block print a loud warning instead.
The gate never prints an allow or ask decision: it exits 2 or stays silent.
Standard library only. No network.
"""
import json
import os
import re
import signal
import sys

sys.dont_write_bytecode = True  # the plugin folder must stay free of compiled files (a release check fails on them)

NAME = "eyesclosed-team"
GATED = ("user-prompt", "pre-tool")
SOFT = ("session-start", "post-tool")
HOOK_ALARM_SECONDS = 8  # shorter than the timeout in hooks.json (10)


def say(msg):
    sys.stderr.write(f"{NAME}: {msg}\n")
    sys.stderr.flush()


def finish(code, ev):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.flush()
        except BaseException:  # a closed pipe must not turn a refusal (2) into a plain error (1)
            pass
    os._exit(code)


def main():
    argv = sys.argv[1:]
    ev = argv[0] if argv else ""
    gated = ev not in SOFT and ev not in CLI_NAMES

    def on_alarm(signum, frame):
        say("the gate took too long. " + ("Refusing, to be safe." if gated else "Skipped."))
        # a hook that cannot block says so and lets on (0); a helper subcommand that was cut short has not finished: 1
        finish(2 if gated else (0 if ev in SOFT else 1), ev)

    if hasattr(signal, "SIGALRM"):
        signal.signal(signal.SIGALRM, on_alarm)
        limit = HOOK_ALARM_SECONDS if ev in GATED + SOFT else 600
        try:  # the variable can only shorten the wait (tests use it)
            limit = max(1, min(limit, int(os.environ.get("EYESCLOSED_ALARM_SECONDS", limit))))
        except ValueError:
            pass
        signal.alarm(limit)
    try:
        code = run(ev, argv[1:])
    except SystemExit:
        raise
    except BaseException as e:  # fail closed
        from_fatal = type(e).__name__ in ("Fatal", "Refuse")
        msg = str(e) if from_fatal else f"internal error ({type(e).__name__}: {e})"
        if ev in GATED or (ev not in SOFT and ev not in CLI_NAMES):
            say("Blocked: " + msg)
            finish(2, ev)
        if ev in SOFT:
            warn(ev, "the gate is not working: " + msg + " Run /doctor.")
            finish(0, ev)
        say(msg)
        finish(1, ev)
    finish(code or 0, ev)


def warn(ev, msg):
    """Events that cannot block still say so loudly."""
    text = f"WARNING from {NAME}: {msg}"
    if ev == "post-tool":
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}}))
    else:
        print(text)
    say(msg)


def read_input():
    raw = sys.stdin.read()
    try:
        data = json.loads(raw)
    except ValueError:
        raise_fatal("the hook input is not JSON")
    if not isinstance(data, dict):
        raise_fatal("the hook input is not a JSON object")
    return data


def raise_fatal(msg):
    from gatelib.state import Fatal
    raise Fatal(msg)


CLI_NAMES = ("init", "line", "status", "hash", "rubric", "check", "selftest")


def run(ev, rest):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from gatelib import bashforms, cli, rules
    from gatelib import log as LG
    from gatelib import person
    from gatelib.state import (Fatal, Refuse, current_idea, find_root, load_process, opt, role_of)
    from gatelib.scan import find_secret

    if ev in CLI_NAMES:
        try:
            return cli.COMMANDS[ev](rest)
        except (Fatal, Refuse) as e:
            say(str(e))
            return 1

    if ev not in GATED + SOFT:
        raise Fatal(f"unknown event {ev!r}")
    data = read_input()
    root = find_root(data.get("cwd") if isinstance(data.get("cwd"), str) else None)
    if root is None and ev == "pre-tool":
        # a different cwd must not silence the gate for a write by absolute path into a project
        ti0 = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
        tp = ti0.get("file_path") or ti0.get("notebook_path")
        if isinstance(tp, str) and tp:
            d = os.path.dirname(os.path.realpath(os.path.expanduser(tp)))
            while d and not os.path.isdir(d) and d != os.path.dirname(d):
                d = os.path.dirname(d)
            root = find_root(d)
    if root is None and ev == "pre-tool" and data.get("tool_name") == "Bash":
        # a shell started outside the project (an extra folder was added): a path in the command that leads into a project
        ti0 = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
        for w in re.findall(r"(?:~|/)[^\s'\"`;|&<>()]*", str(ti0.get("command") or "")):
            d = os.path.realpath(os.path.expanduser(w))  # a folder itself (cd, git -C) or a file in one
            while d and not os.path.isdir(d) and d != os.path.dirname(d):
                d = os.path.dirname(d)
            root = find_root(d)
            if root is not None:
                break
    if root is None:
        return 0  # the project has not started a process: the plugin stays silent
    proc = load_process(root)  # Fatal here refuses every gated action (N9)
    try:
        idea = current_idea(root, proc)
    except Exception:
        idea = None

    if ev == "session-start":
        results = cli.selftest(root)
        bad = [m for ok, m in results if not ok]
        out = []
        if bad:
            out.append(f"WARNING from {NAME}: the gate has a problem: " + "; ".join(bad) + ". Run /doctor.")
        if idea is not None:
            out.append("Process status (built by script):")
            out.append(LG.write_status(root, idea).rstrip())
        else:
            out.append(f"{NAME} is on in this project. No open idea: run /start.")
        print("\n".join(out))
        return 0

    if ev == "post-tool":
        tool = data.get("tool_name")
        role = role_of(data)
        ti = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
        if tool == "Bash":  # the first word only: a command line can hold a token or a customer's text
            words = str(ti.get("command") or "").split()
            info = os.path.basename(words[0]) if words else ""
        else:
            info = str(ti.get("file_path") or ti.get("notebook_path") or "")[:200]
        if find_secret(info):
            info = "(redacted: looks like a secret)"
        LG.log_event(root, idea, event="tool", decision="allow", tool=tool, role=role or "main", target=info)
        if idea is not None:
            reopened = LG.detect_reopen(idea)
            if reopened:
                warn_ctx = f"Step(s) {', '.join(reopened)} changed after they were accepted. They are reopened and need a new review."
                print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": warn_ctx}}))
        return 0

    # gated events
    role = role_of(data)
    if ev == "user-prompt":
        prompt = data.get("prompt")
        if not isinstance(prompt, str):
            raise Fatal("the prompt is missing from the hook input")
        try:
            out = person.handle(root, proc, prompt)
        except Refuse as r:
            LG.log_event(root, idea, event="prompt", rule=r.rule, decision="refuse", why=r.msg[:200])
            say(r.msg)
            return 2
        if out:
            LG.log_event(root, idea, event="prompt", decision="recorded")
            print(out)
        return 0

    # pre-tool
    tool = data.get("tool_name")
    if not isinstance(tool, str) or not tool:
        raise Fatal("the tool name is missing from the hook input")
    try:
        if tool == "Bash":
            bashforms.check_bash(root, proc, data, role)
            bashforms.check_outbound_bash(root, proc, data, role)
            bashforms.issue_line_ticket(root, proc, data, role)  # only after every check allowed the call
        elif tool in rules.WRITE_TOOLS:
            rules.check_write(root, proc, data, role)
        elif tool.startswith("mcp__"):
            bashforms.check_outbound_tool(root, proc, data)
    except Refuse as r:
        soft = (not r.enforce_always) and (opt("gate_mode", "enforce") == "warn" or (r.rule == "W3" and rules.w3_soft()))
        if soft:
            LG.log_event(root, idea, event="tool", rule=r.rule, decision="would-refuse", tool=tool, role=role or "main", why=r.msg[:200])
            return 0
        LG.log_event(root, idea, event="tool", rule=r.rule, decision="refuse", tool=tool, role=role or "main", why=r.msg[:200])
        say(r.msg)
        return 2
    return 0


if __name__ == "__main__":
    main()
