"""Check the encoded dialogue at the linked GBA addresses before publishing."""

import json
import re
import subprocess

import braille_de
import facilities
from toolchain import NM
from widths import DEST, ROOT, expanded_dialogue, format_dialogue, measure


def encode(value):
    table = (ROOT / "charmap.txt").read_text("utf8")
    codes = {
        c: bytes.fromhex(n)
        for c, n in re.findall(r"^'(.|\\[nlp])'\s*=\s*([0-9A-F]{2})", table, re.M)
    }
    for name, n in re.findall(r"^([A-Z_0-9]+)\s*=\s*(FD [0-9A-F]{2})", table, re.M):
        codes["{" + name + "}"] = bytes.fromhex(n)
    return b"".join(codes[c] for c in re.findall(r"\{[^}]+\}|\\[nlp]|.", value))


def script_commands(path):
    for line in path.read_text("utf8").splitlines():
        line = line.strip()
        if (
            line
            and not line.startswith("@")
            and not re.fullmatch(r'\.string\s+"(?:[^"\\]|\\.)*"\s*(?:@.*)?', line)
        ):
            yield line


def verify_scripts():
    files = list(ROOT.glob("data/maps/*/scripts.inc")) + list(ROOT.glob("data/scripts/*.inc"))
    if not files:
        raise ValueError("No scripts found")
    for source in files:
        relative = source.relative_to(ROOT)
        if list(script_commands(source)) != list(script_commands(DEST / relative)):
            raise ValueError(f"Script commands changed in {relative}")
    print(f"{len(files)} map and event scripts checked for command changes")


def run():
    verify_scripts()
    data = json.loads((ROOT / "localization/dialogue-de.json").read_text("utf8"))
    rom = (DEST / "pokeemerald.gba").read_bytes()
    output = subprocess.check_output([NM, "pokeemerald.elf"], cwd=DEST, encoding="utf8")
    symbols = {}
    for address, key in re.findall(r"^([0-9a-fA-F]{8})\s+\w\s+(\w+)$", output, re.M):
        symbols.setdefault(key, []).append(int(address, 16) - 0x08000000)
    braille_de.verify(rom, symbols)
    facilities.verify(rom, symbols, encode)
    trainers = json.loads((ROOT / "localization/trainer-de.json").read_text("utf8"))
    constants = (ROOT / "include/constants/opponents.h").read_text("utf8")
    ids = dict(re.findall(r"^#define (TRAINER_\w+)\s+(\d+)\b", constants, re.M))
    for key, record in trainers.items():
        name = re.fullmatch(r"gTrainers\[(TRAINER_\w+)\]\.trainerName", key)[1]
        # struct Trainer has a 40-byte stride and a 12-byte name at offset 4.
        offset = symbols["gTrainers"][0] + 40 * int(ids[name]) + 4
        expected = encode(record["de"] + "$")
        if len(expected) > 12 or rom[offset : offset + len(expected)] != expected:
            raise ValueError("Trainer name in ROM: " + name)
    print(f"{len(trainers)} trainer names checked in ROM")
    lines = []
    for entries in data.values():
        for key, record in entries.items():
            value = format_dialogue(record["pages"])
            raw = encode(value)
            offsets = symbols.get(key, [])
            if (
                len(offsets) != 1
                or offsets[0] < 0
                or rom[offsets[0] : offsets[0] + len(raw)] != raw
            ):
                raise ValueError(f"ROM mismatch: {key} {offsets}")
            lines.extend(
                measure(expanded_dialogue(line)) for line in re.split(r"\\[nlp]", value[:-1])
            )
    if max(lines) > 200:
        raise ValueError("Dialogue width exceeded")
    print(
        f"{sum(map(len, data.values()))} dialogues checked in ROM, {len(lines)} lines, max {max(lines)} px"
    )


if __name__ == "__main__":
    run()
