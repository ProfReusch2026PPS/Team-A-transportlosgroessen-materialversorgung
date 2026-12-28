# Kennzahlen

Im [Normalbetrieb](normalbetrieb.md) ergänzt `auftraege` die Kennzahlen K1–K9. `fertig` zählt Produktenden, nicht Montagen. `durchlauf_s` reicht vom gemeinsamen Bedarfseingang bis zum letzten Produktende; bei offenen Positionen bleiben Ende und Durchlauf leer. Ein offener Auftrag kann schon gelieferte Sätze und fertige Produkte enthalten. K6 allein misst daher nicht den Auftragsrückstand.

Der [AP3-Tageslauf](tageslauf.md) zählt Montageenden an RASS3. Im [dynamischen AP5-Vergleich](ap5-versuchsplan-dynamisch.md) ist das nur ein Zwischenstand (`rass3`). Maßgeblich sind `produkte` nach dem Nachlauf, `auftraege` nach der letzten Position und die offenen Mengen am Schichtende. Die Zweistundenquote berücksichtigt nur rechtzeitig eingegangene Aufträge. Ein Warnsignal bei über einer Stunde ohne Fortschritt und entsprechend altem Rückstand ist kein Beweis für eine Blockade.

Verantwortlich: AP5. Die [Auswertung](../src/matsim/kennzahlen/kennzahlen.py) liest die gemessenen Ereignisse, die effektive Anlage liefert ausschließlich die Bezugsgrößen (z. B. Boxpositionen und Flottengröße). Zeiten in Sekunden. Ergebnisse: [AP5-Bericht](ap5-auswertung-dynamisch.md).

Kennzahlen brauchen definierte Zeit-, Mengen- und Zustandsdaten; die Lehrunterlagen verweisen dafür auf [ISO 22400] (Kapitel 12 der Lehrunterlagen, Datei `12-smart-factory-mes-und-zielorientierte-prozessverbesserung.md`, Abschnitt „Ereignisdaten statt nur Bestandsaufnahme“). Zu jeder Kennzahl gehört die kritische Frage, was genau gezählt wird (Kapitel 06 der Lehrunterlagen, Datei `06-auftragskoordination-bestand-controlling.md`, Abschnitt „PPS-Controlling“).

## 1. Kennzahlen

| Nr. | Kennzahl | Definition | Formel | Abgrenzung |
|---|---|---|---|---|
| K1 | Transportzahl | Anzahl der Hintransporte im Auswertungszeitraum | Anzahl `transport_beginn` | Leerboxrückführungen werden getrennt gezählt (Anzahl `leerbox_rueck_beginn`) |
| K2 | Fahrzeugbelegungszeit | Zeit, in der Fahrzeuge an einen Auftrag gebunden sind | Summe über alle Fahrzeuge und Aufträge: Freigabe minus Bindung | enthält kein Warten vor vollem Zielpuffer: Die Box wartet darauf an der Kommissionierung, ohne Fahrzeug (A-12); Hin- und Rückfahrt getrennt ausweisen |
| K3 | Boxauslastung | Anteil belegter Boxpositionen je Hintransport | belegte Positionen / 8, gemittelt über die Hintransporte | zusätzlich Verteilung angeben, nicht nur den Mittelwert |
| K4 | Zeit bis zur Materialbereitstellung | je Anforderung: Zeit vom Bedarfseingang bis zur Lieferung am Übergabeplatz | t(`lieferung`) − t(`bedarf_eingang`) | Median, Mittel und 90-%-Quantil je Station |
| K5 | Materialbedingte Montageverzögerung | je begonnene Montage: Zeitverlust durch Weiterfahrt(en) bei Materialmangel | t(erfolgreiche Ankunft) − t(erste Ankunft an derselben Station); ohne Weiterfahrt 0 | Eine anschließende Warteschlange bis `montage_beginn` und Verzögerung aus Vorgängerstationen werden nicht als lokaler Materialmangel gezählt |
| K6 | Offener Restbedarf | Anforderungen, die am Laufende nicht geliefert sind | Anzahl und Liste mit letztem Zustand | getrennt nach „nicht gebunden“, „in Kommissionierung“, „unterwegs“ |
| K7 | Wartezeit-Zerlegung | je Anforderung die Wartezeit je Ursache | Summe der Intervalle `warten_beginn` bis `warten_ende` je Ursache | Regel in Abschnitt 2 |
| K8 | Verpasste Bearbeitungsmöglichkeiten | je Station: Werkstückankünfte, bei denen der Satz fehlte | Anzahl `weiterfahrt_materialmangel` | getrennt von K9 |
| K9 | Tatsächlicher Stationsstillstand | je Station: Zeit ohne Arbeit | Laufzeit minus Summe der Intervalle `montage_beginn` bis `montage_ende` | Der kausal materialbedingte Anteil ist bei Weiterfahrten ohne kontrafaktischen Verlauf nicht identifizierbar (`null`, nicht K8 × Umlaufzeit) |

Ergänzend zu berichten: Zahl erledigter Montagevorgänge, Laufzeit bis zum Endkriterium, Stillstände ohne Fortschritt.

## 2. Wartezeit-Zerlegung

Jede Wartezeit eines Satzes wird genau einer Ursache zugeordnet. Die Zeit vom Bedarfseingang bis zur Lieferung zerfällt in Bearbeitung (Picken, Fahren) und Warten. Für das Warten gilt:

