"""Estimate plain dialog line widths with Legacy's normal Latin glyphs."""

from compare import OUT, ROOT, assembly, language

DEST = ROOT / "build/de"
import csv
import re

font = (
    (ROOT / "src/fonts.c")
    .read_text("utf8")
    .split("gFontNormalLatinGlyphWidths[] = {")[1]
    .split("}")[0]
)
widths = [int(x) for x in re.findall(r"\d+", font)]
glyphs = {
    c: widths[int(n, 16)]
    for c, n in re.findall(
        r"^'(.)'\s*=\s*([0-9A-F]{2})", (ROOT / "charmap.txt").read_text("utf8"), re.M
    )
}


def measure(text):
    text = text.replace("{PLAYER}", "W" * 7).replace("{KUN}", "").replace("{RIVAL}", "W" * 7)
    if "{" in text or any(c not in glyphs for c in text):
        return None
    return sum(glyphs[c] for c in text)


def expanded_dialogue(text):
    # Apprentices may ask about moves in the second and third slots.
    for token, size in [
        ("PLAYER", 7),
        ("KUN", 0),
        ("RIVAL", 5),
        ("STR_VAR_1", 12),
        ("STR_VAR_2", 12),
        ("STR_VAR_3", 12),
    ]:
        text = text.replace("{" + token + "}", "W" * size)
    return text


def wrap_page(page, limit=200, expand=expanded_dialogue):
    words = page.split()
    if not words or any(c in page for c in ("$", chr(92), '"')):
        raise ValueError(page)
    # First minimize line count, then avoid very short final lines.
    best = {len(words): (0, 0, [])}
    for start in range(len(words) - 1, -1, -1):
        choices = []
        for stop in range(start + 1, len(words) + 1):
            line = " ".join(words[start:stop])
            width = measure(expand(line))
            if width is None:
                raise ValueError("Missing glyph or placeholder: " + line)
            if width > limit:
                break
            count, score, rest = best[stop]
            choices.append((count + 1, score + (limit - width) ** 2, [line] + rest))
        if not choices:
            raise ValueError("Too wide: " + words[start])
        best[start] = min(choices)
    lines = best[0][2]
    return lines[0] + (r"\n" + r"\l".join(lines[1:]) if len(lines) > 1 else "")


def format_dialogue(pages):
    value = r"\p".join(wrap_page(page) for page in pages) + "$"
    if not pages or len(expanded_dialogue(value)) > 1000:
        raise ValueError("Empty dialogue or gStringVar4 overflow")
    return value


def run():
    rows = []
    for file in sorted((DEST / "data").rglob("*.inc")):
        src = file.read_text("utf8")
        if ".string" not in src:
            continue
        for e in assembly(file.relative_to(DEST).as_posix(), *language(src, "ENGLISH")):
            if e.kind != "string":
                continue
            for line in re.split(r"\\[nlp]", e.text.rstrip("$")):
                width = measure(line)
                if width is None or width > 208:
                    rows.append((e.file, e.key, width if width is not None else "variabel", line))
                if "birch_speech" in e.file and (width is None or width > 204):
                    print(e.key, width, line)
    with (OUT / "zeilenbreiten.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["Datei", "ID", "Pixel", "Zeile"])
        writer.writerows(rows)
    print(
        ">208 px:",
        sum(isinstance(row[2], int) for row in rows),
        "dynamic:",
        sum(row[2] == "variabel" for row in rows),
    )


if __name__ == "__main__":
    run()
