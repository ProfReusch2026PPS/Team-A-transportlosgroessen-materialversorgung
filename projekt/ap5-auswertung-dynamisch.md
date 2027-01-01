# AP5 – Dynamische Auswertung für eine und drei Schichten

**Bei mittlerer Last verkürzt V4 vor allem die Auftragsdauer.** Gegenüber
V3 endet ein Auftrag im Einschichtbetrieb im Mittel rund 15 Minuten früher.
Dafür sind im Mittel elf zusätzliche beladene Fahrten nötig. Bei hoher Last
füllen sich die Boxen auch ohne langes Warten. Dann liegen die Fahrtzahlen
näher beieinander.

[Handlungsempfehlung](ap5-empfehlung.md) · [Versuchsplan und Reproduktion](ap5-versuchsplan-dynamisch.md) ·
[Tabellendefinitionen](../results/README.md) · [Historischer Vergleich](ap5-ergebnisse.md)

Quelle: eigene Simulation nach A-25 bis A-29, 60 Zufallsstarts je Fall.
Insgesamt 5.220 Vergleichs- und 60 Referenzläufe, ohne Verstoß gegen die
Protokollprüfungen. Die Auswertung ersetzt die vorläufigen Regelvergleiche
aus dem AP3-Tageslauf. Sie zählt **Produktenden nach dem Nachlauf**, nicht
nur die Montage an RASS3. Eine Materialbox enthält bis zu acht Teile, ein
Produkt benötigt fünf Teile auf drei Stationen und ein Auftrag kann mehrere
Produkte umfassen.

## 1. Was wird pro Schicht und Tag fertig?

Mittlere Stückzahl je Zeitfenster aus `vergleich.csv`. Eingang bezeichnet den
tatsächlich simulierten Bedarf, nicht den Sollwert. Die Spitze verdichtet
dieselben Aufträge wie der mittlere Fall. Die Zeiten schwanken auch ohne
zusätzliche Störungen.

| Bedarf | Stunden | Eingang | V0 | V1 | V2 | V3 | V4 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Gering | 8 | 14,87 | 13,20 | 12,77 | 13,17 | 13,08 | **13,45** |
| Gering | 24 | 47,08 | 44,95 | 44,13 | 44,78 | 44,73 | **45,20** |
| Mittel | 8 | 29,95 | 25,80 | 21,08 | 26,05 | 25,58 | **26,35** |
| Mittel | 24 | 94,53 | 89,98 | 72,80 | 90,07 | 90,07 | **90,72** |
| Spitze | 8 | 29,95 | 25,72 | 21,30 | 26,03 | 25,82 | **26,50** |
| Spitze | 24 | 94,53 | 90,18 | 73,10 | 90,20 | 90,17 | **90,80** |
| Hoch | 8 | 78,77 | 46,23 | 24,20 | 49,18 | 50,83 | **52,92** |
| Hoch | 24 | 242,63 | 158,73 | 76,57 | 177,22 | 178,88 | **180,88** |
| Überlast | 8 | 120,03 | 48,42 | 24,33 | 53,13 | 55,23 | **55,80** |

### V4: Schichtübergang und Rückstand

| Last | Fenster | Ganze Aufträge fertig | Produkte fertig ± Standardabweichung | P10–P90 Produkte | Produkte offen |
|---|---|---:|---:|---:|---:|
| Gering | 8 h | 10,53 | 13,45 ± 5,13 | 8,0–20,0 | 1,42 |
| Gering | 24 h | 33,98 | 45,20 ± 9,75 | 35,0–53,2 | 1,88 |
| Mittel | 8 h | 20,23 | 26,35 ± 6,28 | 19,9–33,1 | 3,60 |
| Mittel | 24 h | 67,80 | 90,72 ± 14,59 | 74,9–105,2 | 3,82 |
| Spitze | 8 h | 20,30 | 26,50 ± 6,39 | 20,0–33,2 | 3,45 |
| Spitze | 24 h | 67,77 | 90,80 ± 14,52 | 75,9–104,1 | 3,73 |
| Hoch | 8 h | 40,08 | 52,92 ± 3,45 | 49,0–57,1 | 25,85 |
| Hoch | 24 h | 132,48 | 180,88 ± 5,36 | 174,9–188,0 | 61,75 |

P10–P90 beschreibt die mittleren 80 % der simulierten Mengen, nicht die
Unsicherheit des Mittelwerts. Kleine Rundungsdifferenzen sind möglich.

| V4 im durchgehenden Tageslauf | Schicht 1 | Schicht 2 | Schicht 3 | Gesamt |
|---|---:|---:|---:|---:|
| Gering | 13,45 | 15,15 | 16,60 | 45,20 |
| Mittel | 26,35 | 32,53 | 31,83 | 90,72 |
| Spitze | 26,50 | 32,25 | 32,05 | 90,80 |
| Hoch | 52,92 | 63,80 | 64,17 | 180,88 |

