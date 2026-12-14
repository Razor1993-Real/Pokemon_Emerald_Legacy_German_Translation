"""Verify the linked menu strings and the tight HGSS Pokédex windows."""

import json
import re
import subprocess
from pathlib import Path

import layout_de
import pokenav_de
from compare import assembly, language, reference
from toolchain import NM
from widths import DEST, ROOT, measure

table = (ROOT / "charmap.txt").read_text("utf8")
codes = {
    c: bytes.fromhex(n) for c, n in re.findall(r"^'(.|\\[nlp])'\s*=\s*([0-9A-F]{2})", table, re.M)
}
for name, n in re.findall(r"^([A-Z_0-9]+)\s*=\s*((?:[A-F0-9]{2}\b[ \t]*)+)", table, re.M):
    codes["{" + name + "}"] = bytes.fromhex(n)
codes["{0x5B}"] = b"\x5b"
codes["{PAUSE 0x0F}"] = codes["{PAUSE}"] + bytes([15])
codes["{PAUSE 15}"] = codes["{PAUSE 0x0F}"]
for index in range(4):
    codes["{DYNAMIC " + str(index) + "}"] = codes["{DYNAMIC}"] + bytes([index])
codes["{STRING 5}"] = codes["{KUN}"]
codes["{CLEAR 0x10}"] = codes["{CLEAR}"] + bytes([16])
codes["{CLEAR 0x05}"] = codes["{CLEAR}"] + bytes([5])
for control in ("CLEAR", "CLEAR_TO"):
    for n in range(256):
        codes["{" + control + " " + str(n) + "}"] = codes["{" + control + "}"] + bytes([n])
for control in ("COLOR", "SHADOW"):
    for shade in ("RED", "LIGHT_RED", "DARK_GRAY", "LIGHT_GRAY"):
        codes["{" + control + " " + shade + "}"] = (
            codes["{" + control + "}"] + codes["{" + shade + "}"]
        )
font = (
    (ROOT / "src/fonts.c")
    .read_text("utf8")
    .split("gFontSmallLatinGlyphWidths[] = {")[1]
    .split("}")[0]
)
widths = [int(x) for x in re.findall(r"\d+", font)]


def tokens(value):
    return re.findall(r"\{[^}]+\}|\\[nlp]|.", value)


def encode(value):
    return (
        b"".join(
            codes["{CLEAR_TO}"] + bytes([int(c[10:-1], 16)])
            if re.fullmatch(r"\{CLEAR_TO 0x[\da-fA-F]{2}\}", c)
            else codes[c]
            for c in tokens(value)
        )
        + b"\xff"
    )


def small(value):
    total = 0
    for c in tokens(value):
        raw = codes[c]
        if raw[0] == 0xF8:
            total += 24 if c == "{START_BUTTON}" else 8
        elif raw[0] == 0xF9:
            total += widths[256 + raw[1]]
        elif len(raw) == 1:
            total += widths[raw[0]]
        else:
            raise ValueError(c)
    return total


def layout():
    strings = (DEST / "src/strings.c").read_text("utf8")
    labels = dict(re.findall(r'const u8 gText_(\w+)\[\]\s*=\s*_\("([^"]*)"\)', strings))
    checks = []

    def check(value, limit):
        checks.append((small(value), limit, value))

    for k, v in labels.items():
        if k.startswith("Stats_Buttons"):
            check(v, 87)
        if k.startswith("EVO_Buttons"):
            check(v, 145)
        if k.startswith("Stats_CatchRate_") and not k.endswith("_Number"):
            check(v, 45)
        if k in ("Stats_HP", "Stats_Attack", "Stats_Defense"):
            check(v, 23)
        if k in ("Stats_Speed", "Stats_SpAttack", "Stats_SpDefense"):
            check(v, 27)
        if k in ("Stats_Move", "Stats_MoveEgg", "Stats_MoveLevel", "Stats_MoveTutor"):
            check(v, 26)
    for k, n in [
        ("CatchRate", 43),
        ("Friendship", 65),
        ("ExpYield", 70),
        ("EggCycles", 59),
        ("EggCycles_HatchSteps", 59),
    ]:
        check(labels["Stats_" + k], n)
    for k in ("MEDIUM_FAST", "ERRATIC", "FLUCTUATING", "MEDIUM_SLOW", "FAST", "SLOW"):
        check(labels["Stats_Growthrate"] + labels["Stats_" + k], 85)
    species = (DEST / "src/data/pokemon/species_info.h").read_text("utf8")
    pairs = set(re.findall(r"\.eggGroups\s*=\s*\{\s*EGG_GROUP_(\w+),\s*EGG_GROUP_(\w+)", species))
    if not pairs:
        raise ValueError("Missing egg groups")
    for pair in pairs:
        names = [
            labels["Stats_eggGroup_" + k.replace("NO_EGGS_DISCOVERED", "UNDISCOVERED")]
            for k in dict.fromkeys(pair)
        ]
        check("/".join(names), 88)
    for k in ("HP4", "Attack3", "Defense3", "Speed2", "SpAtk4", "SpDef4"):
        limit = 42 if k in ("HP4", "Attack3", "Defense3") else 36
        checks.append((measure(labels[k]), limit, labels[k]))
    items = dict(
        re.findall(
            r'\[(ITEM_\w+)\]\s*=\s*\{\s*\.name\s*=\s*_\("([^"]*)"\)',
            (DEST / "src/data/items.h").read_text("utf8"),
        )
    )
    data = (DEST / "src/data/pokemon/evolution.h").read_text("utf8")
    edges = re.findall(r"\{(EVO_\w+),\s*(\w+),\s*SPECIES_", data)
    if not edges:
        raise ValueError("Missing evolution data")
    for method, param in edges:
        value = items[param] if method == "EVO_ITEM" else param.zfill(2)
        check(labels[method].replace("{STR_VAR_2}", value), 141)
    check(
        labels["EVO_PreEvo"].replace("{STR_VAR_1}", "W" * 10).replace("{STR_VAR_2}", "W" * 10), 219
    )
    errors = [row for row in checks if row[0] > row[1]]
    if errors:
        raise ValueError(errors[:10])
    print(f"{len(checks)} width checks including {len(edges)} evolutions")


