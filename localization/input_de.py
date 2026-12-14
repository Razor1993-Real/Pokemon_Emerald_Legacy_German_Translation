"""Use the pinned German input layout while retaining Legacy's word IDs."""

import re

from compare import language


def compact(text):
    return re.sub(r"\s+", "", text)


def adapt(file, source, ref):
    en = language(ref, "ENGLISH")[0]
    de = language(ref, "GERMAN")[0]
    if file.startswith("src/data/easy_chat/"):
        if "alphabeticalOrder" in source:
            order = r"\.alphabeticalOrder\s*=\s*(\d+)"
            ids = r"EC_INDEX\((\w+)\)"
            if re.findall(ids, source) != re.findall(ids, de) or re.findall(
                order, source
            ) != re.findall(order, en):
                raise ValueError(file)
            numbers = re.findall(order, de)
            if sorted(map(int, numbers)) != list(range(len(numbers))) or len(numbers) != len(
                re.findall(order, source)
            ):
                raise ValueError(file)
            it = iter(numbers)
            return re.sub(order, lambda m: ".alphabeticalOrder = " + next(it), source)
        # These tables are lists of IDs, not the definitions of those IDs.
        if file.endswith("words_by_letter.h"):
            extra = "".join(
                "    EC_POKEMON(DEOXYS_" + form + "),\n" for form in ("SPEED", "ATTACK", "DEFENSE")
            )
            for_old = "    EC_POKEMON(DEOXYS),\n"
            en = en.replace(for_old, for_old + extra)
            de = de.replace(for_old, for_old + extra)
        if compact(source) != compact(en):
            raise ValueError(file)
        return "\n".join(line for line in de.splitlines() if line.strip()) + "\n"
    if file == "src/naming_screen.c":
        source = source.replace("#define KBCOL_COUNT 8", "#define KBCOL_COUNT 9")
        start = source.index(
            "    u8 buffer[32];", source.index("static void DrawMonTextEntryBox(void)\n{")
        )
        end = source.index("    FillWindowPixelBuffer", start)
        source = (
            source[:start]
            + """    u8 buffer[48];
    StringCopy(gStringVar1, gSpeciesNames[sNamingScreen->monSpecies]);
    StringExpandPlaceholders(buffer, sNamingScreen->template->title);
"""
            + source[end:]
        )
        names = ["sPageColumnXPos"]
    else:
        names = [
            "sMysteryGiftPhrase",
            "sBerryMasterWifePhrases",
            "sDefaultProfileWords",
            "sDefaultBattleStartWords",
            "sDefaultBattleWonWords",
            "sDefaultBattleLostWords",
        ]
    for name in names:
        pat = r"static const u\d+ " + name + r"\[.*?\n};"
        old, expected, new = [re.search(pat, s, re.S)[0] for s in (source, en, de)]
        if compact(old) != compact(expected):
            raise ValueError(name)
        source = source.replace(old, "\n".join(l for l in new.splitlines() if l.strip()))
    return source