Nur die erste Schicht startet leer. Der Vergleich aller 1.800 zugehörigen
Laufpaare ergab jeweils dieselbe Stückzahl für den separaten 8-h-Lauf
und die erste Schicht im 24-h-Lauf. Die Tagesmenge ist **nicht** dreimal
die erste Schicht. Das Modell enthält keine Schichtwechselpausen.

## 2. Wie lange dauert ein Auftrag?

Minuten vom Eingang bis zur letzten fertigen Position. Mittel über die
abgeschlossenen Aufträge aller 60 Läufe (`durchlauf.csv`); die letzten
beiden Spalten zeigen Median und 90. Perzentil von V4.

| Last | Stunden | V0 | V1 | V2 | V3 | V4 | V4 Median | V4 P90 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Gering | 8 | 46,8 | 49,6 | 53,8 | 59,8 | 40,7 | 37,8 | 57,0 |
| Gering | 24 | 49,8 | 64,3 | 55,9 | 61,6 | 42,7 | 39,2 | 61,7 |
| Mittel | 8 | 57,7 | 82,2 | 60,5 | 64,6 | 49,1 | 45,6 | 71,6 |
| Mittel | 24 | 64,4 | 178,8 | 65,7 | 68,3 | 53,0 | 48,8 | 80,4 |
| Spitze | 8 | 65,5 | 96,4 | 66,9 | 69,2 | 57,2 | 51,4 | 90,1 |
| Spitze | 24 | 71,8 | 189,1 | 72,2 | 72,9 | 60,6 | 54,2 | 95,7 |
| Hoch | 8 | 120,0 | 167,8 | 118,7 | 111,0 | 98,5 | 89,7 | 156,2 |
| Hoch | 24 | 268,8 | 486,1 | 230,3 | 219,9 | 204,3 | 182,4 | 362,9 |

**Offene Aufträge** stehen ohne Endzeit in `auftraege.csv`. Bei V4 und
mittlerer Nachfrage enden 99,5 % (8 h) bzw. 98,7 % (24 h) der mindestens
zwei Stunden beobachtbaren Aufträge binnen zwei Stunden. Bei hoher Last
sind es nur 65,0 % bzw. 22,8 %. Die längsten noch offenen Aufträge fehlen
im Zeitmittel. Ein hoher Ausstoß allein ist deshalb kein Nachweis für einen
dauerhaft tragfähigen Betrieb.

### Einfluss der Auftragsgröße bei mittlerer Last mit V4

| Produkte je Auftrag | Mittel 8 h | Mittel 24 h | Median 24 h | P90 24 h | Abgeschlossen / eingegangen in 60 Tagesläufen |
|---:|---:|---:|---:|---:|---:|
| 1 | 46,6 min | 50,1 min | 46,6 min | 74,1 min | 3.514 / 3.644 |
| 2 | 58,4 min | 61,3 min | 54,3 min | 100,8 min | 146 / 150 |
| 3 | 63,1 min | 66,9 min | 62,4 min | 91,9 min | 275 / 288 |
| 5 | 87,2 min | 87,1 min | 83,2 min | 112,4 min | 61 / 65 |
| 7 | 92,7 min | 97,0 min | 94,2 min | 120,4 min | 72 / 77 |

Quelle: `groessen.csv`. Die Zeiten gelten im laufenden Betrieb, nicht für
isolierte Aufträge. Ab fünf Produkten reicht an RASS1 und RASS2 eine einzelne
Box nicht mehr aus. Fünfer- und Siebeneraufträge sind im historischen
Größenprofil jeweils nur einmal vertreten.

## 3. Materialversorgung und Transportlose

Mittlere [Kennzahlen](kennzahlen.md) je 8-h-Lauf bei mittlerer Nachfrage.
K2 summiert die Fahrzeugbindung für beide Richtungen. K4 misst Minuten
bis zur Bereitstellung, K5 die materialbedingte Verzögerung je begonnener
Montage. K6 zählt offene Anforderungen, K8 verpasste Montagemöglichkeiten,
auch mehrmals am selben Werkstück.

| Regel | Hin / Rück (K1) | K2 min | Boxfüllung K3 | K4 | K5 | K6 | K8 |
|---|---:|---:|---:|---:|---:|---:|---:|
| V0 | 37,70 / 36,33 | 122,8 | 46,5 % | 30,7 | 13,0 | 6,33 | 500,8 |
| V1 | 66,48 / 65,88 | 221,3 | 20,9 % | 67,4 | 22,9 | 23,75 | 908,3 |
| V2 | 36,90 / 36,28 | 121,4 | 46,6 % | 36,9 | 13,5 | 7,40 | 508,6 |
| V3 | 31,35 / 30,73 | 102,9 | 54,4 % | 41,1 | 14,4 | 8,28 | 531,7 |
| V4 | 42,33 / 41,50 | 139,3 | 41,9 % | 27,0 | 10,5 | 5,47 | 407,2 |

