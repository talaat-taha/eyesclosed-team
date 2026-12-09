"""Tests added after the third review (backend r2, QA r3): the review-line ticket, the alarm, temp paths,
git checkout paths, W7 forms, more delete forms, find_root, the log, and the status line for a lowered tier."""
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from helpers import GATE, HOOKS, NAME, PLUGIN, Base, git, run  # noqa: E402
from test_gate import to_step3  # noqa: E402


class Ready(Base):
    def ready(self):
        p = self.project()
        to_step3(p)
        return p

    def line_cmd(self, kind="PASS", step="3", by="reviewer", why="ok"):
        return f"python3 {GATE} line {kind} {step} --by {by} --why {why}"


class Ticket(Ready):
    def test_line_without_a_ticket_is_refused(self):
        p = self.ready()
        c, o, e = p.gate("line", "PASS", "3", "--by", "reviewer", "--why", "ok")
        self.assertEqual(c, 1)
        self.assertIn("ticket", e)
        self.assertNotIn("PASS", p.kinds())

    def test_importing_the_gate_cannot_write_a_review_line(self):
        """QA r3 Q1: python3 -c with sys.path and gate.run, as the main session, at the code level and at the hook."""
        p = self.ready()
        code = (f"import sys; sys.path.insert(0, {str(HOOKS)!r}); import gate; "
                "gate.run('line', ['PASS', '3', '--by', 'reviewer', '--why', 'ok'])")
        c, o, e = run([sys.executable, "-c", code], p.root)
        self.assertNotIn("PASS", p.kinds())  # the ticket is missing, so the gate refuses even if the shell let it run
        self.assertIn("ticket", o + e)
        cmd = f"python3 -c \"{code}\""
        self.assertBlocked(p.bash(cmd), "own code")
        self.assertBlocked(p.bash(cmd, role="reviewer"), "own code")
        self.assertBlocked(p.bash("python3 -c \"__import__('gat'+'e').run('line', [])\"", role="reviewer"), "own code")

    def test_ticket_is_one_shot_and_belongs_to_one_call(self):
        p = self.ready()
        self.assertAllowed(p.bash(self.line_cmd(), role="reviewer"))
        tdir = p.idea / ".tickets"
        self.assertEqual(len(list(tdir.iterdir())), 1)
        # different text, step or kind: no ticket
        for args in (("PASS", "3", "reviewer", "other"), ("FAIL", "3", "reviewer", "ok"), ("PASS", "4a", "reviewer", "ok")):
            c, o, e = p.gate("line", args[0], args[1], "--by", args[2], "--why", args[3])
            self.assertEqual(c, 1, e)
            self.assertIn("ticket", e)
        c, o, e = p.gate("line", "PASS", "3", "--by", "reviewer", "--why", "ok")
        self.assertEqual(c, 0, e)
        self.assertEqual(list(tdir.iterdir()), [])
        c, o, e = p.gate("line", "PASS", "3", "--by", "reviewer", "--why", "ok")
        self.assertEqual(c, 1)  # the same call again needs a new ticket
        self.assertIn("ticket", e)

    def test_ticket_expires(self):
        p = self.ready()
        self.assertAllowed(p.bash(self.line_cmd(), role="reviewer"))
        f = next((p.idea / ".tickets").iterdir())
        old = time.time() - 3600
        rec = json.loads(f.read_text())
        rec["time"] = old
        f.write_text(json.dumps(rec))
        c, o, e = p.gate("line", "PASS", "3", "--by", "reviewer", "--why", "ok")
        self.assertEqual(c, 1)
        self.assertIn("expired", e)

    def test_a_ticket_made_for_another_role_does_not_work(self):
        p = self.ready()
        self.assertAllowed(p.bash(self.line_cmd(by="qa"), role="qa"))
        f = next((p.idea / ".tickets").iterdir())
        rec = json.loads(f.read_text())
        rec["role"] = "engineer"  # a ticket whose recorded caller is not the author of the line
        f.write_text(json.dumps(rec))
        c, o, e = p.gate("line", "PASS", "3", "--by", "qa", "--why", "ok")
        self.assertEqual(c, 1)
        self.assertNotIn("PASS", p.kinds())

    def test_the_main_session_gets_no_ticket(self):
        p = self.ready()
        self.assertBlocked(p.bash(self.line_cmd()), "main session")
        self.assertFalse((p.idea / ".tickets").exists() and list((p.idea / ".tickets").iterdir()))

    def test_a_refused_call_leaves_no_ticket(self):
        p = self.ready()
        self.assertBlocked(p.bash(self.line_cmd() + "; ls", role="reviewer"))
        self.assertBlocked(p.bash(self.line_cmd(by="qa"), role="reviewer"))
        self.assertFalse((p.idea / ".tickets").exists() and list((p.idea / ".tickets").iterdir()))

    def test_the_ticket_folder_is_protected(self):
        p = self.ready()
        self.assertAllowed(p.bash(self.line_cmd(), role="reviewer"))
        f = next((p.idea / ".tickets").iterdir())
        self.assertBlocked(p.write(f, "{}"), "gate")
        self.assertBlocked(p.write(p.idea / ".tickets" / "x.json", "{}"), "gate")
        self.assertBlocked(p.bash(f"echo '{{}}' > ideas/demo/.tickets/x.json"), "")
        self.assertBlocked(p.bash("rm ideas/demo/.tickets/x.json"), "")
        self.assertBlocked(p.bash("python3 -c \"open('ideas/demo/.tickets/x.json','w').write('{}')\""), "")
        self.assertBlocked(p.bash("python3 -c \"import os; os.remove('ideas/demo/.tickets/x')\""), "")

    def test_a_hand_made_hook_event_cannot_issue_a_ticket(self):
        p = self.ready()
        payload = json.dumps({"tool_name": "Bash", "agent_type": NAME + ":reviewer", "tool_input": {"command": "x"}})
        self.assertBlocked(p.bash(f"echo '{payload}' | python3 {GATE} pre-tool"), "claude code")
        self.assertBlocked(p.bash(f"python3 {GATE} user-prompt < /tmp/x"), "claude code")
        self.assertBlocked(p.bash(f"cp {GATE} /tmp/g3.py; python3 /tmp/g3.py pre-tool"), "claude code")

    def test_line_ticket_form_bypasses_are_refused(self):
        """Backend r2 finding 1: a script token without .py, a glob, the subcommand in a variable, abbreviations."""
        p = self.ready()
        g = str(GATE)
        forms = [
            f"P={g}; python3 $P line PASS 3 --by reviewer --why ok",
            "python3 $P line PASS 3 --by reviewer --why ok",
            "python3 ${P} line PASS 3 --by reviewer --why ok",
            f"python3 {g[:-3]}.p[y] line PASS 3 --by reviewer --why ok",
            f"python3 {g[:-4]}*.py line PASS 3 --by reviewer --why ok",
            f"python3 {g[:-1]}? line PASS 3 --by reviewer --why ok",
            f"L=line; python3 {g} $L PASS 3 --by reviewer --why ok",
            f"python3 {g} $L PASS 3 --by reviewer --why ok",
            f"python3 {g} line PASS 3 --by reviewer --why \"$X\"",
            f"python3 {g} line PASS 3 --by engineer --by reviewer --why ok",
            f"python3 {g} line PASS 3 --by reviewer --by engineer --why ok",
            f"python3 {g} line PASS 3 --by engineer --b reviewer --why ok",
            f"python3 {g} line PASS 3 --by reviewer --wh ok",
            f"python3 {g} line PASS 3 --by=reviewer --by=reviewer --why ok",
        ]
        for cmd in forms:
            self.assertBlocked(p.bash(cmd, role="reviewer"))
        self.assertFalse((p.idea / ".tickets").exists() and list((p.idea / ".tickets").iterdir()))
        # and without the hook: the code refuses abbreviations and repeats by itself
        for argv in (["PASS", "3", "--by", "engineer", "--b", "reviewer", "--why", "ok"],
                     ["PASS", "3", "--by", "engineer", "--by", "reviewer", "--why", "ok"]):
            c, o, e = p.gate("line", *argv)
            self.assertEqual(c, 1)
        self.assertNotIn("PASS", p.kinds())

    def test_the_plugin_root_form_the_agents_use_still_works(self):
        p = self.ready()
        cmd = 'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/gate.py" line PASS 3 --by reviewer --why "fine"'
        self.assertAllowed(p.bash(cmd, role="reviewer"))
        self.assertAllowed(p.bash('python3 "${CLAUDE_PLUGIN_ROOT}/hooks/gate.py" rubric 3', role="reviewer"))


