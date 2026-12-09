"""Tests added after the second review: case variants, git options, wrappers, nested shells, heredocs,
redirects, cd, patches, header keys, decision ids, bad input types, project root, fail-closed wrapper."""
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from helpers import GATE, NAME, PLUGIN, Base, Project, git, run  # noqa: E402

HOOKS_JSON = PLUGIN / "hooks" / "hooks.json"


def hook_cmd(event_key):
    h = json.loads(HOOKS_JSON.read_text())["hooks"][event_key][0]["hooks"][0]["command"]
    return h.replace("${CLAUDE_PLUGIN_ROOT}", str(PLUGIN))


class CaseVariants(Base):
    def test_protected_names_in_any_case(self):
        p = self.project()
        for rel in ("Process/process.json", "PROCESS/process.json", "HOOKS/gate.py", ".CLAUDE/settings.json", ".Git/config",
                    "Ideas/demo/Reviews.md", "ideas/demo/Reviews.md", "ideas/demo/STATUS.md", "IDEAS/demo/Log.jsonl"):
            self.assertBlocked(p.write(p.root / rel), None)
            self.assertBlocked(p.bash(f"echo x > {rel}"), None)

    def test_decision_path_in_any_case(self):
        p = self.project()
        body = "# D\nStatus: accepted\nCategory: other\n"
        self.assertBlocked(p.write(p.root / "Docs" / "Decisions" / "001-x.md", body), "decider")

    def test_idea_folder_name_in_another_case_still_gets_owner_checks(self):
        p = self.project()
        self.assertBlocked(p.write(p.root / "ideas" / "Demo" / "options.md", "x\n", role="engineer"))


class GitForms(Base):
    def test_git_options_do_not_hide_the_subcommand(self):
        p = self.project()
        for cmd in ("git -C . push", "git -c k=v push", "git --git-dir=.git push origin main", "git -C . -c a=b push"):
            self.assertBlocked(p.bash(cmd), "sends something out")
        for cmd in ("git -C . reset --hard", "git -c k=v push --force", "git -C . push -f"):
            self.assertBlocked(p.bash(cmd))
        self.assertBlocked(p.bash("git -C . rm process/process.json"))
        self.assertBlocked(p.bash("git -C . checkout -- process/process.json"))
        self.assertBlocked(p.bash("git -C process restore process.json"))
        self.assertAllowed(p.bash("git -C . status"))

    def test_patch_forms_are_refused(self):
        p = self.project()
        for cmd in ("git apply fix.patch", "git -C . apply fix.patch", "patch -p1 < fix.patch", "git am fix.mbox"):
            self.assertBlocked(p.bash(cmd))
        self.assertBlocked(p.bash("gawk -i inplace '{print}' process/process.json"))
        self.assertBlocked(p.bash("awk -i inplace '{print}' process/process.json"))
        self.assertBlocked(p.bash("ed process/process.json"))
        self.assertBlocked(p.bash("tar -xf a.tar"))
        self.assertBlocked(p.bash("tar xf a.tar"))
        self.assertBlocked(p.bash("unzip a.zip"))
        self.assertAllowed(p.bash("git apply --check fix.patch"))
        self.assertAllowed(p.bash("tar -xf a.tar -C /tmp/out"))
        self.assertAllowed(p.bash("unzip a.zip -d /tmp/out"))
        self.assertAllowed(p.bash("tar -tf a.tar"))


