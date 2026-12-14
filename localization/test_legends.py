import re
import unittest

import braille_de as braille
from compare import ROOT, reference


class LegendTest(unittest.TestCase):
    def test_braille_reference(self):
        src = (ROOT / braille.FILE).read_text("utf8")
        de = (reference("ref-de") / braille.FILE).read_text("utf8")
        blocks = braille.german(src, de)
        self.assertEqual(len(blocks), 22)
        self.assertEqual(
            braille.encode(blocks["SealedChamber_OuterRoom_Braille_WXYZ"])[6:],
            bytes.fromhex("1A 26 2D FF"),
        )
        self.assertEqual(
            braille.encode(blocks["SealedChamber_OuterRoom_Braille_Period"])[6:],
            bytes.fromhex("3F 10 FF"),
        )
        with self.assertRaises(ValueError):
            braille.german(src.replace("DIG HERE", "DIG THERE"), de)

    def test_braille_limits(self):
        for body in ["A" * 15 + "$", r"A\nB\nC\nD\nE\nF$", "ABC"]:
            with self.assertRaises(ValueError):
                braille.encode(["brailleformat 1, 2, 3, 4, 5, 6", '.braille "' + body + '"'])

    def test_encounters(self):
        # Expected sites and levels for the static Legacy encounters.
        for record in (
            (ROOT / "localization/legend-events.tsv").read_text("utf-8-sig").splitlines()[1:]
        ):
            mon, level, place, reset = record.split("\t")
            src = (ROOT / "data/maps" / place / "scripts.inc").read_text("utf8")
            with self.subTest(mon=mon):
                self.assertRegex(
                    src, r"set(?:wildbattle|eventmon) SPECIES_" + mon + ", " + level + r"\b"
                )
                if reset != "-":
                    self.assertIn("setflag FLAG_DEFEATED_" + reset, src)

    def test_hall_reset(self):
        rows = (ROOT / "localization/legend-events.tsv").read_text("utf-8-sig").splitlines()[1:]
        self.assertEqual(len({r.split("\t")[0] for r in rows}), 21)
        flags = {r.split("\t")[-1] for r in rows} - {"-"}
        text = (ROOT / "data/scripts/hall_of_fame.inc").read_text("utf8")
        label = "EverGrandeCity_HallOfFame_EventScript_ResetDefeatedEventLegendaries"
        self.assertIn("call " + label, text)
        routine = text.split(label + "::")[1].split("return")[0]
        self.assertEqual(set(re.findall(r"clearflag FLAG_DEFEATED_(\w+)", routine)), flags)

    def test_clock_sequence(self):
        text = (
            (ROOT / "src/wallclock.c")
            .read_text("utf8")
            .split("// Time code for Celebi event")[1]
            .split("FlagSet(FLAG_CELEBI_EVENT)")[0]
        )
        self.assertEqual(
            re.findall(r"tHours == (\d+) && .*?tMinutes == (\d+)", text),
            [("4", "0"), ("10", "0"), ("18", "0")],
        )
