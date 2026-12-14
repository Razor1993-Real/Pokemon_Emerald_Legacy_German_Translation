# Pokémon Smaragd Legacy

Die deutsche Fassung wird beim Build aus den englischen Legacy-Quellen, deutschen Referenzdaten und den Anpassungen in diesem Verzeichnis erzeugt. Die Änderungen betreffen unter anderem Dialoge, Trainer, Menüs, Kampfmeldungen, Pokédex, Titelbild und Abspann.

## Unter Windows bauen

Benötigt werden Git, PowerShell 7, Python ab 3.10, Node.js ab 18 und die [Build-Werkzeuge des Projekts](../INSTALL.md). Unter MSYS2 werden UCRT64, GNU Make, GCC und G++, libpng, pkgconf und ARM-Binutils benötigt. Installiere den Game-Boy-Advance-Compiler [pret/agbcc](https://github.com/pret/agbcc) wie in der Projektanleitung beschrieben in diesem Klon. Danach muss `tools/agbcc/lib/libc.a` vorhanden sein.

Die folgenden Befehle gelten für einen Git-Klon im Projektverzeichnis. Beim ersten Lauf lädt Git die unten genannten Referenzen. Ein ZIP-Download enthält die benötigten Git-Metadaten nicht.

```powershell
# An den Installationsort anpassen, falls MSYS2 hier installiert ist
$env:EMERALD_MSYS2 = 'C:\msys64'
.\Build-Deutsch.ps1 -Jobs 8
```

Ohne die Umgebungsvariable verwenden die Skripte `%LOCALAPPDATA%\EmeraldLegacyBuild\msys64`. Die Ausgabe liegt als `Emerald-Legacy-DE-Preview.gba` im Projektordner. Der englische Build ist über `Build-Lokal.ps1` erreichbar. Der deutsche Build ersetzt nur die deutsche Vorschau. Spielstände werden beim Build nicht geändert.

## Übersetzung bearbeiten

- [compare.py](compare.py) vergleicht die englischen Texte mit den Referenzen. [apply_de.py](apply_de.py) wendet die geprüften Zuordnungen in `build/de` an. Änderungen an dieser generierten Kopie werden beim nächsten Build überschrieben.
- Die Dateien `*-de.json` enthalten die Legacy-Anpassungen. [dialogue-de.json](dialogue-de.json) enthält Dialoge, [combat-de.json](combat-de.json) Kampfinhalte und [ui-de.json](ui-de.json) Menütexte. [unchanged-de.json](unchanged-de.json) dokumentiert bewusst beibehaltene Einträge.
- [title.cjs](title.cjs) liest den nativen Schriftzug aus [title-de.tiles](title-de.tiles). [dex.cjs](dex.cjs) verarbeitet die Pokédex-Grafiken.
- [Legenden-DE.md](Legenden-DE.md) dokumentiert besondere Begegnungen und enthält Spoiler. [Entwicklung-DE.md](../docs/Entwicklung-DE.md) beschreibt den Aufbau des englischen Ausgangsprojekts.

## Prüfung

```powershell
python -B -X utf8 localization/compare.py
python -B -X utf8 -m unittest discover -s localization
```

Der deutsche Build prüft zusätzlich Skriptanweisungen, kodierte Texte, Grafikblöcke, Namen und Textbreiten anhand der erzeugten ROM und ihrer ELF-Symbole. Lokale Berichte liegen unter `localization/reports`. Die Breitenprüfung verwendet Testwerte für dynamische Texte.

Für die optionalen Emulatortests werden Pillow und ein passender mGBA-Libretro-Kern unter `%LOCALAPPDATA%\EmeraldLegacyBuild\mgba_libretro.dll` benötigt. Die Tests legen eigene Spielstände und Bilder in `build/qa8` an.

```powershell
Set-Location build/de
foreach ($mode in 'start','story','team','recovery','journey','battles') {
    python -B -X utf8 ../../localization/playtest_de.py $mode
    if ($LASTEXITCODE) { throw "Fehler in $mode" }
}
```

[journey_de.txt](journey_de.txt) enthält die Eingaben bis zum Pokédex. Die weiterführenden Tests verwenden gezielte Kartensprünge und erhöhte Kampfwerte. In [playtest_cases.json](playtest_cases.json) trennt ein senkrechter Strich die Argumente. Für die Liga laufen die Fälle `front-badges`, `front-badges:league` und `postgame` in dieser Reihenfolge. Der Modus für den zweiten Fall lautet ebenfalls `front-badges`. Adressen und Zwischenstände sind versionsabhängig.

Die Fälle `front-link1` und `front-link2` erzeugen separate Spielstände. Die Eingaben `trade` und `versus` sind für den optionalen Testtreiber [link_test.c](link_test.c) mit zwei lokalen mGBA-Kernen vorgesehen. Getestet wurde mGBA 0.10.5 mit emuliertem Linkkabel. Ein vollständiger Durchlauf ohne Hilfen sowie Funk und Originalhardware stehen aus.

## Quellen

- [Emerald Legacy von cRz-Shadows und dem Legacy-Team](https://github.com/cRz-Shadows/Pokemon_Emerald_Legacy/tree/6465639719084852f9bf6eb5b774bbcf8bd2b955)
- [Englische Referenz von pret](https://github.com/pret/pokeemerald/tree/6794a61d4d2d1efdc5a8002bd0fd05ac2a06f516)
- [Deutsche Referenz von WalterWoshid](https://github.com/WalterWoshid/pokeemerald-german/tree/3fec19f6fea2610245e1c9157b3fb0119de1f4d7)

Die Referenzen werden unter `.git/ref-en` und `.git/ref-de` zwischengespeichert und vor der Verwendung geprüft.
