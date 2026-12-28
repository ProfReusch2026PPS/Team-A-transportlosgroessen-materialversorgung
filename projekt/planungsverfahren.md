# Planungsverfahren

Verantwortlich: AP2 (Steckbriefe, Einordnung), AP4 (Umsetzung). V0 bis V4 sind umgesetzt; K3 ist als V4 bestätigt. Die folgende Kalibrierung gehört zum [früheren statischen Vergleich](ap5-ergebnisse.md). Für die dynamische Auswertung gelten die [AP5-Versuchseinstellungen](ap5-versuchsplan-dynamisch.md), insbesondere die halbe Box als V2-Schwelle und die 60-Minuten-Frist von V4.

## 1. Einordnung

Die Entscheidung über die Anzahl gemeinsam gelieferter Materialsätze ist eine Losgrößenentscheidung für den innerbetrieblichen Transport. Die Lehrunterlagen liefern dafür drei Bezüge:

- **Materialbereitstellung:** Sie entscheidet, wann, wo und in welcher Menge Material an der Verbrauchsstelle verfügbar ist (Kapitel 11 der Lehrunterlagen, Datei `11-produktionslogistik-materialfluss-und-synchrones-produktionssystem.md`, Abschnitt „Materialbereitstellung“). Einzelversorgung entspricht einer bedarfssynchronen Bereitstellung mit geringen Puffern, Bündelung nähert sich einem Routenzug, dessen Takt zur Verbrauchsrate passen muss. Die Einordnung von JIT und bedarfssynchroner Versorgung stützt sich dort auf [Schönsleben 2024, S. 293-334].
- **Losgröße:** Lot-for-Lot hält den Bestand niedrig und erzeugt viele Vorgänge; feste Lose sind einfach, aber nicht bedarfsgerecht (Kapitel 04 der Lehrunterlagen, Datei `04-produktionsbedarfs-und-mengenplanung.md`, Abschnitt „Losgrößenverfahren“, mit Verweis auf [Schuh/Stich 2012a, S. 215-216]). V1 ist das Gegenstück zu Lot-for-Lot, V2 das zu einer festen Losgröße.
- **Zielkonflikte:** Große Lose senken Wechselkosten, erhöhen aber Bestand (Nr. 14) und verschlechtern Reaktionsfähigkeit und Durchlaufzeit (Nr. 15); hohe Auslastung erzeugt Warteschlangen (Nr. 16); Bestand schützt die termingerechte Bereitstellung (Nr. 7) (Kapitel 13 der Lehrunterlagen, Datei `13-hannoveraner-lieferkettenmodell-und-logistische-zielkonflikte.md`, Abschnitt „Die 19 zentralen PPS-Zielkonflikte“; Seitenanker dort: Nr. 6-8 [Schmidt/Nyhuis 2021, S. 115-124], Nr. 14-16 [Schmidt/Nyhuis 2021, S. 141-151]).

Übertragung auf unser Problem: Der „Auftragswechsel“ ist der Transport, der „Bestand“ ist Material, das in einer wartenden Box oder am Übergabeplatz gebunden ist, die „Logistikleistung“ ist die Zeit bis zur Materialbereitstellung. Diese Übertragung ist unsere Auslegung und in der Hausarbeit zu begründen.

Zwei weitere Bezüge sind für alle Verfahren bindend:

- **Reservierung:** Physisch vorhandenes Material ist nicht automatisch frei verfügbar; reservierter Bestand, der als frei behandelt wird, erzeugt Scheindeckung und spätere Fehlteile (Kapitel 04 der Lehrunterlagen, Datei `04-produktionsbedarfs-und-mengenplanung.md`, Abschnitt „Dispositives Konto und Reservierung“, mit [Scheer 2025, S. 97-99]).
- **Zuordnung:** Bei der Losbildung geht ohne Zusatzbeziehung verloren, welcher Bedarf welches Los verursacht hat (Kapitel 04 der Lehrunterlagen, Datei `04-produktionsbedarfs-und-mengenplanung.md`, Abschnitt „Bedarfsverfolgung und Pegging“, mit [Scheer 2025, S. 99-106]). Deshalb bleibt jeder Satz in der Charge seiner Anforderung zugeordnet.

