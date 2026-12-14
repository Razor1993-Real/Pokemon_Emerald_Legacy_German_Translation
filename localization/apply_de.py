"""Create an isolated, reproducible German preview tree without changing English sources."""

import csv
import hashlib
import json
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path

import braille_de
import facilities
import input_de
import layout_de
import pokenav_de
from compare import (
    CALL,
    OUT,
    REGION,
    ROOT,
    STRING,
    assembly,
    c_entries,
    classify,
    controls,
    extract,
    git,
    index,
    language,
    reference,
)
from widths import format_dialogue

DEST = ROOT / "build/de"
LIMITS = {
    "gSpeciesNames[": 10,
    "gMoveNames[": 12,
    "gAbilityNames[": 12,
    "gTrainerClassNames[": 12,
    "gTrainers[": 10,
    "sATypeMove_Table[": 15,
    "gItems[": 14,
    "gPokedexEntries[": 11,
}
ASM = re.compile(r'^\s*\.string\s+"(.*)"')


def review_order(original, translation):
    # German grammar changes the order of battle variables. Keep the same
    # variables within each span between commands (e.g. the escape sound).
    def groups(value):
        result = [[]]
        for token in controls(value):
            if token.startswith("{B_") or token == "{POKEBLOCK}":
                result[-1].append(token)
                result[-1].sort()
            else:
                result.extend([token, []])
        return result

    if groups(original) != groups(translation):
        raise ValueError((original, translation))
    return controls(translation)


