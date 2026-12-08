# Versuchsplan

Verantwortlich: AP5. Stand: Szenarien festgelegt und begründet, Parameter auf `kalibrierung` gewählt und eingefroren, alle Läufe gerechnet und geprüft. Auswertung mit Diagrammen: [notebooks/05_auswertung.ipynb](../notebooks/05_auswertung.ipynb); Kennzahlen: [kennzahlen.md](kennzahlen.md).

**Alles neu rechnen** (ein Befehl, rund 3 s):

```text
.venv\Scripts\python -m matsim.experimente alle
```

Einzelne Szenarien: `python -m matsim.experimente basis` (bzw. `bedarfsspitze`, `knappe_boxen`, …), Parameterstudie: `… kalibrierung`, Validierung: `… validierung`. Gleiche Seeds liefern identische Protokolle (Test `test_gleicher_seed_gibt_identisches_protokoll`).

## 1. Szenarien

| Szenario | Datei | Bedarf | Abweichung von der Anlage | Zweck |
|---|---|---|---|---|
| Basis | `basis.yaml` | 12 Produkte, alle 720 s | Anfangsbestand der Satzteile 12 (A-21) | Abschlussprüfung |
| Stress 1 | `bedarfsspitze.yaml` | wie Basis, dazu 6 Produkte im Abstand von 30 s ab 2 880 s (18 Produkte) | Anfangsbestand 18 | Abschlussprüfung |
| Stress 2 | `knappe_boxen.yaml` | wie Basis | 3 statt 7 freie Transportboxen | Abschlussprüfung |
| Ergänzung zu Stress 2 | `knappe_uebergabeplaetze.yaml` | wie Basis | ein statt zwei Übergabeplätze je Station | ergänzend berichtet, bindet kaum |
| Unsicherheit | `unsicherheit.yaml` | wie Basis | Vorlauf, Pickzeit, Quellboxwechsel und Fahrauftrag als gemessene Verteilung, 10 Seeds | Sensitivitätsanalyse |
| Kalibrierung | `kalibrierung.yaml` | 10 Produkte alle 840 s, dazu 4 im Abstand von 60 s ab 2 520 s | Anfangsbestand 14 | Parameterwahl V2 bis V4 |
| Validierung | `validierung_0911.yaml` | 3 Produkte gleichzeitig | keine (Bestand laut Snapshot 15:57) | V0 gegen den 09.11.2026 |

Alle Abschluss-Szenarien: feste Dauern aus `config/anlage.yaml`, eine Replikation (Seed 1), `max_laufzeit_s = 21 600` (6 h), `einschwingphase_s = 0`, Endkriterium „alle Anforderungen montiert und alle Boxen zurück“.

## 2. Entscheidungen und Begründungen

Die offenen Punkte aus dem Entwurf (alter Abschnitt 4) und aus dem Bauplan (`simulationskern.md`, Abschnitt 12, Punkte 8, 11, 14, 15, 16) sind so entschieden. Die Annahmen stehen in [annahmen-und-datenluecken.md](annahmen-und-datenluecken.md).

