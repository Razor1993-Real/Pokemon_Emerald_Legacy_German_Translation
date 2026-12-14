import re
import unittest

from verify_dialogue import encode
from widths import expanded_dialogue, format_dialogue, measure, wrap_page


class DialogueTest(unittest.TestCase):
    def test_expansion(self):
        value = format_dialogue(
            ["Hallo {PLAYER}{KUN}!", "Tauschst du dein {STR_VAR_1} gegen mein {STR_VAR_2}?"]
        )
        self.assertIn(r"\p", value)
        self.assertTrue(value.endswith("$"))
        self.assertEqual(len(expanded_dialogue("{PLAYER}{KUN} {RIVAL} {STR_VAR_1}")), 26)
        for line in re.split(r"\\[nlp]", value[:-1]):
            self.assertLessEqual(measure(expanded_dialogue(line)), 200)

    def test_scroll(self):
        self.assertEqual(wrap_page("ABC ABC ABC", 20), r"ABC\nABC\lABC")

    def test_reject(self):
        for text in ["", "{MISSING}", "W" * 60, "Text$", r"Text\lTest"]:
            with self.assertRaises(ValueError):
                wrap_page(text)
        with self.assertRaises(ValueError):
            format_dialogue(["Beispiel"] * 200)

    def test_story_windows(self):
        import json

        from widths import ROOT

        data = json.loads((ROOT / "localization/dialogue-de.json").read_text("utf8"))
        for labels in data.values():
            for label, record in labels.items():
                with self.subTest(label=label):
                    text = expanded_dialogue(format_dialogue(record["pages"]))
                    self.assertLessEqual(len(text), 1000)
                    for line in re.split(r"\\[nlp]", text[:-1]):
                        self.assertLessEqual(measure(line), 200)

    def test_orb_trailing_string(self):
        from apply_de import ORB_LABEL, translate
        from compare import Entry

        file = "data/maps/SeafloorCavern_Room9/scripts.inc"
        entry = Entry(file, 2, "string", ORB_LABEL, "The BLUE ORB suddenly began shining!$", False)
        source = (
            ORB_LABEL
            + ':\n.string "'
            + entry.text
            + '"\n.string "by itself!$"\nNext:\n.string "OK$"'
        )
        out = translate(file, source, [(entry, "BLAUE KUGEL$", "Dialog DE")])
        self.assertIn("BLAUE KUGEL$", out)
        self.assertNotIn("by itself!", out)
        self.assertTrue(out.endswith('Next:\n.string "OK$"'))

    def test_blank_lines_inside_dialogue(self):
        from apply_de import translate
        from compare import Entry

        e = Entry("test.inc", 2, "string", "Rock", "First.Second.$", False)
        src = 'Rock:\n.string "First."\n\n.string "Second.$"'
        out = translate(e.file, src, [(e, "Felsen$", "Dialog DE")])
        self.assertIn("Felsen", out)
        with self.assertRaises(ValueError):
            translate(e.file, src.replace("\n\n", "\nOther:\n"), [(e, "Felsen$", "Dialog DE")])

    def test_inventory_preserves_duplicate_occurrences(self):
        from compare import Entry
        from remaining import inventory

        a, b = [Entry("test.c", 1, "_", "x", "A", False) for _ in range(2)]
        tables = [{a.identity: [a, b]}, {}, {}, {}]
        total, rows, accepted = inventory(tables, {"test.c": [(a, "B", "test")]}, "orb")
        self.assertEqual((total, len(rows), accepted), (2, 1, []))

    def test_encoding(self):
        self.assertEqual(
            encode(r"{PLAYER}{KUN}\n{RIVAL}\püß$"),
            bytes.fromhex("FD 01 FD 05 FE FD 06 FB F6 15 FF"),
        )


if __name__ == "__main__":
    unittest.main()
