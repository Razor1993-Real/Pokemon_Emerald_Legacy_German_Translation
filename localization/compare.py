"""Inventory of Legacy strings and conservative EN/DE comparison. Python 3.10+."""

import csv
import json
import re
import subprocess
from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "localization" / "reports"
REFS = {
    "ref-en": ("pret/pokeemerald", "6794a61d4d2d1efdc5a8002bd0fd05ac2a06f516"),
    "ref-de": ("WalterWoshid/pokeemerald-german", "3fec19f6fea2610245e1c9157b3fb0119de1f4d7"),
}
REGION = "src/data/region_map/region_map_sections.json"


def git(path, *args):
    return subprocess.check_output(["git", "-C", path, *args], encoding="utf8").strip()


def reference(name):
    repo, commit = REFS[name]
    folder = Path(git(ROOT, "rev-parse", "--absolute-git-dir")) / name
    if not folder.exists():
        folder.mkdir()
        git(folder, "init", "-q")
        git(folder, "fetch", "-q", "--depth=1", f"https://github.com/{repo}.git", commit)
        git(folder, "checkout", "-q", "--detach", "FETCH_HEAD")
    if git(folder, "rev-parse", "HEAD") != commit or git(folder, "status", "--porcelain", "-uno"):
        raise RuntimeError(f"Referenz geändert: {folder}")
    return folder


@dataclass(frozen=True)
class Entry:
    file: str
    line: int
    kind: str
    key: str
    text: str
    explicit: bool

    @property
    def identity(self):
        return self.file, self.kind, self.key


def language(source, lang):
    """Select language branches without shifting original line numbers."""
    stack, enabled, marked = [], True, False
    lines, flags = [], set()
    for n, line in enumerate(source.splitlines(), 1):
        m = re.match(r"^\s*[.#]\s*(ifn?def|if|elif|else|endif)\b\s*(\w*)", line)
        if m:
            op, symbol = m.groups()
            known = symbol in ("ENGLISH", "GERMAN")
            if op.startswith("if"):
                stack.append((enabled, marked, known))
                if known:
                    enabled &= (symbol == lang) != (op == "ifndef")
                    marked = True
            elif stack:
                parent, old, recognized = stack[-1]
                if op == "endif":
                    enabled, marked, _ = stack.pop()
                elif recognized:
                    enabled = parent and (symbol == lang if op == "elif" else not enabled)
            line = ""
        if enabled and marked:
            flags.add(n)
        lines.append(line if enabled else "")
    return "\n".join(lines), flags


def assembly(file, source, flags):
    key, group = "", []
    for n, line in enumerate(source.split("\n") + ["END:"], 1):
        label = re.match(r"^\s*([.\w]+)::?", line)
        match = re.match(r'^\s*\.(string|braille)\s+"(.*)"', line)
        if group and (
            group[-1][2].endswith("$")
            or label
            or (not match and line.strip() and not line.lstrip().startswith("@"))
            or (match and match[1] != group[0][1])
        ):
            yield Entry(
                file,
                group[0][0],
                group[0][1],
                key,
                "".join(x[2] for x in group),
                all(x[0] in flags for x in group),
            )
            group = []
        if label:
            key = label[1]
        if match:
            group.append((n, match[1], match[2]))


STRING = r'"(?:[^"\\]|\\.)*"'
COMMENTS = re.compile(STRING + r"|'(?:[^'\\]|\\.)*'|//[^\n]*|/\*[\s\S]*?\*/")
CALL = re.compile(r"\b(_{1,2})\s*\(\s*((?:" + STRING + r"\s*)+)\)")
TOKEN = re.compile(r"\b_{1,2}\s*\(")
DECL = re.compile(
    r"(?m)^[ \t]*(?:(?:ALIGNED\(\d+\)|static|const|extern)\s+)*(?:struct\s+\w+|\w+)\s+\**(\w+)\s*(?:\[[^\]\n]*\]\s*)*="
)
DESIGNATOR = re.compile(r"\[([A-Z][A-Z_0-9]*)\]\s*=")


