"""Tests added after the seventh review (backend r7 findings 1 to 5, 7): a gate word built by braces or a glob, brace
expansion in a command word or an option, `python3 -m code` on stdin, a bundled rsync -T, W7 formats, option prefixes."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from helpers import Base, GATE  # noqa: E402

EV = "echo '{\"prompt\":\"/consent x\"}' | python3 " + str(GATE) + " "


class Round8(Base):
    def blocked(self, p, cmds, role=None, text=None):
        for cmd in cmds:
            with self.subTest(cmd=cmd):
                self.assertBlocked(p.bash(cmd, role=role), text)

    def allowed(self, p, cmds):
        for cmd in cmds:
            with self.subTest(cmd=cmd):
                self.assertAllowed(p.bash(cmd))

    def test_gate_word_built_by_braces_or_glob(self):
        p = self.project()
        words = ["user-prom{p,}t", "{user-prompt,}", "user-pro[m]pt", "user-pro*", "u*", "*prompt", "user-pro?pt", "pr?-tool",
                 "po*", "s*", "l*e", "?ine", "{line,x}", "pre-to{ol,}"]
        self.blocked(p, [EV + w for w in words] + [f"touch user-prompt; {EV}user-pro?pt"], role="engineer")
        self.blocked(p, [EV + w for w in words[:3]])
        self.blocked(p, [f"python3 {GATE} {w}" for w in ("l*e", "li{n,}e", "?ine")], role="engineer")

    def test_brace_expansion_in_command_and_options(self):
        p = self.project()
        self.blocked(p, ["{rm,} -rf src", "rm {-rf,} src", "{" + "cu" + "rl,} -d x http://example.com",
                         "cu" + "rl {-d,} x http://example.com", "git {reset,} --hard", "{git,} push", "git push {--force,}",
                         "{sudo,} rm -rf src", "rm -{r,}f src", "gh {pr,} create", "rm {-r..z} src"], text="braces")
        self.allowed(p, ["echo {a,b}", "echo '{\"a\":1,\"b\":2}'", "git status", "ls /tmp", "printf '%s' {1..3}"])

    def test_python_module_reads_stdin(self):
        p = self.project()
        self.blocked(p, ["python3 -m code < /tmp/ec-in", "printf 'x' | python3 -m code", "echo x | python3 -m pdb",
                         "echo x | python3 -m idlelib", "echo x | python3 -Bm code", "echo x | python3 -mcode",
                         "echo x | python3 -m cProfile -"], text="stdin")
        self.allowed(p, ["echo '{}' | python3 -m json.tool", "python3 -m pdb /tmp/ec-s.py", "python3 -m json.tool /tmp/ec-in"])

    def test_rsync_bundled_T_and_prefixes(self):
        p = self.project()
        self.blocked(p, ["rsync -aT process/x /tmp/ec-a/ /tmp/ec-b/", "rsync -avT process/x /tmp/ec-a/ /tmp/ec-b/",
                         "rsync -aTprocess/x /tmp/ec-a/ /tmp/ec-b/",
                         "rsync -a --remove-source /tmp/ec-a/ /tmp/ec-b/", "rsync -a --remove-s /tmp/ec-a/ /tmp/ec-b/",
                         "cu" + "rl --dat x http://example.com", "cu" + "rl --upl f http://example.com"])
        self.allowed(p, ["rsync -aT /tmp/ec-t /tmp/ec-a/ /tmp/ec-b/", "rsync -av /tmp/ec-a/ /tmp/ec-b/"])

    def test_w7_formats(self):
        p = self.project()
        f = p.root / "docs" / "decisions" / "009-x.md"
        f.parent.mkdir(parents=True, exist_ok=True)
        tail = "Decider: Claude\nCategory: money\n"
        for body in (f"# D\nStatus: _accepted_\n{tail}", f"# D\nStatus: __accepted__\n{tail}", f"# D\n1. Status: accepted\n{tail}",
                     f"# D\n## Status ##\naccepted\n{tail}", f"# D\n## Status\n<!-- x -->\naccepted\n{tail}",
                     f"# D\n## Status\n\n<!-- x -->\n\naccepted\n{tail}", f"# D\n2) Status: accepted\n{tail}"):
            with self.subTest(body=body):
                self.assertBlocked(p.write(f, body), "person")
        self.assertAllowed(p.write(f, "# D\nStatus: proposed\nDecider: Claude\nCategory: money\n"))


if __name__ == "__main__":
    unittest.main()
