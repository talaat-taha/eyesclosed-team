# Release: eyesclosed-team 0.1.0-beta.1

Status: the release is one commit holding 88 files, manifest hash `a6752247bfbb1876064ffb941a189832cc376c22633dcae13a76697ba19dc049` (this file is left out of the manifest). It is covered by the Backend PASS (2026-12-09 update round) and QA r10 PASS (`qa/merges/2026-12-09-s03-plugin-beta1.r10.md`). A Compliance review of this commit is still to come; do not update the repo or share the link until it passes.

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

The repository tl3ttarek/eyesclosed-team exists. The owner replaces `main` with the new commit and tags it. Needs `git`, logged in to GitHub. Check first that `.claude-plugin/plugin.json` reads `0.1.0-beta.1` and that the manifest hash above matches the commit's tree.

    cd plugin
    git push --force origin main
    git tag eyesclosed-team--v0.1.0-beta.1
    git push origin eyesclosed-team--v0.1.0-beta.1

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

Tree: 88 files, manifest hash `a6752247bfbb1876064ffb941a189832cc376c22633dcae13a76697ba19dc049`, recomputed with the recipe above after removing `__pycache__`. It equals the hash QA r10 cites. Any edit to the tree voids it and every result below.

| Check | Result | File |
|---|---|---|
| Backend (about 450 commands through the gate, 186 hook tests) | PASS (2026-12-09 update round) | reported to the PM, no file |
| QA r10 (186 tests on Python 3.14 and 3.12, `claude plugin validate --strict`, install and uninstall, three scenarios, README against the P0 file) | PASS | `qa/merges/2026-12-09-s03-plugin-beta1.r10.md` |
| Compliance review of the commit | to come | |
| Live test P0 (stand-in plugin, `claude -p` only) | PASS, not this plugin's own gate | `qa/merges/2026-12-09-s03-p0-spike.md` |

Not seen live, so not claimed: this plugin's own gate under Claude Code, interactive sessions, the default prompting permission mode, a marketplace install, C6 after compact, the missing-`python3` branch. Try a marketplace install once the repo shows the new commit.

## Ready to share?

Not until the Compliance review passes, the update is done and the checks after updating are green.
