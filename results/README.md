# Ergebnisse: dynamischer AP5-Vergleich

[Auswertung mit Tabellen und Diagramm](../projekt/ap5-auswertung-dynamisch.md) ·
[Handlungsempfehlung](../projekt/ap5-empfehlung.md) ·
[Versuchsplan](../projekt/ap5-versuchsplan-dynamisch.md)

## Ergebnisse für eine und drei Schichten

Mittlere Zahl fertiger Produkte über 60 Läufe je Verfahren. Die 24 Stunden
laufen ohne Neustart zwischen den Schichten. **V4** hat bei mittlerer Last
die kürzeste mittlere Auftragsdauer, **V3** benötigt die wenigsten Hinfahrten.

| Nachfrage | Dauer | V0 | V1 | V2 | V3 | V4 |
|---|---:|---:|---:|---:|---:|---:|
| Mittel | 8 h | 25,80 | 21,08 | 26,05 | 25,58 | **26,35** |
| Mittel | 24 h | 89,98 | 72,80 | 90,07 | 90,07 | **90,72** |
| Hoch | 8 h | 46,23 | 24,20 | 49,18 | 50,83 | **52,92** |
| Hoch | 24 h | 158,73 | 76,57 | 177,22 | 178,88 | **180,88** |

## Ergebnistabellen für Excel

| CSV-Datei | Datenzeilen | Inhalt |
|---|---:|---|
| [Vergleich](ap5_dynamisch/ergebnisse/vergleich.csv) | 87 | Mittel je Szenario und Verfahren, Schichtmengen, Streuung, Zweistundenquote und Warnungen |
| [Durchlaufzeiten](ap5_dynamisch/ergebnisse/durchlauf.csv) | 87 | Eingegangene und abgeschlossene Aufträge, Dauer über alle abgeschlossenen Aufträge |
| [Auftragsgrößen](ap5_dynamisch/ergebnisse/groessen.csv) | 395 | Dieselbe Auswertung getrennt nach Produkten je Auftrag |
| [Paarvergleich](ap5_dynamisch/ergebnisse/paarvergleich.csv) | 272 | Differenz V4 minus Alternative mit 95-%-Konfidenzintervall, Einheit gemäß Kennzahl |
| [MES-Referenz](ap5_dynamisch/ergebnisse/referenz.csv) | 300 | Fünf Messpunkte des dokumentierten Ablaufs vom 09.11.2026 im Vergleich zu 60 Simulationen |

## Detaildaten für die Nachprüfung

| CSV-Datei | Datenzeilen | Inhalt |
|---|---:|---|
| [Einzelläufe](ap5_dynamisch/details/laeufe.csv) | 5.220 | Kennzahlen je Szenario, Verfahren und Zufallsstart |
| [Stationen](ap5_dynamisch/details/stationen.csv) | 15.660 | Kennzahlen für RASS1, RASS2 und RASS3 je Einzellauf |
| [Simulierte Aufträge](ap5_dynamisch/details/auftraege.csv) | 300.851 | Eingangszeit, Größe, fertige Produkte, Endzeit und Dauer je Auftrag |

**Öffnen:** Die CSV-Datei auf GitHub herunterladen, insbesondere bei großen
Tabellen ohne Vorschau. In deutschem Excel direkt öffnen oder über
„Daten → Aus Text/CSV“ importieren: UTF-8 mit BOM, Semikolon als Trennzeichen,
Dezimalkomma. Zeiten stehen in Sekunden, die Wartezeitsummen K7 in
Satzsekunden. Prozentwerte sind bereits umgerechnet: `71,63` bedeutet
71,63 %. Leere Felder bedeuten nicht beobachtete Werte, z. B. das Ende eines
offenen Auftrags oder eine nicht simulierte Schicht. P10 und P90 sind das
10. und 90. Perzentil.

## Reproduktion

`python -m matsim.experimente.ap5_dynamisch` schreibt standardmäßig nach
`results/ap5_lauf/`. Für weitere Läufe mit `--ausgabe` einen **neuen**
Zielordner wählen. Die [Exportfunktion](../src/matsim/experimente/ap5_csv.py)
erzeugt dort automatisch `ergebnisse/` mit zwei und `details/` mit sechs
Nachkommastellen für Fließkommazahlen. Für die Berechnung verwendet die
Studie ungerundete Werte, keine gerundeten Excel-Tabellen.

Im Laufordner bleiben die ungerundeten CSV-Dateien mit technischen Feldnamen,
Anteilen von 0 bis 1 und `faelle.json` mit Szenarien und Zufallsstarts lokal.
Die Studie prüft die Ereignisse im Speicher. Nur die acht verlinkten
Lesefassungen unter `ap5_dynamisch/` sind für Git freigegeben.
`normalstudie/` und `tageslauf/` sind Modell- und Voruntersuchungen aus AP3.

## Historischer Vergleich – nicht als aktuelles Ergebnis verwenden

Ablage je Lauf: `results/<szenario>/<verfahren>/seed_<seed>/` mit `ereignisse.csv`, `kennzahlen.json` und `pruefbericht.json`.

Die historischen Laufergebnisse und Ereignisprotokolle bleiben lokal und werden nicht versioniert.

`results/ap5/` enthält die [frühere AP5-Kampagne](../projekt/ap5-ergebnisse.md) mit statischem Hauptvergleich. Die festen Zeitansätze waren für die Beurteilung von Schichtleistung und Schwankungen unzureichend. Die Dateien bleiben unverändert. `vergleich.csv` enthält pro Abschlusslauf vier Zeilen (gesamt, RASS1–3); `paarvergleich.csv` enthält die gepaarten Differenzen der Unsicherheitsläufe. `kalibrierung.csv`, `parameter.json` und `referenz_0911.csv` trennen Parameterwahl und historischen Abgleich von den Abschlussdaten.