def plan():
    de = reference("ref-de")
    braille = braille_de.german(
        (ROOT / braille_de.FILE).read_text("utf8"), (de / braille_de.FILE).read_text("utf8")
    )
    tables = []
    for folder, lang in [
        (ROOT, "ENGLISH"),
        (reference("ref-en"), "ENGLISH"),
        (de, "ENGLISH"),
        (de, "GERMAN"),
    ]:
        errors = []
        tables.append(index(extract(folder, lang, errors)))
        if errors:
            raise ValueError(errors[:4])
    custom = json.loads((ROOT / "localization/legacy-de.json").read_text("utf8"))
    sections = json.loads((ROOT / "localization/dialogue-de.json").read_text("utf8"))
    dialogues = {
        (file, key): record for file, items in sections.items() for key, record in items.items()
    }
    menus = json.loads((ROOT / "localization/ui-de.json").read_text("utf8"))
    ui = {(file, key): record for file, items in menus.items() for key, record in items.items()}
    combat = json.loads((ROOT / "localization/combat-de.json").read_text("utf8"))
    reviewed = {
        (file, key): record for file, items in combat.items() for key, record in items.items()
    }
    trainers = json.loads((ROOT / "localization/trainer-de.json").read_text("utf8"))
    changes = defaultdict(list)
    checked = {
        (f, k): pairs
        for f, items in json.loads((ROOT / "localization/review-de.json").read_text("utf8")).items()
        for k, pairs in items.items()
    }
    calls = json.loads((ROOT / "localization/calls-de.json").read_text("utf8"))
    remaining_groups = {(file, key) for file, items in facilities.NAMES.items() for key in items}
    for k, entries in tables[0].items():
        e = entries[0]
        if (e.file, e.key) in checked:
            pairs = checked.pop((e.file, e.key))
            if [x.text for x in entries] != [pair[0] for pair in pairs]:
                raise ValueError(("Review changed source", k))
            for item, (_, value) in zip(entries, pairs):

                def signature(t):
                    tokens = controls(t)
                    variables = [v for v in tokens if re.fullmatch(r"\{STR_VAR_[123]\}", v)]
                    return sorted(variables), [v for v in tokens if v not in variables]

                original = item.text
                if item.key.startswith("gText_NamingScreenKeyboard_"):
                    if not re.fullmatch(r"(?:\{CLEAR \d+\}.){9}", value):
                        raise ValueError(value)
                    original = value
                if item.key == "gEasyChatWord_Pkrs" and original == "{PK}RS" and value == "POKéRUS":
                    original = "POKéRUS"
                if (
                    item.key == "gTrainerClassNames[TRAINER_CLASS_COLLECTOR]"
                    and original == "COLLECTOR"
                ):
                    # The German name includes the two-tile PKMN abbreviation.
                    original = "{PKMN}" + original
                if (
                    signature(original) != signature(value)
                    or '"' in value
                    or (item.kind == "string" and not value.endswith("$"))
                ):
                    raise ValueError((item, value))
                for prefix, limit in LIMITS.items():
                    if item.key.startswith(prefix) and len(value.replace("{PKMN}", "xx")) > limit:
                        raise ValueError((item, value))
                changes[item.file].append((item, value, "Einzelprüfung DE"))
            continue
        if e.key in facilities.NAMES.get(e.file, {}):
            remaining_groups.remove((e.file, e.key))
            for change in facilities.review(entries):
                changes[e.file].append(change)
            continue
        if e.file == braille_de.FILE:
            if e.kind != "braille" or len(entries) != 1:
                raise ValueError(e.key)
            changes[e.file].append((e, braille.pop(e.key), "Braille DE"))
            continue
        groups = [t.get(k, []) for t in tables]
        expected_tokens = controls(e.text)
        if e.file == pokenav_de.FILE:
            if len(entries) != 1 or e.kind != "string":
                raise ValueError(e.key)
            if e.key in calls:
                record = calls.pop(e.key)
                if hashlib.sha256(e.text.encode()).hexdigest() != record["english_sha256"]:
                    raise ValueError(e.key)
                value = r"\p".join(record["pages"]) + "$"
            elif classify(e, groups) == "DE-Kandidat":
                value = groups[-1][0].text
            else:
                raise ValueError(e.key)
            text, origin = pokenav_de.format_call(value), "Anruf DE"
            if Counter(expected_tokens) != Counter(controls(text)):
                raise ValueError((e.key, e.text, text))
            expected_tokens = controls(text)
        elif e.file == REGION and e.key == "MAPSEC_SPECIAL_AREA" and e.text == "SPECIAL AREA":
            text, origin = "SPEZIALGEBIET", "Karte DE"
        elif e.file == "src/data/trainers.h" and e.key in trainers:
            record = trainers.pop(e.key)
            if len(entries) != 1 or e.kind != "_" or e.text != record["en"]:
                raise ValueError("Review trainer: " + e.key)
            text, origin = record["de"], "Trainer DE"
        elif (e.file, e.key) in reviewed:
            record = reviewed.pop((e.file, e.key))
            if len(entries) != 1 or e.kind != "_" or e.text != record["en"]:
                raise ValueError("Review updated combat text: " + e.key)
            text, origin = record["de"], "Kampf DE"
            expected_tokens = review_order(e.text, text)
        elif (e.file, e.key) in ui:
            record = ui.pop((e.file, e.key))
            board = e.key == "Route124_DivingTreasureHuntersHouse_Text_ShardTradeBoard"
            suffix = "$" if board else ""
            if len(entries) != record.get("count", 1) or any(
                item.kind != ("string" if board else "_") or item.text != record["en"] + suffix
                for item in entries
            ):
                raise ValueError("Review updated UI: " + e.key)
            text, origin = record["de"] + suffix, "Menü DE"
            if board:
                # The German trade board uses different column positions.
                if re.sub(r"\{CLEAR_TO 0x[0-9a-f]+\}", "", text) != re.sub(
                    r"\{CLEAR_TO 0x[0-9a-f]+\}",
                    "",
                    groups[-1][0].text.replace("JADESTÜCK", "GRÜNSTÜCK"),
                ):
                    raise ValueError(e.key)
                expected_tokens = controls(groups[-1][0].text)
            if e.key == "gText_UnkHeight" and expected_tokens == ["{CLEAR_TO 0x0C}"]:
                # Metric template already reserves three positions before the comma.
                expected_tokens = []
        elif (e.file, e.key) in dialogues:
            record = dialogues.pop((e.file, e.key))
            # Legacy ends the blue orb message early, leaving a second,
            # unreachable string under the same (historically red) label.
            if e.key == ORB_LABEL:
                if (
                    len(entries) != 2
                    or entries[1].line != e.line + 1
                    or entries[1].text != "by itself!$"
                ):
                    raise ValueError(e.key)
                entries = entries[:1]
            if (
                len(entries) != 1
                or e.kind != "string"
                or hashlib.sha256(e.text.encode()).hexdigest() != record["english_sha256"]
            ):
                raise ValueError("Review updated dialogue: " + e.key)
            text, origin = format_dialogue(record["pages"]), "Dialog DE"
            if record.get("reorder"):
                # Partner names, species and moves are buffered independently.
                apprentice = e.file == "data/text/apprentice.inc" and e.key.startswith(
                    "gText_ApprenticeChallenge"
                )
                if (
                    (
                        not apprentice
                        and e.file
                        != "data/maps/BattleFrontier_BattleTowerMultiPartnerRoom/scripts.inc"
                    )
                    or Counter(expected_tokens) != Counter(controls(text))
                    or not set(expected_tokens)
                    <= {"{STR_VAR_1}", "{STR_VAR_2}", "{STR_VAR_3}", "$"}
                ):
                    raise ValueError("Review partner placeholders: " + e.key)
                expected_tokens = controls(text)
            if e.key == "RivalsHouse_1F_Text_OhYoureTheNewNeighbor":
                # Use the gender-dependent name MAIKE/BRIX instead of repeating
                # Sohn/Tochter three times with incompatible German articles.
                if expected_tokens != ["{PLAYER}", "{KUN}"] + ["{STR_VAR_1}"] * 3 + ["$"]:
                    raise ValueError(e.key)
                expected_tokens = ["{PLAYER}", "{KUN}", "{RIVAL}", "$"]
        elif e.key in custom and e.file in ("data/text/birch_speech.inc", "src/strings.c"):
            if len(entries) != 1:
                raise ValueError(k)
            text, origin = custom.pop(e.key), "Legacy"
        elif classify(e, groups) == "DE-Kandidat":
            text, origin = groups[-1][0].text, "Referenz"
            if e.kind == "string":
                fitted = layout_de.fit(e.file, e.key, text)
                if fitted != text:
                    text, origin = fitted, "Umbruch DE"
        else:
            continue
        if e.key.startswith("sATypeMove_Table["):
            # Also copied into gBattleTextBuff2 (16 bytes including EOS).
            type_name = text.removeprefix("eine ").split()[0].split("-")[0]
            type_name = {
                "NORMALE": "NORMAL",
                "GESTEINS": "GESTEIN",
                "PFLANZEN": "PFLANZE",
                "DRACHEN": "DRACHE",
            }.get(type_name, type_name)
            text, origin = type_name + "-Attacke", "Kurzform"
        if controls(text) != expected_tokens or '"' in text or "{POKE}" in text:
            raise ValueError((k, text))
        for prefix, limit in LIMITS.items():
            if e.key.startswith(prefix) and len(text.replace("{PKMN}", "xx")) > limit:
                raise ValueError((e.key, text, limit))
        for item in entries:
            changes[item.file].append((item, text, origin))
    if remaining_groups:
        raise ValueError(("Missing facility roster", remaining_groups))
    if braille:
        raise ValueError(list(braille))
    if checked:
        raise ValueError(list(checked))
    if calls:
        raise ValueError(list(calls))
    if trainers:
        raise ValueError(list(trainers))
    if reviewed:
        raise ValueError(list(reviewed))
    if ui:
        raise ValueError(list(ui))
    if dialogues:
        raise ValueError(list(dialogues))
    if custom:
        raise ValueError(custom)
    return changes, tables


