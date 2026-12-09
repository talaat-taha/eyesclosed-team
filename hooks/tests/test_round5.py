"""Tests added after the fifth review (backend r2 findings 1 to 9): sh -c option words, folder merges, name case,
gh spellings, inline code write words, process substitution and git output files, W7 variants, a split import,
and the line-only roles' redirects."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from helpers import Base  # noqa: E402

LEDGER = "ideas/demo/reviews.md"


class Round5(Base):
    def blocked(self, p, cmds, role=None):
        for cmd in cmds:
            with self.subTest(cmd=cmd):
                self.assertBlocked(p.bash(cmd, role=role))

    def test_sh_c_with_option_words(self):
        p = self.project()
        self.blocked(p, [f"bash -c -- 'echo x > {LEDGER}'", f"bash -c -x 'echo x > {LEDGER}'", f"bash -c -e 'echo x > {LEDGER}'",
                         f"bash -c +e 'echo x > {LEDGER}'", f"bash -c -o pipefail 'echo x > {LEDGER}'",
                         f"bash -o pipefail -c -- 'echo x > {LEDGER}'", f"sh -ec 'echo x > {LEDGER}'"])
        self.assertAllowed(p.bash("bash -c -x 'echo hi'"))

    def test_folder_merge(self):
        p = self.project()
        self.blocked(p, ["cp -R /tmp/d/ ideas/demo/", "cp -r /tmp/d/. ideas/demo/", "rsync -a /tmp/d/ ideas/demo/",
                         "cp -R /tmp/d/ ./", "mv /tmp/d/ ideas/demo/", "cp -r --target-directory=ideas/demo /tmp/d/"])
        self.assertAllowed(p.bash("cp -R /tmp/d/ /tmp/e/"))
        self.assertAllowed(p.bash("cp notes.txt docs/"))

    def test_other_case_idea_md(self):
        p = self.project(tier="normal")
        body = (p.idea / "idea.md").read_text().replace("tier: normal", "tier: tiny")
        self.assertBlocked(p.write(p.idea / "IDEA.md", body))

    def test_gh_spellings(self):
        p = self.project()
        self.blocked(p, ["gh api x --method=POST", "gh api x -XPOST", "gh api x -X=DELETE", "gh -R a/b pr create",
                         "gh --repo a/b pr create", "gh pr -R a/b create", "gh api x --field=a=b", "gh api x -fa=b"])
        self.assertAllowed(p.bash("gh api x --method=GET"))
        self.assertAllowed(p.bash("gh -R a/b pr list"))

    def test_inline_code_write_words(self):
        p = self.project()
        self.blocked(p, [f"""node -e "require('fs').appendFileSync('{LEDGER}','x')" """,
                         f"""perl -e 'open(F,">{LEDGER}")' """,
                         f"""php -r 'file_put_contents("{LEDGER}","x");' """,
                         f"""python3 -c "import os;os.open('{LEDGER}',1)" """,
                         f"""python3 -c "import pathlib;pathlib.Path('{LEDGER}').touch()" """])

    def test_process_substitution_and_git_output(self):
        p = self.project()
        self.blocked(p, [f"echo x > >(tee {LEDGER})", f"git diff --output={LEDGER}", f"git show --output {LEDGER} HEAD",
                         f"git log --output={LEDGER}", f"git archive -o {LEDGER} HEAD", f"gsed -i s/a/b/ {LEDGER}"])

    def test_w7_variants(self):
        p = self.project()
        f = p.root / "docs" / "decisions" / "031-x.md"
        bad = ("# D\nStatus: accepted\rDecider: Someone\rCategory: rules\r",
               "# D\nSta​tus: accepted\nDecider: Someone\nCategory: rules\n",
               "# D\nStatus: accepted\nDecider: Someone\nCategory: mo​ney\n",
               "# D\nStatus : accepted\nDecider: Someone\nCategory: rules\n",
               "# D\nStatus: accepted\nDecider: Someone\nCategory: other\nCategory: money\n",
               "# D\n| Status | accepted | note |\n| Decider | Someone | x |\n| Category | rules | y |\n")
        for body in bad:
            with self.subTest(body=body):
                self.assertBlocked(p.write(f, body), "person")
        for d in ("-", "?", "unknown", "nobody", "to be decided", "tbd."):
            with self.subTest(decider=d):
                self.assertBlocked(p.write(f, f"# D\nStatus: accepted\nDecider: {d}\nCategory: other\n"), "named decider")
        self.assertAllowed(p.write(f, "# D\n| Status | Category | Decider |\n|---|---|---|\n| proposed | rules | Someone |\n"))

    def test_split_import(self):
        p = self.project()
        self.blocked(p, ["python3 -c 'import \\\ngate'", "python3 - <<X\nfrom \\\ngate import run\nX"])

    def test_line_only_roles_cannot_redirect(self):
        p = self.project()
        self.blocked(p, ["python3 gate.py rubric 4b > src/x.py", "python3 gate.py hash 4b > foo.md"], role="psychologist")
        self.blocked(p, ["python3 gate.py hash 4b > foo.md"], role="ux-designer")


if __name__ == "__main__":
    unittest.main()
