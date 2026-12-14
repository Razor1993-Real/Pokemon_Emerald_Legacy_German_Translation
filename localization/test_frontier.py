"""Regression checks for the seven Battle Frontier GP menus."""

import json
import re
import unittest

from compare import ROOT, assembly, language
from widths import measure


class FrontierTest(unittest.TestCase):
    def test_gp_prices(self):
        menu = (ROOT / "src/field_specials.c").read_text("utf8")
        labels = json.loads((ROOT / "localization/ui-de.json").read_text("utf8"))["src/strings.c"]
        for vendor, site, count in [
            ("EXCHANGE_CORNER", "ExchangeServiceCorner", 43),
            ("MOVE_TUTOR", "Lounge7", 20),
        ]:
            script = (ROOT / f"data/maps/BattleFrontier_{site}/scripts.inc").read_text("utf8")
            prices = re.findall(r"setvar VAR_0x8008, (\d+)\b", script)
            lists = re.findall(r"\[SCROLL_MULTI_BF_" + vendor + r"_\w+\]\s*=\s*\{([^}]+)\}", menu)
            keys = re.findall(r"gText_\w+BP\b", " ".join(lists))
            self.assertEqual(len(keys), count)
            self.assertEqual(len(prices), count)
            for key, price in zip(keys, prices):
                with self.subTest(key=key):
                    de = labels[key]["de"]
                    match = re.fullmatch(r"(.+)\{CLEAR_TO (0x[0-9A-F]+)\}(\d+)GP", de)
                    self.assertIsNotNone(match)
                    self.assertEqual(match[3], price)
                    self.assertLessEqual(measure(match[1]), int(match[2], 16))
                    self.assertLessEqual(
                        int(match[2], 16) + measure(price + "GP"), 112 if count == 20 else 120
                    )

    def test_partner_variables(self):
        records = json.loads((ROOT / "localization/dialogue-de.json").read_text("utf8"))
        file = "data/maps/BattleFrontier_BattleTowerMultiPartnerRoom/scripts.inc"
        entries = assembly(file, *language((ROOT / file).read_text("utf8"), "ENGLISH"))
        for e in entries:
            if e.key in records[file]:
                text = " ".join(records[file][e.key]["pages"])
                self.assertCountEqual(
                    re.findall(r"\{[^}]+\}", e.text), re.findall(r"\{[^}]+\}", text), e.key
                )

    def test_tutor_descriptions(self):
        from compare import reference

        file = "data/maps/BattleFrontier_Lounge7/scripts.inc"
        source = (reference("ref-de") / file).read_text("utf8")
        desc = [e for e in assembly(file, *language(source, "GERMAN")) if e.key.endswith("Desc")]
        self.assertEqual(len(desc), 20)
        for e in desc:
            lines = e.text.rstrip("$").split(r"\n")
            self.assertLessEqual(len(lines), 3)
            for line in lines:
                self.assertLessEqual(measure(line), 96, e.key)
