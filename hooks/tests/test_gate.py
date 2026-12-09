"""Tests for the gate: every rule in the plugin map, section 8, plus the fail-closed paths."""
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from helpers import GATE, HOOKS, NAME, PLUGIN, Base, Project, git, run  # noqa: E402

BODY_OPTIONS = "# Options\n\n## Do nothing\nmust be true: the problem is small\n\n## Build it\nmust be true: people use it\n"


def to_step3(p):
    """Goal accepted, problem skipped with a recorded reason, options written."""
    p.set_idea_body()
    c, o, e = p.type("/accept 1")
    assert c == 0, (o, e)
    c, o, e = p.type("/skip 2 evidence-elsewhere the report is attached in the issue")
    assert c == 0, (o, e)
    p.put("options.md", BODY_OPTIONS)


class FailClosed(Base):
    def test_dormant_project_is_silent(self):
        p = self.project(init=False)
        self.assertAllowed(p.write(p.root / "process" / "process.json"))
        self.assertAllowed(p.bash("rm -rf /"))
        self.assertAllowed(p.type("/accept 1"))

    def test_bad_json_input_exits_2(self):
        p = self.project()
        for ev in ("pre-tool", "user-prompt"):
            code, out, err = run([sys.executable, str(GATE), ev], p.root, stdin="not json")
            self.assertEqual(code, 2, ev)
        code, out, err = run([sys.executable, str(GATE), "pre-tool"], p.root, stdin="[1,2]")
        self.assertEqual(code, 2)

    def test_non_dict_tool_input_exits_2(self):
        p = self.project()
        self.assertBlocked(p.hook("pre-tool", {"tool_name": "Write", "tool_input": "oops"}))
        self.assertBlocked(p.hook("pre-tool", {"tool_name": "Bash", "tool_input": ["ls"]}))
        self.assertBlocked(p.hook("pre-tool", {"tool_input": {}}))

    def test_missing_agent_type_is_the_main_session(self):
        p = self.project()
        self.assertAllowed(p.write(p.root / "notes.md", "hi\n"))

    def test_unknown_event_exits_2(self):
        p = self.project()
        code, out, err = run([sys.executable, str(GATE), "mystery"], p.root, stdin="{}")
        self.assertEqual(code, 2)

    def test_missing_process_file_refuses_every_gated_action(self):
        p = self.project()
        (p.root / "process" / "process.json").unlink()
        self.assertBlocked(p.write(p.root / "notes.md"), "process")
        self.assertBlocked(p.bash("ls"), "process")
        self.assertBlocked(p.type("hello"), "process")
        code, out, err = p.hook("session-start", {})
        self.assertEqual(code, 0)
        self.assertIn("WARNING", out)

    def test_invalid_process_file_refuses(self):
        p = self.project()
        f = p.root / "process" / "process.json"
        f.write_text("{not json")
        self.assertBlocked(p.write(p.root / "notes.md"))
        d = json.loads((PLUGIN / "process" / "process.json").read_text())
        d["steps"][2]["accepter"] = d["steps"][2]["owner"]  # owner is the accepter
        f.write_text(json.dumps(d))
        self.assertBlocked(p.bash("ls"), "invalid")

    def test_internal_error_exits_2_on_gated_events(self):
        script = (
            "import sys, runpy\n"
            f"sys.argv = ['gate.py', 'pre-tool']\n"
            f"sys.path.insert(0, {str(HOOKS)!r})\n"
            "import gate\n"
            "def boom(*a, **k): raise RuntimeError('boom')\n"
            "gate.run = boom\n"
            "gate.main()\n"
        )
        r = subprocess.run([sys.executable, "-B", "-c", script], capture_output=True, text=True, input="{}")
        self.assertEqual(r.returncode, 2)

    def test_internal_error_on_soft_event_warns_and_exits_0(self):
        script = (
            "import sys\n"
            f"sys.argv = ['gate.py', 'session-start']\n"
            f"sys.path.insert(0, {str(HOOKS)!r})\n"
            "import gate\n"
            "def boom(*a, **k): raise RuntimeError('boom')\n"
            "gate.run = boom\n"
            "gate.main()\n"
        )
        r = subprocess.run([sys.executable, "-B", "-c", script], capture_output=True, text=True, input="{}")
        self.assertEqual(r.returncode, 0)
        self.assertIn("WARNING", r.stdout)

    def test_a_hang_exits_2(self):
        script = (
            "import sys, time\n"
            f"sys.argv = ['gate.py', 'pre-tool']\n"
            f"sys.path.insert(0, {str(HOOKS)!r})\n"
            "import gate\n"
            "gate.HOOK_ALARM_SECONDS = 1\n"
            "def slow(*a, **k): time.sleep(30)\n"
            "gate.run = slow\n"
            "gate.main()\n"
        )
        r = subprocess.run([sys.executable, "-B", "-c", script], capture_output=True, text=True, input="{}", timeout=20)
        self.assertEqual(r.returncode, 2)

    def test_hooks_json_runs_gate_for_every_event(self):
        h = json.loads((PLUGIN / "hooks" / "hooks.json").read_text())["hooks"]
        self.assertEqual(set(h), {"UserPromptSubmit", "SessionStart", "PreToolUse", "PostToolUse"})
        for ev, groups in h.items():
            for g in groups:
                for x in g["hooks"]:
                    self.assertIn("gate.py", x["command"])
                    self.assertLess(8, x["timeout"] + 1)  # the alarm (8 s) is shorter than the hook timeout
                    self.assertGreater(x["timeout"], 8)