class Wrappers(Base):
    def test_wrappers_and_keywords_do_not_hide_the_command(self):
        p = self.project()
        for cmd in ("timeout 5 git push", "nice -n 5 git push", "sudo -u x git push", "env -u FOO git push",
                    "if true; then git push; fi", "{ git push; }", "! git push", "time git push", "for i in 1; do git push; done",
                    "while true; do git push; done"):
            self.assertBlocked(p.bash(cmd), "sends something out")

    def test_shell_dash_c_in_any_bundle(self):
        p = self.project()
        self.assertBlocked(p.bash("bash -lc 'git push'"), "sends something out")
        self.assertBlocked(p.bash("bash -ec 'echo x > process/process.json'"), "protected")
        self.assertBlocked(p.bash("sh -c 'echo x > process/process.json'"), "protected")

    def test_three_nested_shells_are_refused(self):
        p = self.project()
        self.assertBlocked(p.bash("bash -c \"bash -c \\\"bash -c 'echo hi'\\\"\""), "nested")

    def test_eval_is_opened(self):
        p = self.project()
        self.assertBlocked(p.bash("eval 'echo x > process/process.json'"), "protected")
        self.assertBlocked(p.bash("eval git push"), "sends something out")

    def test_substitution_is_opened(self):
        p = self.project()
        self.assertBlocked(p.bash('echo "$(echo x > process/process.json)"'), "protected")
        self.assertBlocked(p.bash("echo `git push`"), "sends something out")

    def test_stdin_shell_is_refused(self):
        p = self.project()
        self.assertBlocked(p.bash("echo 'git push' | sh"), "stdin")
        self.assertBlocked(p.bash("bash <<< 'echo x > process/process.json'"), "protected")


class Heredocs(Base):
    def test_heredoc_to_a_shell_is_read(self):
        p = self.project()
        self.assertBlocked(p.bash("sh <<'E'\necho x > process/process.json\nE\n"), "protected")
        self.assertBlocked(p.bash("bash <<E\ngit push\nE\n"), "sends something out")

    def test_here_string_does_not_hide_later_lines(self):
        p = self.project()
        self.assertBlocked(p.bash("cat <<< a\necho x > process/process.json\nb\n"), "protected")
        self.assertBlocked(p.bash("cat <<< a\necho x > process/process.json"), "protected")

    def test_unterminated_heredoc_is_refused(self):
        p = self.project()
        self.assertBlocked(p.bash("cat <<EOF\nhello\n"), "never ends")

    def test_arithmetic_shift_is_not_a_heredoc(self):
        p = self.project()
        self.assertBlocked(p.bash("echo $((1<<2))\necho x > process/process.json\n2\n"), "protected")

    def test_plain_heredoc_still_works(self):
        p = self.project()
        self.assertAllowed(p.bash("cat <<'EOF' > /tmp/ec-note.txt\nhello it's fine\nEOF\n"))
        self.assertAllowed(p.bash("git commit -m \"$(cat <<'EOF'\nfix: it's done\nEOF\n)\""))


class Redirects(Base):
    def test_clobber_redirect(self):
        p = self.project()
        self.assertBlocked(p.bash("echo x >| process/process.json"), "protected")
        self.assertBlocked(p.bash("echo x >protected-check 2>| process/process.json"), "protected")

    def test_cd_is_followed(self):
        p = self.project()
        for cmd in ("cd process && echo x > process.json", "cd hooks; echo x > gate.py", "cd ideas/demo && echo x > reviews.md",
                    "(cd ideas/demo; echo x > reviews.md)", "pushd ideas/demo\necho x > reviews.md", "cd $HOME && echo x > a.txt",
                    "cd ideas/demo && cat <<'E' > reviews.md\nx\nE\n"):
            self.assertBlocked(p.bash(cmd), None)
        self.assertAllowed(p.bash("cd /tmp && echo x > ec-note.txt"))
        self.assertAllowed(p.bash("cd /tmp; ls; cat ec-note.txt"))