ORB_LABEL = "SeafloorCavern_Room9_Text_RedOrbShinesByItself"


def translate(file, source, edits):
    if file == braille_de.FILE:
        return braille_de.render(edits)
    for entry, _, _ in edits:
        if entry.key == ORB_LABEL:
            lines = source.split("\n")
            if lines[entry.line].strip() != '.string "by itself!$"':
                raise ValueError(ORB_LABEL)
            lines[entry.line] = ""
            source = "\n".join(lines)
    if file == REGION:
        data = json.loads(source)
        mapping = {e.key: (e.text, text) for e, text, _ in edits}
        for item in data["map_sections"]:
            if item["map_section"] in mapping:
                old, new = mapping.pop(item["map_section"])
                if item["name"] != old:
                    raise ValueError(item)
                item["name"] = new
        if mapping:
            raise ValueError(mapping)
        return json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    lines = source.split("\n")
    offsets = [0] + [m.end() for m in re.finditer("\n", source)]
    replacements = []
    for e, text, _ in edits:
        start = offsets[e.line - 1]
        if e.kind == "string":
            value = ""
            for j in range(e.line - 1, len(lines)):
                if j > e.line - 1 and not lines[j].strip():
                    continue
                match = ASM.match(lines[j])
                if not match:
                    raise ValueError((e, lines[j]))
                value += match[1]
                replacements.append(
                    (
                        offsets[j] + match.start(1),
                        offsets[j] + match.end(1),
                        (text[:-1] if j == e.line - 1 else "") + ("$" if value == e.text else ""),
                    )
                )
                if value == e.text:
                    break
            if value != e.text:
                raise ValueError(e)
        else:
            found = [
                m
                for m in CALL.finditer(source, start, start + len(lines[e.line - 1]) + 2000)
                if m.start() <= start + len(lines[e.line - 1])
                and "".join(x[1:-1] for x in re.findall(STRING, m[2])) == e.text
            ]
            if len(found) != 1:
                raise ValueError((e, len(found)))
            m = found[0]
            replacements.append((m.start(2), m.end(2), '"' + text + '"'))
    result = []
    cursor = 0
    for a, b, v in sorted(replacements):
        if a < cursor:
            raise ValueError((file, a))
        result.extend((source[cursor:a], v))
        cursor = b
    result.append(source[cursor:])
    translated = "".join(result)

    # Re-extract to detect missing, changed or shifted identifiers.
    def parse(src):
        selected, flags = language(src, "ENGLISH")
        if file.endswith((".s", ".inc")):
            return list(assembly(file, selected, flags))
        return list(c_entries(file, selected, flags, []))

    expected = {(e.identity, e.line): t for e, t, _ in edits}
    if [(e.identity, expected.get((e.identity, e.line), e.text)) for e in parse(source)] != [
        (e.identity, e.text) for e in parse(translated)
    ]:
        raise ValueError("Round trip: " + file)
    return translated


