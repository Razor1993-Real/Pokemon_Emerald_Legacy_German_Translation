"""Preserve the German Braille directives, including raw punctuation and umlauts."""

import re

from compare import ROOT, language

FILE = "data/text/braille.inc"


def blocks(source):
    text = [s.split("@", 1)[0].strip() for s in source.splitlines()]
    result = {}
    for line in filter(None, text):
        if line.endswith(":"):
            key = line[:-1]
            if key in result:
                raise ValueError(key)
            result[key] = []
        else:
            result[key].append(line)
    return result


def encode(lines):
    header = re.fullmatch(r"brailleformat (\d+(?:, \d+){5})", lines[0])
    if not header:
        raise ValueError(lines[0])
    table = (ROOT / "gflib/characters.h").read_text("utf8")
    codes = {
        c: int(n, 16) for c, n in re.findall(r"#define BRAILLE_CHAR_([A-Z])\s+0x([0-9A-F]+)", table)
    }
    codes.update({" ": 0, "\n": 0xFE, "$": 0xFF})
    raw = bytearray()
    for line in lines[1:]:
        match = re.fullmatch(r'\.braille "(.*)"', line)
        if match:
            raw.extend(codes[c] for c in match[1].replace(r"\n", "\n"))
        elif re.fullmatch(r"\.byte 0x[\dA-F]{2}(?:, 0x[\dA-F]{2})*", line):
            raw.extend(int(n, 16) for n in line[6:].split(", "))
        else:
            raise ValueError(line)
    rows = raw[:-1].split(b"\xfe")
    if (
        not raw.endswith(b"\xff")
        or len(rows) > 5
        or any(not 1 <= len(row) <= 14 or max(row) > 63 for row in rows)
    ):
        raise ValueError(lines)
    return bytes(map(int, header[1].split(", "))) + raw


def german(source, ref):
    original = blocks(source)
    if len(original) != 22 or original != blocks(language(ref, "ENGLISH")[0]):
        raise ValueError("Review Legacy Braille puzzles")
    translated = blocks(language(ref, "GERMAN")[0])
    if translated.keys() != original.keys():
        raise ValueError("Braille label mismatch")
    for key, lines in translated.items():
        if lines[0] != original[key][0]:
            raise ValueError(key)
        encode(lines)
    return translated


def render(edits):
    return "".join(e.key + ":\n\t" + "\n\t".join(lines) + "\n\n" for e, lines, _ in edits)


def verify(rom, symbols):
    src = (ROOT / FILE).read_text("utf8")
    from compare import reference

    expected = german(src, (reference("ref-de") / FILE).read_text("utf8"))
    for key, lines in expected.items():
        data = encode(lines)
        offsets = symbols.get(key, [])
        if len(offsets) != 1 or offsets[0] < 0 or rom[offsets[0] : offsets[0] + len(data)] != data:
            raise ValueError("Braille mismatch: " + key)
    print(len(expected), "German Braille inscriptions checked in ROM")