**Wie oft fährt eine volle Box?** Absolute Anzahl der Hinfahrten nach
belegten Positionen, summiert über die 60 Läufe je Verfahren. Quelle:
Boxfüllungshistogramm der Ereignisprotokolle für `normal_8h`. Die
Fahrtzahlen und mittleren Füllungen wurden je Lauf mit `laeufe.csv` abgeglichen.

| Regel | 1 | 2 (25 %) | 3 | 4 (50 %) | 5 | 6 (75 %) | 7 | 8 (100 %) | Gesamt |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| V0 | 313 | 838 | 91 | 390 | 37 | 194 | 15 | 384 | 2.262 |
| V1 | 1.311 | 2.678 | 0 | 0 | 0 | 0 | 0 | 0 | 3.989 |
| V2 | 151 | 604 | 123 | 925 | 24 | 166 | 9 | 212 | 2.214 |
| V3 | 150 | 480 | 116 | 405 | 37 | 287 | 14 | 392 | 1.881 |
| V4 | 287 | 1.231 | 89 | 360 | 32 | 227 | 8 | 306 | 2.540 |

Bei V3 sind 20,8 % der Boxen voll, bei V4 12,0 %. Auch V3 versendet
Teilfüllungen, weil die Wartefrist vor der vollständigen Füllung enden kann.

| V4 je Ziel | Hin | Sätze/Box | Boxfüllung | Flottenanteil | K5 min | K8 | Unbelegte Zeit K9 |
|---|---:|---:|---:|---:|---:|---:|---:|
| RASS1 | 16,92 | 1,70 | 42,5 % | 3,9 % | 20,8 | 279,0 | 412,5 min |
| RASS2 | 14,22 | 1,99 | 49,6 % | 3,2 % | 6,5 | 80,1 | 423,9 min |
| RASS3 | 11,20 | 2,54 | 31,7 % | 2,5 % | 4,0 | 48,1 | 450,7 min |

RASS1 verpasst am häufigsten eine Montagemöglichkeit. Das macht sie nicht
zur am stärksten ausgelasteten Ressource. K9 enthält auch Zeit ohne Bedarf.
RASS3 erhält pro Box mehr Sätze, aber jeder Satz belegt nur einen Platz.

**Wartezeitzerlegung K7:** Unter V4 entfallen im mittleren 8-h-Fall rund
91.204 Satzsekunden auf noch nicht gebundene Sätze (Bündelung), 49.375 auf
Kommissionierung und 162 auf Boxmangel. Bestand, Transport und Stationskapazität
verursachen hier keine weitere gemeldete Wartezeit. Mehrere Sätze warten
gleichzeitig; die Summe ist keine Stillstandszeit. Mit drei Boxen steigt
das Warten auf Boxen auf 44.432 Satzsekunden. Ungebundene Sätze können
auch deshalb warten, weil V4 auf einen freien Kommissionierplatz reagiert.

## 4. Kontrollfälle und Engpass

| 8-h-Versuch, fertige Produkte | V0 | V1 | V2 | V3 | V4 |
|---|---:|---:|---:|---:|---:|
| 32 Einzelaufträge im festen Eingangstakt | 29,00 | 24,77 | 29,42 | 28,40 | 29,75 |
| Nur drei Boxen, mittlere Last | 19,30 | 21,05 | 25,95 | 25,63 | 26,13 |
| Ein Übergabeplatz je Station, mittlere Last | 25,57 | 21,08 | 26,03 | 25,58 | 26,32 |
| Mittlere Last mit zusätzlichen Störungen | 22,28 | 16,52 | 21,82 | 22,40 | 23,93 |
| Hohe Last mit zusätzlichen Störungen | 31,80 | 17,58 | 33,92 | 35,93 | 37,45 |

Im **endlichen Grundfall** wurden in allen 300 Läufen zwölf Produkte ohne
Restbedarf fertig. V3 benötigt acht beladene Fahrten, V4 im Mittel 10,25.
V4 verkürzt die mittlere Auftragszeit von 71,7 auf 67,5 Minuten.
V1 braucht 36 Fahrten und rund 110 Minuten pro Auftrag.

