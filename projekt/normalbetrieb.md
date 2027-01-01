# Normalbetrieb: Wie lange dauern Auftrag und Box?

In der ersten Simulation haben wir für viele Prozessschritte feste Zeiten
angesetzt. Um den Laborbetrieb mit den verfügbaren MES-Daten möglichst
realitätsnah nachzubilden, berücksichtigen wir jetzt auch, wie stark die
Dauer der einzelnen Schritte im Labor schwankt. Dafür haben wir die Aufträge
ausgewertet, deren Ablauf sich vollständig nachvollziehen lässt. Wo Messwerte
fehlen, erläutern wir, welche Annahmen wir stattdessen treffen.

Diese AP3-Untersuchung beschreibt das Zeitmodell, nicht den abschließenden
[AP5-Verfahrensvergleich](ap5-auswertung-dynamisch.md). Wir vergleichen die
simulierten Zeiten mit dem in den Dumps dokumentierten Ablauf vom 09.11.2026.
V0 ist die vorhandene Referenz: Sie beliefert die Stationen reihum, jeweils nur
eine noch nicht abgelieferte Charge. Das ist eine Modellannahme, keine optimale
oder vom Labor bestätigte Disposition. Die alten [AP5-Ergebnisse](ap5-ergebnisse.md)
bleiben zum Vergleich erhalten.

## Welche Laborabläufe wir auswerten konnten

Die sechs November-Dumps enthalten überlappende Historien. Wir verwenden die
Historie des letzten Exports (09.11.2026, 15:57) **einmal**, nicht die Summe der
Exporte. Der gesamte 09.11. bleibt für den Vergleich außerhalb der Schätzung.
Die [Aufbereitung](../src/matsim/daten/normalmodell.py) arbeitet auf einer
Speicherkopie; der [Parametersatz](../data/processed/normalmodell.json) enthält
nur aggregierte Werte.

- Von 61 reinen Standardaufträgen (WPNo 1000) bleiben 54 mit 74 Produkten:
  46 × 1, 2 × 2, 4 × 3, 1 × 5 und 1 × 7. Drei fehlerhafte, zwei
  kalendertagübergreifende und zwei Referenzaufträge gehen nicht ein.
  Kopf und alle Positionen müssen Status 100 haben, die Zeitstempel innerhalb
  desselben Tages liegen, die Schritte vorhanden und fehlerfrei sein.
  Der Tagesfilter ist konservativ: Er würde auch echte Nachtarbeit ausschließen.
- 130 Kommissionieraufträge sind vollständig verknüpft. Alle Picks einer
  Charge müssen zu gültigen Produktionspositionen und Montageschritten gehören.
  Bei fehlendem Bezug entfällt die komplette Charge, nicht nur das einzelne Teil.
- Bei der Bestandsaufnahme gelten nur eindeutige Orte. Um 15:57 bleiben 20 von
  40 Boxen: sechs leere im Kreislauf, 13 Quellboxen und eine am Handarbeitsplatz.
  19 fehlen, Box 11 ist doppelt gebucht. Frühere eindeutige Beobachtungen bleiben
  gültig. Ohne Ort sind Inhalte bis zur Einbringung über ManDock nicht verlässlich.
- Laut Labor gibt es kein historisches Pausenprotokoll. Wie in der bisherigen
  Zeitanalyse entfernen wir je Messreihe Werte außerhalb der äußeren Tukey-Grenzen
  (3 × Quartilsabstand), wenn sie zugleich unter dem halben oder über dem doppelten
  Median liegen. Zusätzlich entfallen unvollständige Fahrtenketten und Chargen
  mit extremen Picklücken nach dem [Zeitfilter](../src/matsim/daten/zeiten.py).
  Das ist eine statistische Eingrenzung, kein Störungsnachweis.

## Was während des Laufs passiert

Das Labor legt Aufträge versuchsabhängig an und gibt sie sofort manuell frei.
`PlannedStart` bedeutet **frühester Start**, nicht Auftragseingang. Aus dem
leeren Feld `Release` folgt kein gemessenes Warteintervall. Der Versuch gibt
Eingänge vor; alle Positionen eines Auftrags werden zusammen bekannt.