def c_entries(file, source, flags, issues):
    src = COMMENTS.sub(lambda m: "\n" * m[0].count("\n") if m[0].startswith("/") else m[0], source)
    starts = [m.start() for m in re.finditer("\n", src)]
    decls = [(m.start(), m[1]) for m in DECL.finditer(src)]
    dimensions = [m.span() for m in DECL.finditer(src)]
    indices = [(m.start(), m[1]) for m in DESIGNATOR.finditer(src)]
    seen = set()
    for m in CALL.finditer(src):
        pos = m.start()
        seen.add(pos)
        n = bisect_right(starts, pos) + 1
        i = bisect_right(decls, (pos, "\uffff"))
        j = bisect_right(indices, (pos, "\uffff"))
        start, key = decls[i - 1] if i else (-1, "")
        if (
            j
            and indices[j - 1][0] > start
            and not any(a <= indices[j - 1][0] < b for a, b in dimensions)
        ):
            key += "[" + indices[j - 1][1] + "]"
        field = re.search(r"\.(\w+)\s*=\s*$", src[max(0, pos - 100) : pos])
        if field:
            key += "." + field[1]
        value = "".join(s[1:-1] for s in re.findall(STRING, m[2]))
        yield Entry(file, n, m[1], key, value, n in flags)
    for m in TOKEN.finditer(src):
        if m.start() not in seen and not src[max(0, m.start() - 8) : m.start()].endswith(
            "#define "
        ):
            issues.append(
                (
                    file,
                    bisect_right(starts, m.start()) + 1,
                    src[m.start() : m.start() + 70].split("\n")[0],
                )
            )


def extract(folder, lang, issues):
    files = git(
        folder,
        "grep",
        "-IlE",
        r'\.(string|braille)[[:space:]]+"|_[(]|_[[:space:]]+[(]',
        "--",
        "src",
        "data",
        "asm",
        "include",
        "gflib",
    ).splitlines()
    for file in sorted(set(files) | {REGION}):
        p = folder / file
        if file == REGION:
            de = lang == "GERMAN"
            if de:
                p = p.with_name("region_map_sections_de.json")
            src = p.read_text("utf8")
            for item in json.loads(src)["map_sections"]:
                k = item.get("map_section") or item["id"]
                yield Entry(
                    file,
                    src.count("\n", 0, src.index('"' + k + '"')) + 1,
                    "map",
                    k,
                    item["name"],
                    de,
                )
            continue
        if p.suffix not in (".inc", ".s", ".c", ".h"):
            continue
        src = p.read_text("utf-8-sig")
        asm = p.suffix in (".inc", ".s")
        if not (re.search(r'\.(string|braille)\s+"', src) if asm else TOKEN.search(src)):
            continue
        src, flags = language(src, lang)
        if asm:
            yield from assembly(file, src, flags)
        else:
            yield from c_entries(file, src, flags, issues)


def index(entries):
    groups = defaultdict(list)
    for e in entries:
        groups[e.identity].append(e)
    return groups


def controls(text):
    return re.findall(r"\{[^}]+\}|\\[^nlp]|\$", text)


def classify(entry, groups):
    if entry.kind == "braille":
        return "Braille"
    if not entry.key or any(len(g) > 1 for g in groups):
        return "Mehrdeutig"
    _, original, english, german = groups
    if not english and not original:
        return "Ohne Referenz"
    if not english or not original or original[0].text != english[0].text:
        return "Referenzkonflikt"
    if entry.text != english[0].text:
        return "Legacy geändert"
    if not german or not german[0].explicit:
        return "Kein eigener DE-Zweig"
    de = german[0].text
    if de == entry.text:
        return "DE und EN identisch"
    if (
        not de
        or controls(de) != controls(entry.text)
        or (entry.kind == "string" and not de.endswith("$"))
    ):
        return "Steuerzeichen prüfen"
    return "DE-Kandidat"


