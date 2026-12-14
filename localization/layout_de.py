"""Native GBA layout checks. Measurements are advance widths, not character counts."""

import csv
import re
import struct

from compare import OUT, assembly, c_entries, language
from widths import DEST, measure, widths, wrap_page

ASSETS = {
    "sCreditsCopyrightEnd_Gfx": "credits/the_end_copyright.4bpp.lz",
    "sCreditsCopyrightEnd_Tilemap": "credits/the_end_copyright_de.bin.lz",
    "gTitleScreenEmeraldVersionPal": "title_screen/smaragd_legacy_palette.bin",
    "gTitleScreenEmeraldVersionGfx": "title_screen/smaragd_legacy.bin.lz",
    "gTitleScreenPressStartPal": "title_screen/press_start_de.gbapal",
    "gTitleScreenPressStartGfx": "title_screen/press_start_de.4bpp.lz",
    "gDomeTourneyTreeButtons_Gfx": "battle_frontier/tourney_buttons.4bpp.lz",
    "gFrontierPassBg_Gfx": "frontier_pass/bg.4bpp.lz",
    "gFrontierPassBg_Tilemap": "frontier_pass/bg.bin.lz",
    "gFrontierPassMapAndCard_Gfx": "frontier_pass/map_and_card.8bpp.lz",
    "sMapScreen_Gfx": "frontier_pass/map_screen.4bpp.lz",
    "sCryMeter_Gfx": "pokedex/cry_meter.4bpp.lz",
    "sBonuses_Gfx": "pokemon_jump/bonuses.4bpp.lz",
    "sBonuses_Tilemap": "pokemon_jump/bonuses.bin.lz",
    "gRouletteCredit_Gfx": "roulette/credit.4bpp.lz",
    "gSlotMachineMenu_Gfx": "slot_machine/menu.4bpp.lz",
    "gSlotMachineInfoBox_Tilemap": "slot_machine/info_box.bin",
    "gSlotMachineDigitalDisplay_Gfx": "slot_machine/digital_display.4bpp.lz",
    "gSlotMachineReelSymbol6Tiles": "slot_machine/reel_symbols/6.4bpp",
    "gHoennTrainerCard_Gfx": "trainer_card/tiles.4bpp.lz",
    "gKantoTrainerCard_Gfx": "trainer_card/frlg/tiles.4bpp.lz",
}


def verify_assets():
    credits = DEST / "graphics/credits"
    end_map = (credits / "the_end_copyright_de.bin").read_bytes()
    tiles = (credits / "the_end_copyright.4bpp").stat().st_size // 32
    if len(end_map) != 1280 or max(v & 1023 for v in struct.unpack("<640H", end_map)) >= tiles:
        raise ValueError("German credits tile range")
    root = DEST / "graphics/pokemon_jump"
    size = (root / "bonuses.4bpp").stat().st_size
    data = (root / "bonuses.bin").read_bytes()
    # BG_BONUSES starts at char block 2, BG_SCENERY at block 3.
    if (
        size > 0x4000
        or len(data) != 8192
        or max(x & 1023 for x in struct.unpack("<4096H", data)) >= size // 32
    ):
        raise ValueError("Jump bonus tile range")
    return {name: (DEST / "graphics" / file).read_bytes() for name, file in ASSETS.items()}


def lengths(file, key):
    # Stress samples for buffers whose meaning depends on the calling script.
    if key == "gTVSafariFanClubText07":
        return (7, 5, 10)  # number of Pokéblocks used
    if key.startswith("gTVPokemonNewsBattleFrontierText"):
        return (7, 5, 10)
    if key.startswith("SmartShopper"):
        return (7, 14, 4)
    if key.startswith("BerryTree_"):
        return (11, 11, 11) if key.endswith("Stage1") else (6, 11, 11)
    if key.startswith("Route117_Text_YourMons"):
        return (10, 10, 10)
    if key.startswith("gText_AppealNum"):
        return (1, 10, 10)
    if file.endswith("contest_strings.inc"):
        return (10, 12, 12)
    if file.endswith(("contest_painting.inc", "contest_link.inc")):
        return (10, 10, 10)
    if file.endswith("mauville_man.inc") and key.endswith("Story"):
        return (6, 12, 7)
    if file.endswith("pokemon_news.inc"):
        return (3, 3, 3)
    if (
        file.endswith("tv.inc")
        and key.startswith("gTVNameRaterText")
        and key[-2:] in ("13", "14", "15", "16", "17")
    ):
        return (10, 10, 2)
    if "BattlePoints" in key or "LaunchNumber" in key or "ChallengeTime" in key or "NeedX" in key:
        return (5, 5, 5)
    if "Apprentice" in key and ("Challenge" in key or key.endswith("Intro")):
        return (10, 3, 10)
    if "Item" in key or "Shopper" in key:
        return (14, 14, 14)
    if "day_care" in file and ("GrownX" in key or "CostX" in key):
        return (10, 5, 10)
    return (12, 12, 12)


def expand(t, sizes):
    for i, n in enumerate(sizes, 1):
        t = t.replace("{STR_VAR_%d}" % i, "W" * n)
    return t.replace("{KUN}", "").replace("{PLAYER}", "W" * 7).replace("{RIVAL}", "W" * 5)


def field(file):
    return file.startswith(("data/maps/", "data/scripts/")) or file in (
        "data/text/tv.inc",
        "data/text/apprentice.inc",
        "data/text/cable_club.inc",
        "data/text/pokemon_news.inc",
        "data/text/pokedex_rating.inc",
        "data/text/lottery_corner.inc",
    )


