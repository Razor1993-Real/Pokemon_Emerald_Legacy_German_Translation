import json
import re
import unittest
from collections import Counter

from compare import ROOT, reference
from input_de import adapt


class GermanInputTest(unittest.TestCase):
    def test_letters_match_display(self):
        data = json.loads((ROOT / "localization/review-de.json").read_text("utf8"))
        for case in ("LOWER", "UPPER"):
            group = data["src/naming_screen.c"][f"sKeyboardChars[KEYBOARD_LETTERS_{case}]"]
            for (_, keys), name in zip(
                group, ("abcdef", "ghijkl", "mnopqrs", "tuvwxyz"), strict=True
            ):
                label = name.upper() if case == "UPPER" else name
                row = data["src/text_input_strings.c"]["gText_NamingScreenKeyboard_" + label][0][1]
                self.assertEqual(len(keys), 9)
                self.assertEqual(keys, re.sub(r"\{CLEAR \d+\}", "", row))

    def test_word_index_keeps_legacy_forms(self):
        file = "src/data/easy_chat/easy_chat_words_by_letter.h"
        src = (ROOT / file).read_text("utf8")
        ref = (reference("ref-de") / file).read_text("utf8")
        result = adapt(file, src, ref)
        species = lambda s: Counter(re.findall(r"EC_POKEMON\((\w+)\)", s))
        self.assertEqual(species(src), species(result))
        self.assertIn("EC_POKEMON(DEOXYS_DEFENSE)", result)
        with self.assertRaises(ValueError):
            adapt(file, src.replace("DEOXYS_DEFENSE", "DEOXYS"), ref)

    def test_questionnaire(self):
        file = "src/easy_chat.c"
        result = adapt(
            file, (ROOT / file).read_text("utf8"), (reference("ref-de") / file).read_text("utf8")
        )
        phrase = result.split("sMysteryGiftPhrase[")[1].split("};")[0]
        self.assertEqual(re.findall(r"EC_WORD_(\w+)", phrase), ["LINK", "WITH", "ALL", "TOGETHER"])
