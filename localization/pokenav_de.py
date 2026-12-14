"""German Match Call messages and original PokéNav graphics."""

import re

from widths import measure, wrap_page

FILE = "data/text/match_call.inc"
LIMIT = 188  # 28 tiles minus the phone icon and a 4 px margin


def assets(graphics):
    files = {
        p.relative_to(graphics).as_posix() for p in (graphics / "pokenav").rglob("*") if p.is_file()
    }
    if len(files) != 34:
        raise ValueError("Check German PokéNav assets")
    return files


def expand(text):
    for token, size in [("STR_VAR_1", 10), ("STR_VAR_2", 18), ("STR_VAR_3", 5), ("POKEBLOCK", 10)]:
        text = text.replace("{" + token + "}", "W" * size)
    return text


def format_call(value):
    if not value.endswith("$"):
        raise ValueError(value)
    value = value.replace("Beep!", "Piep!").replace("Hiya ", "Hallo ")
    value = (
        value.replace("Bye bye!", "Tschüss!")
        .replace("Bye.", "Bis bald.")
        .replace("Bye!", "Tschüss!")
    )
    pages = []
    for page in value[:-1].replace("'", "’").split(r"\p"):
        if not all(
            (measure(expand(line)) or LIMIT + 1) <= LIMIT for line in re.split(r"\\[nl]", page)
        ):
            page = re.sub(r"-\\[ln](?=[a-zäöü])", "", page)
            page = wrap_page(re.sub(r"\\[nl]", " ", page), LIMIT, expand)
        pages.append(page)
    return r"\p".join(pages) + "$"