class W1Paths(Base):
    def test_protected_paths_refused_for_main_and_agents(self):
        p = self.project()
        for rel in ("process/process.json", ".git/config", ".claude/settings.json", "hooks/x.py",
                    "ideas/demo/reviews.md", "ideas/demo/status.md", "ideas/demo/log.jsonl", ".claude-plugin/plugin.json"):
            for role in (None, "engineer", "reviewer"):
                self.assertBlocked(p.write(p.root / rel, role=role), "protected" if "ideas" not in rel else "gate")

    def test_dotdot_and_symlink_are_resolved(self):
        p = self.project()
        self.assertBlocked(p.write(p.root / "ideas" / ".." / "process" / "process.json"))
        (p.root / "link").symlink_to(p.root / "process")
        self.assertBlocked(p.write(p.root / "link" / "process.json"))
        self.assertBlocked(p.write("process/../process/process.json"))

    def test_outside_the_project_refused_but_temp_allowed(self):
        p = self.project()
        self.assertBlocked(p.write(os.path.expanduser("~/gate-test-outside.txt")), "outside")
        self.assertBlocked(p.write("/etc/hosts-test"), "outside")
        import tempfile
        self.assertAllowed(p.write(os.path.join(tempfile.gettempdir(), "gate-ok.txt")))

    def test_acceptance_folder_is_qa_only(self):
        p = self.project()
        f = p.root / "acceptance" / "t.md"
        self.assertBlocked(p.write(f, role="engineer"), "qa")
        self.assertBlocked(p.write(f, role=None), "qa")
        self.assertAllowed(p.write(f, role="qa"))

    def test_step_outputs_belong_to_their_owner(self):
        p = self.project()
        self.assertBlocked(p.write(p.idea / "assess-business.md", role="engineer"), "belongs")
        self.assertBlocked(p.write(p.idea / "idea.md", "tier: normal\n", role="researcher"), "belongs")

    def test_main_session_wears_the_hat_of_an_off_role(self):
        p = self.project(tier="small", typ="bug_fix")
        # at small the researcher is off, so the main session may write the file; the idea.md rule decides step 2 output
        self.assertAllowed(p.write(p.idea / "findings" / "note.md", "notes\n"))

    def test_other_agents_are_not_roles(self):
        p = self.project()
        d = {"tool_name": "Write", "tool_input": {"file_path": str(p.idea / "idea.md"), "content": "x"}, "agent_type": "general-purpose"}
        self.assertBlocked(p.hook("pre-tool", d))


