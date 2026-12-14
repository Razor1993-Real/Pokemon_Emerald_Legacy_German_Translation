import re
import unittest

from layout_de import expand, fit, lengths, measure


class LayoutTests(unittest.TestCase):
    file = "data/text/tv.inc"
    message = r"Dies ist eine sehr lange Zeile mit {STR_VAR_1} und {STR_VAR_2}.\pWeiter.$"

    def test_long_buffers(self):
        result = fit(self.file, "Demo", self.message)
        self.assertNotEqual(result, self.message)
        self.assertEqual(re.sub(r"\\[nl]", " ", result), self.message)
        self.assertEqual(fit(self.file, "Demo", result), result)
        probe = expand(result[:-1], lengths(self.file, "Demo"))
        for line in re.split(r"\\[nlp]", probe):
            self.assertLessEqual(measure(line), 200)

    def test_control_codes(self):
        text = r"{PAUSE 15}" + self.message
        self.assertEqual(fit(self.file, "Demo", text), text)

    def test_non_dialogue(self):
        self.assertEqual(fit("data/text/contest_strings.inc", "Demo", self.message), self.message)
