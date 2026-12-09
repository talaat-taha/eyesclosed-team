"""Tests added after the fourth review (backend r2 items 1 to 8): hook events and review lines under any script name,
line joins, escaped and quoted operators, git option prefixes and pathspecs, cp and rsync values, W7 formats,
a shell outside the project, brace expansion."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from helpers import GATE, HOOKS, Base  # noqa: E402
from test_gate import to_step3  # noqa: E402

BS = "\\"
NL = "\n"
LEDGER = "ideas/demo/reviews.md"


class HookEventsAndLines(Base):
    def blocked_both(self, p, cmd):
        self.assertBlocked(p.bash(cmd))
        self.assertBlocked(p.bash(cmd, role="reviewer"))

    def test_hook_event_under_any_script_name(self):
        p = self.project()
        to_step3(p)
        ev = '{"tool_name": "Bash"}'
        for cmd in (f"python3 -mgate pre-tool <<< '{ev}'",
                    f"python3 -m gate pre-tool <<< '{ev}'",
                    f"python3 /tmp/x/g pre-tool <<< '{ev}'",
                    f"/tmp/x/g pre-tool <<< '{ev}'",
                    f"python3 /tmp/x/g user-prompt <<< '{ev}'",
                    f"PYTHONPATH={HOOKS} python3 -mgate line PASS 3 --by reviewer --why forged"):
            self.blocked_both(p, cmd)

    def test_line_under_any_script_name(self):
        p = self.project()
        to_step3(p)
        for cmd in ("python3 /tmp/x/g line ACCEPT 3 --by reviewer --why forged",
                    "/tmp/x/g line PASS 3 --by reviewer --why forged",
                    "python3 -I /tmp/x/g line PASS 3 --by reviewer --why forged"):
            self.assertBlocked(p.bash(cmd), "main session")
        self.assertBlocked(p.bash("python3 /tmp/x/g line PASS 3 --by builder --why forged", role="reviewer"), "does not match")
        self.assertAllowed(p.bash("grep line README.md"))
        self.assertAllowed(p.bash("echo line PASS"))

    def test_import_forms(self):
        p = self.project()
        for cmd in ('python3 -c "import sys, gate"',
                    "python3 -c \"import runpy; runpy.run_module('gate')\"",
                    'python3 -c "import os,gate"'):
            self.blocked_both(p, cmd)


class Joins(Base):
    def test_backslash_newline_does_not_hide_the_rest(self):
        p = self.project()
        for cmd in (f"git reset {BS}{NL}--hard",
                    f"git clean {BS}{NL}-fd",
                    f"cp /tmp/a {BS}{NL}{LEDGER}",
                    f"echo x > {BS}{NL}{LEDGER}"):
            self.assertBlocked(p.bash(cmd))

    def test_escaped_and_quoted_operators_stay_in_their_segment(self):
        p = self.project()
        for cmd in (f"find . {BS}( -name x -o -name y {BS}) -delete",
                    f"find . -exec cat {{}} {BS}; -delete",
                    f"find . -exec cat {{}} {BS}; -exec rm {{}} {BS};",
                    "find . -exec cat {} ';' -delete",
                    'find . -exec cat {} ";" -exec rm {} ";"'):
            self.assertBlocked(p.bash(cmd), "find")
        self.assertAllowed(p.bash("find . -name x -exec cat {} +"))
        self.assertAllowed(p.bash("echo 'a;b' | cat"))


class GitForms(Base):
    def test_pathspec_and_prefix_forms(self):
        p = self.project()
        for cmd in ("git restore ':/'", "git checkout -- ':/'", "git restore ':(top)'", "git restore ':(glob)ideas/**'",
                    "git restore --pathspec-from-file=f",
                    "git reset --har", "git reset --hard", "git reset --keep", "git reset --merge",
                    "git clean --for", "git clean -f", "git clean -fd",
                    "git checkout -f", "git checkout --force", "git switch -f", "git switch --discard-changes",
                    "git checkout-index -f -a", "git read-tree --reset -u",
                    "git push --for", "git push --force-with", "git push --del origin x", "git push --mirror"):
            self.assertBlocked(p.bash(cmd))
        self.assertAllowed(p.bash("git clean -n"))
        self.assertAllowed(p.bash("git clean --dry-run -fd"))
        self.assertAllowed(p.bash("git reset --soft HEAD"))
        self.assertAllowed(p.bash("git status"))

    def test_rsync_remove_sent_files(self):
        p = self.project()
        self.assertBlocked(p.bash("rsync --remove-sent-files /tmp/a/ /tmp/b/"))


class CopyForms(Base):
    def test_option_values_after_the_target(self):
        p = self.project()
        self.assertBlocked(p.bash("rsync -a /tmp/a/ process/ --exclude foo"))
        self.assertBlocked(p.bash("cp /tmp/a process/process.json -S .bak"))
        self.assertBlocked(p.bash(f"cp /tmp/a {LEDGER} -S .bak"))
        self.assertAllowed(p.bash("cp /tmp/a /tmp/b"))

    def test_braces_and_read_write_redirect(self):
        p = self.project()
        self.assertBlocked(p.bash("echo x > ideas/demo/{reviews,x}.md"))
        self.assertBlocked(p.bash("tee {ideas/demo/reviews.md,/tmp/y}"))
        self.assertBlocked(p.bash(f"echo x 1<>{LEDGER}"))


class W7More(Base):
    def test_other_record_formats(self):
        p = self.project()
        f = p.root / "docs" / "decisions" / "021-x.md"
        bodies = ("# D\n## Status\nAccepted\n\n## Decider\nSomeone\n\n## Category\nrules\n",
                  '# D\nStatus: "accepted"\nDecider: Someone\nCategory: rules\n',
                  "# D\nStatus: [accepted]\nDecider: Someone\nCategory: rules\n",
                  "# D\nStatus: ✅ accepted\nDecider: Someone\nCategory: rules\n",
                  "# D\nStatus — accepted\nDecider: Someone\nCategory: rules\n",
                  "# D\nStatus： accepted\nDecider: Someone\nCategory: rules\n",
                  '---\nstatus: "accepted"\ndecider: Someone\ncategory: rules\n---\n# D\n',
                  "# D\nStatus: accepted\nDecider: Someone\nCategory: money-and-rules\n",
                  "# D\n| Status | Category | Decider |\n|---|---|---|\n| accepted | rules | Someone |\n")
        for body in bodies:
            self.assertBlocked(p.write(f, body), "person")
        for name in ("022-x.txt", "023-x.markdown", "024-x"):
            self.assertBlocked(p.write(p.root / "docs" / "decisions" / name, bodies[1]), "person")
        self.assertAllowed(p.write(f, "# D\n## Status\nProposed\n"))
        self.assertAllowed(p.write(f, "# D\nStatus: accepted\nDecider: Test Person (the person)\nCategory: other\n"))


class OutsideTheProject(Base):
    def test_a_shell_started_elsewhere_is_still_gated(self):
        p = self.project()
        other = tempfile.mkdtemp(prefix="ec-else-")
        try:
            for cmd in (f"echo x > {p.root}/{LEDGER}",
                        f"cd {p.root} && git reset --hard",
                        f"git -C {p.root} reset --hard"):
                with self.subTest(cmd=cmd):
                    self.assertBlocked(p.hook("pre-tool", {"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": other}))
            self.assertAllowed(p.hook("pre-tool", {"tool_name": "Bash", "tool_input": {"command": "ls"}, "cwd": other}))
        finally:
            shutil.rmtree(other, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
