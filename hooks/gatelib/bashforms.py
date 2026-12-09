"""B1 and B2: shell forms. A list of known forms, not a sandbox. Forms not on the list slip (the README says so)."""
import fnmatch
import glob
import os
import re
import shlex

from . import lines as L
from . import paths as P
from . import rules
from .state import ID_RE, PROTECTED_TOP, Idea, Refuse, cf, current_idea, dirty_paths, ideas_dirname, opt, tree_hash

ONLY_LINE_ROLES = ("psychologist", "ux-designer")
LINE_ALLOWED = ("line", "rubric", "hash")
OPS = {";", "&&", "||", "|", "&", "|&"}
GNU_NAMES = ("tee", "cp", "install", "ln", "mv", "rm", "unlink", "rmdir", "shred", "touch", "truncate", "mkdir", "chmod",
             "chown", "chgrp", "dd", "sed", "find", "tar", "patch", "awk", "env", "nice", "timeout", "stdbuf", "nohup", "xargs", "ed")
TILDE_OK = re.compile(r"~(?:[A-Za-z_][A-Za-z0-9_.-]*)?(?:/|$)")
ESCAPABLE = ";&|()"  # inside quotes or after a backslash these are plain text, not operators
PLACEHOLDER_BASE = 0xE000
CODE_LETTERS = {"python": "cm", "node": "ep", "ruby": "e", "perl": "eE", "php": "rBRFE", "osascript": "e"}
# Short options that take a value (separate or attached). A value that is counted as the script name would hide a stdin
# script, so these lists lean wide: skipping a real script word only makes the gate refuse, never allow.
VALUE_LETTERS = {"python": "WXQ", "node": "rC", "ruby": "IrCEF", "perl": "IMmDdFCx", "php": "dcz", "osascript": "l",
                 "shell": "oO"}
SCRIPT_LETTERS = {"php": "f"}  # an option whose value is the script file
LONG_VALUE = ("--require", "--import", "--loader", "--experimental-loader", "--input-type", "--conditions", "--title", "--env-file",
              "--check-hash-based-pycs", "--config", "--import-map", "--rcfile", "--init-file", "--watch-path", "--disable-warning")
LONG_CODE = ("--eval", "--print", "--command", "--module", "--exec", "--execute")
PWSH_VALUE = ("-executionpolicy", "-ep", "-workingdirectory", "-wd", "-configurationname", "-inputformat", "-outputformat",
              "-windowstyle", "-version", "-settingsfile", "-custompipename")
PWSH_CODE = ("-c", "-command", "-encodedcommand", "-e", "-ec")
SUBCOMMAND_RUNNERS = ("deno", "bun")
DEVICE_PREFIXES = ("/dev/", "/proc/")
INTERP = ("python", "python3", "python2", "node", "ruby", "perl", "php", "deno", "bun", "pwsh", "osascript")
SHELLS = ("sh", "bash", "zsh", "dash", "ksh", "ash", "mksh", "rbash", "fish", "csh", "tcsh")
KEYWORDS = ("{", "}", "then", "do", "else", "elif", "if", "while", "until", "!", "time")
WRAPPERS = ("sudo", "env", "command", "nohup", "time", "nice", "exec", "builtin", "xargs", "timeout",
            "ionice", "setsid", "stdbuf", "caffeinate", "doas", "arch", "taskset", "chrt")
ONE_POSITIONAL_WRAPPERS = ("timeout", "taskset", "chrt")  # a duration, a CPU mask or a priority comes before the command
WRAPPER_VALUE_OPTS = {
    "sudo": ("-u", "-g", "-h", "-p", "-C", "-D", "-R", "-T", "-U", "-r", "-t"),
    "doas": ("-u", "-C"),
    "env": ("-u", "-C", "-S"),
    "nice": ("-n",),
    "ionice": ("-c", "-n", "-p"),
    "xargs": ("-I", "-n", "-P", "-L", "-d", "-s", "-E", "-a"),
    "timeout": ("-s", "-k"),
    "stdbuf": ("-i", "-o", "-e"),
    "caffeinate": ("-t", "-w"),
    "time": ("-f", "-o"),
    "arch": ("-e",),
    "taskset": ("-p",),
    "chrt": (),
}
WRITEY = re.compile(r"write|unlink|remove|delete|\brm(?:Sync|dir)?\b|rename|shutil|truncate|rmtree|\.move|\.copy|\bFile\.(?!read|exist|file\?|directory|basename|dirname|extname|join|expand_path|foreach|size|stat)|FileUtils|\bfs\.(?!read|exist|stat|lstat|access|createRead)|\bIO\.(?!read|foreach)|\bos\.(?:remove|unlink|rename|replace|rmdir|removedirs|system|popen|truncate|chmod|link|symlink|write|mkdir|makedirs|exec\w*|spawn\w*)|subprocess|\bsystem\b|popen|open\([^)]*[\"'](?:[wax][bt]?\+?|r[bt]?\+)[\"']|fileinput|FileHandler|zipfile|tarfile|gzip\.|bz2\.|lzma\.|\bcopy\(|>>|\bsed\b.*-i|append|put_contents|copyfile|O_WRONLY|O_RDWR|O_APPEND|\bos\.open|\btouch\b|\bsysopen|\bopen\b[^)]*[\"']\+?>|-content\b|out-file", re.I)
PROTECTED_WORDS = re.compile(r"\bideas\b|reviews\.md|status\.md|log\.jsonl|process\.json|\.claude|\.git/|\bhooks/|\bprocess/|\.claude-plugin|\.tickets")
GATE_RE_JOIN = re.compile(r"\\\r?\n")
GATE_INTERNALS = re.compile(r"gatelib|cli\.COMMANDS|\bgate\.py\b|\bimport\b[^\n;]*\bgate\b|\bfrom\s+gate\s+import|\bgate\.run\b|__import__|importlib|\brunpy\b|\bPYTHONPATH\b")
HOOK_EVENTS = ("user-prompt", "session-start", "pre-tool", "post-tool")
GATE_SUBS = ("line", "check", "init", "status", "hash", "rubric", "selftest")
PLUGIN_ROOT_FORM = re.compile(r"^\$\{?CLAUDE_PLUGIN_ROOT\}?/[\w./-]*$")
FIND_SAFE_EXEC = ("grep", "egrep", "fgrep", "rg", "cat", "head", "tail", "wc", "ls", "file", "stat", "diff", "cmp",
                  "sha256sum", "shasum", "md5sum", "md5", "echo", "printf", "basename", "dirname", "test", "true", "[")
BRACE_RE = re.compile(r"\{[^{}]*(?:,|\.\.)[^{}]*\}")
BRACE_ARG_CMDS = ("rm", "rmdir", "unlink", "shred", "curl", "wget", "git", "gh", "rsync", "scp", "sftp", "ftp", "aws", "gsutil",
                  "npm", "pnpm", "yarn", "cargo", "gem", "poetry", "uv", "bun", "dotnet", "sendmail", "mail", "mailx", "mutt",
                  "msmtp", "find", "truncate", "dd")
GATE_WORDS = HOOK_EVENTS + GATE_SUBS
HEREDOC_AT = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
SHELL_C = re.compile(r"-[A-Za-z]*c[A-Za-z]*")
SUBST = re.compile(r"\$\(([^()]*)\)|`([^`]*)`|[<>]\(([^()]*)\)")  # $( ), backticks and process substitution
MAX_NEST = 2


# ---------- reading the command text ----------

def has_brace(w):
    """A word the shell would expand from braces (`{a,b}`, `{1..3}`). A word with a space or a quote in it was quoted text."""
    return bool(BRACE_RE.search(w)) and not re.search(r"[\s\"']", w)


def expand_braces(w, budget=256):
    """The words a brace word expands to (`{a..b}` becomes a `*`, so it matches anything)."""
    out = [w]
    for _ in range(8):
        nxt, changed = [], False
        for x in out:
            m = re.search(r"\{([^{}]*)\}", x)
            if not m:
                nxt.append(x)
                continue
            changed = True
            body = m.group(1)
            alts = body.split(",") if "," in body else (["*"] if ".." in body else ["\x00" + body + "\x01"])
            nxt += [x[:m.start()] + a + x[m.end():] for a in alts]
        out = nxt[:budget]
        if not changed:
            break
    return [x.replace("\x00", "{").replace("\x01", "}") for x in out]


def may_be_gate_word(w):
    """True when a word the shell expands (braces or a glob) could turn into a gate subcommand or a hook event."""
    if PLUGIN_ROOT_FORM.match(w) or re.search(r"[\s\"']", w) or not (has_brace(w) or any(c in w for c in "*?[")):
        return False
    return any(fnmatch.fnmatchcase(n, e) for e in expand_braces(w) for n in GATE_WORDS)


