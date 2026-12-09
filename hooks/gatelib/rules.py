"""PreToolUse rules for file writes: W1 (paths.py), W2 entry, W3 code open, W5 secrets, W7 decisions."""
import os
import re
import unicodedata
from pathlib import Path

from . import lines as L
from . import paths as P
from .scan import find_secret
from .state import (ID_RE, TIER_ORDER, Fatal, Idea, Refuse, branch_of, cf, current_idea, decisions_dirname,
                    git_user, ideas_dirname, split_header)

W3_WARN_UNTIL_P0 = True  # beta 1: W3 only logs WOULD-REFUSE until the live probes pass. EYESCLOSED_W3=enforce turns it on.
GUARDED_KEYS = ("steps", "roles_on", "talks_to_people", "trust_boundary", "leaves_folder", "spends_money")
WRITE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")


def w3_soft():
    return W3_WARN_UNTIL_P0 and os.environ.get("EYESCLOSED_W3", "warn") != "enforce"


def proposed(tool, ti, current):
    if tool == "Write":
        return ti.get("content", "") if isinstance(ti.get("content", ""), str) else ""
    if tool == "NotebookEdit":
        return ti.get("new_source", "") or ""
    edits = [ti] if tool == "Edit" else (ti.get("edits") or [])
    text = current
    for e in edits:
        if not isinstance(e, dict):
            continue
        old, new = e.get("old_string", ""), e.get("new_string", "")
        if not isinstance(old, str) or not isinstance(new, str):
            continue
        text = text.replace(old, new) if (e.get("replace_all") or old == "") else text.replace(old, new, 1)
    return text


def read_current(rp):
    try:
        return Path(rp).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def highest_tier(idea, lines):
    best = TIER_ORDER.index(idea.tier)
    for d in lines:
        if d.get("kind") == "TIER-RAISE" and d.get("to") in TIER_ORDER:
            best = max(best, TIER_ORDER.index(d["to"]))
    return best


def classify_path(root, proc, role, cwd, p):
    """Resolve one path and apply W1. Returns (real path, parts, idea of that path or None, kind, info)."""
    rp = P.resolve(cwd, p)
    parts = P.rel_parts(root, rp)
    idea = None
    if parts and cf(parts[0]) == cf(ideas_dirname()) and len(parts) >= 2 and ID_RE.match(cf(parts[1])):
        if (Path(root) / ideas_dirname() / parts[1] / "idea.md").is_file():
            idea = Idea(root, cf(parts[1]), proc)
    kind, info = P.classify(root, proc, idea, role, rp)
    return rp, parts, idea, kind, info


def check_write(root, proc, data, role):
    """Raises Refuse. Returns a short note for the log."""
    tool = data.get("tool_name")
    ti = data.get("tool_input")
    if not isinstance(ti, dict):
        raise Fatal("the tool input is not an object")
    p = ti.get("file_path") or ti.get("notebook_path")
    if not isinstance(p, str) or not p:
        raise Refuse("W1", "Blocked: the write names no path, so the gate cannot judge it.", True)
    cwd = data.get("cwd") or str(root)
    rp, parts, idea, kind, info = classify_path(root, proc, role, cwd, p)
    if kind == "temp":
        return "temp"
    cur = read_current(rp)
    new = proposed(tool, ti, cur)
    sec = find_secret(new)
    if sec:
        raise Refuse("W5", f"Blocked: the text looks like it contains {sec}. Keep secrets in environment variables, never in the repo.", True)
    if parts and cf("/".join(parts[:2])) == cf(decisions_dirname()):  # any file type: a record in .txt or with no extension counts too
        w7(root, proc, rp, new)
    if kind == "output" and idea is not None:
        lines = L.load(idea)
        if cf(rp.name) == "idea.md":
            hdr, _ = split_header(new)
            t = hdr.get("tier")
            if t in TIER_ORDER and TIER_ORDER.index(t) < highest_tier(idea, lines):
                top = TIER_ORDER[highest_tier(idea, lines)]
                if any(d.get("kind") == "TIER-RAISE" for d in lines):
                    why = f"It was raised to {top}"
                else:
                    why = f"It is {top} now"
                raise Refuse("G-tier", f"Blocked: the tier can only go up. {why}; use /tier raise, never an edit.", True)
            for k in GUARDED_KEYS:
                if hdr.get(k) != idea.header.get(k):
                    raise Refuse("G-header", f"Blocked: the {k} line of idea.md changes only through /tier and /team, or by the person by hand. It sets which reviews and checks apply.", True)
            if t not in TIER_ORDER and idea.text:
                raise Refuse("G-tier", "Blocked: idea.md must keep a valid tier line (tiny, small, normal or risky).", True)
        elif len(info) == 1:
            sid = info[0]
            if not idea.step_on(sid):
                raise Refuse("W2", f"Blocked: step {sid} is off for this idea's tier. Raise the tier with /tier raise, or skip the file.")
            um = L.unmet_deps(idea, lines, sid)
            if um:
                raise Refuse("W2", f"Blocked: step {sid} needs step {um[0]} accepted first. Run /next, or /skip {um[0]} with your reason.")
            if sid in ("2", "6") and idea.flag("talks_to_people") and not any(d.get("kind") == "CONSENT" for d in lines):
                raise Refuse("W2", f"Blocked: step {sid} means talking to real people, and the person has not typed consent. Run /consent <what and who>.", True)
        return "output"
    if kind == "code":
        w3(root, proc, parts)
    return kind