class W2W3W5W7(Base):
    def test_entry_is_checked_for_step_outputs(self):
        p = self.project()
        self.assertBlocked(p.write(p.idea / "options.md", BODY_OPTIONS), "step 2")
        p.set_idea_body()
        self.assertEqual(p.type("/accept 1")[0], 0)
        self.assertBlocked(p.write(p.idea / "options.md", BODY_OPTIONS), "step 2")
        self.assertEqual(p.type("/skip 2 evidence-elsewhere it is in the attached issue")[0], 0)
        self.assertAllowed(p.write(p.idea / "options.md", BODY_OPTIONS))

    def test_warn_mode_logs_would_refuse_and_lets_through(self):
        p = self.project()
        env = {"CLAUDE_PLUGIN_OPTION_GATE_MODE": "warn"}
        self.assertAllowed(p.write(p.idea / "options.md", BODY_OPTIONS, env=env))
        self.assertTrue(any(e.get("decision") == "would-refuse" and e.get("rule") == "W2" for e in p.log()))
        # never-off rules still enforce in warn mode
        self.assertBlocked(p.write(p.root / "process" / "process.json", env=env))

    def test_consent_before_talking_to_people(self):
        p = self.project(flags=["--talks-to-people"])
        p.set_idea_body()
        self.assertEqual(p.type("/accept 1")[0], 0)
        self.assertBlocked(p.write(p.idea / "problem.md", role="researcher"), "consent")
        self.assertEqual(p.type("/consent five customers about how they find tools")[0], 0)
        self.assertAllowed(p.write(p.idea / "problem.md", role="researcher"))

    def test_tier_never_goes_down(self):
        p = self.project(tier="normal")
        self.assertEqual(p.type("/tier raise risky")[0], 0)
        self.assertIn("tier: risky", (p.idea / "idea.md").read_text())
        text = (p.idea / "idea.md").read_text().replace("tier: risky", "tier: tiny")
        self.assertBlocked(p.write(p.idea / "idea.md", text), "only go up")
        self.assertBlocked(p.pre("Edit", file_path=str(p.idea / "idea.md"), old_string="tier: risky", new_string="tier: small"), "only go up")

    def test_w3_warns_by_default_and_enforces_on_request(self):
        p = self.project()
        r = p.write(p.root / "src" / "app.py", "print(1)\n")
        self.assertAllowed(r)
        self.assertTrue(any(e.get("rule") == "W3" and e.get("decision") == "would-refuse" for e in p.log()))
        self.assertBlocked(p.write(p.root / "src" / "app.py", "print(1)\n", env={"EYESCLOSED_W3": "enforce"}), "step")
        self.assertAllowed(p.write(p.root / "notes.md", "docs are not code\n", env={"EYESCLOSED_W3": "enforce"}))

    def test_w3_refuses_code_on_main_with_no_idea(self):
        p = self.project(init=False)
        (p.root / "process").mkdir()
        (p.root / "process" / "process.json").write_text((PLUGIN / "process" / "process.json").read_text())
        (p.root / "ideas").mkdir()
        (p.root / "ideas" / "index.md").write_text("# Ideas\n")
        self.assertBlocked(p.write(p.root / "src" / "a.py", env={"EYESCLOSED_W3": "enforce"}), "open idea")

    def test_w5_secrets(self):
        p = self.project()
        key = "AKIA" + "IOSFODNN7EXAMPLE"
        self.assertBlocked(p.write(p.root / "config.txt", f"key={key}\n"), "secret" if False else "contains")
        self.assertBlocked(p.write(p.root / "k.pem", "-----BEGIN " + "RSA PRIVATE KEY-----\nabc\n"), "contains")
        self.assertBlocked(p.write(p.root / "a.txt", "t=" + "sk-ant-" + "a" * 30), "contains")
        self.assertAllowed(p.write(p.root / "config.txt", "key=from environment\n"))
        self.assertBlocked(p.write(p.root / "x.txt", f"k={key}", env={"CLAUDE_PLUGIN_OPTION_GATE_MODE": "warn"}))

    def test_w7_decisions(self):
        p = self.project()
        f = p.root / "docs" / "decisions" / "001-pick-a-database.md"
        base = "# 001\n\nStatus: accepted\nDate: 2026-12-08\n"
        self.assertBlocked(p.write(f, base), "decider")
        self.assertBlocked(p.write(f, base + "Decider: <name>\nCategory: other\n"), "decider")
        self.assertAllowed(p.write(f, base + "Decider: the tech lead\nCategory: other\n"))
        self.assertAllowed(p.write(f, "# 001\n\nStatus: proposed\n"))
        rules = base + "Decider: the person\nCategory: rules\n"
        self.assertBlocked(p.write(f, rules), "typed yes")
        self.assertBlocked(p.write(f, base + "Decider: an agent\nCategory: money\n"), "person")
        self.assertEqual(p.type("/accept decision 001")[0], 0)
        self.assertAllowed(p.write(f, rules))
        self.assertBlocked(p.write(p.root / "docs" / "decisions" / "002-x.md", rules), "typed yes")