def cmdname(w):
    """The program a word names: the base name, and a GNU coreutils name with its `g` prefix (`gtee`, `gcp`) as the plain one."""
    b = os.path.basename(w)
    return b[1:] if len(b) > 1 and b[0] == "g" and b[1:] in GNU_NAMES else b


def bad_tilde(p):
    """A word that starts with `~` and is not `~`, `~/x` or `~user/x`: `~+` and `~-` are the current and the previous
    folder in the shell, which the gate does not track, and `~1` or `~+2` name a stack entry."""
    return p.startswith("~") and not TILDE_OK.match(p)


def heredoc_delims(ln):
    """Delimiters a line opens. Skips '<<<', text inside single quotes and shift operators in (( ))."""
    res, q, i, n = [], None, 0, len(ln)
    while i < n:
        ch = ln[i]
        if q == "'":
            q = None if ch == "'" else q
            i += 1
        elif ch == "\\":
            i += 2
        elif ch == "'" and q is None:
            q = "'"
            i += 1
        elif ch == '"':
            q = None if q == '"' else '"'
            i += 1
        elif ln.startswith("<<<", i):
            i += 3
        elif ln.startswith("<<", i):
            before = ln[:i]
            m = HEREDOC_AT.match(ln, i)
            if before.count("((") > before.count("))") or not m:
                i += 2
            else:
                res.append(m.group(2))
                i = m.end()
        else:
            i += 1
    return res


def strip_heredocs(cmd, lenient=False):
    """(the command without heredoc bodies, the bodies as one text). An unterminated heredoc is refused."""
    out, bodies, queue = [], [], []
    for ln in cmd.split("\n"):
        if queue:
            if ln.strip() == queue[0]:
                queue.pop(0)
            else:
                bodies.append(ln)
            continue
        out.append(ln)
        queue = heredoc_delims(ln)
    if queue and not lenient:  # lenient: text cut out of $( ), where the closing line sits outside
        raise Refuse("B1", "Blocked: a heredoc in this shell command never ends, so the gate cannot tell where the commands start again. Write it more simply.", True)
    return "\n".join(out), "".join(b + "\n" for b in bodies)


def protect(ch):
    """An operator character that is plain text (quoted or escaped) becomes a private-use character,
    so that segments() does not split on it. unprotect() puts it back."""
    return chr(PLACEHOLDER_BASE + ESCAPABLE.index(ch)) if ch in ESCAPABLE else ch


def unprotect(t):
    return re.sub("[\ue000-\ue004]", lambda m: ESCAPABLE[ord(m.group()) - PLACEHOLDER_BASE], t)


def newlines_to_semicolons(cmd):
    """Newlines outside quotes become `;`. A backslash plus newline is a line join and disappears.
    Operator characters that are quoted or escaped are protected (see protect)."""
    res, q, esc = [], None, False
    for ch in cmd:
        if esc:
            esc = False
            if ch == "\n":
                res.pop()  # the backslash: a line join, the command goes on
            elif q is None:
                res.pop()
                res.append(protect(ch) if ch in ESCAPABLE else "\\" + ch)
            else:
                res.append(protect(ch))
        elif ch == "\\" and q != "'":
            res.append(ch)
            esc = True
        elif q:
            res.append(protect(ch) if q else ch)
            if ch == q:
                res[-1] = ch
                q = None
        elif ch in "'\"":
            res.append(ch)
            q = ch
        elif ch == "\n":
            res.append(" ; ")
        else:
            res.append(ch)
    return "".join(res)