Für jeden Prozess gibt es einen eigenen Zufallsstrom je Seed. Die Simulation
zieht bei jedem Vorgang aus einer Normalverteilung mit Mittelwert und
Stichprobenstandardabweichung der positiven Messwerte. Nichtpositive Ziehungen
werden wiederholt (bei null abgeschnittene Normalverteilung). Eine tatsächlich
entfallende Wechselpause wird separat mit der beobachteten Nullhäufigkeit gezogen.
`n_roh` und `n` bezeichnen den Umfang vor und nach dem jeweiligen Zeitfilter,
`nullen` die enthaltenen Nullen. Median und P90 beschreiben die bereinigte
Stichprobe einschließlich Nullen. Durch Abschneiden verschieben sich Mittelwert
und Streuung der simulierten Werte, besonders bei langen, stark streuenden Pausen.

**Grenze der Normalannahme:** Ein ergänzender Shapiro-Wilk-Test der positiven
Werte je Messreihe ergab bei allen 18 Reihen p < 0,05 (einzeln, ohne Korrektur
für Mehrfachtests). Eine unbeschränkte Normalverteilung ist damit keine
empirisch bestätigte Form. Zeitstempel sind sekundengenau, Reihen teilweise klein
und Beobachtungen innerhalb eines Versuchs abhängig. Die Normalverteilung ist
eine gewünschte Näherung; der Test bewertet nicht direkt die abgeschnittene Variante.

| Vorgang | Grundlage und Grenzen |
|---|---|
| Auslagerung | Eine Auslagerung gleichzeitig. Für weitere Positionen desselben Auftrags kommt die Lücke ab Ende der vorigen Auslagerung hinzu (18 von 20 Lücken). Kein eigener Carrierbestand mangels belegter Verfügbarkeit. |
| Kommissionierung | Vorlauf ab frühestem Kommissionierstart bis erstem Pick (119 Werte), ein Pick je Teil (348 Werte), Gesamtpause für 2 / 3–5 / 6–8 Teile (64 / 16 / 20 Beobachtungen, davon 15 / 3 / 0 ohne Pause). Bei einem Teil kein Wechsel. Vorlauf und Pausen enthalten Zulieferung der Quellboxen; diese Fahrten werden nicht nochmals berechnet. |
| Robotinos | 98 bereinigte Hinfahrten aus zugeordneten Busy-Meldungen. Warten auf Fahrzeug und Übergabeplatz entsteht im Modell. Rückfahrten verwenden mangels eigener Reihe unabhängige Ziehungen aus den Hinfahrtparametern. Die Flottenquote erfasst nur modellierte Transporte, nicht alle realen Robotino-Fahrten. |
| Band | Gemessene freie Segmente, für eine Runde zehn unabhängige Segmente als Summe (Mittelwert × 10, Standardabweichung × √10). Für die Zufahrt sind 35 s ein angenommener Mittelwert mit relativer Streuung der Bandsegmente, keine gemessene Fahrdauer. |
| Montage | Je Teil eigene Dauer plus Restbelegung, ermittelt aus der Stationszeit abzüglich der tatsächlichen Montageschritte desselben Werkstücks. Kein unabhängig gezogener Gesamtwert, der kürzer als seine Komponenten sein könnte. |
| Nachlauf | Von Ende RASS3 bis zum Ende derselben Position im MES (66 Werte). Prüfung, Beschriftung und Einlagerung sind zusammengefasst, keine einzeln begrenzten Folgestationen. Deren Engpässe kann das Modell nicht identifizieren. |

Die Gesamtdauer wird **nicht** gezogen. Ein Auftrag endet mit seiner letzten
fertigen Position. Das Ende der Montage, das Produktende und die Rückkehr
der letzten Leerbox sind unterschiedliche Zeitpunkte. Materialmangel führt
zu weiteren Umläufen. Nominale Plantermine sind keine Vorschau auf Ziehungen.
Korrelationen zwischen Prozesszeiten werden nicht gesondert geschätzt.

