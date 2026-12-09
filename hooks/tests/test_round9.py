"""Tests added with the first beta update (backend r8 findings and the live test): `python3 -m` fed from stdin, process
substitution given to an interpreter or shell, curl and wget output options in bundled or attached forms, an empty agent_type,
and the alarm that stays below the hook timeout on every event."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from helpers import Base, GATE, HOOKS, PLUGIN, NAME  # noqa: E402

CURL = "cu" + "rl"
WGET = "w" + "get"


class Round9(Base):
    def blocked(self, p, cmds, role=None, text=None):
        for cmd in cmds:
            with self.subTest(cmd=cmd):
                self.assertBlocked(p.bash(cmd, role=role), text)

    def allowed(self, p, cmds):
        for cmd in cmds:
            with self.subTest(cmd=cmd):
                self.assertAllowed(p.bash(cmd))

    def test_python_module_from_stdin_needs_the_short_list(self):
        p = self.project()
        mods = ["asyncio", "pickle -", "_pyrepl", "sqlite3", "turtledemo", "code", "pdb", "idlelib", "cProfile", "timeit",
                "pydoc", "doctest", "trace", "profile", "zipapp", "venv", "http.server", "unittest", "compileall"]
        cmds = []
        for m in mods:
            cmds += [f"echo 'print(1)' | python3 -m {m}", f"python3 -m {m} <<< 'print(1)'", f"python3 -m {m} < /tmp/ec-in",
                     f"cat /tmp/ec-in | python3 -Bm {m}", f"printf x | python3 -m{m.split()[0]}"]
        self.blocked(p, cmds, text="stdin")
        self.blocked(p, ["python3 -m asyncio <<EOF\nprint(1)\nEOF"], text="stdin")
        self.allowed(p, ["echo '{}' | python3 -m json.tool", "python3 -m json.tool <<< '{}'", "echo aGk= | python3 -m base64 -d",
                         "python3 -m json.tool /tmp/ec-in", "python3 -m pdb /tmp/ec-s.py", "python3 -m unittest discover",
                         "python3 -m asyncio --help"])

    def test_process_substitution_given_to_an_interpreter_or_shell(self):
        p = self.project()
        names = ["python3", "python", "python3.12", "node", "ruby", "perl", "php", "bash", "sh", "zsh", "dash", "ksh", "fish",
                 "source", ".", "env bash", "sudo sh", "exec bash", "timeout 5 python3"]
        cmds = []
        for n in names:
            cmds += [f"{n} <(echo 'print(1)')", f"{n} -x <(echo x)", f"{n} <(echo x) arg", f"echo hi | {n} <(echo x)",
                     f"{n} < <(echo x)"]
        self.blocked(p, cmds)
        self.allowed(p, ["diff <(echo a) <(echo b)", "cat <(echo a)", "echo hi", "python3 /tmp/ec-s.py", "source /tmp/ec-s.sh"])

    def test_transfer_output_options_in_every_form(self):
        p = self.project()
        w = "ideas/demo/reviews.md"
        cmds = []
        for c in (CURL,):
            cmds += [f"{c} -o {w} http://example.com", f"{c} -o{w} http://example.com", f"{c} -so {w} http://example.com",
                     f"{c} -sSLo {w} http://example.com", f"{c} -sSLo{w} http://example.com", f"{c} --output {w} http://example.com",
                     f"{c} --output={w} http://example.com", f"{c} --out {w} http://example.com", f"{c} --outp={w} http://example.com",
                     f"{c} -D {w} http://example.com", f"{c} -sD{w} http://example.com", f"{c} --dump-header {w} http://example.com",
                     f"{c} --dump={w} http://example.com", f"{c} -c {w} http://example.com", f"{c} --cookie-jar={w} http://example.com",
                     f"{c} --stderr {w} http://example.com", f"{c} --trace {w} http://example.com",
                     f"{c} --trace-ascii={w} http://example.com", f"{c} --libcurl {w} http://example.com"]
        cmds += [f"{WGET} -O {w} http://example.com", f"{WGET} -O{w} http://example.com", f"{WGET} -qO {w} http://example.com",
                 f"{WGET} -qO{w} http://example.com", f"{WGET} --output-document {w} http://example.com",
                 f"{WGET} --output-document={w} http://example.com", f"{WGET} --output-doc={w} http://example.com",
                 f"{WGET} -o {w} http://example.com", f"{WGET} -a{w} http://example.com", f"{WGET} --output-file={w} http://example.com",
                 f"{WGET} -P process http://example.com", f"{WGET} --directory-prefix=process http://example.com",
                 f"{WGET} --save-cookies {w} http://example.com"]
        self.blocked(p, cmds)
        self.allowed(p, [f"{CURL} -sSL -o /tmp/ec-out http://example.com", f"{CURL} -so /tmp/ec-out http://example.com",
                         f"{CURL} -o- http://example.com", f"{CURL} -sS -H 'X-A: b' http://example.com",
                         f"{WGET} -qO /tmp/ec-out http://example.com", f"{WGET} -O - http://example.com",
                         f"{CURL} --cookie a=b http://example.com"])

    def test_an_empty_agent_type_is_the_main_session_never_a_role(self):
        p = self.project()
        # the platform can send agent_type "" (a SubagentStop during compact). It must not count as a role.
        from gatelib.state import role_of
        self.assertIsNone(role_of({"agent_type": ""}))
        self.assertIsNone(role_of({}))
        self.assertEqual(role_of({"agent_type": NAME + ":reviewer"}), "reviewer")
        self.assertTrue(role_of({"agent_type": NAME + ":"}) != "reviewer")
        self.assertTrue((role_of({"agent_type": NAME + ":"}) or "x") in ("", "x"))
        cmd = f"python3 {GATE} line PASS 3 --by reviewer --why fine"
        for t in ("", None):
            with self.subTest(agent_type=t):
                d = {"tool_name": "Bash", "tool_input": {"command": cmd}}
                if t is not None:
                    d["agent_type"] = t
                self.assertBlocked(p.hook("pre-tool", d), "main session")
        d = {"tool_name": "Write", "agent_type": "", "tool_input": {"file_path": str(p.root / "process" / "x.json"), "content": "x"}}
        self.assertBlocked(p.hook("pre-tool", d))

    def test_python_module_check_skips_option_values(self):
        p = self.project()
        self.blocked(p, [
            "echo x | python3 -W ignore -m asyncio", "python3 -W ignore -m asyncio <<< 'x'", "python3 -W ignore -m code < f",
            "echo x | python3 -X dev -m pickle -", "echo x | python3 -W error -m asyncio", "echo x | python3 -X utf8 -m asyncio",
            "echo x | python3 -BW ignore -m asyncio", "echo x | python3 -W ignore -Bm asyncio",
        ], text="-m")
        self.allowed(p, ["echo '{}' | python3 -W ignore -m json.tool", "echo x | python3 -X dev -m base64"])

    def test_process_substitution_first_does_not_hide_the_write_target(self):
        p = self.project()
        self.blocked(p, [
            "cp <(echo x) process/p", "cp <(echo x) ideas/demo/reviews.md", "cp <(echo x) hooks/gate.py",
            "cp -f <(echo x) process/p", "cp f <(echo x) process/p", "mv <(echo x) process/p", "install <(echo x) process/p",
            "rm <(echo x) process/process.json", "truncate -s 0 <(echo x) process/process.json",
            "git checkout <(echo x) -- process", "cp <(echo x) <(echo y) process/p", "cp <(cat <(echo x)) process/p",
            "cp <(echo x) process/p; true", "cat <(echo x) | tee process/p",
        ])
        self.blocked(p, ["cp <(echo x > process/p) /tmp/y", "cat <(echo x > process/p)"])
        self.allowed(p, ["cat <(echo a)", "diff <(echo a) <(echo b)", "cp <(echo x) /tmp/y", "echo x > >(cat) ; echo y"])

    def test_wget_wgetrc_commands_and_body_data(self):
        p = self.project()
        self.blocked(p, [
            f"{WGET} -e dir_prefix=process http://x.test/", f"{WGET} -e logfile=process/x http://x.test/",
            f"{WGET} -edir_prefix=process http://x.test/", f"{WGET} --execute dir_prefix=process http://x.test/",
            f"{WGET} --execute=logfile=process/x http://x.test/", f"{WGET} -qe dir_prefix=process http://x.test/",
        ])
        self.blocked(p, [f"{WGET} --body-data x http://x.test/", f"{WGET} --body-file f http://x.test/"], text="body")
        self.allowed(p, [f"{WGET} -e robots=off -O - http://x.test/"])

    def test_alarm_is_below_the_hook_timeout_on_every_event(self):
        import gate
        h = json.loads((PLUGIN / "hooks" / "hooks.json").read_text())["hooks"]
        names = {"user-prompt": "UserPromptSubmit", "session-start": "SessionStart", "pre-tool": "PreToolUse", "post-tool": "PostToolUse"}
        self.assertEqual(set(names), set(gate.GATED + gate.SOFT))
        self.assertEqual(set(names.values()), set(h))
        for ev, hook_name in names.items():
            for g in h[hook_name]:
                for x in g["hooks"]:
                    with self.subTest(event=ev):
                        self.assertIn(f'gate.py" {ev}', x["command"])
                        self.assertLess(gate.HOOK_ALARM_SECONDS, x["timeout"])

    def test_overrun_on_each_event(self):
        for ev, want in (("user-prompt", 2), ("pre-tool", 2), ("session-start", 0), ("post-tool", 0)):
            with self.subTest(event=ev):
                script = (
                    "import sys, time\n"
                    f"sys.argv = ['gate.py', {ev!r}]\n"
                    f"sys.path.insert(0, {str(HOOKS)!r})\n"
                    "import gate\n"
                    "gate.HOOK_ALARM_SECONDS = 1\n"
                    "def slow(*a, **k): time.sleep(30)\n"
                    "gate.run = slow\n"
                    "gate.main()\n"
                )
                r = subprocess.run([sys.executable, "-B", "-c", script], capture_output=True, text=True, input="{}", timeout=20)
                self.assertEqual(r.returncode, want)


if __name__ == "__main__":
    unittest.main()