Die Referenzregeln sind nicht Gegenstand des Vergleichs. Für ihre Einordnung dienen Kapitel 05 der Lehrunterlagen, Datei `05-eigenfertigungsplanung-und-steuerung.md`, Abschnitte „Vertiefung: Verfügbarkeitsprüfung und Fehlteile“ (Materialzustände frei, reserviert, unterwegs, fehlend), „Vertiefung: Auftragsfreigabe als WIP-Regelkreis“ und „Vertiefung: Reihenfolgeregeln richtig interpretieren“ (mit [Lödding 2016, S. 507-523]).

## 2. Entscheidungsmodell

| Element | Festlegung |
|---|---|
| Entscheidungsgrößen | je Planungsanlass: welche offenen Sätze bilden jetzt eine Charge, und ab wann darf sie bereitgestellt und versendet werden |
| Ziele | geringer Transportaufwand, kurze Zeit bis zur Materialbereitstellung, geringe materialbedingte Montageverzögerung; Zielhierarchie in [zielsetzung.md](zielsetzung.md), Abschnitt 5.2: Restriktionen einhalten, dann geringe materialbedingte Montageverzögerung, dann geringer Transportaufwand |
| Nebenbedingungen | nur vollständige Sätze; höchstens 8 Boxpositionen; nur Sätze einer Station je Charge (A-06); nur freier, nicht reservierter Bestand; freie Box erforderlich; Satz bleibt seiner Anforderung zugeordnet |
| Entscheidungshorizont | der zum Anlass bekannte Zustand; keine Vorschau auf künftige Bedarfe |
| Modellgrenze | Produktionsabschnitt RASS1 bis RASS3; Referenzregeln fest |

## 3. Steckbriefe

Schema nach Kapitel 13 der Lehrunterlagen, Datei `13-hannoveraner-lieferkettenmodell-und-logistische-zielkonflikte.md`, Abschnitt „Aufgabensteckbrief als Lernschema“ (dort mit [Schmidt/Nyhuis 2021, S. 165-208]): Aufgabe, Eingaben, Ergebnis, Verfahren, Zielkonflikt, Rückkopplung.

### V0 Referenz (beobachtetes MES-Verhalten)

| Feld | Inhalt |
|---|---|
| Aufgabe | den Ablauf vom 09.11.2026 nachbilden, um das Modell zu validieren |
| Eingaben | offene Sätze je Station, freie Box |
| Ergebnis | je Station eine Charge mit allen offenen Sätzen; nächste Station erst nach Ablieferung der vorherigen Box |
| Verfahren | feste Stationsfolge RASS1, RASS2, RASS3, zyklisch |
| Zielkonflikt | wenige Transporte, aber spätere Stationen warten lange (erste Montage RASS3 rund 36 Minuten nach dem Auslagern) |
| Rückkopplung | Abweichung der simulierten von den beobachteten Zeitpunkten |

Umgesetzte Regel (`V0Referenz` in `src/matsim/regeln/verfahren.py`), je Planungsaufruf:

1. Warten, solange eine gebundene Charge noch nicht abgeliefert ist (`zusatz["chargen_in_versorgung"] > 0`, siehe [logikstruktur.md](logikstruktur.md), Abschnitt 4) oder keine Box frei ist.
2. Sonst die Stationen zyklisch durchsuchen, beginnend bei der Station nach der zuletzt bedienten. Bedient wird die erste Station mit mindestens einem versorgbaren Satz.
3. Die Box mit den offenen Sätzen dieser Station in Eingangsfolge füllen, solange Boxpositionen und freier Bestand den vollständigen Satz decken. Ein Satz ohne Bestand wird übersprungen.
4. Passen nicht alle Sätze in die Box, bleibt der Rest offen und kommt in der nächsten Runde an die Reihe (A-17).
5. Höchstens eine Charge je Aufruf, Versand sofort. V0 meldet keine Wartefrist an.

Parameter: `stationsfolge` (optional; ohne Angabe RASS1, RASS2, RASS3). Am Referenzfall mit je drei Sätzen je Station ergibt die Regel drei Chargen in der beobachteten Folge (Test `test_ablauf_09_11_je_station_eine_box_nacheinander`).