def tokenize(cmd):
    lex = shlex.shlex(newlines_to_semicolons(cmd), posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    lex.commenters = ""
    return list(lex)


def segments_flagged(toks):
    """[(segment, piped)]: piped is True when a `|` or `|&` stands between this segment and the one before it.
    A process substitution `<(...)` or `>(...)` is its own segment (judged as a command). The words after its `)` go on
    in the outer segment, so `cp <(a) process/p` still reads as one `cp` with its target."""
    res, cur, ops, piped = [], [], set(), False
    stack = []  # None for a plain "(", else the outer (segment, piped, ops) saved while inside a substitution
    for t in toks:
        if t in ("<(", ">("):
            cur.append(t)
            stack.append((cur, piped, ops))
            cur, ops, piped = [], set(), False
        elif stack and t and set(t) <= set(";&|()"):
            rest = ""
            for ch in t:
                if ch in "()":
                    if cur:
                        res.append((cur, piped))
                    cur, ops = [], set()
                    if ch == "(":
                        stack.append(None)
                    else:
                        top = stack.pop() if stack else None
                        if top:
                            cur, piped, ops = top
                else:
                    rest += ch
            if rest:
                if cur:
                    res.append((cur, piped))
                    cur, ops = [], set()
                ops.add(rest)
        elif t in OPS or (t and set(t) <= set(";&|()")):
            if cur:
                res.append((cur, piped))
                cur, ops = [], set()
            ops.add(t)
        else:
            if not cur:
                piped = bool(ops & {"|", "|&"})
            cur.append(unprotect(t))
    while True:
        if cur:
            res.append((cur, piped))
        while stack and stack[-1] is None:
            stack.pop()
        if not stack:
            break
        cur, piped, ops = stack.pop()
    return res


def segments(toks):
    return [s for s, _ in segments_flagged(toks)]


def is_redir(t):
    if not t or ">" not in t:
        return False
    return set(t) <= set("<>&0123456789") or bool(re.fullmatch(r"[0-9&]*>>?\|", t))


def strip_prefix(seg):
    """Drop shell keywords, VAR=val and wrapper words (with their option values) at the front."""
    return seg[prefix_info(seg)[0]:]


def prefix_info(seg):
    """(where the command starts, [(wrapper, its option words)]) after keywords, VAR=val and wrappers."""
    i = 0
    wraps = []
    while i < len(seg):
        w = seg[i]
        b = cmdname(w)
        if w in KEYWORDS:
            i += 1
        elif re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", w):
            i += 1
        elif b in WRAPPERS:
            i += 1
            vals = WRAPPER_VALUE_OPTS.get(b, ())
            opts = []
            wraps.append((b, opts))
            while i < len(seg) and seg[i].startswith("-") and seg[i] != "--":
                a = seg[i]
                opts.append(a)
                i += 1
                if a in vals and i < len(seg):
                    i += 1
            if i < len(seg) and seg[i] == "--":
                i += 1
            if b in ONE_POSITIONAL_WRAPPERS and i < len(seg):
                i += 1  # the duration, mask or priority
        else:
            break
    return i, wraps


def flags_and_args(args):
    fl = [a for a in args if a.startswith("-") and a != "-"]
    pos = [a for a in args if not a.startswith("-") or a == "-"]
    return fl, pos


def git_parse(args):
    """(subcommand, its arguments, the folder git was pointed at or None). Skips git's own options."""
    base, i = None, 0
    while i < len(args):
        a = args[i]
        if a == "-C" and i + 1 < len(args):
            base = os.path.join(base, args[i + 1]) if base else args[i + 1]
            i += 2
        elif a == "--work-tree" and i + 1 < len(args):
            base = args[i + 1]
            i += 2
        elif a.startswith("--work-tree="):
            base = a.split("=", 1)[1]
            i += 1
        elif a in ("-c", "--git-dir", "--namespace", "--super-prefix", "--config-env", "--exec-path") and i + 1 < len(args):
            i += 2
        elif a.startswith("-"):
            i += 1
        else:
            return a, args[i + 1:], base
    return "", [], base


def under(base, p):
    if p.startswith("~"):
        return p  # the shell expands it before git sees it, so the folder git was pointed at does not apply
    return os.path.join(base, p) if base and not os.path.isabs(p) else p


# ---------- write targets ----------

def write_targets(seg):
    """(path, mode) pairs a segment would write, change or remove (known forms only).
    mode: w = written or changed, rm = removed, tree = a folder and everything in it is removed or moved."""
    out = []
    for i, t in enumerate(seg):
        if is_redir(t) and (not t.startswith("<") or t.startswith("<>")):
            nxt = seg[i + 1] if i + 1 < len(seg) else ""
            if t.endswith("&") and re.fullmatch(r"\d+|-", nxt):
                continue
            if nxt:
                out.append((nxt, "w"))
    body = []
    skip = False
    for t in seg:
        if is_redir(t):
            skip = True
            continue
        if skip:
            skip = False
            continue
        body.append(t)
    seg = strip_prefix(body)
    if not seg:
        return out
    cmd = cmdname(seg[0])
    args = seg[1:]
    fl, pos = flags_and_args(args)
    shortf = "".join(a[1:] for a in fl if not a.startswith("--"))
    if cmd == "tee":
        out += [(p, "w") for p in pos]
    elif cmd in ("cp", "install", "ln", "mv", "rsync"):
        t, tpos = target_option(cmd, args) if cmd in TARGET_CMDS else (None, pos)
        has_t = bool(t)
        if t:
            srcs = tpos
        else:
            t = pos[-1] if pos else None
            srcs = pos[:-1]
        if t:
            out.append((t, "w"))
            out += [(os.path.join(t, os.path.basename(s.rstrip("/"))), "w") for s in srcs]  # a file dropped into a folder
        if not has_t:
            # An option's value (`--exclude foo`, `-S .bak`) may come after the real target and look like the last word.
            # So every word but the first is checked as a target. A protected path named as a later source is refused too.
            out += [(p, "w") for p in pos[1:]]
        if cmd == "mv":
            out += [(s, "tree") for s in srcs]
        elif cmd == "ln":
            # A link to a protected file is a way to edit it, and a link to `ideas/` or `ideas/<id>` lets a later write in
            # the same command reach the ledger through the link (the gate resolves links when it looks, not later).
            out += [(s, "tree") for s in srcs]
        elif cmd == "cp" and (re.search("[sl]", shortf) or any(a in ("--symbolic-link", "--link") for a in fl)):
            out += [(s, "tree") for s in srcs]  # `cp -s` and `cp -l` make links the same way
        elif cmd == "rsync":
            out += rsync_writes(args)
    elif cmd == "tar":
        first = args[0] if args else ""
        old_style = first if first and not first.startswith("-") else ""
        shorts = [a[1:] for a in args if a.startswith("-") and not a.startswith("--") and len(a) > 1]
        make = any(c in b for b in shorts + [old_style] for c in "cru") or any(a in ("--create", "--append", "--update") for a in args)
        if make:
            for j, a in enumerate(args):
                if a.startswith("--file="):
                    out.append((a.split("=", 1)[1], "w"))
                elif a == "--file" and j + 1 < len(args):
                    out.append((args[j + 1], "w"))
                elif a.startswith("-") and not a.startswith("--") and a.endswith("f") and j + 1 < len(args):
                    out.append((args[j + 1], "w"))
            if first and not first.startswith("-") and "f" in first and len(args) > 1:
                out.append((args[1], "w"))
    elif cmd in ("gzip", "gunzip", "bzip2", "bunzip2", "xz", "unxz", "zstd", "unzstd", "compress", "uncompress", "lzma", "unlzma"):
        if not any(a in ("-c", "--stdout", "--to-stdout", "-t", "--test", "-l", "--list") for a in fl):
            out += [(p, "w") for p in pos]
    elif cmd == "zip":
        out += [(p, "w") for p in pos[:1]]
    elif cmd in ("rm", "unlink", "rmdir", "shred"):
        rec = "r" in shortf.lower() or "--recursive" in fl
        out += [(p, "tree" if rec else "rm") for p in pos]
    elif cmd in ("touch", "truncate", "mkdir", "chmod", "chown", "chgrp"):
        out += [(p, "w") for p in pos]
    elif cmd in ("sed", "gsed", "perl", "ruby") and any(re.match(r"^-[A-Za-z]*i", a) or a == "--in-place" or a.startswith("--in-place=") for a in args):
        out += [(p, "w") for p in pos]
    elif cmd in ("awk", "gawk") and ("inplace" in args or "--inplace" in args):
        out += [(p, "w") for p in pos]
    elif cmd in ("ed", "ex"):
        out += [(p, "w") for p in pos]
    elif cmd == "find":
        for j, a in enumerate(args):
            if a in ("-fprint", "-fprint0", "-fprintf", "-fls") and j + 1 < len(args):
                out.append((args[j + 1], "w"))
    elif cmd == "dd":
        out += [(a.split("=", 1)[1], "w") for a in args if a.startswith("of=")]
    elif cmd in ("curl", "wget"):
        out += transfer_writes(cmd, args)
    elif cmd == "git":
        sub, rest, base = git_parse(args)
        if sub in ("rm", "mv"):
            rec = any(a in ("-r", "-R") or (a.startswith("-") and not a.startswith("--") and "r" in a.lower()) for a in rest) or sub == "mv"
            out += [(under(base, a), "tree" if rec else "rm") for a in rest if not a.startswith("-")]
        elif sub in ("diff", "show", "log", "archive", "format-patch", "bundle", "blame", "grep", "shortlog", "range-diff"):
            for j, a in enumerate(rest):
                name = a.split("=", 1)[0]
                if name == "--output" or (sub == "archive" and long_opt(a, "--output", 4)):
                    out.append((a.split("=", 1)[1] if "=" in a else (rest[j + 1] if j + 1 < len(rest) else ""), "w"))
                elif sub in ("archive", "format-patch") and a in ("-o",) and j + 1 < len(rest):
                    out.append((rest[j + 1], "w"))
                elif sub == "format-patch" and name == "--output-directory":
                    out.append((a.split("=", 1)[1] if "=" in a else (rest[j + 1] if j + 1 < len(rest) else ""), "w"))
            if sub == "bundle" and len(rest) > 1 and rest[0] == "create":
                out.append((rest[1], "w"))
        elif sub in ("restore", "checkout"):
            # With `--`, only what follows is a path. Without it, any word may be one (`git checkout .`), so all are checked.
            # A path may be a folder, so the folder rule applies ("tree"). `.` is the folder git was run in.
            names = rest[rest.index("--") + 1:] if "--" in rest else [a for a in rest if not a.startswith("-")]
            out += [(under(base, a), "tree") for a in names]
    return [o for o in out if o[0]]


# curl and wget options that write a file. Short options are read letter by letter, so a bundle (`-so f`) and an attached
# value (`-of`) are seen. Long options are matched by any prefix of four characters or more, as both tools accept.
CURL_VALUE_LETTERS = "AbcCdDeEFHKmoPQrtTuUwxXyYz"
CURL_WRITE_LETTERS = "oDc"
CURL_WRITE_LONG = ("--output", "--output-dir", "--dump-header", "--cookie-jar", "--stderr", "--trace", "--trace-ascii", "--libcurl",
                   "--etag-save", "--hsts", "--alt-svc")
WGET_VALUE_LETTERS = "OoaPetTwQiBUlIXARDLHCnN"
WGET_WRITE_LETTERS = "OoaPe"
WGET_WRITE_LONG = ("--output-document", "--output-file", "--append-output", "--directory-prefix", "--save-cookies", "--warc-file",
                   "--rejected-log", "--save-headers-to", "--execute")


def transfer_writes(cmd, args):
    """Paths a curl or wget call writes through its output options: short options in bundled or attached form, long options
    by any prefix. A file named from the URL (`curl -O`, `wget -r`) is not seen."""
    value_letters, write_letters, write_long = ((CURL_VALUE_LETTERS, CURL_WRITE_LETTERS, CURL_WRITE_LONG) if cmd == "curl"
                                                else (WGET_VALUE_LETTERS, WGET_WRITE_LETTERS, WGET_WRITE_LONG))
    out = []
    k = 0
    while k < len(args):
        a = args[k]
        k += 1
        if a == "--":
            break
        if a.startswith("--"):
            name, eq, val = a.partition("=")
            if len(name) >= 4 and name != "--cookie" and any(full.startswith(name) for full in write_long):
                if not eq and k < len(args):
                    val = args[k]
                    k += 1
                if "--execute".startswith(name):
                    val = val.partition("=")[2].strip()  # a wgetrc command (`dir_prefix=DIR`): its value may be a path
                if val and val != "-":
                    out.append((val, "w"))
        elif a.startswith("-") and len(a) > 1:
            body = a[1:]
            for idx, c in enumerate(body):
                if c in value_letters:
                    rest = body[idx + 1:]
                    if not rest and k < len(args):
                        rest = args[k]
                        k += 1
                    if cmd == "wget" and c == "e":
                        rest = rest.partition("=")[2].strip()  # a wgetrc command (`logfile=PATH`): its value may be a path
                    if c in write_letters and rest and rest != "-":
                        out.append((rest, "w"))
                    break
    return out


RSYNC_PATH_OPTS = ("--log-file", "--write-batch", "--only-write-batch", "--backup-dir", "--temp-dir", "--partial-dir")


def rsync_writes(args):
    """Paths rsync writes through its own options, in both spellings (`--log-file=x` and `--log-file x`, `-T x`)."""
    res = []
    for j, a in enumerate(args):
        name = a.split("=", 1)[0]
        if name.startswith("--") and len(name) >= 5 and any(o.startswith(name) for o in RSYNC_PATH_OPTS):
            v = a.split("=", 1)[1] if "=" in a else (args[j + 1] if j + 1 < len(args) else "")
            res.append((v, "w"))
        elif a.startswith("-") and not a.startswith("--") and "T" in a[1:]:
            rest = a[a.index("T", 1) + 1:]  # `-T x`, `-Tx`, `-aT x`, `-avTx`
            v = rest or (args[j + 1] if j + 1 < len(args) else "")
            if v:
                res.append((v, "w"))
    return res


TARGET_CMDS = ("cp", "install", "mv", "ln")
SHORT_VALUE_LETTERS = {"cp": "St", "install": "Stgmo", "mv": "St", "ln": "St"}


def target_option(cmd, args):
    """(the folder named by a target option or None, the positional words without that option's value).
    GNU `cp`, `install`, `mv` and `ln` take `-t DIR`, `-tDIR`, `-ft DIR` (bundled), `--target-directory[=]DIR` and any
    prefix of it (`--t=`, `--target-d DIR`). BSD tools have none, and then this finds nothing."""
    letters = SHORT_VALUE_LETTERS.get(cmd, "St")
    t, pos, skip, opts_done = None, [], False, False
    for j, a in enumerate(args):
        if skip:
            skip = False
            continue
        if not opts_done and a == "--":
            opts_done = True
        elif not opts_done and a.startswith("--"):
            name = a.split("=", 1)[0]
            if len(name) >= 3 and "--target-directory".startswith(name):
                if "=" in a:
                    t = a.split("=", 1)[1]
                elif j + 1 < len(args):
                    t = args[j + 1]
                    skip = True
        elif not opts_done and a.startswith("-") and a != "-":
            body = a[1:]
            for idx, c in enumerate(body):
                if c in letters:
                    rest = body[idx + 1:]
                    if rest:
                        if c == "t":
                            t = rest
                    elif j + 1 < len(args):
                        if c == "t":
                            t = args[j + 1]
                            skip = True
                    break
        else:
            pos.append(a)
    return t, pos


def link_maker(cmd, args):
    """`ln`, `cp -s` and `cp -l` make links."""
    if cmd == "ln":
        return True
    fl, _ = flags_and_args(args)
    shortf = "".join(a[1:] for a in fl if not a.startswith("--"))
    return cmd == "cp" and (bool(re.search("[sl]", shortf)) or any(a in ("--symbolic-link", "--link") for a in fl))


DOTDOT = re.compile(r"(?:^|[/\s'\"=:])\.\.(?:$|[/\s'\"])")


def link_problem(root, cmd, args, cwd):
    """A link whose source is inside the project is judged by what it points at, and the link does not exist yet when the
    gate looks, so a later `..` through it is read as plain text. Only a plain file inside the project may be linked. A link
    to a device (stdin in disguise) is refused too."""
    tdir, pos = target_option(cmd, args)
    srcs = pos if tdir else pos[:-1]
    for s in srcs:
        if "$" in s or "`" in s:
            return f"{cmd} makes a link from {s!r}, a path the shell builds"
        if s.startswith(DEVICE_PREFIXES) or str(P.resolve(cwd, s)).startswith(DEVICE_PREFIXES):
            return f"{cmd} makes a link to a device or /proc entry"
        ex = os.path.expanduser(s)
        full = ex if os.path.isabs(ex) else os.path.join(cwd, ex)
        if P.rel_parts(root, P.resolve(cwd, s)) is not None and not (os.path.isfile(full) and not os.path.islink(full)):
            return f"{cmd} makes a link to {s!r}, which is inside the project and not a plain file"
    return None


APPLY_OK_FLAGS = ("--check", "--stat", "--numstat", "--summary", "--cached", "--index", "-v", "--verbose", "-z", "-R", "--reverse",
                  "--recount", "--ignore-whitespace", "--ignore-space-change", "-q", "--quiet", "--unidiff-zero", "--no-add", "--")
APPLY_OK_PREFIXES = ("-p", "-C", "--whitespace=", "--exclude=", "--include=", "--directory=")


def apply_is_read_only(rest):
    """The patch tool reads only with --check, --stat, --numstat or --summary and nothing else that could switch the apply on
    (`--apply`, `--reject`, `--3way` and their prefixes). Only a short list of flags is accepted."""
    if not any(a in ("--check", "--stat", "--numstat", "--summary") for a in rest):
        return False
    return all(not a.startswith("-") or a in APPLY_OK_FLAGS or a.startswith(APPLY_OK_PREFIXES) for a in rest)


def refused_form(root, seg, cwd):
    """Forms that change files the gate cannot name. Returns a message or None."""
    s = strip_prefix(seg)
    if not s:
        return None
    cmd = cmdname(s[0])
    args = s[1:]
    fl, pos = flags_and_args(args)
    if cmd == "git":
        sub, rest, _ = git_parse(args)
        if sub == "apply" and not apply_is_read_only(rest):
            return "git apply changes files the gate cannot name"
        if sub == "am":
            return "git am changes files the gate cannot name"
        if sub in ("restore", "checkout") and any(a.startswith(":") or a.startswith("--pathspec-from-file") for a in rest):
            return f"git {sub} with a pathspec the gate cannot name (a `:` form or a file of paths)"
    if cmd in ("cp", "rsync", "install", "mv", "ditto", "bsdtar", "ln"):
        merged = folder_merge(root, cmd, args, cwd)
        if merged:
            return merged
    if cmd == "patch" and not (args and args[0] in ("--dry-run", "--check", "-C")):
        return "patch changes files the gate cannot name"  # only a dry run named first counts: later words may be option values
    if cmd in TARGET_CMDS and link_maker(cmd, args):
        lp = link_problem(root, cmd, args, cwd)
        if lp:
            return lp
    if cmd == "tar":
        first = args[0] if args else ""
        shorts = [a[1:] for a in args if a.startswith("-") and not a.startswith("--") and len(a) > 1]
        extract = "--extract" in args or "--get" in args or any("x" in b for b in shorts) \
            or (first and not first.startswith("-") and "x" in first)
        if extract and (any(a == "--absolute-names" for a in args) or any("P" in b for b in shorts)
                        or (first and not first.startswith("-") and "P" in first)):
            return "tar extracts with absolute names, which can land anywhere"
        if extract:
            dest = "."
            for j, a in enumerate(args):
                if a in ("-C", "--directory") and j + 1 < len(args):
                    dest = args[j + 1]
                elif a.startswith("--directory="):
                    dest = a.split("=", 1)[1]
            if not is_temp_path(root, cwd, dest):
                return "tar extracts files the gate cannot name"
    if cmd == "unzip" and not any(a in ("-l", "-t", "-p", "-Z", "-v") for a in args):
        dest = "."
        for j, a in enumerate(args):
            if a == "-d" and j + 1 < len(args):
                dest = args[j + 1]
        if not is_temp_path(root, cwd, dest):
            return "unzip extracts files the gate cannot name"
    return None


def folder_merge(root, cmd, args, cwd):
    """A whole folder copied or synced into the project root, a ledger folder or a protected folder would overwrite
    files the gate never sees by name (`cp -R /tmp/d/ ideas/demo/`). Message or None."""
    t, pos = target_option(cmd, args) if cmd in TARGET_CMDS else (None, flags_and_args(args)[1])
    if t:
        srcs = pos
    else:
        t, srcs = (pos[-1] if pos else None), pos[:-1]
    if not t or "$" in t or "`" in t:
        return None
    parts = P.rel_parts(root, P.resolve(cwd, t))
    if parts is None:  # outside the project: W1 judges it
        return None
    if parts and cf(parts[0]) != cf(ideas_dirname()) and cf(parts[0]) not in {cf(x) for x in PROTECTED_TOP}:
        return None
    for s in srcs:
        if s.endswith(("/", "/.", "/..")) or s in (".", "..") or os.path.isdir(P.resolve(cwd, s)):
            return f"{cmd} of a whole folder into {t!r}, which merges files the gate cannot name"
    return None


# ---------- code a segment would run ----------

def gate_script(t):
    return t.endswith(".py")


def nested_shell_texts(seg, bodies):
    """Shell text that a shell, eval or gate.py check segment would run."""
    s = strip_prefix(seg)
    if not s:
        return []
    cmd = cmdname(s[0])
    args = s[1:]
    texts = []
    if cmd in SHELLS:
        j = next((k for k, a in enumerate(args) if SHELL_C.fullmatch(a)), None)
        if j is not None:
            k = j + 1  # after -c: skip `--`, option words and the values of -o, +o, -O, +O
            while k < len(args):
                a = args[k]
                if a == "--":
                    k += 1
                    break
                if a in ("-o", "+o", "-O", "+O"):
                    k += 2
                elif a.startswith(("-", "+")) and len(a) > 1:
                    k += 1
                else:
                    break
            if k < len(args):
                texts.append(args[k])
        else:
            here = [s[k + 1] for k, a in enumerate(s) if a == "<<<" and k + 1 < len(s)]
            texts += here
            if bodies:
                texts.append(bodies)
    elif cmd == "eval":
        texts.append(" ".join(args))
    for i, t in enumerate(s):
        if gate_script(t) and i + 1 < len(s) and s[i + 1] == "check":
            rest = s[i + 2:]
            if "--" in rest:
                texts.append(" ".join(rest[rest.index("--") + 1:]))
    return texts


def inner_code(seg, bodies):
    """Interpreter code text, for a protected-name read."""
    s = strip_prefix(seg)
    if not s:
        return []
    cmd = cmdname(s[0])
    texts = []
    base = re.sub(r"[\d.]+$", "", cmd)
    if base in INTERP or cmd in INTERP:
        for j, a in enumerate(s):
            if a in ("-c", "-e", "-E", "-p", "-r") and j + 1 < len(s):
                texts.append(s[j + 1])
        if bodies:
            texts.append(bodies)
    return texts


def joined(text):
    """A backslash and newline is a line join: `import \\<newline>gate` is `import gate`."""
    return GATE_RE_JOIN.sub("", text)


def substitutions(text):
    return [a or b or c for a, b, c in SUBST.findall(text)]


def check_target(root, proc, role, cwd, path, mode="w"):
    p = path
    if bad_tilde(p):
        raise Refuse("B1", f"Blocked: the shell writes to {p!r}, a path that starts with `~` and is not your home folder (`~+` and `~-` are folders the shell tracks and the gate does not). Write the real path.", True)
    if re.search(r"\{[^{}]*(,|\.\.)[^{}]*\}", p):
        raise Refuse("B1", f"Blocked: the shell writes to {p!r}, a path the shell expands into several paths (braces), which the gate cannot check. Write each path out.", True)
    if "$" in p or "`" in p:
        raise Refuse("B1", f"Blocked: the shell writes to {p!r}, a path built from a variable, which the gate cannot check. Use the Write tool, or write the real path (for a temp file, /tmp/<name>, not $TMPDIR).", True)
    p = os.path.expanduser(p)
    if any(c in p for c in "*?["):
        base = p if os.path.isabs(p) else os.path.join(cwd, p)
        hits = glob.glob(base)
        for h in hits or [base]:
            _check_one(root, proc, role, cwd, h, mode)
        return
    _check_one(root, proc, role, cwd, p, mode)


def _check_one(root, proc, role, cwd, p, mode):
    rp, parts, idea, kind, info = rules.classify_path(root, proc, role, cwd, p)
    if kind == "output":
        raise Refuse("B1", f"Blocked: {rp.name} is a step output. Write it with the Write or Edit tool, so the entry checks run. The shell does not run them.", True)
    if parts is not None and parts and cf(parts[0]) == cf(ideas_dirname()):
        if mode in ("rm", "tree") and cf(parts[-1]) == "idea.md":
            raise Refuse("B1", "Blocked: idea.md holds the idea's tier and settings. It is not removed from the shell.", True)
        if mode == "tree" and len(parts) <= 2:
            raise Refuse("B1", "Blocked: this removes or moves a folder that holds the review ledger. The ledger is changed only by the gate.", True)


def long_opt(a, full, minlen):
    """git accepts any unambiguous prefix of a long option (`--har` is `--hard`)."""
    name = a.split("=", 1)[0]
    return name.startswith("--") and len(name) >= minlen and full.startswith(name)


def is_temp_path(root, cwd, p):
    if "$" in p or "`" in p or bad_tilde(p):
        return False  # a variable can be reassigned in ways the gate cannot see: only literal temp paths count
    rp = P.resolve(cwd, p)
    return P.is_temp(rp) and P.rel_parts(root, rp) is None


def destructive(root, seg, cwd):
    seg = strip_prefix(seg)
    if not seg:
        return None
    cmd = cmdname(seg[0])
    args = seg[1:]
    fl, pos = flags_and_args(args)
    shortf = "".join(a[1:] for a in fl if not a.startswith("--"))
    if cmd == "rm":
        rec = "r" in shortf.lower() or "--recursive" in fl
        frc = "f" in shortf or "--force" in fl
        if rec and frc:
            bad = [t for t in pos if not is_temp_path(root, cwd, t)]
            if bad:
                return f"rm -rf on {bad[0]!r}, which is not in a temp folder"
    if cmd == "find":
        if "-delete" in args:
            return "find -delete"
        for j, a in enumerate(args):
            if a in ("-exec", "-execdir", "-ok", "-okdir") and j + 1 < len(args):
                if os.path.basename(args[j + 1]) not in FIND_SAFE_EXEC:
                    return f"find {a} {os.path.basename(args[j + 1])}"
    if cmd == "rsync" and any(a in ("--del", "--remove-source-files", "--remove-sent-files") or a.startswith("--delete")
                              or long_opt(a, "--remove-source-files", 8) or long_opt(a, "--remove-sent-files", 9) for a in args):
        return "rsync with --delete or --remove-source-files"
    if cmd == "git":
        sub, rest, _ = git_parse(args)
        rfl = "".join(a[1:] for a in rest if a.startswith("-") and not a.startswith("--"))
        if sub == "stash" and (not rest or rest[0] not in ("list", "show")):
            return "git stash (it puts tracked files, including the ledger, back to an earlier state)"
        if sub == "sparse-checkout" and rest and rest[0] != "list":
            return "git sparse-checkout " + rest[0] + " (it can put tracked files back)"
        if sub == "update-ref":
            return "git update-ref"
        if sub == "worktree" and rest and rest[0] != "list":
            return "git worktree " + rest[0]
        if sub == "reset" and any(long_opt(a, o, 3) for a in rest for o in ("--hard", "--keep", "--merge")):
            return "git reset --hard (or --keep, --merge)"
        if sub == "clean" and ("f" in rfl or any(long_opt(a, "--force", 3) for a in rest)) \
                and not ("n" in rfl or any(long_opt(a, "--dry-run", 3) for a in rest)):
            return "git clean -f"
        if sub in ("checkout", "switch") and ("f" in rfl or any(long_opt(a, "--force", 3) or long_opt(a, "--discard-changes", 4) for a in rest)):
            return f"git {sub} --force (it throws away changes to tracked files)"
        if sub == "checkout-index" and ("f" in rfl or any(long_opt(a, "--force", 3) for a in rest)):
            return "git checkout-index --force"
        if sub == "read-tree" and any(long_opt(a, "--reset", 4) for a in rest):
            return "git read-tree --reset"
        if sub == "push" and (any(long_opt(a, o, m) for a in rest for o, m in (("--force", 5), ("--force-with-lease", 5), ("--delete", 4), ("--mirror", 3)))
                              or "f" in rfl or any(a.startswith("+") for a in rest)):
            return "git push --force"
    return None


def outbound(seg, extra_args_text=""):
    seg = strip_prefix(seg)
    if not seg:
        return None
    cmd = cmdname(seg[0])
    args = seg[1:]
    fl, pos = flags_and_args(args)
    sub = pos[0] if pos else ""
    if cmd == "git":
        gsub, _, _ = git_parse(args)
        if gsub == "push":
            return "git push"
    if cmd in ("npm", "pnpm", "yarn", "cargo", "gem", "poetry", "uv", "bun", "dotnet") and sub in ("publish", "push"):
        return f"{cmd} {sub}"
    if cmd in ("twine", "flit") and sub in ("upload", "publish"):
        return f"{cmd} {sub}"
    if cmd == "docker" and sub == "push":
        return "docker push"
    if cmd == "gh":
        gargs, k = [], 0
        while k < len(args):  # gh's own value options (`-R a/b`, `--repo a/b`) come before or after the subcommand
            a = args[k]
            if a in ("-R", "--repo", "--hostname") and k + 1 < len(args):
                k += 2
            elif a.startswith(("--repo=", "--hostname=")) or (a.startswith("-R") and len(a) > 2 and not a.startswith("--")):
                k += 1
            else:
                gargs.append(a)
                k += 1
        _, gpos = flags_and_args(gargs)
        sub = gpos[0] if gpos else ""
        two = " ".join(gpos[:2])
        if sub in ("release", "repo", "gist") and len(gpos) > 1 and gpos[1] in ("create", "upload", "edit", "delete", "fork", "sync", "rename", "archive"):
            return f"gh {two}"
        if two in ("pr create", "pr merge", "pr comment", "issue create", "issue comment", "pr review", "pr edit", "pr close", "pr reopen",
                   "pr ready", "issue edit", "issue close", "issue reopen", "issue delete", "workflow run", "secret set", "variable set"):
            return f"gh {two}"
        if sub == "api":
            for j, a in enumerate(gargs):
                m = re.match(r"^(?:--method=|-[A-Za-z]*X=?)(.+)$", a)
                method = m.group(1) if m else (gargs[j + 1] if a in ("-X", "--method") and j + 1 < len(gargs) else None)
                if method and method.upper() != "GET":
                    return "gh api (write)"
                if a in ("-f", "-F", "--field", "--raw-field", "--input") or a.startswith(("--field=", "--raw-field=", "--input=")) \
                        or re.match(r"^-[fF][^-]", a):
                    return "gh api (with a body)"
    if cmd == "curl":
        for j, a in enumerate(args):
            if a.startswith("--"):
                if a.startswith(("--data", "--form", "--json", "--upload-file")) \
                        or any(long_opt(a, o, 5) for o in ("--data", "--form", "--json", "--upload-file", "--data-binary", "--data-raw",
                                                           "--data-urlencode", "--data-ascii", "--form-string")):
                    return "curl with a body"
                method = a.split("=", 1)[1] if a.startswith("--request=") else (args[j + 1] if a == "--request" and j + 1 < len(args) else None)
            else:
                m = re.match(r"^-[sSLkvIiOfgGqZ]*X(.*)$", a)
                method = (m.group(1) or (args[j + 1] if j + 1 < len(args) else "")) if m else None
                if not m and re.match(r"^-[sSLkvIiOfgGqZ]*[dFT]", a):
                    return "curl with a body"
            if method and method.upper() in ("POST", "PUT", "PATCH", "DELETE"):
                return "curl with a write method"
    if cmd == "wget" and any(a.startswith(("--post-data", "--post-file", "--body-data", "--body-file", "--method")) for a in args):
        return "wget with a body"
    if cmd in ("scp", "sftp", "ftp", "sendmail", "mail", "mailx", "mutt", "msmtp"):
        return cmd
    if cmd == "rsync":
        for a in pos:
            if a.startswith("rsync://") or re.match(r"^[\w.@-]+:", a):
                return "rsync to a remote"
    if cmd == "aws" and sub == "s3" and any(a.startswith("s3://") for a in pos) and len(pos) > 1 and pos[1] in ("cp", "sync", "mv"):
        return "aws s3 upload"
    if cmd == "gsutil" and any(a.startswith("gs://") for a in pos) and sub in ("cp", "rsync", "mv"):
        return "gsutil upload"
    return None


def looks_like_gate(t):
    """A word that may be the gate: any .py file, a name starting with gate, or a word the shell builds."""
    return t.endswith(".py") or os.path.basename(t).startswith("gate") or any(c in t for c in "$`*?[")


def line_argv(seg):
    """If this segment runs `<script> line ...`, the words after `line`, else None.
    Any script name counts, so a renamed copy or a variable is judged the same way."""
    s = strip_prefix(seg)
    for i, t in enumerate(s):
        if looks_like_gate(t) and i + 1 < len(s) and s[i + 1] == "line":
            return s[i + 2:]
    # Whatever the script is called (`python3 -mgate line`, a renamed copy, an executable): the word `line`
    # followed by a review kind, in a segment that runs an interpreter or a program of its own.
    for i, t in enumerate(s):
        if t == "line" and i + 2 < len(s) and s[i + 1].upper() in ("PASS", "FAIL", "ACCEPT") and (runs_script(s) or i == 1):
            return s[i + 1:]
    return None


def runs_script(s):
    """The segment starts an interpreter or a program by path (not a plain tool like grep or echo)."""
    if not s:
        return False
    c = os.path.basename(s[0])
    return re.sub(r"[\d.]+$", "", c) in INTERP or c in INTERP or "/" in s[0] or s[0].startswith(".")


def shell_built_script(seg):
    """Message when an interpreter runs a script whose name the shell builds, or gate.py gets a built subcommand."""
    s = strip_prefix(seg)
    if not s:
        return None
    base = re.sub(r"[\d.]+$", "", os.path.basename(s[0]))
    rest = s[1:]
    if base in INTERP or os.path.basename(s[0]) in INTERP:
        # the words before the first gate subcommand are the script (a path with spaces is several words)
        for i, a in enumerate(rest):
            if a in GATE_SUBS and i > 0:
                if any(c in w for w in rest[:i] if not w.startswith("-") and not PLUGIN_ROOT_FORM.match(w) for c in "$`*?[{"):
                    return "an interpreter is run on a script whose name the shell builds"
                break
    for i, t in enumerate(s):
        if os.path.basename(t) == "gate.py" and i + 1 < len(s) and (any(c in s[i + 1] for c in "$`") or may_be_gate_word(s[i + 1])):
            return "gate.py is given a subcommand the shell builds"
    # any program run by path or any interpreter, given a word the shell may expand into a gate subcommand or a hook event
    # (`user-prom{p,}t`, `user-pro?pt`, `po*`): the gate would read the unexpanded word and the shell would run the other
    if runs_script(s) and cmdname(s[0]) not in FIND_SAFE_EXEC and any(may_be_gate_word(w) for w in s[1:]):
        return "a program is given a word the shell expands (braces or a glob) into a gate subcommand"
    return None


def gate_sub(seg):
    s = strip_prefix(seg)
    for i, t in enumerate(s):
        if os.path.basename(t) == "gate.py" and i + 1 < len(s):
            return s[i + 1]
    return None


def hook_event_call(seg):
    """A hook event run by hand (`gate.py pre-tool` with forged input) could issue a ticket. Only Claude Code runs those."""
    s = strip_prefix(seg)
    if any(looks_like_gate(t) and i + 1 < len(s) and s[i + 1] in HOOK_EVENTS for i, t in enumerate(s)):
        return True
    # any script name, `-mgate`, a renamed copy: an interpreter or a program by path that is given a hook-event word
    return runs_script(s) and any(t in HOOK_EVENTS for t in s[1:])


def issue_line_ticket(root, proc, data, role):
    """After the hook allowed a role's `gate.py line` call: write the one-shot ticket that lets the gate write the line."""
    if role is None:
        return
    ti = data.get("tool_input")
    cmd = ti.get("command") if isinstance(ti, dict) else None
    if not isinstance(cmd, str):
        return
    _, _, segs = parse(cmd)
    if len(segs) != 1:
        return
    argv = line_argv(segs[0])
    if argv is None:
        return
    a = L.parse_line_argv(argv)
    if a.by != role:
        return
    if a.idea:
        if not ID_RE.match(a.idea):
            return
        idea = Idea(root, a.idea, proc)
    else:
        idea = current_idea(root, proc)
    if idea is None or not (idea.dir / "idea.md").is_file():
        return
    L.issue_ticket(idea, a.kind, a.step, a.by, a.why, role)


def release_allowed(root, proc):
    idea = current_idea(root, proc)
    if idea is None:
        return "there is no open idea, so there is no release yes on record"
    lines = L.load(idea)
    th = tree_hash(root)
    dirty = dirty_paths(root)
    if th is None:
        return "the gate cannot read the git tree"
    if dirty:
        return f"the tree is not clean ({dirty[0]} changed)"
    if not any(d.get("kind") == "YES" and d.get("scope") == "release" and d.get("tree") == th for d in lines):
        return "the person has not typed /release yes for this exact tree"
    if idea.on("compliance"):
        if not any(d.get("kind") == "PASS" and d.get("by") == "compliance" and d.get("tree") == th for d in lines):
            return "there is no compliance PASS for this exact tree"
    return None


def hidden_command(seg):
    """Message when the command itself is hidden: a name built by the shell (a variable, a substitution, a glob),
    `env -S '...'` (a command in a string), or `xargs` running a program whose arguments come from input."""
    i, wraps = prefix_info(seg)
    for name, opts in wraps:
        if name == "env" and any(o.startswith("--split-string") or (o.startswith("-") and not o.startswith("--") and "S" in o) for o in opts):
            return "env -S runs a command that is written as text"
        if name == "xargs" and i < len(seg) and cmdname(seg[i]) not in FIND_SAFE_EXEC:
            return f"xargs runs {os.path.basename(seg[i])} with arguments that come from input"
    if i < len(seg):
        w = seg[i]
        if BRACE_RE.search(w):
            return "the command name is built by the shell (braces such as {a,b})"
        if cmdname(w) in BRACE_ARG_CMDS and any(has_brace(a) for a in seg[i + 1:]):
            return f"{cmdname(w)} is given a word the shell expands from braces (such as {{-f,}} or {{reset,}})"
        if not PLUGIN_ROOT_FORM.match(w) and (("$" in w or "`" in w) or any(c in w for c in "*?") or ("[" in w and w not in ("[", "[["))):
            return "the command name is built by the shell (a variable, a substitution or a glob)"
    return None


def real_script(script, cwd):
    """True when a word names a script by a literal path that is not a device or a /proc entry (those are stdin in disguise)."""
    if script and PLUGIN_ROOT_FORM.match(script):
        return True  # the plugin's own folder, which the agents' commands use
    if not script or script == "-" or any(c in script for c in "$`*?[") or bad_tilde(script):
        return False
    rp = str(P.resolve(cwd, script))
    raw = os.path.normpath(os.path.join(cwd or ".", os.path.expanduser(script)))
    for x in (rp, raw):
        if x.startswith(DEVICE_PREFIXES) or x in ("/dev", "/proc"):
            return False
    if os.path.exists(rp) and not os.path.isfile(rp):
        return False  # a fifo or a device
    return True


def scan_args(args, base, shell=False):
    """Read an interpreter's or shell's arguments. Returns (from_stdin, dash, script, code, s_flag, after_unknown_long).
    code is True when the code is on the command line (-c, -e, -m and the like)."""
    code_letters = "" if shell else CODE_LETTERS.get(base, "")
    vals = VALUE_LETTERS["shell"] if shell else VALUE_LETTERS.get(base, "")
    script_letters = SCRIPT_LETTERS.get(base, "")
    from_stdin = dash = s_flag = unknown_long = sub_seen = False
    script = None
    opts_done = False
    k = 0
    n = len(args)
    while k < n:
        a = args[k]
        if re.fullmatch(r"\d*<{1,3}-?", a):
            from_stdin = True
            k += 2
            continue
        if re.fullmatch(r"\d+", a) and k + 1 < n and (is_redir(args[k + 1]) or re.fullmatch(r"<{1,3}-?", args[k + 1])):
            k += 1
            continue
        if is_redir(a):
            k += 2  # an output redirect and its target are not the script
            continue
        if script is not None:
            k += 1  # the script's own arguments
            continue
        prev_unknown = unknown_long
        unknown_long = False
        if not opts_done and a == "--":
            opts_done = True
        elif a == "-":
            dash = True
        elif base == "pwsh" and not opts_done and a.startswith("-"):
            low = a.lower()
            if low in PWSH_CODE:
                if k + 1 < n and args[k + 1] == "-":
                    dash = True
                else:
                    return from_stdin, dash, script, True, s_flag, False
            elif low in ("-file", "-f") and k + 1 < n:
                script = args[k + 1]
                k += 1
            elif low in PWSH_VALUE:
                k += 1
        elif not opts_done and a.startswith("--"):
            name = a.split("=", 1)[0]
            if name in LONG_CODE and not shell:
                return from_stdin, dash, script, True, s_flag, False
            if "=" not in a:
                if name in LONG_VALUE:
                    k += 1
                elif name not in ("--version", "--help", "--norc", "--noprofile", "--login", "--posix", "--verbose"):
                    unknown_long = True
        elif not opts_done and (a.startswith("-") or (shell and a.startswith("+") and len(a) > 1)):
            body = a[1:]
            for idx, c in enumerate(body):
                if c in code_letters:
                    return from_stdin, dash, script, True, s_flag, False
                if shell and c == "s" and a.startswith("-"):
                    s_flag = True
                if c in script_letters:
                    script = body[idx + 1:] or (args[k + 1] if k + 1 < n else "")
                    if not body[idx + 1:]:
                        k += 1
                    break
                if c in vals:
                    if idx == len(body) - 1:
                        k += 1  # the value is the next word
                    break
        elif base in SUBCOMMAND_RUNNERS and not sub_seen:
            sub_seen = True  # `deno run x.ts`, `bun run x.ts`: the first word is the subcommand, not the script
            if a == "eval":
                return from_stdin, dash, script, True, s_flag, False
        elif not a.startswith("<"):
            script = a
            if prev_unknown and not os.path.isfile(a):
                script = None  # it may be the value of an option the gate does not know
                unknown_long = True
        k += 1
    return from_stdin, dash, script, False, s_flag, False


# `python -m <module>` fed from a pipe, a here-string, a heredoc or a redirect is refused unless the module is on this short
# list of modules that only read the input and print (the list is the rule: a module not on it may run what it reads).
STDIN_SAFE_MODULES = ("json.tool", "base64", "ast", "tokenize", "calendar")


def python_module(args):
    """The module after `-m` (also `-Bm mod`, `-mmod`), or None. The values of -W, -X and --check-hash-based-pycs are skipped."""
    j = 0
    while j < len(args):
        a = args[j]
        if a.startswith("-") and not a.startswith("--") and "m" in a[1:]:
            rest = a[a.index("m", 1) + 1:]
            return rest or (args[j + 1] if j + 1 < len(args) else None)
        if a in ("-W", "-X", "--check-hash-based-pycs"):
            j += 2
            continue
        if a.startswith("-") and not a.startswith("--") and a[1:] and a[-1] in "WX":
            j += 2  # `-BW ignore`: the last letter takes the next word
            continue
        if not a.startswith("-"):
            return None
        j += 1
    return None


def stdin_interpreter(seg, piped, cwd="."):
    """Message when an interpreter takes its script from stdin (a pipe, `<<<`, a heredoc, `<`, `-` or a device path such as
    /dev/stdin): the gate cannot read it. A script is a stdin script unless a literal, non-device path names it."""
    s = strip_prefix(seg)
    if not s:
        return None
    name = cmdname(s[0])
    base = re.sub(r"[\d.]+$", "", name)
    if base not in INTERP and name not in INTERP:
        return None
    from_stdin, dash, script, code, _, _ = scan_args(s[1:], base)
    mod = python_module(s[1:]) if base == "python" else None
    if mod and mod not in STDIN_SAFE_MODULES and (from_stdin or piped or dash or any(t.startswith("<") for t in s[1:])):
        return f"{name} -m {mod} is fed from stdin, and a module can run what it reads"
    if code:
        return None  # the code is on the command line, and inner_code reads it
    if dash or (script is not None and not real_script(script, cwd)):
        return f"{name} reads its script from stdin (a pipe, a here-string, a heredoc, a file redirect or a device path)"
    if (from_stdin or piped) and script is None:
        return f"{name} reads its script from stdin (a pipe, a here-string, a heredoc or a file redirect)"
    return None


def procsub_script(seg):
    """Message when an interpreter, a shell, `source` or `.` is given a process substitution (`<(...)`). The shell turns it into
    a file the gate never sees, so the whole class is refused, wherever it stands among the arguments."""
    s = strip_prefix(seg)
    if not s:
        return None
    name = cmdname(s[0])
    base = re.sub(r"[\d.]+$", "", name)
    if (base in INTERP or name in INTERP or name in SHELLS or name in ("source", ".")) and any(t.startswith("<(") for t in s[1:]):
        return f"{name} is given a process substitution (<(...)), which is a file the gate cannot read"
    return None


def stdin_shell(seg, piped, cwd, has_text):
    """Message when a shell would run commands from stdin that the gate cannot read. `has_text` means a here-string or a
    heredoc body is given, which is checked as shell text."""
    s = strip_prefix(seg)
    if not s or cmdname(s[0]) not in SHELLS:
        return None
    args = s[1:]
    if any(SHELL_C.fullmatch(a) for a in args):
        return None
    from_stdin, dash, script, _, s_flag, _ = scan_args(args, cmdname(s[0]), shell=True)
    if has_text:
        return None
    if dash or s_flag or script is None or (script is not None and not real_script(script, cwd)):
        return "a shell that reads its commands from a pipe, stdin or a device path cannot be checked. Run the commands directly"
    return None


# ---------- B1 ----------

def parse(cmd, lenient=False):
    stripped, bodies = strip_heredocs(cmd, lenient)
    try:
        toks = tokenize(stripped)
    except ValueError:
        raise Refuse("B1", "Blocked: the gate cannot read this shell command (unbalanced quotes). Write it more simply.", True)
    return stripped, bodies, segments(toks)


def cd_target(seg, cur):
    """The folder after a cd, pushd or popd segment. None means the gate cannot tell."""
    s = strip_prefix(seg)
    if os.path.basename(s[0]) == "popd":
        return None
    arg = [a for a in s[1:] if not a.startswith("-")]
    if len(arg) != 1 or cur is None or any(c in arg[0] for c in "$`*?[") or arg[0] == "-" or bad_tilde(arg[0]):
        return None
    return os.path.join(cur, os.path.expanduser(arg[0]))


def check_bash(root, proc, data, role, depth=0, lenient=False):
    ti = data.get("tool_input")
    if not isinstance(ti, dict) or not isinstance(ti.get("command"), str):
        raise Refuse("B1", "Blocked: the shell call has no command text, so the gate cannot judge it.", True)
    cmd = ti["command"]
    cwd = data.get("cwd") if isinstance(data.get("cwd"), str) and data.get("cwd") else str(root)
    if depth == 0 and (re.search(r"gatelib|cli\.COMMANDS|\bimport\b[^\n;]*\bgate\b|\bfrom\s+gate\s+import|\bgate\.run\b|\brunpy\b|-m\s*gate\b|\bPYTHONPATH\b", joined(cmd))):
        raise Refuse("B1", "Blocked: the shell may not import or read the gate's own code. Run `gate.py` by its commands only.", True)
    stripped, bodies, segs = parse(cmd, lenient)
    for seg, piped in segments_flagged(tokenize(stripped)):
        hc = hidden_command(seg)
        if hc:
            raise Refuse("B1", f"Blocked: {hc}, so the gate cannot tell what runs. Write the program and its arguments out.", True)
        si = procsub_script(seg) or stdin_interpreter(seg, piped, cwd) or stdin_shell(seg, piped, cwd, bool(bodies) or "<<<" in seg)
        if si:
            raise Refuse("B1", f"Blocked: {si}, so the gate cannot read what it runs. Write the script to a file in a temp folder and run that, or use -c.", True)
    if any(s and cmdname(s[0]) in TARGET_CMDS and link_maker(cmdname(s[0]), s[1:]) for s in (strip_prefix(x) for x in segs)) \
            and DOTDOT.search(" " + cmd + " "):
        raise Refuse("B1", "Blocked: a command that makes a link also has a `..` path. The gate reads `..` before the link exists, so it cannot tell where the path ends. Make the link in one command and use it in the next, with real paths.", True)
    # (c) the caller check for gate.py line, and the line-only roles
    calls = [(s, line_argv(s)) for s in segs]
    for seg in segs:
        if hook_event_call(seg):
            raise Refuse("B1", "Blocked: hook events are run by Claude Code, never from the shell. A hand-made event could forge the caller of a review line.", True)
        bs = shell_built_script(seg)
        if bs:
            raise Refuse("B1", f"Blocked: {bs}, so the gate cannot tell what runs. Write the script and the subcommand out.", True)
    if any(argv is not None for _, argv in calls):
        if len(segs) != 1 or "`" in cmd or "$(" in cmd or "<(" in cmd:
            raise Refuse("B1", "Blocked: `gate.py line` must be one plain command, with nothing chained to it and no substitutions.", True)
        if role is None:
            raise Refuse("B1", "Blocked: only a reviewer or accepter role writes review lines. The main session never does. Spawn the reviewer (/review).", True)
        argv = calls[0][1]
        if any(c in w for w in argv for c in "$`"):
            raise Refuse("B1", "Blocked: `gate.py line` must be one plain command with the text written out. A variable in it would be filled in by the shell after the gate has read it.", True)
        try:
            by = L.parse_line_argv(argv).by
        except Refuse as r:
            raise Refuse("B1", "Blocked: " + r.msg, True)
        if by != role:
            raise Refuse("B1", f"Blocked: --by {by or '(missing)'} does not match the calling role ({role}). A role writes only its own lines.", True)
    if role in ONLY_LINE_ROLES:
        ok = len(segs) == 1 and gate_sub(segs[0]) in LINE_ALLOWED
        if any(argv is not None for _, argv in calls):
            ok = len(segs) == 1
        if ok:  # no redirect to a file, no process substitution
            ok = not any(t != "/dev/null" for seg in segs for t, _ in write_targets(seg)) and not re.search(r"[<>]\(", cmd)
        if not ok:
            raise Refuse("B1", f"Blocked: {role} uses the shell only to run `gate.py line`, `rubric` or `hash`, with no redirect.", True)
    # nested shell text: sh -c, eval, a heredoc fed to a shell, gate.py check --, $( ) and backticks
    nested = []
    for seg in segs:
        nested += [(t, False) for t in nested_shell_texts(seg, bodies)]
        for code in inner_code(seg, bodies):
            if GATE_INTERNALS.search(joined(code)):
                raise Refuse("B1", "Blocked: a script run from the shell mentions the gate's own code. The gate cannot check what it does.", True)
            if PROTECTED_WORDS.search(code) and WRITEY.search(code):
                raise Refuse("B1", "Blocked: a script run from the shell touches a protected path. The gate cannot check what a script writes. Use the Write tool.", True)
    nested += [(t, True) for t in substitutions(stripped)]
    if nested and depth >= MAX_NEST:
        raise Refuse("B1", "Blocked: shells are nested too deep for the gate to check. Write the commands directly.", True)
    for text, soft in nested:
        sub = dict(data)
        sub["tool_input"] = {"command": text}
        sub["cwd"] = cwd
        check_bash(root, proc, sub, role, depth + 1, soft)
    # (a) write forms and (b) destructive forms, following cd
    cur = cwd
    seen_cd = False
    for seg in segs:
        s = strip_prefix(seg)
        if s and os.path.basename(s[0]) in ("cd", "pushd", "popd"):
            seen_cd = True
            cur = cd_target(seg, cur)
            continue
        cwds = [cwd] + ([cur] if seen_cd and cur not in (None, cwd) else [])
        d = destructive(root, seg, cur if (seen_cd and cur) else cwd)
        if d:
            raise Refuse("N1", f"Blocked: {d}. Destructive commands are not run by agents here. Ask the person to run it by hand.", True)
        rf = refused_form(root, seg, cur if (seen_cd and cur) else cwd)
        if rf:
            raise Refuse("B1", f"Blocked: {rf}. Use the Edit or Write tool, so the gate can check the path.", True)
        for t, mode in write_targets(seg):
            if seen_cd and cur is None and not os.path.isabs(os.path.expanduser(t)):
                raise Refuse("B1", f"Blocked: after a cd the gate cannot tell where {t!r} is. Write the full path, or run it from the project folder.", True)
            for c in cwds:
                check_target(root, proc, role, c, t, mode)
    return "bash"


# ---------- B2 ----------

def all_segments(cmd, depth=0, lenient=False):
    """Every segment of a command and of the shell text nested in it."""
    stripped, bodies, segs = parse(cmd, lenient)
    out = list(segs)
    texts = []
    for seg in segs:
        texts += [(t, False) for t in nested_shell_texts(seg, bodies)]
    texts += [(t, True) for t in substitutions(stripped)]
    if depth < MAX_NEST:
        for t, soft in texts:
            out += all_segments(t, depth + 1, soft)
    return out


def check_outbound_bash(root, proc, data, role):
    ti = data.get("tool_input") or {}
    cmd = ti.get("command", "") if isinstance(ti, dict) else ""
    try:
        segs = all_segments(cmd)
    except Refuse:
        return  # check_bash already judged the form
    found = None
    for seg in segs:
        found = outbound(seg)
        if found:
            break
    if not found:
        return
    why = release_allowed(root, proc)
    if why:
        raise Refuse("B2", f"Blocked: {found} sends something out of this folder, and {why}. Run /release yes after the compliance review, then try again.", True)


def check_outbound_tool(root, proc, data):
    name = data.get("tool_name", "")
    pats = [x.strip() for x in opt("outbound_tool_patterns", "mcp__*__send*,mcp__*__publish*,mcp__*__post_*,mcp__*__upload*").split(",") if x.strip()]
    if not any(fnmatch.fnmatch(name, p) for p in pats):
        return
    why = release_allowed(root, proc)
    if why:
        raise Refuse("B2", f"Blocked: {name} sends something out of this folder, and {why}. Run /release yes after the compliance review, then try again.", True)