def run():
    OUT.mkdir(exist_ok=True)
    de = reference("ref-de")
    inputs = [(ROOT, "ENGLISH"), (reference("ref-en"), "ENGLISH"), (de, "ENGLISH"), (de, "GERMAN")]
    tables = []
    for path, lang in inputs:
        issues = []
        tables.append(index(extract(path, lang, issues)))
        if issues:
            raise ValueError((path, lang, issues[:10]))
    # A renamed label can have the same text. These hints never promote a row.
    hints = defaultdict(set)
    for k, english in tables[2].items():
        german = tables[3].get(k, [])
        if (
            len(english) == len(german) == 1
            and german[0].explicit
            and german[0].text != english[0].text
        ):
            hints[english[0].text].add(german[0].text)
    review = []
    counts = Counter()
    by_file = defaultdict(Counter)
    with (OUT / "vergleich.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(
            ["Datei", "Zeile", "Typ", "Schlüssel", "Status", "pret EN", "Walter EN", "Walter DE"]
        )
        for key, entries in tables[0].items():
            groups = [table.get(key, []) for table in tables]
            for entry in entries:
                status = classify(entry, groups)
                if status != "DE-Kandidat":
                    suggestion = (
                        hints[entry.text]
                        if status in ("Ohne Referenz", "Referenzkonflikt")
                        else set()
                    )
                    review.append(
                        dict(
                            datei=entry.file,
                            zeile=entry.line,
                            id=entry.key,
                            status=status,
                            legacy=entry.text,
                            pret=[x.text for x in groups[1]],
                            referenz_en=[x.text for x in groups[2]],
                            referenz_de=[x.text for x in groups[3] if x.explicit],
                            texthinweis=next(iter(suggestion)) if len(suggestion) == 1 else None,
                        )
                    )
                counts[status] += 1
                by_file[entry.file][status] += 1
                writer.writerow(
                    [
                        entry.file,
                        entry.line,
                        entry.kind,
                        entry.key,
                        status,
                        *[",".join(str(e.line) for e in group) for group in groups[1:]],
                    ]
                )
    with (OUT / "dateien.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["Datei", "Gesamt", *sorted(counts)])
        for file, totals in sorted(by_file.items()):
            writer.writerow([file, totals.total(), *[totals[k] for k in sorted(counts)]])
    with (OUT / "pruefliste.jsonl").open("w", encoding="utf8") as f:
        for record in review:
            print(json.dumps(record, ensure_ascii=False), file=f)
    summary = [
        "# Textvergleich für Emerald Legacy",
        "",
        f"Legacy {git(ROOT, 'rev-parse', 'HEAD')} mit dem aktuellen Inhalt der versionierten Dateien.",
        *[
            f"- [{repo}](https://github.com/{repo}/tree/{sha}) bei {sha}"
            for repo, sha in REFS.values()
        ],
        "",
        f"**{counts.total():,} Textblöcke in {len(by_file)} Dateien**".replace(",", "."),
        "",
        "| Zuordnung | Blöcke | Anteil |",
        "|---|---:|---:|",
        *[
            f"| {key} | {n} | {100 * n / counts.total():.2f} % |".replace(".", ",")
            for key, n in counts.most_common()
        ],
        "",
        f"Die [Prüfliste](pruefliste.jsonl) umfasst {len(review)} Fälle. "
        f"Für {sum(bool(r['texthinweis']) for r in review)} gibt es einen eindeutigen deutschen Textvorschlag aus einem anderen Kontext. "
        "Diese Hinweise zählen nicht als bestätigte Treffer.",
        "",
        "Die Kandidatenquote misst die Übereinstimmung der Quellen. Sichtbarkeit, fachliche Richtigkeit und Platz im Textfenster sind noch offen.",
        "",
        "[Einzelvergleich](vergleich.csv) · [Auswertung je Datei](dateien.csv) · [Methodik](../README.md)",
    ]
    (OUT / "Ergebnis.md").write_text("\n".join(summary) + "\n", encoding="utf8")
    print(counts, counts.total(), len(by_file))
    for file in [
        "data/text/birch_speech.inc",
        "src/data/text/species_names.h",
        "src/data/text/move_names.h",
        "src/data/items.h",
        "src/data/trainers.h",
        REGION,
        "src/strings.c",
    ]:
        print(file, by_file[file])


if __name__ == "__main__":
    run()
