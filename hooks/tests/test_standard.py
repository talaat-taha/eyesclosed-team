"""Think first, the written standard and the look: in the process file, the guides and the roles."""
import json
import re
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2]
PROC = json.loads((PLUGIN / "process" / "process.json").read_text(encoding="utf-8"))
STEP = {s["id"]: s for s in PROC["steps"]}
THINK = "skills/solution/refs/think-first.md"
QUALITY = "skills/build/refs/quality-standard.md"


def exits(sid):
    return " ".join(e["text"] for e in STEP[sid]["exit"]).lower()


class Standard(unittest.TestCase):
    def test_the_exit_lists_ask_for_reasoning_and_a_standard(self):
        for sid, word in (("1", "quality line"), ("3", "proves the choice wrong"), ("5", "side-by-side"), ("7", "written standard"),
                          ("8", "design line of the standard"), ("9", "engineering line of the standard"), ("12", "line of the standard")):
            self.assertIn(word, exits(sid), sid)

    def test_a_design_with_no_look_line_does_not_pass_the_probes(self):
        def ok(text):
            return all(re.search(p["pattern"], text, re.M) for p in STEP["8"]["probes"])
        self.assertFalse(ok("# Design\npreview: a.html\n"))
        self.assertFalse(ok("# Design\nlook:\n\npreview: a.html\n"))
        self.assertTrue(ok("# Design\nlook: not needed, no screen\npreview: a.txt\n"))

    def test_every_pointer_leads_to_a_file(self):
        for f in list((PLUGIN / "skills").rglob("*.md")) + list((PLUGIN / "agents").glob("*.md")):
            for ref in re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+\.md)", f.read_text(encoding="utf-8")):
                self.assertTrue((PLUGIN / ref).is_file(), f"{f.name}: {ref}")

    def test_the_roles_and_guides_point_to_the_lists(self):
        for f in ("skills/solution/steps/3.md", "skills/solution/steps/5.md", "agents/reviewer.md"):
            self.assertIn(THINK, (PLUGIN / f).read_text(encoding="utf-8"), f)
        for f in ("skills/start/SKILL.md", "skills/build/steps/7.md", "skills/build/steps/8.md", "agents/ux-designer.md", "agents/tech-lead.md"):
            self.assertIn(QUALITY, (PLUGIN / f).read_text(encoding="utf-8"), f)

    def test_small_ideas_are_not_asked_for_a_full_standard(self):
        self.assertIn("at tiny and small", exits("7"))
        self.assertIn("at tiny and small", exits("12"))

    def test_the_reviewer_gets_the_standard_where_it_is_judged(self):
        table = (PLUGIN / "templates/brief.md").read_text(encoding="utf-8")
        for sid in ("7", "8", "9", "11", "12"):
            row = next(x for x in table.splitlines() if x.startswith(f"| {sid} |"))
            self.assertIn("the standard", row, sid)

    def test_a_new_idea_asks_for_the_quality_level(self):
        self.assertRegex((PLUGIN / "templates/idea.md").read_text(encoding="utf-8"), r"(?m)^quality: <fill:")


if __name__ == "__main__":
    unittest.main()