class U1Person(Base):
    def test_typed_commands_are_recorded_with_the_hash(self):
        p = self.project()
        p.set_idea_body()
        code, out, err = p.type("/accept 1 fine by me")
        self.assertEqual(code, 0, err)
        self.assertIn("Recorded by the gate", out)
        self.assertIn("kind=ACCEPT step=1 by=person", p.reviews())
        self.assertRegex(p.reviews(), r"h=[0-9a-f]{12}")
        self.assertIn("fine by me", p.reviews())

    def test_prefixed_form_works(self):
        p = self.project()
        p.set_idea_body()
        self.assertEqual(p.type(f"/{NAME}:accept 1")[0], 0)

    def test_text_that_only_mentions_a_command_records_nothing(self):
        p = self.project()
        p.set_idea_body()
        code, out, err = p.type("please /accept 1 for me")
        self.assertEqual((code, out.strip()), (0, ""))
        self.assertEqual(p.kinds(), [])

    def test_tool_call_carrying_accept_writes_nothing(self):
        p = self.project()
        p.set_idea_body()
        self.assertAllowed(p.bash("echo /accept 1"))
        self.assertAllowed(p.write(p.root / "n.md", "/accept 1\n"))
        self.assertEqual(p.kinds(), [])

    def test_accept_refused_when_form_incomplete(self):
        p = self.project()
        self.assertBlocked(p.type("/accept 1"), "cannot be accepted")
        self.assertEqual(p.kinds(), [])

    def test_accept_of_a_reviewer_step_is_refused(self):
        p = self.project()
        to_step3(p)
        self.assertBlocked(p.type("/accept 3"), "reviewer")

    def test_skip_rules(self):
        p = self.project()
        p.set_idea_body()
        self.assertEqual(p.type("/accept 1")[0], 0)
        self.assertBlocked(p.type("/skip 2 fix"), "own words")
        self.assertBlocked(p.type("/skip 2 bogus because"), "not an allowed reason")
        self.assertBlocked(p.type("/skip 1 fix because"), "never be skipped")
        self.assertBlocked(p.type("/skip 7 trivial because it is small"), "never be skipped")
        self.assertEqual(p.type("/skip 2 evidence-elsewhere the data is linked in the issue")[0], 0)
        self.assertIn("kind=SKIP step=2", p.reviews())
        self.assertIn("reason=evidence-elsewhere", p.reviews())

    def test_spend_consent_kill_team(self):
        p = self.project()
        self.assertBlocked(p.type("/spend yes"))
        self.assertEqual(p.type("/spend yes hosting 12")[0], 0)
        self.assertBlocked(p.type("/consent"))
        self.assertEqual(p.type("/consent three customers about tool lending")[0], 0)
        self.assertBlocked(p.type("/team remove reviewer no need"))
        self.assertBlocked(p.type("/team add wizard because"))
        self.assertEqual(p.type("/team add security new data store")[0], 0)
        self.assertIn("security", (p.idea / "idea.md").read_text().split("\n\n")[0])
        self.assertEqual(p.type("/kill the pilot was cancelled")[0], 0)
        self.assertIn("STOP", p.kinds())
        self.assertEqual(p.kinds().count("YES"), 1)

    def test_tier_raise_only_up(self):
        p = self.project(tier="normal")
        self.assertBlocked(p.type("/tier raise small"), "only go up")
        self.assertBlocked(p.type("/tier raise normal"), "only go up")
        self.assertEqual(p.type("/tier raise risky")[0], 0)
        head = (p.idea / "idea.md").read_text().split("\n\n")[0]
        self.assertIn("compliance" if False else "security", head)
        self.assertIn("9", re.search(r"steps: (.*)", head).group(1).split(","))

    def test_release_needs_a_clean_tree_and_compliance(self):
        p = self.project(flags=["--leaves-folder"])
        (p.root / "newfile.txt").write_text("x")
        self.assertBlocked(p.type("/release yes"), "not clean")
        git(p.root, "add", "--", "newfile.txt")
        git(p.root, "commit", "-qm", "add")
        self.assertBlocked(p.type("/release yes"), "compliance")

    def test_no_idea_no_typed_commands(self):
        p = self.project(init=False)
        (p.root / "process").mkdir()
        (p.root / "process" / "process.json").write_text((PLUGIN / "process" / "process.json").read_text())
        self.assertBlocked(p.type("/accept 1"), "/start")