def fit(file, key, text):
    if not field(file) or "{STR_VAR_" not in text or not text.endswith("$"):
        return text
    sizes = lengths(file, key)
    pages = text[:-1].split(r"\p")
    for i, page in enumerate(pages):
        probe = expand(page, sizes)
        if "{" in probe or not any((measure(s) or 0) > 204 for s in re.split(r"\\[nl]", probe)):
            continue
        # Never change paragraph boundaries, commands or the order of buffers.
        original = re.sub(r"-\\[ln](?=[a-zäöü])", "", page)
        original = original.replace("Wechselkampf-Herausforderung", "Wechselkampf- Herausforderung")
        plain = re.sub(r"\\[nl]", " ", original)
        pages[i] = wrap_page(plain, 200, lambda s: expand(s, sizes))
    return r"\p".join(pages) + "$"


def verify(rom, symbols, encode, small):
    """Measure the generated messages and check changed line breaks after linking."""
    from pokenav_de import FILE
    from pokenav_de import expand as call_expand

    with (OUT / "uebernahme.csv").open(encoding="utf-8-sig") as source:
        fitted = {(f, k) for f, _, k, o in csv.reader(source, delimiter=";") if o == "Umbruch DE"}
    count = len(fitted)
    rows = []

    def check(area, key, line, n, limit):
        rows.append((area, key, n, limit, limit - n, line))

    def normal(s):
        # Strip only nonprinting pauses. CLEAR_TO positions the following glyph.
        s = re.sub(r"\{PAUSE(?: 15| 0x0F|_UNTIL_PRESS)\}|\{STRING 5\}", "", s)
        pos = 0
        for token in re.split(r"(\{CLEAR_TO 0x[\da-fA-F]+\}|\{PLUS\})", s):
            if token.startswith("{CLEAR_TO "):
                pos = max(pos, int(token[10:-1], 16))
            elif token == "{PLUS}":
                pos += widths[260]
            else:
                pos += sum(widths[b] for b in encode(token)[:-1])
        return pos

    checked = 0
    for path in [*sorted((DEST / "data").rglob("*.inc")), DEST / "data/event_scripts.s"]:
        file = path.relative_to(DEST).as_posix()
        src = path.read_text("utf8")
        if ".string" not in src:
            continue
        if file == "data/text/contest_strings.inc":
            contest_end = src[: src.index("gText_RainDance:")].count("\n") + 1
        previous = None
        for e in assembly(file, *language(src, "ENGLISH")):
            if e.kind != "string":
                continue
            if not e.text.endswith("$"):
                raise ValueError(("Unterminated string", file, e.key))
            raw = encode(e.text[:-1])
            # The TV data includes two consecutive strings under one label.
            if previous != e.key:
                offsets = symbols.get(e.key, [])
            offsets = [i + len(raw) for i in offsets if i >= 0 and rom[i : i + len(raw)] == raw]
            if not offsets:
                raise ValueError(("Script text mismatch", file, e.line, e.key))
            previous = e.key
            checked += 1
            if (file, e.key) in fitted:
                fitted.remove((file, e.key))
            if file == "data/event_scripts.s":
                continue
            area, limit = "Dialog", 208
            if file == FILE:
                area, limit = "Trainer-Ruf", 188
            if file == "data/text/contest_strings.inc":
                area, limit = (
                    ("Wettbewerbsattacke", 144) if e.line < contest_end else ("Wettbewerb", 136)
                )
            for line in re.split(r"\\[nlp]", e.text[:-1]):
                t = call_expand(line) if file == FILE else expand(line, lengths(file, e.key))
                t = t.replace("{KUN}", "").replace("{PLAYER}", "W" * 7).replace("{RIVAL}", "W" * 5)
                check(area, e.key, line, normal(t), limit)
    if fitted:
        raise ValueError(fitted)
    print(f"{checked} script strings checked in ROM")
    for path, label, limit, height, short in [
        ("pokemon/pokedex_text", "Pokédex", 240, 4, 0),
        ("text/move_descriptions", "Attacken", 154, 2, 139),
        ("text/abilities", "Fähigkeiten", 144, 1, 139),
        ("text/item_descriptions", "Items", 109, 3, 0),
        ("berry", "Beerendaten", 211, 1, 0),
        ("credits", "Abspann", 240, 1, 0),
    ]:
        f = "src/berry.c" if path == "berry" else "src/data/" + path + ".h"
        for e in c_entries(f, *language((DEST / f).read_text("utf8"), "ENGLISH"), []):
            if "Names[" in e.key or (label == "Beerendaten" and "DescriptionPart" not in e.key):
                continue
            lines = e.text.split(r"\n")
            if len(lines) > height:
                raise ValueError((f, e.key, lines))
            for line in lines:
                n = normal(line.replace("'", "’"))
                if label == "Abspann" and n + len(line) <= 240:
                    n += len(line)
                check(label, e.key, line, n, limit)
                if short:
                    check(label + " im Pokédex", e.key, line, small(line), short)
    with (OUT / "fensterbreiten.csv").open("w", encoding="utf-8-sig", newline="") as target:
        w = csv.writer(target, delimiter=";")
        w.writerow(["Bereich", "ID", "Pixel", "Grenze", "Reserve", "Zeile"])
        w.writerows(rows)
    errors = [r for r in rows if r[4] < 0]
    if errors:
        raise ValueError((len(errors), errors[:5]))
    print(f"{len(rows)} layout checks, {count} reflowed messages checked in ROM")