def metric_records(source):
    start = source.index("#ifdef UNITS_IMPERIAL", source.index("static void FormatMonSizeRecord("))
    end = source.index("#endif", start) + len("#endif")
    if source[start:end].count(";") != 1 or "CM_PER_INCH" not in source[start:end]:
        raise ValueError("Review size record units")
    return source[:start] + source[end:]


def metric_dex(source):
    # Both Pokédex implementations read decimetres and hectograms.
    start = source.index("static void PrintMonHeight(u16 height, u8 left, u8 top)\n{")
    end = source.index("\n}", source.index("static void PrintMonWeight(", start)) + 2
    if "10000" not in source[start:end] or "4536" not in source[start:end]:
        raise ValueError("Review Pokédex units")
    return (
        source[:start]
        + (ROOT / "localization/metric.inc").read_text("utf8").rstrip()
        + source[end:]
    )


# Assets where the Legacy and reference English layouts are identical.
MENU_ASSETS = {
    "battle_frontier/tourney_buttons.png",
    "frontier_pass/bg.bin",
    "frontier_pass/bg.png",
    "frontier_pass/map_and_card.png",
    "frontier_pass/map_screen.png",
    "pokedex/cry_meter.png",
    "pokemon_jump/bonuses.bin",
    "pokemon_jump/bonuses.png",
    "roulette/credit.png",
    "slot_machine/menu.png",
    "slot_machine/info_box.bin",
    "slot_machine/digital_display.png",
    "slot_machine/reel_symbols/6.png",
    "trainer_card/tiles.png",
    "trainer_card/frlg/tiles.png",
    "bag/berry_tag.bin",
    "bag/check_berry.png",
    "bag/hm.png",
    "battle_interface/healthbox_singles_player.png",
    "battle_interface/hpbar.png",
    *(f"battle_interface/status{i}.png" for i in ("", 2, 3, 4)),
    "interface/menu_info.png",
    "interface/mon_markings_menu.png",
    "interface/status_icons.png",
    "party_menu/bg.png",
    "pokemon_storage/menu.png",
    "shop/money.png",
}


def berry_screen(source, reference_source):
    # Import the original German window allocation and metric formatter only.
    german = language(reference_source, "GERMAN")[0]
    for start, end in [
        ("static const struct WindowTemplate sWindowTemplates[] =", "\n};"),
        ("static void PrintBerryNumberAndName(void)\n{", "\n}"),
        ("static void PrintBerrySize(void)\n{", "\n}"),
    ]:
        i = source.index(start)
        j = german.index(start)
        block = german[j : german.index(end, j)]
        block = block.replace(
            "BERRY_TO_ITEM(sBerryTag->berryId)", "FIRST_BERRY_INDEX + sBerryTag->berryId - 1"
        )
        source = source[:i] + re.sub(r"\n{2,}", "\n", block) + source[source.index(end, i) :]
    for n in (1, 2):
        before = f"berry->description{n}, 0,"
        if source.count(before) != 1:
            raise ValueError(before)
        source = source.replace(before, f"berry->description{n}, 5,")
    return source