def w3(root, proc, parts):
    idea = current_idea(root, proc)
    if idea is None:
        raise Refuse("W3", "Blocked: code needs an open idea on its own branch. Run /start (or switch to the idea/<id> branch).")
    b = branch_of(root)
    if b and b != f"idea/{idea.id}":
        raise Refuse("W3", f"Blocked: code goes on the branch idea/{idea.id}, and this is {b}. Switch branch first.")
    lines = L.load(idea)
    notmet = [s for s in ("7", "8", "9", "10") if not L.met(idea, lines, s)]
    if notmet:
        raise Refuse("W3", f"Blocked: code opens after step(s) {', '.join(notmet)} are accepted. Run /next.")
    if idea.step_on("10"):
        t = idea.dir / "tests.md"
        txt = read_current(t)
        m = re.search(r"^red-run:\s*(\S+).*\d{4}-\d\d-\d\d", txt, re.I | re.M)
        if not m:
            raise Refuse("W3", "Blocked: tests.md has no dated red-run line yet (the tests must fail before the build).")
        f = m.group(1).strip("`'\"")
        if not ((idea.dir / f).exists() or (Path(root) / f).exists()):
            raise Refuse("W3", f"Blocked: the red-run file {f} does not exist.")


def decision_id(rp):
    m = re.match(r"(\d+)", Path(rp).name)
    return m.group(1) if m else Path(rp).stem


KEYS = ("status", "decider", "category")
SEP = r"[ \t*_]*(?::|：|—|–|=|\s-\s)[ \t*_]*"


def w7_view(text):
    """The text as W7 reads it, with every common record format turned into `Key: value` lines:
    backticks gone; a table row `| Status | accepted |`; a header row with one data row under it;
    a `## Status` heading with the value on the next line; YAML front matter; full-width colons and dashes."""
    text = unicodedata.normalize("NFKC", text)  # a no-break space or a full-width form becomes the plain one
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")  # zero-width and other invisible characters
    rows = text.replace("`", "").replace("\r\n", "\n").replace("\r", "\n").splitlines()
    out = []
    i = 0
    while i < len(rows):
        ln = rows[i]
        if "|" in ln:
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            low = [re.sub(r"[ *_]+", "", c).lower() for c in cells]
            nxt = rows[i + 1] if i + 1 < len(rows) else ""
            data_i = i + 2 if re.fullmatch(r"[\s|:-]+", nxt) and "-" in nxt else i + 1
            if any(k in low for k in KEYS) and data_i < len(rows) and "|" in rows[data_i] and not (len(cells) == 2 and low[0] in KEYS):
                data = [c.strip() for c in rows[data_i].strip().strip("|").split("|")]
                if low[0] in KEYS and len(low) > 1 and low[1] not in KEYS and re.sub(r"[ *_]+", "", data[0]).lower() in KEYS:
                    out.append(f"{cells[0]}: {cells[1]}")  # a key and value table with a third column, not a header row
                    i += 1
                    continue
                for k, v in zip(low, data):
                    if k in KEYS:
                        out.append(f"{k}: {v}")
                if low[0] in KEYS and len(low) > 1 and low[1] not in KEYS:  # or a key and value row with a third column
                    out.append(f"{cells[0]}: {cells[1]}")
                i = data_i + 1
                continue
            if len(cells) >= 2 and re.fullmatch(r"[\w *_-]+", cells[0]):
                ln = cells[0] + ": " + cells[1]
        elif re.fullmatch(r"[ \t>#*_.()\d-]*(status|decider|category)[ \t*_:：#]*", ln, re.I):
            j = i + 1
            while j < len(rows) and (not rows[j].strip() or re.fullmatch(r"\s*<!--.*-->\s*", rows[j])):
                j += 1  # blank lines and one-line HTML comments sit between a heading and its value
            # a heading: the value is the next non-blank line. The value line stays in the text as it is, and a next line that
            # is itself a key (`Status: accepted`, or another bare `Status`) is not taken as the value, so a bare heading
            # placed before the real line cannot hide it.
            if j < len(rows) and not re.match(r"[ \t>#*_|.()\d-]*(status|decider|category)\b", rows[j], re.I):
                ln = re.sub(r"[^A-Za-z]", "", ln) + ": " + rows[j].strip()
        out.append(ln)
        i += 1
    return "\n".join(out)


