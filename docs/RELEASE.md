# Release: eyesclosed-team 0.1.0-beta.2

Status: 95 files, manifest hash `c6a7dbddbfa7ecbe4ae4c46b9c64a366c96b2a1a4a92b285522faa8a3659dcd3` (this file is left out of the manifest). What changed is in `CHANGELOG.md`. The checks that were run, and those that were not, are in the table below.

## Tree manifest hash

Any edit to the tree changes the hash. The value is in "Checks on the release tree" below; recompute with the recipe here and compare before updating (`docs/RELEASE.md` itself is left out of it).

How it is built: for every file under the plugin folder (skip the version-control folder, `__pycache__`, `.qa`, `*.pyc`, `.DS_Store` and `docs/RELEASE.md`), take `sha256(file bytes)`. Make one line per file, `<hash>  <relative path>`, sort by path, join with a newline, end with a newline, and take the SHA-256 of that text. To recompute, save this as `manifest.py` outside the plugin folder and run `python3 -I manifest.py plugin`:

    import hashlib, os, sys
    root = sys.argv[1]
    skip_dirs = ("__pycache__", ".qa", ".git")
    lines = []
    for d, ds, fs in os.walk(root):
        ds[:] = [x for x in ds if x not in skip_dirs]
        for f in fs:
            if f == ".DS_Store" or f.endswith(".pyc"): continue
            p = os.path.join(d, f)
            rel = os.path.relpath(p, root)
            if rel == os.path.join("docs", "RELEASE.md"): continue
            lines.append("%s  %s" % (hashlib.sha256(open(p, "rb").read()).hexdigest(), rel))
    lines.sort(key=lambda l: l.split("  ", 1)[1])
    print(len(lines), "files", file=sys.stderr)
    print(hashlib.sha256(("\n".join(lines) + "\n").encode()).hexdigest())

Remove test leftovers (`__pycache__`, `.qa`) before committing. The gate and the test runner switch bytecode off, so a normal test run leaves none. If you ran something else (a plain `python3` import, an editor), delete them: look in `hooks/` and `hooks/gatelib/` for `__pycache__` and remove each one. Run the tests as `PYTHONDONTWRITEBYTECODE=1 python3 -B hooks/tests/run_tests.py`.

## Update (the owner runs this, not an agent)

The repository tl3ttarek/eyesclosed-team exists. The owner adds the new commit to `main` and tags it. No force push is needed. Needs `git`, logged in to GitHub. Check first that `.claude-plugin/plugin.json` reads `0.1.0-beta.2` and that the manifest hash above matches the commit's tree.

    cd plugin
    git push origin main
    git tag eyesclosed-team--v0.1.0-beta.2
    git push origin eyesclosed-team--v0.1.0-beta.2

The tag form `<plugin>--v<version>` is the one the Claude Code plugin-dependencies docs name (checked 2026-12-07), so a later version can be pinned by tag. The post goes out only after the repo shows the new commit, the LICENSE and the tag.

## Beta user install

In Claude Code:

    /plugin marketplace add tl3ttarek/eyesclosed-team
    /plugin install eyesclosed-team@eyesclosed-team

Installing shows the hooks for review. Tell beta users to read them: they are short, stdlib-only Python 3. The README says what the hooks can and cannot stop.

## Check after updating

1. In a clean empty folder with no other plugins, run the two install commands. Both must succeed, and `claude plugin validate --strict` on a fresh clone must pass.
2. Start one sample idea with the plugin's first skill. Confirm the hook creates its state files, refuses code before the entry items are done, and lets a normal read work.
3. Confirm the repo shows the MIT licence, "Copyright (c) 2026 Eyes Closed" and the tag.
4. Run the secret scan on the fresh clone: no leaks.

## Checks on the release tree

Tree: 95 files, manifest hash `c6a7dbddbfa7ecbe4ae4c46b9c64a366c96b2a1a4a92b285522faa8a3659dcd3`, computed with the recipe above, leaving out the untracked `ideas/` folder. Any edit to the tree voids it and every result below.

| Check | Result |
|---|---|
| All hook tests, 204 of them, each file in its own process, on the installed Python only | PASS |
| `claude plugin validate --strict` | PASS |
| Fresh review of the first round of changes | 15 points found, all worked in |
| Compliance review of this tree (2026-12-26, fourth round, by a model). The gate's own code was not read, apart from the version line | PASS |

Not checked for this version: a live run of any step under the new rules, a second Python version, install and uninstall, a marketplace install, the scenarios QA ran for beta.1, and the points beta.1 listed as not seen live. A project that is already started keeps its own copy of `process/process.json`, so the new exit lines reach it only when that file is replaced by the person.

## Ready to share?

Not until the update is done and the checks after updating are green.