class Alarm(Base):
    def test_a_helper_subcommand_cut_short_is_not_a_success(self):
        p = self.project()
        c, o, e = run([sys.executable, str(GATE), "check", "--", "sleep 5"], p.root, env={"EYESCLOSED_ALARM_SECONDS": "1"})
        self.assertEqual(c, 1, (o, e))
        self.assertIn("too long", e)

    def test_alarm_cannot_be_lengthened(self):
        p = self.project()
        c, o, e = run([sys.executable, str(GATE), "check", "--", "true"], p.root, env={"EYESCLOSED_ALARM_SECONDS": "99999"})
        self.assertEqual(c, 0, e)


class TempPaths(Base):
    def test_reassigned_temp_variables_do_not_hide_a_protected_path(self):
        p = self.project()
        for cmd in ("TMPDIR=ideas/demo; echo x > $TMPDIR/reviews.md", "export TMPDIR=ideas/demo; echo x > ${TMPDIR}/reviews.md",
                    "env TMPDIR=ideas/demo sh -c 'echo x > $TMPDIR/reviews.md'", "TMP=ideas/demo; echo x > $TMP/reviews.md",
                    "TEMP=ideas/demo; cp README.md $TEMP/reviews.md", "TMPDIR=. ; rm -rf $TMPDIR/ideas", "echo x > $TMPDIR/x"):
            self.assertBlocked(p.bash(cmd), "")
        self.assertAllowed(p.bash("echo x > /tmp/gate-r3-x"))
        self.assertAllowed(p.bash("rm -rf /tmp/gate-r3-dir"))