Was das MES tut, wenn mehr als 8 Positionen offen sind, ist aus einem Ablauf mit drei Produkten nicht ableitbar. Die historischen Auftragsgrößen enden bei 8 Positionen (B-15). Diese Lücke schließt die Annahme A-17; ebenso ist die Wiederaufnahme bei RASS1 nach RASS3 nicht beobachtet.

### V1 Einzelversorgung

| Feld | Inhalt |
|---|---|
| Aufgabe | jeden vollständigen Satz frühestmöglich versorgen |
| Eingaben | offene Sätze in Eingangsfolge, freier Bestand, freie Box |
| Ergebnis | je Satz eine Charge mit sofortigem Versand |
| Verfahren | Lot-for-Lot in Eingangsfolge |
| Zielkonflikt | kürzeste Bündelungswartezeit gegen höchste Transportzahl, höchsten Boxbedarf und geringste Boxauslastung |
| Rückkopplung | Transportzahl, Boxauslastung, Warten auf Box und Fahrzeug |

### V2 Füllschwelle

| Feld | Inhalt |
|---|---|
| Aufgabe | Sätze einer Station sammeln, bis eine festgelegte Füllschwelle erreicht ist |
| Eingaben | offene Sätze je Station, Füllschwelle in Positionen, freier Bestand, freie Box |
| Ergebnis | Charge, sobald die Schwelle erreicht ist |
| Verfahren | feste Losgröße in Boxpositionen |
| Zielkonflikt | hohe Boxauslastung und wenige Transporte gegen Bündelungswarten bei schwachem Bedarf |
| Rückkopplung | Bündelungswartezeit, Boxauslastung, verpasste Bearbeitungsmöglichkeiten |

**Restbedarfsregel (festgelegt):** Unterhalb der Schwelle wird eine Box trotzdem versendet, sobald ihr ältester Satz `hoechstwartezeit_s` lang offen ist. V2 meldet diesen Zeitpunkt über `naechste_wartefrist` an, damit die Simulation die Station dann erneut plant. So bleibt kein Restbedarf dauerhaft liegen.

- Die Regel braucht nur die Eingangszeit der Sätze, die jeder Planungszustand enthält.
- Die Bedingung „Bedarfsende des Szenarios“ ist bewusst nicht umgesetzt. Sie bräuchte einen neuen `zusatz`-Schlüssel und damit eine Änderung der Schnittstelle S2 mit AP3. Die Höchstwartezeit deckt das Bedarfsende mit ab, weil auch der letzte Restbedarf spätestens nach dieser Frist versendet wird.
- Abgrenzung zu V3: Bei V2 bestimmt die Füllschwelle die Charge, die Frist ist ein Sicherheitsnetz. Der ursprüngliche Entwurf setzte 600 s gegenüber 300 s bei V3. Im AP5-Abschlussvergleich ergab die unabhängige Parameterwahl für beide 1.500 s; bei Schwelle acht sind die beiden wirksamen Auslösebedingungen dann gleich.