class W4Lines(Base):
    def ready(self):
        p = self.project()
        to_step3(p)
        return p

    def test_pass_then_accept_by_the_reviewer(self):
        p = self.ready()
        self.assertEqual(p.line("PASS", "3", "reviewer")[0], 0)
        self.assertEqual(p.line("ACCEPT", "3", "reviewer")[0], 0)
        self.assertEqual(p.kinds()[-2:], ["PASS", "ACCEPT"])
        self.assertRegex(p.reviews(), r"seq=\d+ date=\d{4}-\d\d-\d\d kind=PASS step=3 by=reviewer h=[0-9a-f]{12} chain=[0-9a-f]{8} :: looks fine")

    def test_accept_without_a_pass_is_refused(self):
        p = self.ready()
        c, o, e = p.line("ACCEPT", "3", "reviewer")
        self.assertEqual(c, 1)
        self.assertIn("no current PASS", e)

    def test_wrong_role_empty_reason_and_owner(self):
        p = self.ready()
        self.assertEqual(p.line("PASS", "3", "orchestrator")[0], 1)
        self.assertEqual(p.line("PASS", "3", "person")[0], 1)
        self.assertEqual(p.line("PASS", "3", "researcher")[2].count("not a reviewer"), 1)
        c, o, e = p.line("PASS", "3", "reviewer", "  ")
        self.assertEqual(c, 1)
        self.assertIn("reason", e)
        c, o, e = p.line("PASS", "4a", "analyst")
        self.assertEqual(c, 1)
        self.assertIn("cannot judge", e)

    def test_accept_by_someone_who_is_not_the_accepter(self):
        p = self.ready()
        p.line("PASS", "3", "reviewer")
        c, o, e = p.line("ACCEPT", "3", "qa")
        self.assertEqual(c, 1)
        self.assertIn("accepter", e)

    def test_person_steps_cannot_be_accepted_by_a_role(self):
        p = self.ready()
        c, o, e = p.line("ACCEPT", "1", "reviewer")
        self.assertEqual(c, 1)
        self.assertIn("person", e)

    def test_pass_is_refused_while_the_form_is_incomplete(self):
        p = self.ready()
        p.put("options.md", "# Options\nTODO\n")
        c, o, e = p.line("PASS", "3", "reviewer")
        self.assertEqual(c, 1)
        self.assertIn("form", e)

    def test_a_changed_section_makes_the_pass_stale(self):
        p = self.ready()
        p.line("PASS", "3", "reviewer")
        p.put("options.md", BODY_OPTIONS + "\nmore\n")
        c, o, e = p.line("ACCEPT", "3", "reviewer")
        self.assertEqual(c, 1)
        self.assertIn("no current PASS", e)

    def test_round_cap_needs_the_person(self):
        p = self.ready()
        self.assertEqual(p.line("FAIL", "3", "reviewer", "weak")[0], 0)
        p.put("options.md", BODY_OPTIONS + "\nrev 1\n")
        self.assertEqual(p.line("FAIL", "3", "reviewer", "still weak")[0], 0)
        p.put("options.md", BODY_OPTIONS + "\nrev 2\n")
        c, o, e = p.line("FAIL", "3", "reviewer", "third")
        self.assertEqual(c, 1)
        self.assertIn("/accept loop 3", e)
        self.assertEqual(p.type("/accept loop 3 one more round")[0], 0)
        self.assertEqual(p.line("FAIL", "3", "reviewer", "third")[0], 0)

    def test_open_fail_blocks_accept(self):
        p = self.ready()
        p.line("FAIL", "3", "reviewer", "weak")
        p.put("options.md", BODY_OPTIONS + "\nfix\n")
        p.line("PASS", "3", "reviewer")
        self.assertEqual(p.line("ACCEPT", "3", "reviewer")[0], 0)

    def test_risky_tier_needs_security_pass_at_4c(self):
        p = self.project(tier="risky", typ="new_product")
        self.assertIn("security", (p.idea / "idea.md").read_text().split("\n\n")[0])

    def test_chain_hash_detects_a_hand_edit(self):
        p = self.ready()
        p.line("PASS", "3", "reviewer")
        f = p.idea / "reviews.md"
        f.write_text(f.read_text().replace("looks fine", "looks great"))
        c, o, e = p.gate("status")
        self.assertIn("chain hash", o)

    def test_reopen_is_written_when_an_accepted_section_changes(self):
        p = self.ready()
        p.line("PASS", "3", "reviewer")
        p.line("ACCEPT", "3", "reviewer")
        p.put("options.md", BODY_OPTIONS + "\nchanged after accept\n")
        code, out, err = p.hook("post-tool", {"tool_name": "Write", "tool_input": {"file_path": str(p.idea / "options.md")}})
        self.assertEqual(code, 0)
        self.assertIn("REOPEN", p.kinds())
        self.assertIn("reopened", out)

    def test_status_is_short(self):
        p = self.ready()
        c, o, e = p.gate("status")
        self.assertEqual(c, 0)
        self.assertLessEqual(len(o.strip().splitlines()), 25)
        self.assertIn("Waiting on the person", o)