def verify_review(rom, symbols):
    data = json.loads((ROOT / "localization/review-de.json").read_text("utf8"))
    # Array strides and field offsets in the linked GBA structures.
    fields = {
        "gBerries.name": (28, 0, 7),
        "gDefaultContestWinners.monName": (32, 11, 11),
        "gDefaultContestWinners.trainerName": (32, 22, 8),
        "sParty_Craig.nickname": (44, 2, 11),
        "sParty_Weebra.nickname": (44, 2, 11),
    }
    constants = (ROOT / "include/constants/trainers.h").read_text("utf8")
    trades = (ROOT / "include/constants/trade.h").read_text("utf8")
    count = 0
    for file, items in data.items():
        for key, pairs in items.items():
            symbol = key.split(".")[0].split("[")[0]
            stride, start, limit = fields.get(key, (0, 0, None))
            if symbol == "sKeyboardChars":
                stride = 9
                start = 36 if key.endswith("UPPER]") else 0
            if symbol == "sIngameTrades":
                name = key.split("[")[1].split("]")[0]
                start = 60 * int(re.search(r"#define\s+" + name + r"\s+(\d+)", trades)[1])
                if key.endswith(".otName"):
                    start += 43
                limit = 11
            if symbol == "gTrainerClassNames":
                name = key.split("[")[1][:-1]
                start = 13 * int(re.search(r"#define\s+" + name + r"\s+(\w+)", constants)[1], 0)
                limit = 13
            for i, (_, text) in enumerate(pairs):
                raw = encode(text.removesuffix("$") if file.endswith((".inc", ".s")) else text)
                if symbol == "sKeyboardChars":
                    raw = raw[:-1]
                    if len(raw) != stride:
                        raise ValueError(text)
                offset = start + i * stride
                if (limit and len(raw) > limit) or not any(
                    base >= 0 and rom[base + offset : base + offset + len(raw)] == raw
                    for base in symbols.get(symbol, [])
                ):
                    raise ValueError((key, i, text))
                if not stride:
                    start += len(raw)
                count += 1
    assets = 0
    graphics = reference("ref-de") / "graphics-de"
    for folder in (
        "contest",
        "berry_blender",
        "pokeblock",
        "union_room_chat",
        "naming_screen",
        "easy_chat",
        "credits",
    ):
        for source in (graphics / folder).rglob("*"):
            if source.suffix not in (".png", ".bin"):
                continue
            local = DEST / "graphics" / source.relative_to(graphics)
            binary = local if local.suffix == ".bin" else local.with_suffix(".4bpp")
            if not (
                folder == "naming_screen"
                or local.name == "updown.png"
                or (folder == "contest" and local.suffix == ".bin")
            ):
                binary = Path(str(binary) + ".lz")
            if (
                local.read_bytes() != source.read_bytes()
                or not binary.stat().st_size
                or binary.read_bytes() not in rom
            ):
                raise ValueError(source)
            assets += 1
    if assets != 31:
        raise ValueError(assets)
    print(f"{count} reviewed entries and {assets} localized assets checked in ROM")