def battle_format(source, reference_source):
    # In German, the trainer/wild marker follows the nickname.
    start = "#define HANDLE_NICKNAME_STRING_CASE("
    pos = reference_source.index(start, reference_source.index(start) + 1)
    macro = reference_source[pos : reference_source.index("\n#endif", pos)]
    i = source.index(start)
    source = source[:i] + macro + source[source.index("\n\n", i) :]
    i = source.index("        case B_BUFF_MON_NICK_WITH_PREFIX:")
    j = source.index("            srcID += 3;", i)
    source = (
        source[:i]
        + """        case B_BUFF_MON_NICK_WITH_PREFIX:
            if (GetBattlerSide(src[srcID + 1]) == B_SIDE_PLAYER)
                GetMonData(&gPlayerParty[src[srcID + 2]], MON_DATA_NICKNAME, nickname);
            else
                GetMonData(&gEnemyParty[src[srcID + 2]], MON_DATA_NICKNAME, nickname);
            StringGet_Nickname(nickname);
            StringAppend(dst, nickname);
            if (GetBattlerSide(src[srcID + 1]) != B_SIDE_PLAYER)
                StringAppend(dst, (gBattleTypeFlags & BATTLE_TYPE_TRAINER) ? sText_FoePkmnPrefix : sText_WildPkmnPrefix);
"""
        + source[j:]
    )
    # The German sentence already ends in "ein!". Avoid a second punctuation
    # mark in the move name, including in the fixed-size battle text buffer.
    call = "        ChooseTypeOfMoveUsedString(gBattleTextBuff2);"
    if source.count(call) != 1:
        raise ValueError(call)
    source = source.replace(call, "")
    # The German intensifiers are complete predicates ("steigt stark!").
    # Skip only the redundant second predicate, keeping the raw IDs for TV.
    marker = "StringAppend(dst, gBattleStringsTable[hword - BATTLESTRINGS_TABLE_START]);"
    if source.count(marker) != 1:
        raise ValueError(marker)
    return source.replace(
        marker,
        marker
        + """
            if (src[srcID + 3] == B_BUFF_STRING
                && ((hword == STRINGID_STATSHARPLY && T1_READ_16(&src[srcID + 4]) == STRINGID_STATROSE)
                 || (hword == STRINGID_STATHARSHLY && T1_READ_16(&src[srcID + 4]) == STRINGID_STATFELL)))
                srcID += 3;""",
    )