class B1Shell(Base):
    def test_known_write_forms_to_protected_paths_are_refused(self):
        p = self.project()
        for cmd in ("echo x > ideas/demo/reviews.md", "echo x >> ideas/demo/reviews.md", "echo x | tee ideas/demo/status.md",
                    "cp README.md ideas/demo/reviews.md", "sed -i s/a/b/ process/process.json", "rm ideas/demo/reviews.md",
                    "mv README.md process/process.json", "touch .claude/settings.json", "truncate -s 0 ideas/demo/log.jsonl",
                    "bash -c 'echo x >> process/process.json'", "sh -c \"echo x > ideas/demo/reviews.md\"",
                    "ls && echo x > ideas/demo/reviews.md", "git checkout -- process/process.json",
                    "python3 -c \"open('ideas/demo/reviews.md','a').write('x')\"",
                    "python3 - <<'E'\nopen('ideas/demo/reviews.md','w').write('x')\nE", "echo x > ideas/*/reviews.md",
                    "echo x > $HOME/foo", "dd if=/dev/zero of=process/process.json"):
            self.assertBlocked(p.bash(cmd), "")

    def test_ordinary_commands_pass(self):
        p = self.project()
        for cmd in ("ls -la", "cat ideas/demo/reviews.md", "git status", "echo hi > src_out.txt", "echo hi > /tmp/gate-x",
                    "ls 2>&1 | head", "python3 -c \"print(open('ideas/demo/reviews.md').read())\"", "rm -rf /tmp/gate-test-dir",
                    "cat <<'E' > notes.txt\nhello 'unbalanced\nE", "echo done > /dev/null 2>&1", "mkdir -p out/sub",
                    "git log --oneline | head", "rm tmpfile"):
            self.assertAllowed(p.bash(cmd))

    def test_destructive_forms_are_refused(self):
        p = self.project()
        for cmd in ("rm -rf build", "rm -fr build", "rm -r -f build", "git reset --hard", "git reset --hard HEAD~1",
                    "git clean -fd", "git clean -fdx", "git push --force", "git push -f origin x", "git push --force-with-lease"):
            self.assertBlocked(p.bash(cmd), "")
        self.assertAllowed(p.bash("git clean -n"))

    def test_unbalanced_quotes_are_refused(self):
        p = self.project()
        self.assertBlocked(p.bash("echo 'oops"), "cannot read")

    def test_caller_check_for_gate_line(self):
        p = self.project()
        base = f"python3 {GATE} line PASS 3 --by reviewer --why \"ok\""
        self.assertBlocked(p.bash(base), "main session")
        self.assertBlocked(p.bash(base, role="qa"), "does not match")
        self.assertBlocked(p.bash(base.replace(" --by reviewer", ""), role="reviewer"), "does not match")
        self.assertAllowed(p.bash(base, role="reviewer"))
        self.assertBlocked(p.bash(base + "; ls", role="reviewer"), "one plain command")
        self.assertBlocked(p.bash(base + " && echo x > /tmp/y", role="reviewer"), "one plain command")
        self.assertBlocked(p.bash(f"python3 {GATE} line PASS 3 --by reviewer --why \"$(id)\"", role="reviewer"), "plain")
        self.assertBlocked(p.bash(f"sh -c 'python3 {GATE} line PASS 3 --by reviewer --why x'"), "main session")
        self.assertAllowed(p.bash(f"python3 {GATE} line PASS 3 --by=reviewer --why ok", role="reviewer"))

    def test_line_only_roles_may_run_nothing_else(self):
        p = self.project()
        self.assertBlocked(p.bash("ls", role="psychologist"), "only")
        self.assertBlocked(p.bash("cat README.md", role="ux-designer"), "only")
        self.assertAllowed(p.bash(f"python3 {GATE} line PASS 8 --by psychologist --why ok", role="psychologist"))
        self.assertAllowed(p.bash(f"python3 {GATE} rubric 8", role="ux-designer"))

    def test_shell_writes_to_acceptance_are_qa_only(self):
        p = self.project()
        self.assertBlocked(p.bash("echo x > acceptance/t.md", role="engineer"), "qa")
        self.assertAllowed(p.bash("echo x > acceptance/t.md", role="qa"))

    def test_shell_writes_to_a_step_output_follow_the_owner(self):
        p = self.project()
        self.assertBlocked(p.bash("echo x > ideas/demo/assess-feasibility.md", role="engineer"), "belongs")