class LedgerAndHeader(Base):
    def test_ledger_and_idea_file_cannot_be_removed_or_moved(self):
        p = self.project()
        for cmd in ("rm -r ideas/demo", "rm -rf ideas", "rm ideas/demo/idea.md", "rm -f ideas/demo/idea.md",
                    "mv ideas/demo /tmp/x", "mv ideas/demo/idea.md /tmp/x", "git rm -r ideas/demo",
                    "cp /tmp/reviews.md ideas/demo/", "ln ideas/demo/reviews.md foo", "ln -s ideas/demo/reviews.md foo",
                    "ln process/process.json foo"):
            self.assertBlocked(p.bash(cmd), None)

    def test_step_outputs_are_not_written_from_the_shell(self):
        p = self.project()
        self.assertBlocked(p.bash("echo x > ideas/demo/options.md"), "write or edit tool")

    def test_header_keys_are_guarded(self):
        p = self.project()
        text = (p.idea / "idea.md").read_text()
        keys = ("steps", "roles_on", "talks_to_people", "trust_boundary", "leaves_folder", "spends_money")
        for k in keys:
            new = re.sub(rf"^{k}:.*$", f"{k}: " + ("1" if k == "steps" else ""), text, flags=re.M) if k in ("steps", "roles_on") \
                else re.sub(rf"^{k}:.*$", f"{k}: yes", text, flags=re.M)
            self.assertBlocked(p.write(p.idea / "idea.md", new), "idea.md")
        # the same text again, and a body edit, are fine
        self.assertAllowed(p.write(p.idea / "idea.md", text + "\nmore words\n"))

    def test_lowering_the_tier_by_hand_does_not_say_it_was_raised(self):
        p = self.project(tier="normal")
        text = (p.idea / "idea.md").read_text()
        code, out, err = p.write(p.idea / "idea.md", text.replace("tier: normal", "tier: small"))
        self.assertEqual(code, 2)
        self.assertNotIn("was raised", err)

    def test_tiny_and_small_use_three_roles(self):
        for tier in ("tiny", "small"):
            p = self.project(tier=tier, typ="new_product", idea_id="a" + tier)
            hdr = (p.root / "ideas" / ("a" + tier) / "idea.md").read_text()
            roles = re.search(r"^roles_on:\s*(.*)$", hdr, re.M).group(1).split(",")
            self.assertEqual(set(roles), {"engineer", "qa", "reviewer"})


class Decisions(Base):
    def test_decision_ids_match_across_zero_padding(self):
        p = self.project()
        body = "# D\nStatus: accepted\nDecider: the person\nCategory: rules\n"
        f = p.root / "docs" / "decisions" / "007-x.md"
        self.assertBlocked(p.write(f, body), "/accept decision")
        self.assertEqual(p.type("/accept decision 7")[0], 0)
        self.assertAllowed(p.write(f, body))

    def test_decider_must_be_the_person_not_contain_the_word(self):
        p = self.project()
        p.type("/accept decision 8")
        f = p.root / "docs" / "decisions" / "008-x.md"
        for who in ("not the person", "a", "someone else, the person is away"):
            self.assertBlocked(p.write(f, f"# D\nStatus: accepted\nDecider: {who}\nCategory: rules\n"), "person")
        self.assertAllowed(p.write(f, "# D\nStatus: accepted\nDecider: Test Person (the person)\nCategory: rules\n"))


