import unittest

from apply_de import metric_dex
from verify_ui import ROOT, encode, small


class MenuTest(unittest.TestCase):
    def test_trade_board(self):
        self.assertEqual(
            encode("{CLEAR_TO 0x59}{LEFT_ARROW}{RIGHT_ARROW}"), bytes.fromhex("FC 13 59 7B 7C FF")
        )

    def test_record_units(self):
        from apply_de import metric_records

        source = (ROOT / "src/pokemon_size_record.c").read_text("utf8")
        converted = metric_records(source)
        self.assertNotIn(
            "CM_PER_INCH", converted[converted.index("static void FormatMonSizeRecord") :]
        )
        self.assertIn("size / 10", converted)
        self.assertIn("size % 10", converted)
        self.assertEqual(
            source[source.index("static u8 CompareMonSize") :],
            converted[converted.index("static u8 CompareMonSize") :],
        )
        with self.assertRaises(ValueError):
            metric_records(converted)

    def test_controls(self):
        value = "{A_BUTTON}{DPAD_UPDOWN}{0x5B}{PAUSE_UNTIL_PRESS}"
        self.assertEqual(encode(value), bytes.fromhex("F8 00 F8 0A 5B FC 09 FF"))

    def test_icons(self):
        self.assertEqual(small("{A_BUTTON}{START_BUTTON}{DPAD_UPDOWN}"), 40)
        with self.assertRaises(ValueError):
            small("{STR_VAR_2}")

    def test_units(self):
        for file in ("src/pokedex.c", "src/pokedex_plus_hgss.c"):
            source = (ROOT / file).read_text("utf8")
            converted = metric_dex(source)
            self.assertEqual(converted.count("static void PrintMetric("), 1)
            self.assertIn("CHAR_COMMA", converted)
            self.assertNotIn("4536;", converted)
            with self.assertRaises(ValueError):
                metric_dex(converted)

    def test_berry_tag(self):
        from apply_de import berry_screen
        from compare import reference

        file = "src/berry_tag_screen.c"
        source = berry_screen(
            (ROOT / file).read_text("utf8"), (reference("ref-de") / file).read_text("utf8")
        )
        self.assertIn("berry->size / 10", source)
        self.assertIn("berry->size % 10", source)
        self.assertNotIn("inches", source)
        self.assertIn("ItemId_GetName(FIRST_BERRY_INDEX + sBerryTag->berryId - 1)", source)
        self.assertIn(".baseBlock = 278,", source)

    def test_battle_tokens(self):
        from apply_de import review_order

        a = "{B_ATK_NAME_WITH_PREFIX}"
        b = "{B_ATK_ABILITY}"
        sound = "{PLAY_SE SE_FLEE}"
        self.assertEqual(review_order(a + b, b + " von " + a), [b, a])
        for invalid in (a, a + a, b + b + a, a + sound + b):
            with self.assertRaises(ValueError):
                review_order(sound + a + b, invalid)

    def test_combat_layout(self):
        import json

        from verify_ui import combat_width

        data = json.loads((ROOT / "localization/combat-de.json").read_text("utf8"))
        for file, entries in data.items():
            for key, record in entries.items():
                combat_width(file, key, record["de"])
        with self.assertRaises(ValueError):
            combat_width("src/data/text/move_descriptions.h", "long", "W" * 30)
