"""Tests added after the sixth review (backend r6 findings 1 to 10): `~+` and `~-`, a link made and used in one command,
W7 heading and word lists, an interpreter that reads its script from stdin, rsync path options, and a command name
the shell builds."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from helpers import Base  # noqa: E402

LEDGER = "ideas/demo/reviews.md"


class Round6(Base):
    def blocked(self, p, cmds, role=None, text=None):
        for cmd in cmds:
            with self.subTest(cmd=cmd):
                self.assertBlocked(p.bash(cmd, role=role), text)

    def allowed(self, p, cmds):
        for cmd in cmds:
            with self.subTest(cmd=cmd):
                self.assertAllowed(p.bash(cmd))

    # (1) ~+ and ~-
    def test_tilde_plus_and_minus(self):
        p = self.project()
        self.blocked(p, [f"echo x > ~+/{LEDGER}", f"echo x >> ~-/{LEDGER}", "echo x > ~+/process/process.json",
                         "echo x > ~+/.claude/settings.json", "cp /tmp/a ~+/.claude/settings.json", f"tee ~+/{LEDGER}",
                         "rm -r ~+/ideas", "rm ~+/process/process.json", "git checkout ~+/ideas", "git -C ~+ checkout ideas",
                         "git -C ~+ rm -r ideas", "mv /tmp/a ~+/ideas/demo", "echo x > ~1/ideas/demo/reviews.md",
                         "touch ~+2/ideas/x", "cd ~+ && echo x > ideas/demo/reviews.md"])
        self.blocked(p, ["echo x > ~+/ideas/demo/reviews.md"], role="reviewer")
        self.allowed(p, ["echo x > /tmp/ec-ok.txt", "ls ~root", "cp /tmp/a /tmp/b"])

    # (2) a link made and used in one command
    def test_link_to_ideas_then_write(self):
        p = self.project()
        root = p.root
        self.blocked(p, [f"ln -s {root}/ideas/demo /tmp/ec-d; echo x >> /tmp/ec-d/reviews.md",
                         f"ln -s {root}/ideas/demo /tmp/ec-d && echo x >> /tmp/ec-d/reviews.md",
                         "ln -s ideas/demo /tmp/ec-d", "ln -sfn ideas /tmp/ec-d", "ln -s ideas/demo/ /tmp/ec-d",
                         "ln -s ideas/demo/idea.md /tmp/ec-i", "cp -s ideas/demo /tmp/ec-d", "cp -sf ideas /tmp/ec-d",
                         "cp -l ideas/demo/reviews.md /tmp/ec-r", "cp --symbolic-link ideas/demo /tmp/ec-d",
                         "ln -s process /tmp/ec-p", "ln -s .claude /tmp/ec-c"])
        self.allowed(p, ["ln -s /tmp/ec-a /tmp/ec-b", "cp README.md /tmp/ec-copy.md"])

    # (3) W7 heading before the real key line
    def test_w7_bare_heading_does_not_hide_the_line(self):
        p = self.project()
        f = p.root / "docs" / "decisions" / "032-x.md"
        for head in ("Status", "## Status", "**Status**", "Status:", "> Status"):
            with self.subTest(head=head):
                self.assertBlocked(p.write(f, f"# D\n{head}\nStatus: accepted\nDecider: Someone\nCategory: rules\n"), "person")
                self.assertBlocked(p.write(f, f"# D\n{head}\n\nStatus: accepted\nDecider: Someone\nCategory: rules\n"), "person")
        for head in ("Decider", "## Decider", "**Decider**"):
            with self.subTest(head=head):
                self.assertBlocked(p.write(f, f"# D\n{head}\nStatus: accepted\nDecider: tbd\nCategory: other\n"), "named decider")
                self.assertBlocked(p.write(f, f"# D\nStatus: accepted\n{head}\nDecider: tbd\nCategory: other\n"), "named decider")
        self.assertBlocked(p.write(f, "# D\nStatus: accepted\nCategory\nCategory: rules\nDecider: Someone\n"), "person")
        # the heading form still works, and a normal record still passes
        self.assertBlocked(p.write(f, "# D\n## Status\naccepted\n## Decider\nSomeone\n## Category\nrules\n"), "person")
        self.assertAllowed(p.write(f, "# D\n## Status\nproposed\n"))
        self.assertAllowed(p.write(f, "# D\nStatus: accepted\nDecider: Dana Lee\nCategory: other\n"))

    def test_w7_wider_words(self):
        p = self.project()
        f = p.root / "docs" / "decisions" / "033-x.md"
        for st in ("adopted", "approved", "final", "ratified", "Accepted"):
            with self.subTest(status=st):
                self.assertBlocked(p.write(f, f"# D\nStatus: {st}\nDecider: Someone\nCategory: rules\n"), "person")
        for cat in ("releases", "pricing", "finance", "budget", "policy"):
            with self.subTest(category=cat):
                self.assertBlocked(p.write(f, f"# D\nStatus: accepted\nDecider: Someone\nCategory: {cat}\n"), "person")
        for d in ("tbc", "whoever", "[name]", "<name>", "to be confirmed", "Whoever is free", "anyone", "your name"):
            with self.subTest(decider=d):
                self.assertBlocked(p.write(f, f"# D\nStatus: accepted\nDecider: {d}\nCategory: other\n"), "named decider")

    # (4) an interpreter that reads its script from stdin
    def test_interpreter_script_on_stdin(self):
        p = self.project()
        self.blocked(p, [f"python3 <<< \"open('{LEDGER}','a').write('x')\"", "python3 <<< 'print(1)'",
                         "echo 'print(1)' | python3", "echo aW1wb3J0IG9z | base64 -d | python3", "echo x | python3 -",
                         "python3 - <<X\nprint(1)\nX", "python3 < /tmp/ec-s.py", "echo 'puts 1' | ruby", "node <<< 'console.log(1)'",
                         "echo 1 | perl", "echo 1 | env python3", "cat /tmp/ec-s | /usr/bin/python3 2>/dev/null",
                         "(echo 'print(1)') | python3.12", "echo 1 | sudo python3"], text="stdin")
        self.allowed(p, ["python3 -c 'print(1)'", "echo '{}' | python3 -m json.tool", "python3 -c 'import sys' < /tmp/ec-in",
                         "cat /tmp/ec-in | python3 /tmp/ec-s.py", "python3 --version", "echo 1 | python3 -c 'print(1)'",
                         "echo x | node -e 'console.log(1)'", "python3 /tmp/ec-s.py <<< hi", "echo x | perl -e 'print 1'",
                         "python3 -B /tmp/ec-s.py < /tmp/ec-in"])

    # (5) rsync options that write to a path
    def test_rsync_path_options(self):
        p = self.project()
        cmds = []
        for opt in ("--log-file", "--write-batch", "--only-write-batch", "--backup-dir", "--temp-dir", "--partial-dir"):
            for tgt in (LEDGER, "process/process.json", ".claude/settings.json"):
                cmds += [f"rsync -a {opt}={tgt} /tmp/ec-a/ /tmp/ec-b/", f"rsync -a {opt} {tgt} /tmp/ec-a/ /tmp/ec-b/"]
        cmds += ["rsync -a -T .claude /tmp/ec-a/ /tmp/ec-b/", "rsync -a -T.claude /tmp/ec-a/ /tmp/ec-b/"]
        self.blocked(p, cmds)
        self.allowed(p, ["rsync -a --log-file=/tmp/ec-l /tmp/ec-a/ /tmp/ec-b/", "rsync -a --temp-dir /tmp/ec-t /tmp/ec-a/ /tmp/ec-b/"])

    # (6) other shells, (7) a bare `ideas`, (9) GNU names
    def test_other_shells_and_gnu_names(self):
        p = self.project()
        self.blocked(p, [f"fish -c 'echo x > {LEDGER}'", f"csh -c 'echo x > {LEDGER}'", f"tcsh -c 'echo x > {LEDGER}'",
                         f"ksh -c 'echo x > {LEDGER}'", "echo x | fish", f"gtee {LEDGER}", f"echo x | gtee -a {LEDGER}",
                         f"gcp /tmp/ec-a {LEDGER}", "gmv /tmp/ec-a process/process.json", "gln -s ideas/demo /tmp/ec-d",
                         "grm -r ideas", "gtouch ideas/demo/reviews.md", "gtimeout 5 gcp /tmp/a ideas/demo/reviews.md",
                         "python3 -c \"import shutil; shutil.rmtree('ideas')\"", "python3 -c \"import os; os.remove('ideas')\"",
                         "node -e \"require('fs').rmSync('ideas', {recursive:true})\""])
        self.allowed(p, ["fish -c 'echo hi'", "gtee /tmp/ec-t < /dev/null", "python3 -c \"print('ideas are good')\""])

    # (10) a command name that hides the command
    def test_hidden_command_names(self):
        p = self.project()
        self.blocked(p, ["g=git; $g stash", "g=git\n$g stash", "$(echo git) stash", "`echo git` stash", "cmd=rm; $cmd -rf ideas",
                         "env -S 'git stash'", "env -S'git stash'", "env -iS 'git stash'", "env --split-string='git stash'",
                         "echo stash | xargs git", "echo ideas | xargs rm -r", "echo x | xargs -I{} sh -c '{}'", "/usr/bin/g* stash",
                         "g?t stash", "echo x | xargs tee ideas/demo/reviews.md", "${G} stash", "\"$G\" stash"])
        self.allowed(p, ["x=$(git rev-parse HEAD); echo $x", "echo $(date)", "ls | xargs wc -l", "echo a b | xargs echo",
                         "[ -f README.md ] && echo yes", "FOO=bar echo hi", "echo $HOME > /dev/null"])


if __name__ == "__main__":
    unittest.main()
