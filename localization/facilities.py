"""Checked positions for the multilingual apprentice names and Legacy Hill rosters."""

import json

from compare import ROOT

NAMES = json.loads((ROOT / "localization/facility-names-de.json").read_text("utf8"))
HILL = "src/data/battle_frontier/trainer_hill.h"
PUPILS = "src/data/battle_frontier/apprentice.h"


def review(entries):
    e = entries[0]
    group = NAMES[e.file][e.key]
    if [v[0] if isinstance(v, list) else v for v in group] != [x.text for x in entries]:
        raise ValueError("Review facility roster: " + e.key)
    for entry, record in zip(entries, group):
        if isinstance(record, list):
            if (
                entry.file != HILL
                or not entry.key.endswith(".nickname")
                or not 1 <= len(record[1]) <= 10
            ):
                raise ValueError(record)
            yield entry, record[1], "Trainerberg DE"


def local_apprentice(src):
    # Only new local records get a German language tag, before checksumming.
    for old, new in [
        (
            "GetApprenticeNameInLanguage(PLAYER_APPRENTICE.id, GAME_LANGUAGE), GAME_LANGUAGE",
            "GetApprenticeNameInLanguage(PLAYER_APPRENTICE.id, LANGUAGE_GERMAN), LANGUAGE_GERMAN",
        ),
        ("apprentices[0].language = gGameLanguage;", "apprentices[0].language = LANGUAGE_GERMAN;"),
    ]:
        if src.count(old) != 1:
            raise ValueError(old)
        src = src.replace(old, new)
    return src


def verify(rom, symbols, encode):
    def check(symbol, offset, text):
        (addr,) = symbols[symbol]
        pos = addr + offset
        data = encode(text + "$")
        if addr < 0 or rom[pos : pos + len(data)] != data:
            raise ValueError((symbol, offset, text))

    # Each 952-byte floor has two 328-byte trainers starting at byte 4.
    for mode in ("Normal", "Variety", "Unique", "Expert"):
        symbol = "sFloors_" + mode
        (header,) = symbols["sChallenge_" + mode]
        if symbols[symbol] != [header + 8]:
            raise ValueError("Hill data must follow its header")
        for i, name in enumerate(NAMES[HILL][symbol + ".name"]):
            trainer = (i // 2) * 952 + 4 + (i % 2) * 328
            check(symbol, trainer, name)
            for slot in range(6):
                value = NAMES[HILL][symbol + ".nickname"][6 * i + slot]
                check(
                    symbol,
                    trainer + 64 + 44 * slot + 32,
                    value[1] if isinstance(value, list) else value,
                )
    # 88 bytes per apprentice, German name in the fifth 8-byte slot.
    for i, name in enumerate(NAMES[PUPILS]["gApprentices"][4::6]):
        check("gApprentices", 88 * i + 32, name)
    print("32 Hill trainers, 192 nicknames and 16 German apprentice names checked in ROM")
