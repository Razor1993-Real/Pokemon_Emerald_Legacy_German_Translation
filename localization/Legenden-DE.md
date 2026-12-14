# Legendäre Begegnungen und Ereignisse nach der Liga

Diese Notizen enthalten Rätsellösungen. Die [Tabelle der 21 Arten](legend-events.tsv) nennt die englischen Konstanten im Quellcode, Level, Kartenverzeichnis und die in der Ruhmeshalle gelöschten Niederlagenmarkierungen. Die beiden Einträge für LATIAS und LATIOS sind Alternativen auf der INSEL IM SÜDEN. Die Tabelle erfasst die ortsfesten Kämpfe, nicht die Wanderroute.

## Freischaltung und Hinweise

| Begegnung | Abgleich mit Legacy |
|---|---|
| REGIROCK, REGICE, REGISTEEL | Die SIEGELKAMMER verlangt WAILORD an erster und RELICANTH an letzter Stelle. Die deutschen Tafeln nennen ZERTRÜMMERER, eine Runde an der Wand und Licht im Zentrum. |
| RAYQUAZA | Der Kampf auf dem HIMMELTURM ist von der Storysequenz getrennt. PROF. KOSMO prüft für das AURORATICKET nach der Rückgabe des METEORITEN, ob RAYQUAZA im Team ist. |
| DEOXYS | Das AURORATICKET führt zur Insel mit dem Dreiecksrätsel. Bei PROF. KOSMO ist die Formänderung ein eigener Dialogzweig. |
| GROUDON und KYOGRE | Das KLIMA-INSTITUT meldet nach der Liga das ungewöhnliche Wetter. Die Kämpfe finden am Ende der jeweiligen Höhle statt. |
| SUICUNE | Die Messungen auf ROUTE 128 und ROUTE 134 führen zum SCHIFFSWRACK auf ROUTE 108. |
| RAIKOU | Die Sichtungen führen von ROUTE 123 über die KAMPFZONE zum Kampf auf ROUTE 119. |
| ENTEI | Die Hinweise betreffen den SCHLOTBERG, die Ascheprobe auf ROUTE 113 und schließlich die Karte ScorchedSlab. |
| ARKTOS, ZAPDOS, LAVADOS | TryReleaseBirds in src/gym_leader_rematch.c prüft alle acht Trainerkennungen mit der Endung _3. Die Kämpfe finden im Eisraum bei Ebbe, in NEU MALVENFROH und im MAGMA-VERSTECK statt. |
| MEWTU | Die Karte AlteringCave prüft die sieben silbernen Symbole über FLAG_COLLECTED_ALL_SILVER_SYMBOLS. |
| MEW | Bei der nationalen Bewertung vergibt PROF. BIRK die ALTE KARTE. HasAllMons in src/pokedex.c nimmt MEW, CELEBI, JIRACHI und DEOXYS aus der Fangprüfung aus. |
| HO-OH und LUGIA | Das GEHEIMTICKET gehört zu den Belohnungen des Museums in SEEGRASULB CITY. Die Begegnungen liegen oben und unten im NABELFELS. |
| LATIAS oder LATIOS | TROY vergibt in den METEORFÄLLEN das ÄON-TICKET für die INSEL IM SÜDEN. |
| JIRACHI | Nach der Pokédex-Erweiterung erscheint PROF. BIRK am Wunschfelsen in MOOSBACH CITY. Sowohl Sieg als auch Flucht setzen FLAG_BATTLED_JIRACHI. |
| CELEBI | Nach dem Champ-Titel prüft die Uhr im eigenen Zimmer nacheinander 04:00, 10:00 und 18:00. Ein falscher zweiter oder dritter Schritt setzt die Folge zurück. Nach Flucht bleibt FLAG_BATTLED_CELEBI frei, nach Sieg wird die Markierung gesetzt. |

## Grenzen der Prüfung

Die Ruhmeshalle löscht zwölf Niederlagenmarkierungen. Sie löscht in dieser Routine keine Fangmarkierungen. Ein Strich in der Tabelle bedeutet nur, dass diese Routine die jeweilige Begegnung nicht zurücksetzt. Andere Voraussetzungen der Karte gelten weiterhin.

test_legends.py prüft die 21 Einträge gegen die Skripte, die Rücksetzliste, die Uhrfolge und das Brailleformat. Die 22 Inschriften wurden in der ROM bytegenau verglichen und über ein temporäres Skript in mGBA angezeigt. Ein regulärer Durchlauf der Rätsel, Anreisen, Kämpfe und Wiederholungen fehlt noch.