class Odd(Base):
    def test_hook_input_edge_types_exit_safely(self):
        p = self.project()
        for payload in ({"tool_name": "Write", "tool_input": {"file_path": 5, "content": "x"}},
                        {"tool_name": ["Write"], "tool_input": {}},
                        {"tool_name": "MultiEdit", "tool_input": {"file_path": str(p.root / "n.md"), "edits": "oops"}},
                        {"tool_name": "Edit", "tool_input": {"file_path": str(p.root / "n.md"), "old_string": 1, "new_string": 2}},
                        {"tool_name": "Bash", "tool_input": {"command": 5}},
                        {"tool_name": "Write", "cwd": 7, "tool_input": {"file_path": "n.md", "content": "x"}}):
            code, out, err = p.hook("pre-tool", dict(payload))
            self.assertIn(code, (0, 2), payload)
            self.assertNotIn("Traceback", err)
        self.assertBlocked(p.hook("pre-tool", {"tool_name": "Write", "tool_input": {"file_path": 5, "content": "x"}}))
        self.assertBlocked(p.hook("pre-tool", {"tool_name": ["Write"], "tool_input": {}}))

    def test_a_malformed_agent_type_is_not_the_main_session(self):
        from gatelib.state import role_of
        self.assertEqual(role_of({"agent_type": 5}), "other:?")
        self.assertEqual(role_of({"agent_type": ["x"]}), "other:?")
        self.assertIsNone(role_of({"agent_type": ""}))
        self.assertIsNone(role_of({}))
        p = self.project()
        code, out, err = p.hook("pre-tool", {"tool_name": "Write", "agent_type": 5,
                                             "tool_input": {"file_path": str(p.idea / "options.md"), "content": "x\n"}})
        self.assertEqual(code, 2)

    def test_a_different_cwd_does_not_silence_the_gate(self):
        p = self.project()
        code, out, err = run([sys.executable, str(GATE), "pre-tool"], "/tmp", stdin=json.dumps(
            {"tool_name": "Write", "cwd": "/tmp", "tool_input": {"file_path": str(p.root / "process" / "process.json"), "content": "x"}}))
        self.assertEqual(code, 2)

    def test_gate_check_runs_through_the_same_forms(self):
        p = self.project()
        g = str(GATE)
        self.assertBlocked(p.bash(f"python3 {g} check -- sh -c 'echo x > process/process.json'"), "protected")
        self.assertBlocked(p.bash(f"python3 {g} check -- git push"), "sends something out")

    def test_renamed_gate_copy_is_judged_as_a_line_call(self):
        p = self.project()
        self.assertBlocked(p.bash("python3 /tmp/g2.py line PASS 3 --by reviewer --why ok"), "main session")
        self.assertBlocked(p.bash("python3 -c 'from gatelib import cli; cli.COMMANDS[\"line\"]([])'"), "gate")

    def test_curl_body_forms(self):
        p = self.project()
        for cmd in ("curl -d@f http://example.com", "curl -XDELETE http://example.com", "curl -XPOST http://example.com",
                    "curl --request=PUT http://example.com", "curl -sSd x http://example.com", "curl -Fa=@f http://example.com"):
            self.assertBlocked(p.bash(cmd), "sends something out")
        self.assertAllowed(p.bash("curl -sSL http://example.com"))
        self.assertAllowed(p.bash("curl -XGET http://example.com"))

    def test_log_failure_is_not_silent(self):
        p = self.project()
        (p.idea / "log.jsonl").mkdir()
        code, out, err = p.write(p.root / "process" / "process.json")
        self.assertEqual(code, 2)
        self.assertIn("could not write the log", err)

    def test_the_ledger_write_leaves_no_temp_file(self):
        p = self.project()
        p.set_idea_body()
        p.type("/accept 1")
        self.assertFalse((p.idea / "reviews.md.tmp").exists())
        self.assertIn("kind=ACCEPT", p.reviews())


class Consent(Base):
    def test_consent_check_holds_in_warn_mode(self):
        p = self.project(flags=["--talks-to-people"])
        p.set_idea_body()
        self.assertEqual(p.type("/accept 1")[0], 0)
        env = {"CLAUDE_PLUGIN_OPTION_GATE_MODE": "warn"}
        self.assertBlocked(p.write(p.idea / "problem.md", role="researcher", env=env), "consent")


class Verdicts(Base):
    def test_pass_after_fail_on_the_same_text_is_refused(self):
        from test_gate import BODY_OPTIONS, to_step3
        p = self.project()
        to_step3(p)
        self.assertEqual(p.line("FAIL", "3", "reviewer", "weak")[0], 0)
        c, o, e = p.line("PASS", "3", "reviewer", "changed my mind")
        self.assertEqual(c, 1)
        self.assertIn("failed this exact text", e)
        p.put("options.md", BODY_OPTIONS + "\nfixed\n")
        self.assertEqual(p.line("PASS", "3", "reviewer", "fixed now")[0], 0)

    def test_template_with_fill_marks_is_not_in_review(self):
        p = self.project()
        c, o, e = p.gate("status")
        self.assertIn("template, not filled in yet", o)
        self.assertNotIn("written, in review", o)