def sync(changes):
    marker = DEST / ".de-generated"
    if DEST.exists() and not marker.exists():
        raise ValueError("Unknown build directory")
    DEST.mkdir(parents=True, exist_ok=True)
    marker.write_text("Emerald Legacy", encoding="utf8")
    graphics = reference("ref-de") / "graphics-de"
    nav_assets = pokenav_de.assets(graphics)
    end_map = Path("graphics/credits/the_end_copyright_de.bin")
    (DEST / end_map).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(graphics.parent / end_map, DEST / end_map)
    for folder in (
        "contest",
        "berry_blender",
        "pokeblock",
        "union_room_chat",
        "naming_screen",
        "easy_chat",
        "credits",
    ):
        nav_assets.update(
            p.relative_to(graphics).as_posix()
            for p in (graphics / folder).rglob("*")
            if p.suffix in (".png", ".bin")
        )
    for file in git(ROOT, "ls-files").splitlines():
        if file.startswith(("localization/", "docs/", "build/")):
            continue
        dst = DEST / file
        src = ROOT / file
        if file == "graphics/pokedex/area_unknown.png" or (
            file.startswith("graphics/types/") and file.endswith(".png")
        ):
            src = graphics / Path(file).relative_to("graphics")
        elif file.startswith("graphics/") and (file[9:] in MENU_ASSETS or file[9:] in nav_assets):
            if src.read_bytes() != (graphics.parent / file).read_bytes():
                raise ValueError("Review changed graphics: " + file)
            src = graphics / file[9:]
        berry = file == "src/berry_tag_screen.c"
        metric = file in ("src/pokedex.c", "src/pokedex_plus_hgss.c")
        records = file == "src/pokemon_size_record.c"
        keyboard = file in (
            "src/easy_chat.c",
            "src/naming_screen.c",
            "src/data/easy_chat/easy_chat_words_by_letter.h",
        ) or file.startswith("src/data/easy_chat/easy_chat_group_")
        if (
            file in changes
            or metric
            or berry
            or records
            or keyboard
            or file in ("src/apprentice.c", "src/item.c", "src/credits.c")
        ):
            source = src.read_text("utf-8-sig")
            if file == "src/credits.c":
                # The German sheet requires its own tilemap and blank tile 0.
                a = source.index("static const u8 sTheEnd_LetterMap_T[]")
                b = source.index('#include "data/credits.h"', a)
                source = (
                    source[:a]
                    + """static const u32 sCreditsCopyrightEnd_Tilemap[] = INCBIN_U32("graphics/credits/the_end_copyright_de.bin.lz");

"""
                    + source[b:]
                )
                a = source.index("((u16 *) (VRAM + tileOffsetWrite))[i] = baseTile + 1;")
                b = source.index("#define sState data[0]", a)
                source = (
                    source[:a]
                    + """((u16 *) (VRAM + tileOffsetWrite))[i] = baseTile;
}

static void DrawTheEnd(u16 offset, u16 palette)
{
    LZ77UnCompVram(sCreditsCopyrightEnd_Tilemap, (void *)(VRAM + offset));
}

"""
                    + source[b:]
                )
                # Keep the full names of organizations on a single line.
                old = "    x = GetStringCenterAlignXOffsetWithLetterSpacing(FONT_NORMAL, string, DISPLAY_WIDTH, 1);"
                if source.count(old) != 1:
                    raise ValueError("Check credit spacing")
                source = source.replace(
                    "static void PrintCreditsText(const u8 *string, u8 y, bool8 isTitle)\n{",
                    "static void PrintCreditsText(const u8 *string, u8 y, bool8 isTitle)\n{\n    u8 spacing;",
                )
                source = source.replace(
                    old,
                    """    spacing = GetStringWidth(FONT_NORMAL, string, 1) > DISPLAY_WIDTH ? 0 : 1;
    x = GetStringCenterAlignXOffsetWithLetterSpacing(FONT_NORMAL, string, DISPLAY_WIDTH, spacing);""",
                )
                source = source.replace(
                    "FONT_NORMAL, x, y, 1, 0, color, TEXT_SKIP_DRAW, string);",
                    "FONT_NORMAL, x, y, spacing, 0, color, TEXT_SKIP_DRAW, string);",
                )
            if file == "src/item.c":
                # Join the stem and BEERE/BEEREn just like the bag item names.
                old = "    *txtPtr = CHAR_SPACE;\n    StringCopy(txtPtr + 1, berryString);"
                if source.count(old) != 1:
                    raise ValueError("Check berry count suffix")
                source = source.replace(old, "    StringCopy(txtPtr, berryString);")
            if file == "src/apprentice.c":
                source = facilities.local_apprentice(source)
            if records:
                source = metric_records(source)
            if file in changes:
                source = translate(file, source, changes[file])
            if keyboard:
                source = input_de.adapt(file, source, (graphics.parent / file).read_text("utf8"))
            if file == "src/battle_message.c":
                source = battle_format(source, (graphics.parent / file).read_text("utf8"))
            if berry:
                source = berry_screen(source, (graphics.parent / file).read_text("utf8"))
            content = (metric_dex(source) if metric else source).encode("utf8")
            if not dst.exists() or dst.read_bytes() != content:
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(content)
        elif (
            not dst.exists()
            or src.stat().st_mtime_ns != dst.stat().st_mtime_ns
            or src.stat().st_size != dst.stat().st_size
        ):
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    if not (DEST / "tools/agbcc/lib/libc.a").exists():
        shutil.copytree(ROOT / "tools/agbcc", DEST / "tools/agbcc", dirs_exist_ok=True)


if __name__ == "__main__":
    from remaining import report

    edits, tables = plan()
    sync(edits)
    OUT.mkdir(exist_ok=True)
    with (OUT / "uebernahme.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["Datei", "Zeile EN", "Schlüssel", "Quelle"])
        for file, items in edits.items():
            writer.writerows((file, e.line, e.key, origin) for e, t, origin in items)
    report(tables, edits, ORB_LABEL)
    print(len(edits), Counter(o for items in edits.values() for _, _, o in items))