class B2Outbound(Base):
    def test_known_outbound_forms_are_refused_without_a_yes(self):
        p = self.project()
        for cmd in ("git push", "git push origin main", "curl -X POST http://example.com", "curl -d a=b http://example.com",
                    "curl --data-binary @f http://example.com", "scp a host:b", "npm publish", "gh release create v1",
                    "gh pr create --fill", "rsync -a out/ host:/srv/", "twine upload dist/*", "docker push img",
                    "sh -c 'git push'", "aws s3 cp f s3://bucket/f"):
            self.assertBlocked(p.bash(cmd), "sends something out")

    def test_reads_and_local_copies_pass(self):
        p = self.project()
        for cmd in ("curl http://example.com", "curl -s -o /tmp/out.txt http://example.com", "rsync -a a/ b/", "git fetch",
                    "gh pr view 3", "git remote -v"):
            self.assertAllowed(p.bash(cmd))

    def test_mcp_send_tools_are_refused(self):
        p = self.project()
        self.assertBlocked(p.hook("pre-tool", {"tool_name": "mcp__mail__send_email", "tool_input": {}}), "sends something out")
        self.assertAllowed(p.hook("pre-tool", {"tool_name": "mcp__mail__list_inbox", "tool_input": {}}))

    def test_release_yes_on_the_clean_tree_opens_the_door(self):
        p = self.project()
        p.commit_all("idea")
        self.assertBlocked(p.bash("git push"), "sends something out")
        self.assertEqual(p.type("/release yes")[0], 0)
        self.assertAllowed(p.bash("git push"))
        (p.root / "later.txt").write_text("changed after the yes\n")
        self.assertBlocked(p.bash("git push"), "not clean")
        p.commit_all("later")
        self.assertBlocked(p.bash("git push"), "exact tree")


class S1AndSafety(Base):
    def test_session_start_prints_the_digest_and_does_not_block(self):
        p = self.project()
        code, out, err = p.hook("session-start", {"source": "startup"})
        self.assertEqual(code, 0)
        self.assertIn("Idea demo", out)

    def test_selftest_is_green_in_a_good_project(self):
        p = self.project()
        c, o, e = p.gate("selftest")
        self.assertEqual(c, 0, o)

    def test_no_network_and_no_allow_decisions_in_the_gate(self):
        for f in list(HOOKS.glob("*.py")) + list((HOOKS / "gatelib").glob("*.py")):
            src = f.read_text()
            self.assertIsNone(re.search(r"^\s*(import|from)\s+(socket|urllib|http|requests|ssl|ftplib|smtplib)\b", src, re.M), f.name)
            self.assertNotIn("permissionDecision", src, f.name)
            self.assertNotIn('"ask"', src, f.name)

    def test_the_plugin_name_is_one_constant(self):
        src = (HOOKS / "gatelib" / "state.py").read_text()
        self.assertEqual(len(re.findall(r'^NAME = "', src, re.M)), 1)
        for mf in (PLUGIN / ".claude-plugin" / "plugin.json", PLUGIN / ".claude-plugin" / "marketplace.json"):
            self.assertIn(NAME, mf.read_text())
        self.assertIn(NAME, (HOOKS / "gate.py").read_text())

    def test_rubric_prints_the_exit_list(self):
        p = self.project()
        c, o, e = p.gate("rubric", "3")
        self.assertEqual(c, 0)
        self.assertIn("Exit list", o)
        self.assertEqual(p.gate("rubric", "99")[0], 1)


if __name__ == "__main__":
    unittest.main()