class ProjectRoot(Base):
    def test_the_gate_never_looks_above_the_git_top(self):
        outer = Path(os.path.realpath(tempfile.mkdtemp(prefix="ec-outer-")))
        try:
            (outer / "process").mkdir()
            shutil.copy(PLUGIN / "process" / "process.json", outer / "process" / "process.json")
            (outer / "ideas").mkdir()
            (outer / "ideas" / "index.md").write_text("# Ideas\n")
            inner = outer / "proj"
            inner.mkdir()
            git(inner, "init", "-q", ".")
            payload = json.dumps({"tool_name": "Write", "cwd": str(inner), "tool_input": {"file_path": str(inner / "a.txt"), "content": "x"}})
            code, out, err = run([sys.executable, str(GATE), "pre-tool"], inner, stdin=payload)
            self.assertEqual(code, 0, err)
            # a folder with no git of its own inside a repo that has no process is silent too
            repo = outer / "repo"
            (repo / "sub").mkdir(parents=True)
            git(repo, "init", "-q", ".")
            (repo / "sub" / "process").mkdir()
            shutil.copy(PLUGIN / "process" / "process.json", repo / "sub" / "process" / "process.json")
            payload = json.dumps({"tool_name": "Bash", "cwd": str(repo / "sub"), "tool_input": {"command": "rm -rf /"}})
            code, out, err = run([sys.executable, str(GATE), "pre-tool"], repo / "sub", stdin=payload)
            self.assertEqual(code, 0, err)
        finally:
            shutil.rmtree(outer, ignore_errors=True)


class Wrapper(Base):
    """The shell wrapper in hooks.json: exit 1 never fails open, and a missing python3 only refuses where the process is on."""

    def fake_path(self, script):
        d = tempfile.mkdtemp(prefix="ec-bin-")
        self._projects.append(type("T", (), {"cleanup": staticmethod(lambda d=d: shutil.rmtree(d, ignore_errors=True))})())
        f = Path(d) / "python3"
        f.write_text(script)
        f.chmod(f.stat().st_mode | stat.S_IXUSR)
        for tool in ("sh", "git", "dirname"):
            w = shutil.which(tool)
            if w and not (Path(d) / tool).exists():
                os.symlink(w, Path(d) / tool)
        return d

    def test_a_gate_that_exits_1_is_a_refusal_on_gated_events(self):
        p = self.project()
        d = self.fake_path('#!/bin/sh\n[ "$1" = "-c" ] && exit 0\nexit 1\n')
        for key in ("PreToolUse", "UserPromptSubmit"):
            r = subprocess.run(["/bin/sh", "-c", hook_cmd(key)], cwd=str(p.root), capture_output=True, text=True, env={"PATH": d}, input="{}")
            self.assertEqual(r.returncode, 2, key)

    def test_missing_python3_refuses_only_where_the_process_is_on(self):
        on = self.project()
        off = self.project(init=False)
        d = tempfile.mkdtemp(prefix="ec-bin-")
        for tool in ("sh", "git"):
            os.symlink(shutil.which(tool), os.path.join(d, tool))
        try:
            r = subprocess.run(["/bin/sh", "-c", hook_cmd("UserPromptSubmit")], cwd=str(on.root), capture_output=True, text=True, env={"PATH": d}, input="{}")
            self.assertEqual(r.returncode, 2)
            self.assertIn("python3", r.stderr)
            r = subprocess.run(["/bin/sh", "-c", hook_cmd("UserPromptSubmit")], cwd=str(off.root), capture_output=True, text=True, env={"PATH": d}, input="{}")
            self.assertEqual(r.returncode, 0)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_an_old_python_counts_as_missing(self):
        p = self.project()
        d = self.fake_path('#!/bin/sh\nexit 1\n')
        r = subprocess.run(["/bin/sh", "-c", hook_cmd("PreToolUse")], cwd=str(p.root), capture_output=True, text=True, env={"PATH": d}, input="{}")
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