**Warnsignale:** Bei drei Boxen blieb V0 in 23 von 60 Läufen am Ende über
eine Stunde ohne Fortschritt bei bestehendem Rückstand. In Seed 201 hielten
RASS2 und RASS3 alle drei Boxen für Positionen, denen noch Material an RASS1
fehlte. Mit hoher Last und Störungen trat das Warnsignal in 8 h je einmal
bei V0 und V3 auf. Ein Warnsignal allein beweist keine Blockade. Alle Läufe
bleiben in der Auswertung.

**Kommissionierplatz:** Bei V4 steigt seine Auslastung von 71,6 % bei
mittlerer Last auf 97,4 % bei hoher Last in 8 h. Die Flotte liegt dann bei
9,2 %, RASS1/2/3 bei 28,4/23,3/12,1 %. Die Gegenproben ändern jeweils nur
eine Gruppe von Zeiten um 10 %.

```mermaid
xychart-beta
    title "V4 bei hoher Last: fertige Produkte in 8 Stunden"
    x-axis ["Ausgangsfall", "Fahrzeugzeiten −10 %", "Kommissionierzeiten −10 %"]
    y-axis "Produkte" 0 --> 60
    bar [52.92, 52.88, 57.75]
```

Kürzere Kommissionierzeiten einschließlich Vorlauf und Wechselpausen erhöhen
die Menge von 52,92 auf 57,75 Produkte, kürzere Fahrzeugzeiten ergeben 52,88.
Quellboxfahrten sind im Vorlauf enthalten; die Flottenquote ist keine
vollständige Auslastung aller realen Roboter.

**Störungen im Dreischichtbetrieb:** Bei mittlerer Last liefern V0 bis V4
84,87 / 54,93 / 86,27 / 86,70 / 87,58 Produkte. Bei hoher Last sind es
112,07 / 56,25 / 127,72 / 129,50 / 130,58. Die Auftragszeit unter V4 steigt
bei mittlerer Last von 53,0 auf 93,7 Minuten und bei hoher Last von 204,3
auf 359,2 Minuten. Die Häufigkeit solcher Verzögerungen bleibt unsicher.

## 5. Wie sicher sind die Unterschiede?

Gepaarte Mittelwertdifferenzen mit 95-%-Bootstrap-Intervallen,
jeweils V4 minus Alternative (`paarvergleich.csv`). Zeitmittel hier je
Lauf gleich gewichtet, in Abschnitt 2 je abgeschlossenem Auftrag.

| Fall | Alternative | Differenz Produkte | Differenz Auftragszeit in Minuten |
|---|---|---:|---:|
| Mittel, 8 h | V0 | +0,55 [0,18; 0,97] | −8,36 [−9,35; −7,36] |
| Mittel, 8 h | V2 | +0,30 [−0,12; 0,70] | −11,24 [−12,36; −10,17] |
| Mittel, 8 h | V3 | +0,77 [0,47; 1,07] | −15,67 [−16,56; −14,74] |
| Mittel, 24 h | V3 | +0,65 [0,33; 0,95] | −15,28 [−16,01; −14,59] |
| Hoch, 8 h | V3 | +2,08 [1,65; 2,52] | −12,32 [−14,08; −10,51] |
| Hoch, 24 h | V3 | +2,00 [1,40; 2,62] | −15,45 [−17,72; −13,17] |

Der Mengenvorteil gegenüber V2 ist bei mittlerer Last in einer Schicht
nicht eindeutig. Bei Überlast unterscheiden sich V3 und V4 auch bei der
Montageverzögerung kaum: K5-Differenz −11,8 s [−32,5; +9,1]. V3 benötigt
dort 38,13 statt 39,88 Hinfahrten und verpasst 2.977 statt 2.983 Gelegenheiten.
Die Intervalle beschreiben nur die Streuung innerhalb dieses Modells.

## 6. Abgleich mit dem historischen Ablauf

V0, Sekunden ab 15:05:15 am 09.11.2026, gemessen an den vorhandenen
Produktionsdaten (`referenz.csv`). Die Iststarts der drei Positionen sind
vorgegeben; die Prozesszeiten werden simuliert.

| Messpunkt | Labor | Median Modell | P10–P90 |
|---|---:|---:|---:|
| Erste Box RASS1 | 749 | 764 | 526–1.074 |
| Erste Box RASS2 | 1.779 | 1.571 | 1.153–1.965 |
| Erste Box RASS3 | 2.392 | 2.151 | 1.798–2.787 |
| Letzte Montage | 2.642 | 2.402 | 2.019–3.060 |
| Letztes Produktende | 3.019 | 3.217 | 2.747–3.917 |

Die letzte Montage liegt im Median etwa vier Minuten zu früh, das letzte
Produktende gut drei Minuten zu spät. Der Nachlauf fasst Folgestationen
zusammen. Die Daten stützen daher einen relativen Verfahrensvergleich,
nicht die Zusicherung einer absoluten Tagesleistung.
