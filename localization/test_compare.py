import unittest
from dataclasses import replace

from compare import Entry, assembly, c_entries, classify, controls, language


class Comparison(unittest.TestCase):
    def test_branches_and_lines(self):
        src = 'A::\n.ifdef ENGLISH\n.string "A$"\n.else\n.ifdef GERMAN\n.string "B"\n.string "C$"\n.endif\n.endif'
        self.assertEqual(
            list(assembly("f", *language(src, "GERMAN"))),
            [Entry("f", 6, "string", "A", "BC$", True)],
        )

    def test_array_id_and_comment(self):
        src = """const u8 names[COUNT] = {
        // _("ignored")
        [MON_A] = _("AB" "C"),
        [MON_B] = _("D"),
        };"""
        items = list(c_entries("f", src, set(), []))
        self.assertEqual(
            [(x.key, x.text) for x in items], [("names[MON_A]", "ABC"), ("names[MON_B]", "D")]
        )

    def test_rejection(self):
        e = Entry("f", 1, "string", "A", "Hello {PLAYER}$", False)
        d = replace(e, text="Hallo {PLAYER}$", explicit=True)
        for de, expected in [
            (d, "DE-Kandidat"),
            (replace(d, text="Hallo$"), "Steuerzeichen prüfen"),
            (replace(d, text=e.text), "DE und EN identisch"),
            (e, "Kein eigener DE-Zweig"),
        ]:
            self.assertEqual(classify(e, [[e], [e], [e], [de]]), expected)
        self.assertEqual(classify(e, [[e, e], [e], [e], [d]]), "Mehrdeutig")
        self.assertEqual(classify(e, [[e], [], [], []]), "Ohne Referenz")
        changed = replace(e, text="Welcome {PLAYER}$")
        self.assertEqual(classify(changed, [[changed], [e], [e], [d]]), "Legacy geändert")
        self.assertEqual(classify(e, [[e], [changed], [e], [d]]), "Referenzkonflikt")

    def test_controls(self):
        self.assertEqual(
            controls(r"A\nB\pC\l{PLAYER}{STR_VAR_1}$"), ["{PLAYER}", "{STR_VAR_1}", "$"]
        )


if __name__ == "__main__":
    unittest.main()
