import re
import unittest
from dataclasses import replace

from apply_de import translate
from compare import ROOT, c_entries, index, language
from facilities import HILL, NAMES, PUPILS, local_apprentice, review


class FacilityTests(unittest.TestCase):
    def test_ordered_hill_names(self):
        src = (ROOT / HILL).read_text("utf8")
        groups = index(c_entries(HILL, *language(src, "ENGLISH"), []))
        edits = [item for group in groups.values() for item in review(group)]
        self.assertEqual(len(edits), 112)
        out = translate(HILL, src, edits)

        # Compare all bytes outside the nickname fields, including stats and trainer names.
        def strip_names(text):
            return re.sub(r'\.nickname = _\("[^"]+"\)', "", text)

        self.assertEqual(strip_names(src), strip_names(out))
        self.assertIn('_("TRAUNFUGIL")', out)
        self.assertIn('_("DOSDOS")', out)
        self.assertIn('_("pOlIWrAtH")', out)

    def test_roster_changes_need_review(self):
        src = (ROOT / HILL).read_text("utf8")
        group = next(iter(index(c_entries(HILL, *language(src, "ENGLISH"), [])).values()))
        group[0] = replace(group[0], text="NEW")
        with self.assertRaises(ValueError):
            list(review(group))

    def test_apprentice_language(self):
        names = NAMES[PUPILS]["gApprentices"]
        self.assertEqual(len(names), 16 * 6)
        self.assertEqual(names[12 * 6 + 4], "JÜRGEN")
        source = (ROOT / "src/apprentice.c").read_text("utf8")
        out = local_apprentice(source)
        self.assertIn("GetApprenticeNameInLanguage(PLAYER_APPRENTICE.id, LANGUAGE_GERMAN)", out)
        self.assertIn("apprentices[0].language = LANGUAGE_GERMAN;\n    CalcApprenticeChecksum", out)
        self.assertEqual(
            source.split("const u8 *GetApprenticeNameInLanguage(")[1],
            out.split("const u8 *GetApprenticeNameInLanguage(")[1],
        )
        with self.assertRaises(ValueError):
            local_apprentice(out)