def w7_values(new, key):
    """Every value the record gives for a key (a second line cannot hide behind the first)."""
    return [m.strip(" *_\t\"'[]") for m in re.findall(r"^[ \t>*_#.()\d-]*" + key + SEP + r"(.+)$", new, re.I | re.M)]


PLACEHOLDERS = ("tbd", "tba", "none", "n a", "na", "nobody", "no one", "unknown", "unassigned", "pending", "undecided",
                "to be decided", "to be determined", "to decide", "todo", "to do")


ACCEPTED_WORDS = ("accepted", "adopted", "approved", "final", "ratified", "agreed", "decided", "enacted", "signed[ -]?off")
PLACEHOLDER_FIRST = ("whoever", "tbc", "tbd", "tba", "anyone", "everyone")
PLACEHOLDERS += ("tbc", "to be confirmed", "whoever", "anyone", "everyone", "name", "your name", "the name", "full name", "person name",
                 "placeholder", "decider", "owner", "team", "the team")
CATEGORY_WORDS = {"money": ("pricing", "price", "prices", "finance", "financial", "budget", "budgets", "spend", "spending", "cost", "costs",
                            "payment", "payments", "billing", "revenue", "funding", "expense", "expenses"),
                  "release": ("releases", "releasing", "launch", "launches", "publish", "publishing", "shipping", "deploy", "deployment"),
                  "rules": ("rule", "policy", "policies", "governance")}


def placeholder(d):
    n = re.sub(r"[\W_]+", " ", d.lower()).strip()
    return not n or n in PLACEHOLDERS or n.split()[0] in PLACEHOLDER_FIRST or n.startswith(("to be ", "any ")) or d.startswith("<")


def cat_of(w, person_cats):
    """The person category a Category word stands for (`releases` is release, `pricing` is money), or None."""
    if w in person_cats:
        return w
    for cat, words in CATEGORY_WORDS.items():
        if cat in person_cats and w in words:
            return cat
    return None


def w7(root, proc, rp, new):
    new = w7_view(new)
    if not re.search(r"^[ \t>*_#.()\d-]*status" + SEP + r"[^A-Za-z\n]*(?:" + "|".join(ACCEPTED_WORDS) + r")(?![A-Za-z])", new, re.I | re.M):
        return
    decs = w7_values(new, "decider")
    if not decs or any(placeholder(d) for d in decs):
        raise Refuse("W7", "Blocked: a decision cannot be accepted without a named Decider. Add a Decider line.", True)
    cvals = w7_values(new, "category")
    if not cvals or any(not re.search(r"[A-Za-z]", c) for c in cvals):
        raise Refuse("W7", "Blocked: a decision cannot be accepted without a Category line (rules, money, release or other).", True)
    cats = [w for c in cvals for w in re.split(r"[^a-z]+", c.lower()) if w]
    person_cats = (proc.get("decisions") or {}).get("person_categories", ["rules", "money", "release"])
    hit = next((cat_of(w, person_cats) for w in cats if cat_of(w, person_cats)), None)
    if hit:
        cat = hit
        whos = [re.sub(r"\s*\(.*\)\s*", " ", d).strip().lower() for d in decs]
        if any(who not in ("person", "the person", git_user(root).lower()) for who in whos):
            raise Refuse("W7", f"Blocked: a {cat} decision is decided by the person. Name the person as Decider.", True)
        did = decision_id(rp)
        base = Path(root) / ideas_dirname()
        found = False
        try:
            for n in os.listdir(base):
                f = base / n / "reviews.md"
                if f.is_file():
                    for d in L.parse(f.read_text(encoding="utf-8")):
                        if d.get("kind") == "YES" and d.get("scope") == "decision" and str(d.get("ref", "")).lstrip("0") == did.lstrip("0"):
                            found = True
        except OSError:
            pass
        if not found:
            raise Refuse("W7", f"Blocked: a {cat} decision needs the person's typed yes. Type /accept decision {did}, then write the status.", True)
