"""Tests added after the seventh review (backend r7 findings 1 to 5, and the cheap notes): option values and device paths
for stdin scripts, bundled target options, git apply and patch, short git option prefixes, a link made and used in one
command. All data is made up."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from helpers import Base  # noqa: E402

LEDGER = "ideas/demo/reviews.md"


class Round7(Base):
    def blocked(self, p, cmds, role=None, text=None):
        for cmd in cmds:
            with self.subTest(cmd=cmd):
                self.assertBlocked(p.bash(cmd, role=role), text)

    def allowed(self, p, cmds):
        for cmd in cmds:
            with self.subTest(cmd=cmd):
                self.assertAllowed(p.bash(cmd))

    # (1) stdin scripts behind option values and device paths
    def test_stdin_with_option_values_and_devices(self):
        p = self.project()
        self.blocked(p, ["echo 'print(1)' | python3 -W ignore", "python3 -X dev <<< 'print(1)'", "echo 1 | ruby -I lib",
                         "echo 1 | ruby -r json", "echo 1 | perl -I lib", "echo 1 | php -d x=1", "echo 1 | node -r x.js",
                         "echo 1 | python3 /dev/stdin", "echo 1 | node /dev/stdin", "echo 1 | php -f /dev/stdin",
                         "echo 1 | python3 /dev/fd/0", "echo 1 | python3 -u /proc/self/fd/0", "echo 1 | python3 -W ignore -u",
                         f"echo 'open(\"{LEDGER}\",\"a\")' | python3 -W ignore", "echo 1 | python3 -Wignore",
                         "echo 1 | python3 --unknown-opt value"], text="stdin")
        self.blocked(p, ["echo 'ls' | sh -o pipefail", "echo ls | bash -O extglob", "echo ls | bash --rcfile x",
                         "echo ls | sh /dev/stdin", "echo ls | bash /dev/fd/0", "echo ls | bash -s", "echo ls | sh +o pipefail"])
        self.allowed(p, ["echo 1 | python3 -W ignore /tmp/ec-s.py", "echo 1 | python3 -X dev /tmp/ec-s.py",
                         "echo 1 | ruby -I lib /tmp/ec-s.rb", "echo 1 | node -r x.js /tmp/ec-s.js", "echo 1 | php -f /tmp/ec-s.php",
                         "echo 1 | bash -o pipefail /tmp/ec-s.sh", "echo 1 | python3 -u /tmp/ec-s.py arg"])

    # (2) target options that are bundled, attached or abbreviated
    def test_target_options(self):
        p = self.project()
        cmds = []
        for opt in ("-ft process", "-at process", "-vt process", "-Dt process", "-Ct process", "-tprocess", "--target-d=process",
                    "--t=process", "--target process", "--target-directory process", "--target-directory=process"):
            cmds += [f"cp {opt} /tmp/ec-a/process.json", f"install {opt} /tmp/ec-a/process.json", f"mv {opt} /tmp/ec-a/process.json"]
        cmds += ["cp -ft ideas/demo /tmp/ec-a/reviews.md", "cp -tideas/demo /tmp/ec-a/reviews.md", "cp --target-d=ideas/demo /tmp/ec-a/reviews.md",
                 "mv --target-d=ideas/demo /tmp/ec-a/reviews.md", "ln -s --target-d=ideas/demo /tmp/ec-a/reviews.md", "cp -rt ideas/demo /tmp/ec-d/.",
                 "cp -rft ideas/demo /tmp/ec-d/"]
        self.blocked(p, cmds)
        self.allowed(p, ["cp -t /tmp/ec-t /tmp/ec-a", "cp -ft /tmp/ec-t /tmp/ec-a", "cp --target-d=/tmp/ec-t /tmp/ec-a",
                         "install -Dt /tmp/ec-t /tmp/ec-a"])

    # (3) git apply and patch
    def test_apply_and_patch(self):
        p = self.project()
        self.blocked(p, ["git apply --check --apply p", "git apply --stat --apply p", "git apply --check --ap p",
                         "git apply --summary --reject p", "git apply --check --3way p", "git apply --check -3 p",
                         "patch -r -C -i p", "patch -z --dry-run -i p", "patch -b --dry-run -i p", "patch -p1 --dry-run -i p",
                         "patch -i p", "patch -o x -i p"])
        self.allowed(p, ["git apply --check p", "git apply --stat p", "git apply --numstat --summary p", "git apply --check -p1 p",
                         "patch --dry-run -i p", "patch -C -i p"])

    # (4) short prefixes of destructive git options
    def test_short_git_prefixes(self):
        p = self.project()
        self.blocked(p, ["git reset --h", "git reset --ha", "git reset --k HEAD~1", "git reset --m", "git checkout --f",
                         "git checkout --f HEAD~1", "git checkout --fo", "git switch --fo main", "git clean --f", "git clean --fo",
                         "git checkout-index --f -a", "git push --mirror", "git push --m", "git push --for", "git sparse-checkout disable",
                         "git sparse-checkout set docs", "git checkout --di"])
        self.allowed(p, ["git reset --mixed", "git reset --soft HEAD~1", "git clean -n", "git clean --dry-run", "git sparse-checkout list",
                         "git switch main"])

    # (5) a link made and used in one command
    def test_link_then_dotdot(self):
        p = self.project()
        root = p.root
        self.blocked(p, [f"ln -s {root}/docs /tmp/ec-d && echo x >> /tmp/ec-d/../{LEDGER}",
                         f"ln -s {root}/docs /tmp/ec-d && rm /tmp/ec-d/../{LEDGER}",
                         "ln -sf docs /tmp/ec-d && cp /tmp/ec-a /tmp/ec-d/../process/process.json",
                         f"ln -s {root}/docs /tmp/ec-d", f"ln -s {root} /tmp/ec-d", "ln -s docs /tmp/ec-d", "ln -s . /tmp/ec-d",
                         "ln -s /tmp/ec-a /tmp/ec-d && cat /tmp/ec-d/../ec-x", "cp -s docs /tmp/ec-d", f"ln -s /dev/stdin /tmp/ec-i",
                         "ln -s /proc/self/fd/0 /tmp/ec-i"])
        self.allowed(p, ["ln -s README.md /tmp/ec-r", "ln -s /tmp/ec-a /tmp/ec-b", "cat ../x 2>/dev/null; echo done"])

    # the cheap notes
    def test_archivers_and_inline_words(self):
        p = self.project()
        self.blocked(p, [f"tar -cf {LEDGER} /tmp/ec-a", f"tar -rf {LEDGER} /tmp/ec-a", f"tar cf {LEDGER} /tmp/ec-a",
                         f"tar --file={LEDGER} -c /tmp/ec-a", f"gzip {LEDGER}", f"bzip2 -k {LEDGER}", f"xz {LEDGER}", f"zip {LEDGER} /tmp/ec-a",
                         "tar -xPf /tmp/ec-a.tar -C /tmp/ec-t", "tar --absolute-names -xf /tmp/ec-a.tar -C /tmp/ec-t",
                         f"python3 -c \"import pickle; pickle.dump(1, open('{LEDGER}','wb'))\"",
                         f"python3 -c \"open('{LEDGER}','r+').write('x')\"", f"python3 -c \"import fileinput; fileinput.input('{LEDGER}', inplace=1)\"",
                         f"caffeinate -t 5 tee {LEDGER}", f"arch -arm64 tee {LEDGER}", f"taskset 1 tee {LEDGER}",
                         f"chrt 1 tee {LEDGER}", f"/usr/bin/time -f %e tee {LEDGER}"])
        self.allowed(p, ["gzip -c /tmp/ec-a > /tmp/ec-a.gz", "tar -cf /tmp/ec-a.tar /tmp/ec-b", "tar -xf /tmp/ec-a.tar -C /tmp/ec-t"])


if __name__ == "__main__":
    unittest.main()
