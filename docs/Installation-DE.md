# Pokémon Smaragd Legacy – Deutsche Übersetzung

## Installation der Version 1.0.0

Du brauchst eine eigene, unveränderte Kopie von **Pokémon Smaragd-Edition (Deutschland)** als GBA-Datei. Der BPS-Patch enthält bereits die Legacy-Änderungen und die deutsche Übersetzung. Die englische Emerald-ROM und bereits gepatchte Versionen sind als Grundlage ungeeignet.

1. Lade das [deutsche Release-Paket](https://github.com/Razor1993-Real/Pokemon_Emerald_Legacy_German_Translation/releases/download/v1.0.0/Pokemon-Smaragd-Legacy-DE-v1.0.0.zip) herunter und entpacke es. Die ROM selbst ist nicht enthalten.
2. Öffne [ROM Patcher JS](https://www.marcrobledo.com/RomPatcher.js/) im Browser.
3. Wähle als ROM-Datei deine unveränderte deutsche Smaragd-Datei. Die angezeigte CRC32-Prüfsumme muss `34C9DF89` sein. Bei einer Abweichung prüfe Sprache und Dateiversion, bevor du fortfährst.
4. Wähle als Patch-Datei `Pokemon-Smaragd-Legacy-DE-v1.0.0.bps` und klicke auf „Apply patch“ beziehungsweise „Patch anwenden“.
5. Speichere das Ergebnis als `Pokemon-Smaragd-Legacy-DE.gba` in einem eigenen Ordner. Öffne diese Datei in einem GBA-Emulator wie [mGBA](https://mgba.io/). Bewahre die Originaldatei separat auf.

## Spielstände

Für einen Neustart genügt ein leerer Spielordner. Wenn du bereits einen Spielstand hast, sichere die ursprüngliche `.sav`-Datei vorab. Für die Übernahme eines passenden Legacy-Spielstands kannst du eine Kopie als `Pokemon-Smaragd-Legacy-DE.sav` im Speicherordner des Emulators ablegen. Lade den Spielstand über „Weiter“. Die Kompatibilität mit anderen Spielversionen ist nicht garantiert.

## Prüfsummen

| Datei | Verfahren | Prüfsumme |
| --- | --- | --- |
| Deutsche Original-ROM | SHA-1 | `61c2eb2b380b1a75f0c94b767a2d4c26cd7ce4e3` |
| BPS-Patch | SHA-256 | `79ef71b16a0e76f2af20a3983e73bd75396bae722e97915f5af630efba73df41` |
| Fertige ROM | CRC32 | `F5A3BA00` |
| Fertige ROM | SHA-256 | `0f1e89dd9219dcbd30900639b6c0d72a0d134e5000e439ad658d0d80f05460b3` |