| Nr. | Frage | Entscheidung | Begründung |
|---|---|---|---|
| 1 | Bedarfsmenge gegen Bestand (L-11) | Anfangsbestand der Satzteile 800, 814, 811, 813, 831 je Szenario gleich der Zahl der Produkte (**A-21**); übrige Teile wie in der Anlage | Mit dem belegten Bestand (4 RASS1-Sätze) endet jeder Lauf mit 12 Produkten nach dem 4. Produkt im Materialmangel; der Vergleich würde dann Bestandsmangel statt Bündelungsregeln messen. Genau bedarfsdeckend heißt: kein Warten auf Bestand, aber auch kein „unendlicher“ Puffer. Die Mengenbilanz prüft das in jedem Lauf. |
| 2 | Bedarfseingang gegen Werkstückfreigabe | gleichzeitig, `freigabe_s = eingang_s` (A-16) | So lief es am 09.11.2026: Der Kommissionierauftrag entsteht praktisch mit dem Produktionsauftrag, das Werkstück wartet an RASS1 auf die Box (B-08). Folge: Jede Erstversorgung kommt nach dem Werkstück an; K5 ist nie null. Das gilt für alle Verfahren gleich. |
| 3 | Laufdauer und Endkriterium | alle Anforderungen montiert und alle Boxen zurück, höchstens 21 600 s | Im Basisfall enden alle Verfahren nach 9 600 bis 12 700 s; die Grenze lässt doppelten Spielraum und deckt die Bedarfsspitze (V1: 18 845 s). Erreicht ein Lauf die Grenze, weist er Restbedarf und Stillstand ohne Fortschritt aus. |
| 4 | Einschwingphase | 0 s | Endlicher Auftragsvorrat, leere Anlage am Start wie am 09.11.2026; ein eingeschwungener Zustand wird nicht gesucht. |
| 5 | Grundlast des Basisfalls | 720 s Zwischenankunftszeit | Kriterium vor den Läufen: Einzelversorgung soll den Engpass überlasten, eine Bündelung von zwei Sätzen je Box ihn tragen, damit die Bündelungsentscheidung überhaupt zählt. Kommissionierdauer je Produkt bei V1: 3 Chargen = 372 + 372 + 287 = 1 031 s (143 % bei 720 s); bei zwei Sätzen je Box 604 s (84 %). |
| 6 | Bedarfsspitze (Punkt 15) | die 6 Spitzenprodukte kommen zur Grundlast hinzu (**A-22**) | Stress 1 soll mehr Last bringen als Basis, nicht dieselbe Last anders verteilt. 6 Produkte in 150 s erzeugen 18 Anforderungen, die gleichzeitig um Kommissionierplatz, Boxen und Fahrzeuge konkurrieren. Beginn 2 880 s: nach 4 Produkten Grundlast, das System ist dann schon belegt. |
| 7 | Zweiter Stressfall | knappe Boxen mit 3 Boxen (**A-23**); knappe Übergabeplätze ergänzend | 3 Boxen binden in allen fünf Verfahren (Warten auf Box in K7 > 0). Ein Übergabeplatz je Station bindet bei Basislast kaum (Stationskapazität 28 s bei V0, sonst 0), weil Boxen vor der nächsten Lieferung geleert sind. Bei 2 Boxen verklemmt die Versorgung bei allen bündelnden Verfahren (Abschnitt 6.4). |
| 8 | Sensitivität (Punkte 6, 16) | Kommissionierzeitansatz (Vorlauf, Pickzeit, Quellboxwechsel) und Fahrauftrag als empirische Verteilung, 10 Seeds (**A-24**) | Der Kommissionierplatz ist der Engpass, und sein Vorlauf ist der unsicherste Zeitansatz (q10/q90 = 185/503 s nach Bereinigung). `fahrzeuge.hintransport_s` aus dem Entwurf ist durch `fahrauftrag_s` ersetzt, weil der Kern nur diesen nutzt (A-07). Die Bereinigungsentscheidung zum Anfangsbestand (A-02) wird nicht variiert: Sie ist durch A-21 im Vergleich neutralisiert. |
| 9 | Zufahrt Lager → RASS1 | 0 s (**A-20**) | Nicht gemessen (#20). Jede Erstversorgung braucht mindestens 468 s; ob das Werkstück 0 oder einige Sekunden nach der Freigabe an RASS1 ist, ändert kein Ergebnis. |
| 10 | Validierung von V0 | in AP5 (Team, 08.12.2026) | `arbeitspakete.md` und Zielsetzung T5 ordnen sie AP5 zu. |

## 3. Vergleichsregeln

- Jedes Verfahren (V0 bis V4) läuft in jedem Abschluss-Szenario.
- Innerhalb eines Szenarios sind Eingangsdaten, Abläufe, Ressourcen und Referenzregeln identisch. Es ändern sich nur das Verfahren und die ausgewiesenen Parameter.
- **Vorab erzeugte Verläufe:** `erzeuge_verlaeufe(szenario, seed)` erzeugt die Produktaufträge (Bedarfseingang, Freigabe) einmal je Seed und gibt sie allen Verfahren unverändert vor. Zufällige Dauern kommen aus einem eigenen Strom je Parameter (`"<seed>/<parameterpfad>"`); der n-te Fahrauftrag hat also in V0 bis V4 dieselbe Dauer. Die ersten 500 Werte je Strom legt der Runner in `results/<szenario>/verlauf_seed_<seed>.json` ab; ein Test zeigt, dass die Simulation genau diese Folge zieht.
- Der Hauptvergleich (Basis, Stress 1, Stress 2) verwendet feste Dauern und eine Replikation. Nur `unsicherheit` verwendet Verteilungen, mit 10 Replikationen, Streuung und gepaartem Vergleich je Seed.
- Parameter werden nur auf `kalibrierung` gewählt und für die Abschluss-Szenarien eingefroren (Abschnitt 5).
- Kennzahlen eines Laufs werden nur berichtet, wenn die unabhängige Prüfung keinen Verstoß meldet. Alle 107 Läufe von `python -m matsim.experimente alle` (36 Kalibrierung, 20 Hauptvergleich, 50 Sensitivität, 1 Validierung) bestehen die Prüfung.

## 4. Schema der Szenario-Dateien

Geprüft von `matsim.experimente.szenario.pruefe_szenario`.

| Schlüssel | Bedeutung |
|---|---|
| `schema_version` | derzeit 1 |
| `name`, `beschreibung` | eindeutiger Name, ein Satz |
| `zweck` | `abschlusspruefung`, `parameterwahl` oder `validierung` |
| `laufzeit.max_laufzeit_s` | harte Obergrenze der Simulationszeit |
| `laufzeit.einschwingphase_s` | von Zeitkennzahlen ausgeschlossene Anfangsphase |
| `laufzeit.endkriterium` | Bedingung für das reguläre Ende |
| `replikationen.anzahl`, `replikationen.seeds` | Seeds, paarweise verschieden, Anzahl muss passen |
| `bedarf.muster` | `gleichmaessig` (Produkt k bei (k − 1) × `zwischenankunft_s`) oder `spitze` (zusätzlich `spitze.produkte` ab `spitze.beginn_s` im Abstand `spitze.zwischenankunft_s`) |
| `bedarf.produkte`, `bedarf.zwischenankunft_s` | ganze Zahl ≥ 1, Sekunden ≥ 0 |
| `zeiten.modus` | `fest` oder `verteilung`; bei `verteilung` die Liste `verteilt` der Parameterpfade |
| `anlage_abweichungen` | Punktpfade aus `config/anlage.yaml` mit abweichendem Wert (werden dort als Annahme gekennzeichnet) |
| `verfahren`, `verfahren_parameter` | Kurznamen und Parameter je Verfahren |

## 5. Parameterwahl (#14)

**Kriterium, vor den Läufen festgelegt** (`matsim.experimente.kalibrierung`, nach der Zielhierarchie in [zielsetzung.md](zielsetzung.md), Abschnitt 5.2): nur Läufe ohne Prüfverstoß und mit regulärem Ende; kleinste mittlere materialbedingte Montageverzögerung K5; als gleichwertig gilt, was höchstens 5 % (mindestens 10 s) darüber liegt; darunter die wenigsten Transporte K1, dann die kürzere mittlere Bereitstellung K4.

**Raster:** V2 Füllschwelle 2/4/6/8 Positionen × Höchstwartezeit 300/600/900/1 200/1 800 s; V3 Höchstwartezeit 60 bis 900 s, Vorlauf 468 s allein und kombiniert; V4 Höchstwartezeit 600 bis 3 600 s. 36 Läufe, alle ohne Verstoß.

| Verfahren | Gewählt | K5 Ø | K1 | Bemerkung |
|---|---|---|---|---|
| V2 | `fuellschwelle_positionen: 8`, `hoechstwartezeit_s: 1200` | 616 s | 17 | bester Wert 597 s (8/900) hat 18 Transporte |
| V3 | `max_wartezeit_s: 900` | 597 s | 18 | Dringlichkeit über `vorlauf_s` greift nie, weil der Bedarfszeitpunkt bei gleichzeitiger Freigabe immer schon erreicht ist (Entscheidung 2) |
| V4 | `hoechstwartezeit_s: 900` | 515 s | 22 | 900 und 1 200 s identisch; 1 800 s (Entwurf AP4) liegt mit 547 s knapp über der 5-%-Grenze |
| V0, V1 | ohne Parameter | 602 / 1 377 s | 18 / 42 | Bezug |

Die Werte stehen in allen Abschluss-Szenarien unter `verfahren_parameter`. `python -m matsim.experimente kalibrierung` endet mit Exitcode 1, wenn die Szenario-Dateien von der Wahl abweichen.

## 6. Ergebnisse

Tabellen: `data/processed/ergebnisse_*.csv`. Diagramme und Lesart: [notebooks/05_auswertung.ipynb](../notebooks/05_auswertung.ipynb).

### 6.1 Hauptvergleich (feste Dauern)

| Szenario | Verfahren | K1 Transporte | K3 Box | K4 Ø s | K5 Ø s | K8 verpasst | Laufende s |
|---|---|---|---|---|---|---|---|
| Basis | V0 | 20 | 0,38 | 1 266 | 551 | 135 | 10 165 |
| Basis | V1 | 36 | 0,21 | 2 522 | 859 | 221 | 12 685 |
| Basis | V2 | 18 | 0,42 | 1 757 | 636 | 156 | 9 925 |
| Basis | V3 | 18 | 0,42 | 1 457 | 536 | 126 | 9 625 |
| Basis | **V4** | 24 | 0,31 | **1 015** | **404** | **103** | 9 605 |
| Bedarfsspitze | V0 | 19 | 0,59 | 2 006 | 960 | 355 | 10 701 |
| Bedarfsspitze | V1 | 54 | 0,21 | 5 950 | 2 001 | 772 | 18 845 |
| Bedarfsspitze | V2 | 20 | 0,56 | 2 279 | 856 | 302 | 10 345 |
| Bedarfsspitze | V3 | 20 | 0,56 | 1 979 | 758 | 261 | 10 045 |
| Bedarfsspitze | **V4** | 23 | 0,49 | **1 564** | **634** | **231** | 10 001 |
| Knappe Boxen | V0 | 17 | 0,44 | 1 433 | 640 | 158 | 10 281 |
| Knappe Boxen | V1 | 36 | 0,21 | 2 522 | 859 | 221 | 12 685 |
| Knappe Boxen | V2 | 18 | 0,42 | 1 757 | 636 | 156 | 9 925 |
| Knappe Boxen | V3 | 18 | 0,42 | 1 457 | 536 | 126 | 9 625 |
| Knappe Boxen | **V4** | 24 | 0,31 | **1 028** | **407** | **103** | 9 745 |

Alle 20 Läufe (mit knappen Übergabeplätzen) enden über das Endkriterium, ohne Restbedarf (K6 = 0) und ohne Prüfverstoß. Die Wartezeit-Zerlegung geht für jeden Satz auf (Abweichung 0 s).

1. **V4 hat in jedem Szenario die kleinste materialbedingte Montageverzögerung, die kürzeste Bereitstellung und die wenigsten verpassten Bearbeitungsmöglichkeiten.** Gegenüber V0 (heutiges MES-Verhalten) sinkt K5 im Basisfall um 27 %, in der Bedarfsspitze um 34 %.
2. **Der Preis sind Transporte:** V4 fährt 20 % mehr als V0 und ein Drittel mehr als V2/V3. Kein Verfahren ist in beiden Zielen das beste (Zielkonflikt, Notebook Abschnitt 3).
3. **Einzelversorgung (V1) ist bei Last das schlechteste Verfahren:** Jede Charge kostet 264 s Vorlauf am Kommissionierplatz; viele kleine Chargen stauen sich dort und binden Boxen (K7: Kommissionierung und Box).
4. **V2 und V3 bündeln am stärksten, verzögern aber jeden Satz** (K5 > 0 für 36 von 36): Ihr Warten auf Füllschwelle oder Frist ist auch dann wirksam, wenn der Kommissionierplatz frei wäre. V4 wartet nur, solange der Platz ohnehin belegt ist.

### 6.2 Sensitivität (10 Replikationen, gemessene Verteilungen)

| Verfahren | K5 Ø s (Mittel ± SD) | Differenz zu V0, Mittel [95-%-KI] | besser als V0 | K1 Mittel |
|---|---|---|---|---|
| V0 | 685 ± 63 | – | – | 16,9 |
| V1 | 1 328 ± 135 | +643 [+572; +715] | 0 von 10 | 36,0 |
| V2 | 788 ± 86 | +103 [+73; +132] | 0 von 10 | 18,0 |
| V3 | 688 ± 87 | +3 [−28; +34] | 5 von 10 | 18,0 |
| V4 | 622 ± 84 | **−63 [−95; −32]** | 9 von 10 | 21,3 |

Die Rangfolge aus dem Hauptvergleich bleibt erhalten; der Vorteil von V4 bei K5 ist auch unter Streuung gesichert. Bei der Bereitstellungszeit K4 ist V4 unter Streuung nicht mehr sicher besser als V0 (Differenz +12 s, Intervall schließt null ein). V3 ist mit V0 gleichauf. Mit Verteilungen werden alle Verfahren langsamer, weil die Vorlaufverteilung rechtsschief ist.

### 6.3 Validierung von V0 gegen den 09.11.2026

| Station | Ablieferung Modell | Nachrechnung mit Tageswerten | Beobachtet | Sätze in der Box |
|---|---|---|---|---|
| RASS1 | 560 s | 692 s | 767 s (15:17:47) | 3 |
| RASS2 | 1 120 s | 1 590 s | 1 798 s (15:34:58) | 3 |
| RASS3 | 1 611 s | 2 369 s | 2 409 s (15:45:09) | 3 |

Nullpunkt: Anlage des Kommissionierauftrags 9177, rund 15:05:00 (±30 s). **Reihenfolge:** stimmt (je Station eine Box mit allen drei Sätzen, RASS1 → RASS2 → RASS3, der nächste Auftrag erst nach der vorherigen Ablieferung, Montage kurz nach der Ablieferung). **Größenordnung:** Das Modell ist mit Medianwerten um 27 bis 38 % schneller. Die Nachrechnung mit den Tageswerten der drei Aufträge (Vorlauf 240/386/269 s, 3/4/3 Quellboxen, 81 s Warten auf das Fahrzeug, Fahraufträge 109/113/109 s) erklärt den größten Teil; der Rest bei RASS2 kommt von Quellboxwechseln von rund 120 s statt 62 s. Nicht nachgebildet wird die Montagereihenfolge an RASS1 (beobachtet 9178/2 zuerst), weil die einzelnen Auslagerzeiten nicht im Repo belegt sind. Bewertung: Das Modell gibt die Abfolge des MES-Verhaltens wieder und unterschätzt die Dauern am Kommissionierplatz eher; das spricht nicht gegen, sondern für den Befund „Kommissionierplatz ist der Engpass“. Code: `matsim.experimente.validierung`.

### 6.4 Ergänzende Analysen (nicht Teil der Abschlussprüfung)

- **Lastabhängigkeit** (Basisfall, Zwischenankunftszeit 300 bis 1 440 s): Bei schwacher Last (≥ 1 080 s) versorgen V1 und V4 gleich gut und am besten, V0, V2 und V3 verzögern durch Warten. Mit steigender Last fällt V1 zurück, V4 bündelt von selbst stärker. V4 ist in keinem Lastpunkt schlechter als das jeweils beste andere Verfahren.
- **Grenzfall 2 Boxen:** V0, V2, V3 und V4 verklemmen: Beide Boxen stehen mit Sätzen für RASS2/RASS3 an Stationen, deren Werkstücke erst RASS1 brauchen – dafür ist keine Box mehr frei. Danach kreisen nur noch Werkstücke (Stillstand ohne Fortschritt ab 3 500 bis 4 900 s), der Restbedarf wird ausgewiesen. Nur V1 kommt durch.

## 7. Handlungsempfehlung mit Gültigkeitsbedingungen

**Empfehlung:** V4 (engpassabhängige Bündelung) mit `hoechstwartezeit_s` zwischen 900 und 1 200 s. Es senkt die materialbedingte Montageverzögerung gegenüber dem heutigen Verhalten (V0) in allen untersuchten Fällen und braucht keinen lastabhängig eingestellten Schwellwert.

**Gültig, solange:**
- der Kommissionierplatz der Engpass ist (eine Charge zur Zeit, Vorlauf je Charge in der Größenordnung von Minuten, A-04, A-11);
- mindestens 3 freie Transportboxen zur Verfügung stehen (bei 2 Boxen verklemmt jede bündelnde Regel);
- rund 20 % mehr Transporte als bei V0 tragbar sind (2 Fahrzeuge waren in keinem Lauf ein Engpass: Warten auf Transport höchstens 200 s Summe);
- die Referenzregeln gelten, die bis zum Referenzpaket als Annahmen gesetzt sind (A-12 bis A-16).

**Nicht vorzuziehen:**
- V1 bei Last: Der Vorlauf je Charge macht Einzelversorgung zum langsamsten Verfahren.
- V2/V3, wenn Transporte nicht knapp sind: Sie sparen gegenüber V4 sechs Transporte, verzögern aber jeden Satz.
- Wenn Transporte das knappste Gut sind (z. B. nur ein Fahrzeug, lange Fahrwege), ist V2 mit Füllschwelle 8 und 1 200 s die Alternative; das wurde hier nicht variiert.

**Außerhalb der Bündelungsregel:** Weil die Freigabe gleichzeitig mit dem Bedarf kommt (B-08), ist jede Erstversorgung später als das Werkstück. Ein Kommissionierauftrag, der vor der Werkstückfreigabe entsteht, würde K5 für alle Verfahren senken; das liegt außerhalb der hier betrachteten Entscheidung.

## 8. Ergebnisablage

`results/<szenario>/<verfahren>/seed_<seed>/` mit `ereignisse.csv`, `kennzahlen.json` und `pruefbericht.json`, je Szenario `verlauf_seed_<seed>.json` und `uebersicht.csv`. Der Ordner `results/` wird nicht versioniert. Die kleinen Ergebnistabellen liegen versioniert in `data/processed/` (`ergebnisse_hauptvergleich.csv`, `ergebnisse_kalibrierung.csv`, `ergebnisse_sensitivitaet.csv`, `ergebnisse_sensitivitaet_laeufe.csv`, `ergebnisse_validierung_0911.csv`), erzeugt von `python -m matsim.experimente alle`.