class GitCheckout(Base):
    def test_checkout_of_a_folder_or_dot_is_refused(self):
        p = self.project()
        for cmd in ("git checkout .", "git checkout -f .", "git checkout HEAD .", "git checkout -- .", "git restore .",
                    "git restore --source=HEAD .", "git checkout ideas", "git checkout ideas/demo", "git checkout ideas/demo/reviews.md",
                    "git -C . checkout .", "git checkout -f ideas/"):
            self.assertBlocked(p.bash(cmd), "")
        self.assertAllowed(p.bash("git checkout main"))
        self.assertAllowed(p.bash("git checkout -b newbranch"))
        self.assertAllowed(p.bash("git checkout README.md"))

    def test_checkout_dot_from_the_ideas_folder_is_refused(self):
        p = self.project()
        self.assertBlocked(p.hook("pre-tool", {"tool_name": "Bash", "cwd": str(p.root / "ideas" / "demo"),
                                               "tool_input": {"command": "git checkout ."}}), "")
        self.assertBlocked(p.hook("pre-tool", {"tool_name": "Bash", "cwd": str(p.root / "ideas"),
                                               "tool_input": {"command": "git restore ."}}), "")


class DeleteForms(Base):
    def test_more_delete_and_overwrite_forms_are_refused(self):
        p = self.project()
        for cmd in ("find . -name x -delete", "find ideas -delete", "find . -name x -exec rm {} \\;", "find . -exec rm -rf {} +",
                    "find . -execdir mv {} /tmp \\;", "find . -name x -fprint ideas/demo/reviews.md",
                    "rsync -a --delete /tmp/a/ build/", "rsync -a --remove-source-files a b", "rsync -a src/ ideas/demo/reviews.md",
                    "git stash", "git stash -u", "git stash push", "git stash pop", "git update-ref -d refs/heads/x",
                    "git worktree add ../x", "git worktree remove x",
                    "ruby -e 'File.delete(\"ideas/demo/reviews.md\")'",
                    "ruby -e 'FileUtils.rm(\"process/process.json\")'",
                    "node -e \"fs.unlinkSync('ideas/demo/reviews.md')\"",
                    "node -e \"require('fs').rmSync('process/process.json')\"",
                    "python3 -c \"import os; os.remove('ideas/demo/reviews.md')\"",
                    "perl -e 'unlink(\"ideas/demo/reviews.md\")'"):
            self.assertBlocked(p.bash(cmd), "")

    def test_read_only_uses_of_the_same_commands_pass(self):
        p = self.project()
        for cmd in ("find . -name x", "find . -name '*.md' -exec grep -l a {} \\;", "git stash list", "git worktree list",
                    "rsync -an a/ /tmp/gate-b/", "ruby -e 'puts 1'", "git checkout main"):
            self.assertAllowed(p.bash(cmd))


