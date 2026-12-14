# Emerald Legacy lokal entwickeln

Die Analyse bezieht sich auf den englischen Stand `6465639`. Für die Übersetzung gilt die [deutsche Build-Anleitung](../localization/README.md). Die englische Version dient als Ausgangspunkt für spätere Änderungen.

## Unter Windows bauen

Im Projektordner mit PowerShell 7 ausführen.

```powershell
.\Build-Lokal.ps1
```

Der lokale Aufruf nutzt MSYS2 in `%LOCALAPPDATA%\EmeraldLegacyBuild\msys64` und die bereits gebauten Werkzeuge in `tools/agbcc`. Das Skript setzt die Umgebung nur für den Aufruf. Auf einem anderen Rechner zuerst die Toolchain nach INSTALL.md bereitstellen und bei Bedarf die Umgebungsvariable `EMERALD_MSYS2` setzen. Hier wurden GNU Make, UCRT64 GCC, libpng, pkgconf, ARM-Binutils und pret/agbcc (da598c1) verwendet. Die Option `-include cstdint` stellt für mapjson die Typdefinition von uint8_t bereit.

Die Standardausgabe ist `pokeemerald.gba`. Die ELF-Datei enthält Symbole für die Fehlersuche. Die Map-Datei zeigt Adressen und Speicherbelegung. Der SHA-1 in rom.sha1 gehört zum ursprünglichen Emerald und eignet sich nicht als Referenz für Legacy.

## Wo Änderungen ansetzen

| Bereich | Einstieg und Abhängigkeiten |
| --- | --- |
| Start und Menüs | AgbMain in src/main.c ruft die Hauptschleife auf. src/intro.c, src/title_screen.c und src/main_menu.c wechseln die aktiven Callbacks. src/new_game.c übernimmt die gewählten Schwierigkeitsflags über die Initialisierung hinweg. |
| Karten und Handlung | data/maps/<Ort>/map.json enthält Objekte, Warps und Auslöser. In scripts.inc stehen Abläufe und Dialoge. In LittlerootTown steuert VAR_LITTLEROOT_TOWN_STATE etwa Begegnung, Rettung und Pokédex. Bei neuen Ereignissen auch Rückkehr und Laden nach dem Ereignis prüfen. |
| Skriptbefehle | RunScriptCommand in src/script.c verwendet data/script_cmd_table.inc. Die Implementierungen stehen in src/scrcmd.c. Bei Änderungen der Befehle auch die Makros in asm/macros prüfen. |
| Pokémon | src/data/pokemon/species_info.h für Werte und Fähigkeiten, evolution.h für Entwicklungen, level_up_learnsets.h und level_up_learnset_pointers.h für Attacken. TM/VM, Zucht und Tutoren haben getrennte Tabellen. Die Auswertung erfolgt u. a. in src/pokemon.c. |
| Funde und Begegnungen | src/data/wild_encounters.json ändern und die Auswahl in src/wild_encounter.c prüfen. json_data_rules.mk erzeugt die zugehörige Headerdatei. Die generierte Datei wird beim nächsten Build überschrieben. |
| Trainer | src/data/trainers.h verbindet ID, KI-Flags und Team aus src/data/trainer_parties.h. Die Struktur TrainerMon steht in include/data.h. Rückkämpfe können eigene IDs und Teams verwenden. |
| Kampf | src/data/battle_moves.h definiert Attackenwerte und Effekte. Über gBattleScriptsForMoveEffects in data/battle_scripts_1.s gelangt die Ausführung zu Kampfbefehlen in src/battle_script_commands.c. KI-Entscheidungen in data/battle_ai_scripts.s und src/battle_ai_script_commands.c separat prüfen. |
| Gegenstände | src/data/items.h, src/data/text/item_descriptions.h, src/data/item_icon_table.h und src/item_use.c gemeinsam prüfen. |
| Spielstände | SaveBlock1 und SaveBlock2 in include/global.h, Verwaltung in src/load_save.c und src/save.c. Änderungen an Feldgrößen, IDs oder bestehenden Flags mit einer Kopie eines älteren Spielstands testen. |

## Beispiel für eine Änderung mit Nebenwirkungen

TRAINER_ROXANNE_1 verweist auf sParty_Roxanne1 mit Level 13, 12 und 15. getLevelCap in src/battle_setup.c ermittelt das Maximum des Teams abhängig von Orden und Champion-Status. Wer Nasgnet von 15 auf 16 setzt, hebt damit auch die erste Levelgrenze in Hard und Hardcore an. Normal bleibt bei 100. Beim Test auch EP im Kampf, Anzeige und Pension vergleichen. Für den zweiten Orden existiert ein Sonderzweig, falls spätere Orden bereits vorhanden sind.

Hardcore setzt FLAG_HARD und FLAG_NUZLOCKE. Der K.-o.-Fall hängt in src/battle_script_commands.c und src/field_poison.c zusätzlich vom Pokédex-Erhalt ab. Den Zustand MON_DATA_DEAD auch beim Heilen im Teammenü prüfen.

## Deutsche Texte vorbereiten

1. Für einen ersten Test eignen sich data/text/birch_speech.inc und die Dialoge in data/maps/LittlerootTown/scripts.inc. Steuerzeichen wie `\n`, `\l`, `\p`, Platzhalter und das abschließende `$` erhalten. Nur die angezeigten Texte übersetzen.
2. Menütexte liegen u. a. in src/strings.c, Kampftexte in src/battle_message.c, Namen und Beschreibungen in src/data/text, Pokédex-Texte in src/data/pokemon/pokedex_text.h. Ortsnamen werden aus src/data/region_map/region_map_sections.json erzeugt. Beschriftungen in Grafiken separat prüfen.
3. charmap.txt enthält Ä, Ö, Ü, ä, ö, ü und ß. include/constants/global.h begrenzt Spieler-, Pokémon- und Attackennamen auf 7, 10 und 12 Zeichen. Zusätzlich die tatsächliche Pixelbreite mit der jeweiligen Schrift aus gflib/text.c prüfen. Für variable Texte den längsten eingesetzten Namen testen.
4. Zum Abnehmen einen frischen Spielstand, längere Dialoge, Kampfmeldungen, Pokédex, Beutel, Speichern und erneutes Laden testen. Bei einer reinen Übersetzung IDs, Skriptlabels und die Speicherstruktur beibehalten.

## Referenzbuild 6465639

- SHA-256 der 16-MiB-ROM `9A33576FCCE60DD68F8EA72C0322C944A9FE1BEDDD6A2A056CC342AC1F7CB8AC`. Der inkrementelle Zweitbuild ergab denselben Hash.
- Der Linker meldete 15.017.377 Byte ROM vor dem Auffüllen, 250.876 Byte EWRAM und 31.372 Byte IWRAM. Bei weiteren globalen Daten die verbleibenden 11.268 bzw. 1.396 Byte und die Platzierung in ld_script.ld beachten.
- 24 PNG-Quelldateien haben einen ungültigen bKGD-Palettenindex. Die Konvertierung lief durch. Eine Sichtprüfung sämtlicher Sprites steht aus.
- Header-Prüfsumme gültig. In mGBA mit simulierten A-Tastendrücken anhand der ELF-Symbole die Hauptmenü- und Intro-Callbacks bis Task_NewGameBirchSpeech_ChooseGender geprüft. Spielstände, Kämpfe und späterer Spielverlauf waren nicht Teil des Starttests.
