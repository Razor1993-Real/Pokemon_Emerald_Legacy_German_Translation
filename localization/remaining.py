"""Account for each source occurrence, including repeated keys on one line."""

import csv
import json
from collections import Counter

import facilities
from compare import OUT, ROOT, classify

WINGULL = (
    "data/maps/MossdeepCity_House2/scripts.inc",
    "MossdeepCity_House2_Text_Wingull",
    "WINGULL: Pihyoh!$",
)
UNCHANGED = json.loads((ROOT / "localization/unchanged-de.json").read_text("utf8"))


def inventory(tables, edits, orb_label):
    # The import plan retains the actual source objects, so equal rows stay distinct.
    applied = Counter(id(e) for group in edits.values() for e, _, _ in group)
    rows = []
    accepted = []
    total = 0
    for key, entries in tables[0].items():
        groups = [table.get(key, []) for table in tables]
        for e in entries:
            total += 1
            if applied[id(e)]:
                applied[id(e)] -= 1
                continue
            status = classify(e, groups)
            row = (e.file, e.line, e.key, status, e.text)
            decision = UNCHANGED.get(e.file, {}).get(e.key)
            if e.key in facilities.NAMES.get(e.file, {}):
                # The full ordered group has already been validated during import.
                reason = (
                    "Sprachvariante"
                    if e.file == facilities.PUPILS
                    else "Trainerberg: Eigenname oder Reservetabelle"
                )
                accepted.append((*row, reason))
            elif decision and (
                decision[0] == (e.text if len(entries) == 1 else [item.text for item in entries])
            ):
                accepted.append((*row, decision[1]))
            elif (e.file, e.key, e.text) == WINGULL and status == "DE und EN identisch":
                accepted.append((*row, "Originalruf beibehalten"))
            elif (
                e.key == orb_label
                and len(entries) == 2
                and e is entries[1]
                and e.text == "by itself!$"
                and any(x is entries[0] for x, _, _ in edits.get(e.file, []))
            ):
                accepted.append((*row, "Im vorherigen Dialog enthalten"))
            else:
                rows.append(row)
    if applied.total():
        raise ValueError("Import außerhalb des Textbestands")
    return total, sorted(rows), sorted(accepted)


def report(tables, edits, orb_label):
    total, rows, accepted = inventory(tables, edits, orb_label)
    header = ["Datei", "Zeile EN", "Schlüssel", "Status", "Original"]
    for name, columns, data in [
        ("resttexte", header, rows),
        ("geprueft", header + ["Grund"], accepted),
    ]:
        with (OUT / (name + ".csv")).open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(columns)
            writer.writerows(data)
    files = Counter(row[0] for row in rows)
    status = Counter(row[3] for row in rows)
    imported = total - len(rows) - len(accepted)
    lines = [
        "# Resttexte der deutschen Arbeitskopie",
        "",
        f"Von {total} Fundstellen wurden {imported} importiert und {len(accepted)} gesondert geprüft.",
        f"**{len(rows)} offene Fundstellen in {len(files)} Dateien.**",
        "",
        "Die Liste enthält auch Eigennamen und ungenutzte Einträge. Grafiktexte und Spieltests werden separat geprüft.",
        "Der Stand bezieht sich auf den letzten Textimport vor dem Kompilieren.",
        "",
        "[Offene Texte](resttexte.csv) · [Einzelfallentscheidungen](geprueft.csv) · [Import](uebernahme.csv)",
        "",
        "| Grund | Offen |",
        "|---|---:|",
        *[f"| {key} | {n} |" for key, n in status.most_common()],
        "",
        "| Datei | Offen |",
        "|---|---:|",
        *[f"| `{path}` | {n} |" for path, n in files.most_common()],
    ]
    (OUT / "Resttexte.md").write_text("\n".join(lines) + "\n", encoding="utf8")
    print(lines[3])