class W7Forms(Base):
    def test_backticks_tables_and_leading_words_are_read(self):
        p = self.project()
        f = p.root / "docs" / "decisions" / "020-x.md"
        for body in ("# D\nStatus: `accepted`\nDecider: `Someone`\nCategory: `rules`\n",
                     "# D\n| Status | accepted |\n| Decider | Someone |\n| Category | rules |\n",
                     "# D\n**Status:** Accepted (2026-12-08)\n**Decider:** Someone\n**Category:** money, release\n",
                     "# D\nStatus: accepted\nDecider: Someone\nCategory: `release`/other\n",
                     "# D\nStatus: accepted\nDecider: Someone\nCategory: Rules & money\n"):
            self.assertBlocked(p.write(f, body), "person")
        # a status in backticks without a Decider is refused too
        self.assertBlocked(p.write(f, "# D\n| Status | `accepted` |\n"), "decider")
        # ordinary text still passes
        self.assertAllowed(p.write(f, "# D\nStatus: proposed\nCategory: rules\n"))
        self.assertAllowed(p.write(f, "# D\nStatus: accepted\nDecider: Test Person (the person)\nCategory: other\n"))


class Opt(Base):
    def test_an_ideas_folder_with_an_idea_counts_as_opted_in(self):
        outer = Path(os.path.realpath(tempfile.mkdtemp(prefix="ec-root-")))
        try:
            git(outer, "init", "-q", ".")
            (outer / "ideas" / "one").mkdir(parents=True)
            (outer / "ideas" / "one" / "idea.md").write_text("tier: normal\n")
            from gatelib.state import find_root
            self.assertEqual(find_root(str(outer)), outer)
            shutil.rmtree(outer / "ideas" / "one")
            (outer / "ideas" / "notes").mkdir()
            self.assertIsNone(find_root(str(outer)))
        finally:
            shutil.rmtree(outer, ignore_errors=True)


class LogAndStatus(Base):
    def test_log_keeps_the_first_word_of_a_shell_command(self):
        p = self.project()
        p.hook("post-tool", {"tool_name": "Bash", "tool_input": {"command": "/usr/bin/curl -H 'X-Name: some customer text' https://example.com"}})
        ev = [e for e in p.log() if e.get("event") == "tool"]
        self.assertTrue(ev)
        self.assertEqual(ev[-1]["target"], "curl")
        self.assertNotIn("customer", json.dumps(p.log()))
        p.hook("post-tool", {"tool_name": "Write", "tool_input": {"file_path": "/x/y.txt", "content": "secret words"}})
        self.assertEqual([e for e in p.log() if e.get("tool") == "Write"][-1]["target"], "/x/y.txt")

    def test_status_says_when_the_tier_was_lowered_by_hand(self):
        p = self.project(tier="normal")
        self.assertEqual(p.type("/tier raise risky")[0], 0)
        text = (p.idea / "idea.md").read_text()
        (p.idea / "idea.md").write_text(text.replace("tier: risky", "tier: small"))
        c, o, e = p.gate("status")
        self.assertIn("lowered by hand", o)
        self.assertIn("risky", o)
        # no raise, no note
        q = self.project(tier="normal")
        self.assertNotIn("lowered by hand", q.gate("status")[1])


if __name__ == "__main__":
    unittest.main()