def verify_names(rom, symbols):
    # These four designated initializers follow numeric ID order in Legacy.
    tables = [
        ("species_names", "gSpeciesNames", 11, 415),
        ("move_names", "gMoveNames", 13, 355),
        ("abilities", "gAbilityNames", 13, 78),
        ("trainer_class_names", "gTrainerClassNames", 13, 69),
    ]
    for file, key, stride, count in tables:
        src = (
            (DEST / f"src/data/text/{file}.h").read_text("utf8").split(key + "[")[1].split("};")[0]
        )
        names = re.findall(r'\]\s*=\s*_\("([^"]*)"\)', src)
        if len(names) != count:
            raise ValueError((key, len(names)))
        for i, name in enumerate(names):
            pos = symbols[key][0] + i * stride
            if not rom[pos : pos + stride].startswith(encode(name)):
                raise ValueError((key, i, name))
    print(
        sum(t[3] for t in tables), "species, move, ability and trainer class names checked in ROM"
    )


def verify_calls(rom, symbols):
    file = pokenav_de.FILE
    entries = list(assembly(file, *language((DEST / file).read_text("utf8"), "ENGLISH")))
    if len(entries) != 317:
        raise ValueError(len(entries))
    widths = []
    for e in entries:
        raw = encode(e.text[:-1])
        if not any(i >= 0 and rom[i : i + len(raw)] == raw for i in symbols.get(e.key, [])):
            raise ValueError(e.key)
        for line in re.split(r"\\[nlp]", e.text[:-1]):
            width = measure(pokenav_de.expand(line))
            if width is None or width > pokenav_de.LIMIT:
                raise ValueError((e.key, line))
            widths.append(width)
    print(f"{len(entries)} calls checked in ROM, {len(widths)} lines, max {max(widths)} px")


def verify_graphics(rom, symbols):
    source = "\n".join(
        (DEST / "src" / f).read_text("utf8") for f in ("graphics.c", "pokedex_plus_hgss.c")
    )
    assets = re.findall(
        r'(\w+)\[\]\s*=\s*INCBIN_U(?:8|32)\("(graphics/(?:pokedex/hgss/\w+_de\.bin(?:\.lz)?|pokedex/area_unknown\.4bpp\.lz|types/move_types\.4bpp\.lz))"\)',
        source,
    )
    if len(assets) != 21:
        raise ValueError(assets)
    source += "\n".join(
        (DEST / "src" / f).read_text("utf8") for f in ("fonts.c", "data/graphics/berries.h")
    )
    extra = re.findall(
        r'(\w+)\[\]\s*=\s*INCBIN_U(?:8|16|32)\("(graphics/(?:fonts/\w+_de\.bin|summary_screen/tiles_de\.bin\.lz|(?:bag/(?:check_berry|berry_tag|hm)|battle_interface/healthbox_singles_player|interface/(?:menu_info|mon_markings_menu|status_icons)|party_menu/bg|pokemon_storage/menu|shop/money)\.(?:4bpp|bin)(?:\.lz)?))"\)',
        source,
    )
    if len(extra) != 17:
        raise ValueError(extra)
    blocks = {symbol: (DEST / file).read_bytes() for symbol, file in assets + extra}
    nav = pokenav_de.assets(reference("ref-de") / "graphics-de")
    source += "\n".join(f.read_text("utf8") for f in (DEST / "src").glob("pokenav*.c"))
    for key, path in re.findall(
        r'(\w+)\[\]\s*=\s*INCBIN_U(?:8|16|32)\("(graphics/pokenav/[^"]+)"\)', source
    ):
        if (
            path[9:].removesuffix(".lz").replace(".4bpp", ".png") in nav
            or key == "gPokenavOptions_Gfx"
        ):
            blocks[key] = (DEST / path).read_bytes()
    if len(blocks) != len(assets) + len(extra) + 22:
        raise ValueError("Check PokéNav graphics")
    table = source.split("gHealthboxElementsGfxTable[] = INCBIN_U8(")[1].split(");")[0]
    files = re.findall(r'"(graphics/battle_interface/[^"]+\.4bpp)"', table)
    if len(files) != 13:
        raise ValueError(files)
    blocks["gHealthboxElementsGfxTable"] = b"".join((DEST / file).read_bytes() for file in files)
    blocks.update(layout_de.verify_assets())
    for symbol, data in blocks.items():
        if not any(i >= 0 and rom[i : i + len(data)] == data for i in symbols.get(symbol, [])):
            raise ValueError("Missing UI asset " + symbol)
    print(f"{len(blocks)} graphics and font blocks checked in ROM")