## Versuche und Ergebnisse

18 Fälle × 20 Seeds (101–120), alle Ereignisfolgen unabhängig geprüft.
P10–P90 sind interpolierte Quantile der simulierten Läufe, keine
Konfidenzintervalle. Versuchsaufbau: drei Robotinos, sieben Transportboxen,
ein Kommissionierplatz, drei Montagestationen. Wir stellen ausreichend Material
für den jeweiligen Versuch bereit. Der echte Bestand von 15:57 reicht nur für
vier Standardprodukte. Nachschub, Schichtwechsel, Pausen und Personal sind
nicht separat simuliert.

### Einzelaufträge aus leerem System

| Produkte im Auftrag | Mittlere Zeit bis Auftragsende | P10–P90 |
|---:|---:|---:|
| 1 | 34,9 min | 30,2–41,2 min |
| 2 | 46,3 min | 38,2–53,9 min |
| 3 | 52,8 min | 46,3–58,7 min |
| 4 | 55,8 min | 48,5–62,1 min |
| 5 | 69,9 min | 61,2–77,9 min |
| 6 | 81,0 min | 67,4–92,0 min |
| 7 | 88,9 min | 75,7–102,1 min |
| 8 | 92,8 min | 81,4–106,7 min |

Bei RASS1 und RASS2 benötigt ein Produkt je zwei Teile, bei RASS3 eines.
Ab fünf Produkten brauchen die ersten beiden Stationen eine zweite Box.
Acht Produkte sind ein synthetischer Test oberhalb der beobachteten Größen.

| Füllung einer RASS3-Box | Kommissionierung inkl. Vorlauf | Bis Lieferung ab Kommissionierbeginn |
|---|---:|---:|
| 1/8 (12,5 %) | 5,1 min | 6,6 min |
| 2/8 (25 %) | 6,7 min | 8,2 min |
| 4/8 (50 %) | 9,9 min | 11,4 min |
| 6/8 (75 %) | 11,3 min | 12,8 min |
| 8/8 (100 %) | 12,1 min | 13,6 min |

Mittelwerte je 20 Läufe; nur RASS3 erlaubt alle Füllgrade mit vollständigen
Sätzen. Die Boxzeiten beginnen **nicht** beim Auftragseingang. Sie sind aus
den Prozesszeiten simuliert, keine direkten Messreihen für jeden Füllgrad.

### Schichten und Engpass

Ein Dreierauftrag alle 30 Minuten ab t = 0. Jeder Lauf startet leer und läuft
ohne Unterbrechung bis zur jeweiligen Zeitgrenze. Offene Positionen zählen
nicht als fertig; der Lauf wird deswegen nicht verworfen.

| Dauer | Angebotsmenge | Fertige Produkte: Mittel ± Standardabweichung | Ganze Aufträge im Mittel |
|---|---:|---:|---:|
| 8 h | 48 | 42,45 ± 1,28 | 13,80 |
| 16 h | 96 | 90,25 ± 1,52 | 29,70 |
| 24 h | 144 | 136,50 ± 6,28 | 45,25 |

Im Achtstundenfall ist der Kommissionierplatz einschließlich Vorlauf und
Wechselpausen zu 86,8 % belegt, die Flotte zu 8,6 %, RASS1/2/3 zu
22,1/18,5/9,7 %. Zur Kontrolle wurden je Ressourcengruppe alle zugehörigen
Zeiten separat um 10 % verkürzt, mit denselben Seeds und unverändertem V0.
Mittlere Differenz gegenüber dem Achtstundenfall: Kommissionierung +1,00,
Fahrzeuge +0,20, RASS1 −0,10, RASS2 +0,05 und RASS3 0,00 Produkte.
Die Kommissionierung hat in diesem Versuch den größten Einfluss. Das beweist
weder einen alleinigen Engpass noch die maximale Tagesleistung.