| Phase des Satzes | Mögliche Ursachen | Zuordnung |
|---|---|---|
| vor der Bindung in eine Charge | Bestand, Box, Bündelung | Rangfolge, siehe unten |
| gebunden, wartet auf den Kommissionierplatz und den Vorlauf | Kommissionierung | eindeutig |
| in der Box, während andere Teile der Charge gepickt werden | Kommissionierung | eindeutig; zusätzlich als „bündelungsbedingte Pickzeit“ auswertbar |
| Box fertig, kein Übergabeplatz frei (die Box wartet an der Kommissionierung, A-12) | Stationskapazität | eindeutig |
| Übergabeplatz reserviert, wartet auf ein Fahrzeug | Transport | eindeutig |

**Rangfolge vor der Bindung**, wenn mehrere Ursachen gleichzeitig vorliegen:

1. **Bestand:** Mindestens eine Komponente des Satzes ist nicht frei verfügbar.
2. **Box:** Bestand ist da, aber keine Box ist frei.
3. **Bündelung:** Bestand und Box sind da; der Satz könnte sofort als eigene Charge gebunden werden, das Verfahren wartet aber.

Begründung: Bündelungswarten ist die einzige freiwillige Wartezeit. Sie soll nur dann gezählt werden, wenn das Verfahren tatsächlich eine Wahl hatte. Die Simulation wechselt die Ursache, sobald sich die Lage ändert (`warten_ende` mit alter, `warten_beginn` mit neuer Ursache zum selben Zeitpunkt). Ein belegter Kommissionierplatz oder ein fehlendes Fahrzeug vor der Bindung zählt nicht als eigene Ursache, weil eine Charge auch bei belegtem Platz gebunden werden kann.

Prüfung: Für jede gelieferte Anforderung gilt K4 = Summe der Wartezeiten aller Ursachen + Pickzeit der eigenen Teile + Fahrzeit. Diese Gleichung ist Teil der unabhängigen Prüfung.

## 3. Verpasste Bearbeitungsmöglichkeit gegen Stationsstillstand

- **Verpasste Bearbeitungsmöglichkeit (K8):** Ein Werkstück war an der Station, der Satz fehlte, das Werkstück fuhr weiter. Das ist ein Ereignis am Werkstück.
- **Tatsächlicher Stationsstillstand (K9):** Die Station hatte keine Arbeit. Das ist ein Zustand der Station über die Zeit.

Beide fallen nicht zusammen: Eine Station kann eine Möglichkeit verpassen und trotzdem mit einem anderen Werkstück arbeiten; sie kann auch stillstehen, ohne dass Material fehlt, weil kein Werkstück da ist.

## 4. Auswertungsregeln

- Verglichen wird nur innerhalb eines Szenarios mit denselben Eingangs- und Dauerverläufen.
- Bei zufälligen Dauern: Mittelwert über die Replikationen mit Streuungsangabe; gepaarter Vergleich je Seed.
- Die Einschwingphase des Szenarios wird aus Zeitkennzahlen ausgeschlossen, nicht aus der Mengenbilanz.
- Kennzahlen eines Laufs werden nur berichtet, wenn die unabhängige Prüfung keinen Verstoß meldet.
- Je Zielstation werden beladene Hinfahrten, Leerboxrückfahrten, vollständige Sätze pro Hinfahrt, Histogramm der belegten Positionen sowie die Fahrzeugbindungssekunden in beiden Richtungen ausgewiesen. Hin- und Rückzeiten zur Station / (Laufzeit × Fahrzeuganzahl) sind ihr additiver Anteil an der gemeinsamen Flottenkapazität. Fahrten für Quellboxen sind darin nicht explizit enthalten.

## 5. K6 im Schichtbetrieb und im historischen Vergleich

Im [dynamischen Schichtbetrieb](ap5-auswertung-dynamisch.md) endet die Beobachtung nach 8 oder 24 Stunden, auch wenn noch Sätze fehlen. Bei mittlerer Last und V4 sind nach 8 Stunden durchschnittlich 5,47 Anforderungen offen. Das ist nicht mit den 3,60 noch nicht fertigen Produkten gleichzusetzen.

In allen 325 Abschlussläufen und allen 40 Kalibrierläufen der [historischen AP5-Kampagne](ap5-ergebnisse.md) ist K6 = 0. Das ist eine Folge der damaligen Laufsteuerung, kein Ausfall der Kennzahl:

- Ein Lauf endet regulär (`laufende = endkriterium`) erst, wenn alle Produkte des Bedarfsverlaufs montiert und alle Boxen zurückgekehrt sind (`Simulation.laufe` in `src/matsim/modell/simulation.py`). Zu diesem Zeitpunkt ist jeder Satz geliefert.
- Alle Läufe erreichen dieses Endkriterium vor der Zeitgrenze von 43 200 s; der längste Abschlusslauf dauert 22 640 s (`schwacher_bedarf`). Der Szenariobestand von zwölf Einheiten je Teilenummer deckt alle zwölf Produkte, und jedes Bündelungsverfahren hat eine Restbedarfsregel (R-16).
- K6 kann daher nur größer als null werden, wenn ein Lauf an der Zeitgrenze abbricht (`laufende = max_laufzeit`). Dann schreibt die Simulation für jeden nicht gelieferten Satz ein Ereignis `restbedarf` mit dem letzten Zustand („nicht gebunden“ oder Zustand der Box).

Dass die Kennzahl in diesem Fall zählt und unabhängig geprüft wird, belegen die Tests `test_kennzahlen.py` (Zeitgrenze 400 s: sechs offene Sätze, darunter „unterwegs“), `test_laufsteuerung.py` (Abbruch genau beim ersten Transport) und `test_protokollpruefung.py::test_offener_restbedarf_wird_unabhaengig_ueberprueft`. Für die Abschlussläufe wurde kein zusätzlicher Lauf mit verkürzter Zeitgrenze durchgeführt.