def combat_width(file, key, text):
    if file != "src/battle_message.c":
        rows, limit = {
            "move_descriptions.h": (2, 150),
            "item_descriptions.h": (3, 108),
            "abilities.h": (1, 140),
            "items.h": (1, 84),
        }[Path(file).name]
        lines = text.split(r"\n")
        if len(lines) > rows or any(measure(line) > limit for line in lines):
            raise ValueError((key, text))
        return

    # Exercise long names, including the German suffix for enemy Pokémon.
    def sample(match):
        token = match[0]
        if token.startswith(("{PLAY_SE", "{PALETTE", "{COLOR_HIGHLIGHT_SHADOW")):
            return ""
        if "_WITH_PREFIX" in token:
            return "W" * 10 + " (Gegner)"
        if "PREFIX" in token:
            return "Anwender"
        if "CLASS" in token or "ABILITY" in token or "MOVE" in token:
            return "W" * 12
        if "BUFF2" in token and "Stat" in key:
            return "steigt stark!"
        if "BUFF1" in token and ("Traced" in key or "Switching" in key):
            return "W" * 10 + " (Gegner)"
        if "ITEM" in token:
            return "W" * 14
        if "BUFF" in token:
            return "W" * 12
        if "POKEBLOCK" in token:
            return "W" * 5
        if "PARTNER" in token or "TRAINER" in token or "MON" in token:
            return "W" * 10
        return "W" * 7

    value = re.sub(r"\{[^}]+\}", sample, text)
    if any(measure(line) > 216 for line in re.split(r"\\[nlp]", value)):
        raise ValueError((key, text))


def verify_combat(rom, symbols):
    data = json.loads((ROOT / "localization/combat-de.json").read_text("utf8"))
    codes["{PALETTE 5}"] = bytes.fromhex("FC 05 05")
    codes["{COLOR_HIGHLIGHT_SHADOW DYNAMIC_COLOR4 DYNAMIC_COLOR5 DYNAMIC_COLOR6}"] = bytes.fromhex(
        "FC 04 0D 0E 0F"
    )
    songs = (ROOT / "include/constants/songs.h").read_text("utf8")
    flee = int(re.search(r"#define SE_FLEE\s+(\d+)", songs)[1])
    codes["{PLAY_SE SE_FLEE}"] = bytes.fromhex("FC 10") + flee.to_bytes(2, "little")
    errors = []
    for file, entries in data.items():
        for key, record in entries.items():
            raw = encode(record["de"])
            combat_width(file, key, record["de"])
            where = symbols.get(key, [])
            if key == "gItems[ITEM_BRICK_PIECE].name":
                # The name is the first field of the 44-byte GBA Item.
                items = (ROOT / "include/constants/items.h").read_text("utf8")
                item = int(re.search(r"#define ITEM_BRICK_PIECE\s+(\d+)", items)[1])
                where = [symbols["gItems"][0] + 44 * item]
                raw = raw.ljust(14, b"\x00") + item.to_bytes(2, "little")
            if not any(i >= 0 and rom[i : i + len(raw)] == raw for i in where):
                errors.append(key)
    if errors:
        raise ValueError(errors)
    print(f"{sum(map(len, data.values()))} combat and description strings checked in ROM")


def run():
    data = json.loads((ROOT / "localization/ui-de.json").read_text("utf8"))
    rom = (DEST / "pokeemerald.gba").read_bytes()
    output = subprocess.check_output([NM, "pokeemerald.elf"], cwd=DEST, encoding="utf8")
    symbols = {}
    for address, key in re.findall(r"^([0-9a-fA-F]{8})\s+\w\s+(\w+)(?:\.\d+)?$", output, re.M):
        symbols.setdefault(key, []).append(int(address, 16) - 0x08000000)
    errors = []
    for entries in data.values():
        for key, record in entries.items():
            raw = encode(record["de"])
            if key in ("pwr_desc", "acc_desc"):
                # Automatic arrays in the battle controller have no ELF label.
                if len(raw) > 7 or raw not in rom:
                    errors.append(key)
                continue
            hits = [i for i in symbols.get(key, []) if i >= 0 and rom[i : i + len(raw)] == raw]
            if len(hits) != record.get("count", 1):
                errors.append((key, hits, symbols.get(key)))
    if errors:
        raise ValueError(errors)
    print(f"{sum(map(len, data.values()))} UI strings checked in ROM")
    layout()
    verify_graphics(rom, symbols)
    verify_calls(rom, symbols)
    verify_review(rom, symbols)
    verify_names(rom, symbols)
    layout_de.verify(rom, symbols, encode, small)
    verify_combat(rom, symbols)


if __name__ == "__main__":
    run()