**Bei höherer Nachfrage fällt die Leistung ab:** Bei einem Dreierauftrag
alle 20 Minuten (72 Produkte in 8 h) enden nur 22,85 Produkte im Mittel.
Alle 20 Stressläufe und einer von 20 Tagesläufen zeigen zum Schluss über
eine Stunde ohne Fortschritt. Im Tageslauf mit Seed 106 steht Charge C090
vor RASS3. Beide Plätze tragen Teile für Werkstücke, denen noch RASS1-Sätze
fehlen. V0 liefert nichts Weiteres, bevor C090 abgeliefert ist. Auch im
Stresslauf mit Seed 101 tritt dieser Zyklus auf. Die Blockade ist ein
Modellbefund, kein belegter Laborstillstand. Die Läufe bleiben enthalten.

### Abgleich mit dem 09.11.2026

Nullpunkt 15:05:15, drei bekannte Positionen aus zwei Aufträgen, zwei an
diesem Tag beobachtete Robotinos. Die Auslagerstarts bei 153, 194 und 243 s
sind vorgegeben, keine geschätzten Auftragseingänge. Vergleich in Sekunden:

| Messpunkt | MES | Simulation Median | P10–P90 |
|---|---:|---:|---:|
| Lieferung RASS1 | 749 | 774 | 527–965 |
| Lieferung RASS2 | 1.779 | 1.403 | 1.278–1.859 |
| Lieferung RASS3 | 2.392 | 2.094 | 1.804–2.673 |
| Letzte Montage RASS3 | 2.642 | 2.318 | 2.019–2.895 |
| Letztes Positionsende | 3.019 | 3.162 | 2.771–3.537 |

Die statische Referenz lieferte nach 560, 1.120 und 1.611 s. Die neuen
Liefermediane liegen näher am Labor, RASS2 und RASS3 aber weiter zu früh.
Der Nachlauf gleicht einen Teil der Abweichung aus. Ein einzelner beobachteter
Ablauf mit vorgegebenen Starts validiert keine kontinuierliche Produktion.

## Reproduktion und eigene Eingaben

Im Repo nach Installation gemäß [Schnellstart](../README.md):

```powershell
# Optional: Parameter aus Originalexport oder importierter SQLite-Datei neu ableiten
.\.venv\Scripts\python.exe -m matsim.daten.normalmodell "D:\MES\DB_Export_2026.11.09_1557_production_finished.sql" --ausgabe profil_vergleich.json
# Studie mit dem versionierten Profil (ohne Dumps)
.\.venv\Scripts\python.exe -m matsim.experimente.normalbetrieb --ausgabe results\normalstudie_neu
# Einzelnes, frei konfigurierbares Szenario mit vollständigen Ereignisprotokollen
.\.venv\Scripts\python.exe -m matsim.experimente.runner normalbetrieb --ausgabe results\eigener_versuch
```

In [normalbetrieb.yaml](../config/szenarien/normalbetrieb.yaml) sind
`auftragsgroessen: [1, 2, 3, 1, 5]` fünf Aufträge mit zusammen `produkte: 12`.
`zwischenankunft_s` gilt zwischen Aufträgen. Bei Änderungen Materialmenge
und Zeitgrenze mitprüfen. Die [Studie](../src/matsim/experimente/normalbetrieb.py)
setzt Größen, Takte, Bestände und Horizonte für ihre definierten Versuche selbst.

Die Studie schreibt nur in einen neuen Ordner (Standard `results/normalstudie`).
`faelle.json` und `normalmodell.json` sichern die Eingaben, `laeufe.csv` die
Laufbilanzen mit Auslastungsanteilen von 0 bis 1 und Wartezeiten in Satzsekunden
(parallele Sätze addieren sich). `auftraege.csv` enthält auch offene Aufträge,
`boxen.csv` die Einzelversuche aller Stationen. `statistik.csv` enthält Mittel,
Streuung und Quantile, `referenz_seeds.csv` und `referenz.csv` den Laborvergleich.
Verstöße der Protokollprüfung brechen die Auswertung ab. Wie bisher liegen
Ergebnisse lokal und sind nicht Bestandteil des Git-Verlaufs.