Umgesetzt in `V2Fuellschwelle` (#35); der Parameter steht seit #43 in allen Szenarien.

### V3 Wartezeit oder Dringlichkeit

| Feld | Inhalt |
|---|---|
| Aufgabe | bündeln, aber spätestens nach einer maximalen Wartezeit oder bei erreichter Dringlichkeitsgrenze versenden |
| Eingaben | offene Sätze mit Eingangszeit und Bedarfszeitpunkt, freier Bestand, freie Box |
| Ergebnis | Charge mit allen bis dahin offenen Sätzen der Station |
| Verfahren | Zeitschranke je ältestem Satz oder Dringlichkeit aus dem Produktionsbedarf |
| Zielkonflikt | begrenzte Versorgungszeit gegen schwankende Boxauslastung |
| Rückkopplung | Zeit bis zur Materialbereitstellung, materialbedingte Montageverzögerung |

Die Dringlichkeitsgrenze ist aus dem Produktionsbedarf abgeleitet: Ein Satz ist fällig bei `bedarfszeitpunkt_s - vorlauf_s`. Frei gesetzte Dringlichkeitspunkte sind nicht zulässig.

**Bedarfszeitpunkt (festgelegt, mit AP3 abgestimmt über `simulationskern.md`, Punkt 9):** `Anforderung.bedarfszeitpunkt_s` ist die geplante Ankunft des Werkstücks an der Station, wenn es nirgends warten müsste: Freigabe + Auslagern + Zufahrt + Belegung der Vorgängerstationen + Bandsegmente (`simulationskern.md`, Abschnitt 5). Er ist ein fester Plantermin und ändert sich nicht, wenn das Werkstück unterwegs warten muss. Damit lassen sich Verletzungen fester Plantermine getrennt ausweisen. Eine laufend aktualisierte Ankunftsprognose braucht V3 nicht, ein neuer `zusatz`-Schlüssel ist dafür nicht nötig (#11).

**Vorlauf:** `vorlauf_s` deckt Kommissionierung und Hintransport eines Satzes ab und wird aus `config/anlage.yaml` abgeleitet:

`vorlauf_s = kommissionierplatz.vorlauf_s + Teile × pickzeit_je_teil_s + (quellboxen_je_auftrag − 1) × quellboxwechsel_s + fahrzeuge.fahrauftrag_s`

Für einen Satz mit zwei Teilen ergibt das 264 + 2 × 23 + 1 × 62 + 96 = 468 s. Wartezeiten auf Kommissionierplatz, Box oder Fahrzeug sind nicht enthalten. Die Kalibrierung (#14) hat die Dringlichkeitsvariante mit diesem Vorlauf nicht gewählt; der Abschlussvergleich verwendet `max_wartezeit_s` ohne `vorlauf_s`.

**Parameter:** `max_wartezeit_s` (> 0), `vorlauf_s` (≥ 0) oder beide; sind beide gesetzt, gilt die zuerst erreichte Grenze. Die Abschlussszenarien verwenden `max_wartezeit_s: 1500`.

### V4 Engpassabhängige Bündelung (Kandidat K3, vom Team bestätigt)

Drei Kandidaten standen zur Wahl. AP4 hat K3 umgesetzt; das Team hat K3 am 07.12.2026 als V4 bestätigt (Issue #12).

| Kandidat | Idee | Begründung | Risiko |
|---|---|---|---|
| K1 Bedarfsgekoppelte Füllschwelle (in V2) | Die Schwelle ist nicht fest, sondern richtet sich nach den Werkstücken, die bis zur nächsten möglichen Lieferung an der Station erwartet werden | Eine feste Schwelle wartet bei schwachem Bedarf zu lange und versendet bei starkem Bedarf zu früh. Die Kopplung an den Bedarf folgt dem Gedanken, dass der Versorgungstakt zur Verbrauchsrate passen muss (Kapitel 11, Abschnitt „Materialbereitstellung“) | braucht eine belastbare, laufend aktualisierte Vorschau auf Werkstückankünfte, also einen neuen `zusatz`-Schlüssel (Änderung an S2, #11) |
| K2 Rückwärtsterminierte Dringlichkeit mit Auffüllen (in V3) | Versandzeitpunkt = spätester Zeitpunkt, zu dem der dringendste Satz noch rechtzeitig vor seinem Werkstück ankommt; bis dahin wird die Box mit weiteren Sätzen derselben Station aufgefüllt | nutzt die Wartezeit, die ohnehin unschädlich ist, zum Bündeln; trennt unschädliches von schädlichem Bündelungswarten | empfindlich gegen unsichere Transport- und Kommissionierzeiten; braucht einen Sicherheitszuschlag und den späteren Versand (`simulationskern.md`, Abschnitt 12, Punkt 13) |
| **K3 Engpassabhängige Bündelung (in V3), umgesetzt** | Bei freier Versorgungskapazität einzeln oder klein liefern, bei belegtem Engpass stärker bündeln | Bündeln lohnt sich dort, wo Transport- und Boxkapazität der Engpass ist; ohne Engpass verzögert es nur (Zielkonflikt Nr. 15 und 16) | Umschaltregel braucht einen Engpass, der sich im Planungszustand erkennen lässt |

**Warum K3:**

- **Der Engpass ist bekannt und im Planungszustand sichtbar.** Der Kommissionierplatz bearbeitet eine Charge zur Zeit (A-04), jede Charge belegt ihn zusätzlich zu den Picks mit 264 s Vorlauf (A-11). Im AP3-Prototyp ist er im Basisfall etwa vierfach überlastet (`simulationskern.md`, Abschnitt 12, Punkt 10). `freie_kommissionierplaetze` steht schon im Planungszustand; K3 braucht keine Änderung an S2.
- **Die Enumeration zeigt den Hebel.** Warten ist nur so lange unschädlich, wie der Platz ohnehin belegt ist (Abschnitt 4, Befund 3). V2 und V3 erreichen die optimale Aufteilung, aber erst zur Frist.
- **K1 und K2 tragen mehr Risiko.** K1 hängt an einer aktualisierten Ankunftsprognose (#11), K2 an unsicheren Zeitansätzen und einem Sicherheitszuschlag.

| Feld | Inhalt |
|---|---|
| Aufgabe | bündeln, solange der Engpass belegt ist, und bei freiem Engpass sofort versorgen |
| Eingaben | offene Sätze mit Eingangszeit und Bedarfszeitpunkt, freier Bestand, freie Box, freie Kommissionierplätze |
| Ergebnis | bei freiem Platz eine Charge mit allen offenen Sätzen der dringendsten Station, soweit sie in eine Box passen; sonst Warten |
| Verfahren | V3 mit zustandsabhängiger Zeitschranke: null bei freiem Platz, bis zur Freigabe bei belegtem Platz, höchstens `hoechstwartezeit_s` |
| Zielkonflikt | kurze Zeit bis zur Materialbereitstellung und wenige Kommissionieraufträge bei Last gegen mehr Transporte bei schwacher Last |
| Rückkopplung | Belegung des Kommissionierplatzes, Zeit bis zur Materialbereitstellung, Transportzahl |

Umgesetzte Regel (`V4EngpassBuendelung` in `src/matsim/regeln/verfahren.py`), je Planungsaufruf:

1. Ohne freie Box wird gewartet.
2. Stationen und Sätze werden nach Dringlichkeit geordnet: erst Sätze, die die Höchstwartezeit erreicht haben, dann frühester Bedarfszeitpunkt, dann Eingang, dann Identität.
3. Je Station wird eine Box in dieser Folge gefüllt, solange Boxpositionen und freier Bestand den vollständigen Satz decken.
4. Gebunden wird, wenn ein Kommissionierplatz frei ist (je freiem Platz höchstens eine Charge, für die dringendste Station) oder ein Satz der Box seit `hoechstwartezeit_s` offen ist. Sonst wartet die Station.
5. Versand sofort. Den Neuaufruf bei Freigabe des Platzes löst die Simulation mit dem Anlass „Kapazität frei“ aus.

**Restbedarfsregel:** Die Freigabe des Platzes kommt nach jeder Kommissionierung; ein offener Satz wird also spätestens dann gebunden. Als Sicherheitsnetz meldet V4 über `naechste_wartefrist` den Zeitpunkt an, zu dem der älteste Satz `hoechstwartezeit_s` offen ist. Dann wird auch bei belegtem Platz gebunden.

**Wahl der Höchstwartezeit:** Sie muss deutlich über der Belegung des Platzes durch eine Charge liegen (bis 264 + 8 × 23 + 62 = 510 s). Sonst greift die Restbedarfsregel bei Last ständig, und V4 stellt wie V1 kleine Chargen in die Warteschlange. Im Vorab-Vergleich (`notebooks/04_v4_vorabvergleich.ipynb`) war 600 s zu knapp, 1 800 s bei allen drei Lasten am besten. Auf `kalibrierung` (#14) gewählt: 1 200 s. Die Fristen 1 200, 1 800, 2 400 und 3 600 s waren dort gleichwertig, es gilt die kürzeste. Die Enumeration in Abschnitt 4 rechnet mit den eingefrorenen 1 200 s; das Ergebnis von V4 ist dort dasselbe wie mit 1 800 s.

**Vorab-Vergleich im Simulationskern** (von Hand getrieben, weil die Laufsteuerung noch fehlt; 12 Produkte, feste Dauern, Bestand erhöht; keine Ergebnisse für die Abgabe): Mit `hoechstwartezeit_s = 1800` hat V4 bei 240 s, 480 s und 900 s Zwischenankunftszeit die kürzeste mittlere Bereitstellung (1 479, 1 130 und 991 s; V0: 1 816, 1 410 und 1 150 s) und die wenigsten Weiterfahrten. Weniger Transporte braucht nur V0 bei schwächerer Last.

**Abgrenzung:** Gegenüber V3 wartet V4 nicht auf eine feste Frist, wenn der Platz frei ist. Gegenüber V1 bindet V4 bei belegtem Platz keine Chargen, die nur in der Warteschlange stünden. Gegenüber V0 wartet V4 nicht auf die Ablieferung der vorherigen Box und bedient Stationen nach Dringlichkeit statt reihum.

## 4. Enumeration eines kleinen Falls

Umgesetzt in `src/matsim/regeln/enumeration.py` (Tests: `tests/test_regeln_enumeration.py`), Auswertung in `notebooks/04_regeln_enumeration.ipynb` (#13).

- **Entscheidungshorizont:** genau eine Entscheidung zum Zeitpunkt 0 s mit allen offenen Sätzen; künftige Bedarfe sind unbekannt. Wartende Verfahren werden über ihre Wartefristen und die Freigabe des Kommissionierplatzes weitergeführt, bis alle Sätze gebunden sind.
- **Zielgrößen:** Zahl der Transporte (Boxen) sowie mittlere und größte Bereitstellungszeit der Sätze ab der Entscheidung, im Bewertungsmodell mit einem Kommissionierplatz (A-04), der Belegungsformel aus A-11 und `hintransport_s`.
- **Alternativen:** alle Mengenpartitionen der Sätze je Station, die `pruefe_charge` bestehen, in jeder Kommissionierreihenfolge.
- **Parameter:** V2 bis V4 mit den eingefrorenen Werten aus Abschnitt 5, wie im Simulationsvergleich. Bis zum 10.12.2026 stand hier eine Rechnung mit Beispielwerten (V2 600 s, V3 300 s, V4 1 800 s); damals erreichten V2 und V3 in Fall 2 das Optimum.

| | Fall 1 | Fall 2 | Fall 1 ohne Vorlauf |
|---|---|---|---|
| Sätze | 3 × RASS1, 2 × RASS3 | 5 × RASS1, 1 × RASS3 | wie Fall 1 |
| Aufteilungen / Alternativen | 10 / 242 | 51 / 2 610 | 10 / 242 |
| Optimum (Transporte, Ø s) | 2, 718 | 3, 798 | Zielkonflikt: 2, 259 bis 5, 227 |
| V1 | 5, 1 161 | 6, 1 390 | 5, 245 |
| V2 (Schwelle 8, Frist 1 500 s) | 2, 2 098 | 3, 1 098 | 2, 1 666 |
| V3 (Frist 1 500 s) | 2, 2 098 | 3, 1 098 | 2, 1 666 |
| V4 (Höchstwartezeit 1 200 s) | 2, 718 | 3, 798 | 2, 286 |

Befunde:

1. Mit den gemessenen Zeiten gibt es im Kleinen keinen Zielkonflikt: Weil der Vorlauf je Kommissionierauftrag einmal anfällt, ist je Station eine Box zugleich die Lösung mit den wenigsten Transporten und der kürzesten Bereitstellungszeit.
2. V2 und V3 finden in Fall 1 die optimale Aufteilung, binden sie aber erst zur Frist von 1 500 s ab dem ältesten Satz.
3. Warten ist nur so lange unschädlich, wie der Kommissionierplatz ohnehin belegt ist. In Fall 2 ist er bis 510 s belegt; V2 und V3 warten bis zur Frist und verfehlen deshalb das Optimum bei gleicher Transportzahl. Darauf baut V4.
4. V4 erreicht in Fall 1 und Fall 2 das Optimum ohne Wartefrist.
5. Ohne Vorlauf entsteht ein Zielkonflikt zwischen Transportzahl und Bereitstellungszeit.

Ohne künftige Bedarfe kann Warten in der Enumeration keinen weiteren Satz in die Box bringen; sie bewertet nur Aufteilung und Zeitpunkt der vorhandenen Sätze. Eine optimale Einzelentscheidung beweist keinen insgesamt optimalen Ablauf; dafür ist der Simulationsvergleich (AP5) da. Annahmen der Enumeration: A-18 und A-19.

## 5. Parameter

Die Parameter von V2 bis V4 wurden auf dem Szenario `kalibrierung` gewählt (#14) und vor den Abschlussläufen eingefroren. Grundlage sind 40 Kandidaten auf einem getrennten 360-s-Bedarfstakt; gewählt wurde je Verfahren zuerst der vollständige Abschluss, dann die geringste mittlere materialbedingte Montageverzögerung (K5). Raster und Auswahlregel: [Versuchsplan](versuchsplan.md), Abschnitt 4; Begründung und Gleichstände: [AP5-Ergebnisbericht](ap5-ergebnisse.md), Abschnitt 1.

| Verfahren | Parameter | Wertebereich | Festgelegter Wert |
|---|---|---|---|
| V2 | `fuellschwelle_positionen` | 2 bis 8, je Station an der Satzgröße auszurichten | 8 |
| V2 | `hoechstwartezeit_s` (Restbedarfsregel) | > 0 s | 1 500 s |
| V3 | `max_wartezeit_s` | > 0 s | 1 500 s |
| V3 | `vorlauf_s` | ≥ 0 s, Richtwert 468 s je Satz mit zwei Teilen | nicht verwendet; die Dringlichkeitsvariante gewann die Kalibrierung nicht |
| V4 | `hoechstwartezeit_s` (Restbedarfsregel) | deutlich über der Belegung des Platzes durch eine Charge (bis 510 s) | 1 200 s |

V2 und V3 lösen mit diesen Werten gleich aus (volle Box oder 1 500 s); ihre übereinstimmenden Ergebnisse sind kein zweiter unabhängiger Nachweis. Parameterwahl und abschließende Prüfung erfolgten auf getrennten Szenarien.


## 6. Wissenschaftliche Belegzuordnung

Die folgenden Belege beziehen sich auf die bereits dokumentierten Projektentscheidungen und Ergebnisse. Massgeblich sind die Abschnitte 1 bis 5, die dort genannten lokalen Nachweise und die Implementierung in `src/matsim/regeln/verfahren.py`. Die folgenden Verweise sind keine neuen Projektergebnisse und keine Aenderung des Entscheidungsmodells. Vollstaendige bibliografische Angaben stehen in [literatur-ergaenzung.md](literatur-ergaenzung.md).

| Bestehender Projektinhalt | Lokaler Nachweis | Wissenschaftlicher Verweis | Belegart |
|---|---|---|---|
| Stationsbezogene Versorgung mit vollstaendigen Materialsaetzen | Abschnitte 1-2; `config/anlage.yaml` | [Schmid et al. 2024, PDF-S. 1-3]; [Simões et al. 2025, S. 7013]; [Liang et al. 2025, S. 887-888] | Fachliche Einordnung als Kitbereitstellung; konkrete Boxregeln lokal belegt |
| V0: beobachtete sequenzielle MES-Versorgung | Abschnitt 3, V0; MES-Befund B-08 | [Reinhardt et al. 2025a, S. 528-530]; [Reinhardt et al. 2025b, S. 564-565] | Methodik des Referenzvergleichs; V0 selbst folgt dem lokalen Ablauf |
| V1: Einzelversorgung, Eingangsfolge | Abschnitt 3, V1; Klasse `V1Einzelversorgung` | [Liang et al. 2025, S. 887-888]; [Peng et al. 2025, S. 19-21]; [Tappia et al. 2025, S. 495-498] | Vollstaendige Saetze und Vergleich kleiner Lose; FCFS-Analogie |
| V2: Fuellschwelle mit Hoechstwartezeit | Abschnitt 3, V2; Klasse `V2Fuellschwelle` | [Wei et al. 2023, S. 12-16]; [Zhang et al. 2026, S. 35-36]; [Peng et al. 2025, S. 19-21] | Mengen-/Zeit-Hybridprinzip und Buendelung; keine lokalen Grenzwerte |
| V3: volle Box oder Zeitgrenze, Bedarf minus Vorlauf | Abschnitt 3, V3; Klasse `V3WartezeitDringlichkeit` | [Wei et al. 2023, S. 12-16]; [Ralfs et al. 2025, S. 101-102]; [Tappia et al. 2025, S. 495-498]; [Puka et al. 2025, S. 13-16] | Zeitgrenzen, Bedarfsvorschau und Zeitunsicherheit |
| V4: engpassabhaengige Buendelung bei freiem Kommissionierplatz oder Hoechstwartezeit | Abschnitt 3, V4; Klasse `V4EngpassBuendelung`; Teamentscheidung K3 | [Prabhu et al. 2024, S. 51-52]; [Prabhu et al. 2025, S. 461, 465]; [Simões et al. 2025, S. 7028-7034]; [Gianassi et al. 2025, S. 649-650] | Analogie zu engpassbezogener Freigabe; V4 ist keine publizierte PFB-/CONWIP-Regel |
| Ereignisbezogene Aufrufe der fest gewaehlten Regel | Abschnitt 3; `projekt/logikstruktur.md` | [Marques et al. 2025, PDF-S. 11-12]; [Tappia et al. 2025, S. 495-498] | Relevanz zeitnaher Zustandsinformation; kein Nachweis fuer die konkreten Ausloeser |
| Enumeration und dokumentierte Ergebnisse der Kleinfaelle | Abschnitt 4; `src/matsim/regeln/enumeration.py`; `notebooks/04_regeln_enumeration.ipynb` | [Liang et al. 2025, S. 897-898]; [Wei et al. 2023, S. 12-16] | Literatur zur gemeinsamen Bewertung von Versorgung und Ressourcen; konkrete Optima und Zahlen sind ausschliesslich lokale Ergebnisse |
| Vorhandene Zielgroessen K1 bis K9 | Abschnitt 2; `projekt/kennzahlen.md` | [Schmid et al. 2024, PDF-S. 15-17]; [Peng et al. 2025, S. 19-21]; [Lödding et al. 2025, S. 2298-2299]; [Völker/Mönch 2027, S. 94-95, 108-110, online 2026]; [Tiacci 2024, PDF-S. 10-14]; [Castiglione et al. 2025, S. 515-518]; [Pihnastyi et al. 2025, S. 17-19] | Literaturbezug der mehrdimensionalen Bewertung, keine neue Kennzahl oder Zielgewichtung |
| Vorhandener Versuchsplan, feste Dauern sowie Replikationen bei Zufallsdauern | `projekt/versuchsplan.md`, Abschnitt 2 | [Law 2023, S. 1487-1495]; [Frey et al. 2025, S. 547-548, 553, 556-558] | Terminierende Simulation und Unsicherheitsarten; kein neuer Versuchsplan |
| Unabhaengige Pruefregeln und Ereignisprotokoll | `projekt/anforderungsmatrix.md`, R-50/R-53; `projekt/kennzahlen.md` | [Thiesing 2025, PDF-S. 2]; [Wilsdorf et al. 2024, PDF-S. 9-10]; [Bemthuis/Anbalagan 2026, S. 1492-1496] | Methodische Belegzuordnung; keine Aussage ueber erreichten Abnahmestatus |
| Einheitlicher Planungszustand und empirische Zeitansaetze | Abschnitt 2; `projekt/datenmodell-mes.md` | [Inginshetty et al. 2025, S. 593-596]; [Castiglione 2024, PDF-S. 4, 12-13]; [Ambe 2024, S. 819, 824]; [Jericho et al. 2024, S. 274-275] | Datenbedarf, Ereignissemantik und Datenqualitaet; konkrete Werte lokal |

Die Literatur verweist auf wissenschaftlich untersuchte Mechanismen und Methoden. Sie ersetzt nicht die lokalen Nachweise und begruendet keine eigenstaendige Leistungsrangfolge von V0 bis V4.
