"""The new script checks through the real gate: a review line on an output with a part of the list missing."""
import unittest

from helpers import Base


class ThroughTheGate(Base):
    def test_a_tech_design_without_parts_gets_no_pass(self):
        p = self.project(tier="risky", typ="new_product")
        p.put("tech-design.md", "# Tech design\n\nIt reads well.\n")
        code, out, err = p.line("PASS", "9", "reviewer")
        self.assertNotEqual(code, 0, out + err)
        self.assertIn("parts", (out + err).lower())
        p.put("tech-design.md", "# Tech design\n\n## Parts\n\n| Part | Where |\n|---|---|\n| Data | below |\n")
        code, out, err = p.line("PASS", "9", "reviewer")
        self.assertEqual(code, 0, out + err)

    def test_a_design_without_a_preview_gets_no_pass(self):
        p = self.project(tier="risky", typ="new_product", flags=("--also", "8"))
        p.put("design.md", "# Design\n\npreview:\n\nWords only.\n")
        code, out, err = p.line("PASS", "8", "psychologist")
        self.assertNotEqual(code, 0, out + err)
        self.assertIn("preview", (out + err).lower())
        p.put("design.md", "# Design\n\npreview: preview/index.html; sign-in is not drawn\n")
        code, out, err = p.line("PASS", "8", "psychologist")
        self.assertNotEqual(code, 0, out + err)
        self.assertIn("look", (out + err).lower())
        p.put("design.md", "# Design\n\nlook: the person chose B of A and B, log.md\npreview: preview/index.html; sign-in is not drawn\n")
        code, out, err = p.line("PASS", "8", "psychologist")
        self.assertEqual(code, 0, out + err)


if __name__ == "__main__":
    unittest.main()
