# Versuchsplan

Für die aktuelle Untersuchung gilt der [Versuchsplan zum Normalbetrieb](normalbetrieb.md). Die folgenden Kalibrierungen und Verfahrensvergleiche betreffen ausschließlich die frühere AP5-Kampagne. Schichten mit allen Regeln, Störungen und Testreihen beschreibt der [Tageslauf](tageslauf.md).

Verantwortlich: AP5. Die folgenden Werte sind dokumentierte Versuchsannahmen, keine Prognose des Laborbetriebs. Auswertung und Gültigkeitsgrenzen: [AP5-Ergebnisbericht](ap5-ergebnisse.md).

## 1. Szenarien

| Szenario | Datei | Faktor gegenüber dem Basisfall | Zweck |
|---|---|---|---|
| Basis | `config/szenarien/basis.yaml` | gleichmäßige Bedarfe, feste Dauern | Abschlussprüfung |
| Stress 1 | `bedarfsspitze.yaml` | zeitlich gebündelte Bedarfe; RASS1 bis RASS3 konkurrieren um Kommissionierplatz, Boxen und Fahrzeuge | Abschlussprüfung |
| Stress 2a | `knappe_boxen.yaml` | weniger freie Transportboxen | Abschlussprüfung |
| Stress 2b | `knappe_uebergabeplaetze.yaml` | ein Übergabeplatz je Station statt zwei | Abschlussprüfung, Alternative zu 2a |
| Schwacher Bedarf | Kampagne, aus `basis.yaml` | 1 Produkt je 1.800 statt 240 s | Übertragbarkeit bei großen Bedarfslücken |
| Unsicherheit | `unsicherheit.yaml` | nur der beladene Fahrauftrag variiert, Rückfahrt fest | gepaarte Sensitivitätsanalyse |
| Schwankende Zeiten | `zeiten_verteilt.yaml` | alle 14 gemessenen Zeiten variieren, Bedarf wie Basis | Streuung der Ergebnisse, 60 Seeds |
| Schwankende Zeiten nach Boxgröße | `zeiten_boxgroesse.yaml` | wie `zeiten_verteilt`, Wechselpausen passend zur Teilezahl (A-20) | realitätsnähere Kommissionierung, gleiche Seeds |
| Kalibrierung | `kalibrierung.yaml` | eigener Bedarfsverlauf, 1 Produkt je 360 statt 240 s | Parameterwahl für V2 bis V4 |

Beide Kapazitätsvarianten werden separat ausgewertet. Das Angebot zu verringern heißt noch nicht, dass es zum Engpass wird: dafür sind die beobachteten Warteursachen heranzuziehen.

## 2. Vergleichsregeln

- Jedes Verfahren (V0 bis V4) läuft in jedem Szenario.
- Innerhalb eines Szenarios sind Eingangsdaten, Abläufe, Ressourcen und Referenzregeln identisch. Es ändern sich nur das Verfahren und die ausgewiesenen Parameter.
- Bedarfseingänge und Dauern werden je Seed **vorab** erzeugt und allen Verfahren unverändert vorgegeben (`erzeuge_verlaeufe` im Runner).
- Der Hauptvergleich (Basis, Stress 1, Stress 2) verwendet feste Dauern und eine Replikation. Nur `unsicherheit`, `zeiten_verteilt` und `zeiten_boxgroesse` verwenden Verteilungen; dann sind mehrere Replikationen und Unsicherheitsangaben Pflicht.
- Parameter werden nur auf `kalibrierung` gewählt und danach für die Abschluss-Szenarien eingefroren.

## 3. Schema der Szenario-Dateien

Geprüft von `matsim.experimente.szenario.pruefe_szenario`.

| Schlüssel | Bedeutung |
|---|---|
| `schema_version` | derzeit 1 |
| `name`, `beschreibung` | eindeutiger Name, ein Satz |
| `zweck` | `abschlusspruefung` oder `parameterwahl` |
| `laufzeit.max_laufzeit_s` | harte Obergrenze der Simulationszeit |
| `laufzeit.einschwingphase_s` | von Zeitkennzahlen ausgeschlossene Anfangsphase |
| `laufzeit.endkriterium` | Bedingung für das reguläre Ende |
| `replikationen.anzahl`, `replikationen.seeds` | Seeds, paarweise verschieden, Anzahl muss passen |
| `bedarf.muster` | `gleichmaessig` oder `spitze`, dazu Mengen und Zwischenankunftszeiten |
| `zeiten.modus` | `fest` oder `verteilung`; bei `verteilung` die Liste der verteilten Parameter |
| `bedarf.muster: zufaellig` | zufällige Abstände bis `bis_s`; `zwischenankunft_s` ist der mittlere Abstand je Produkt, `groessenverteilung` gewichtet die Auftragsgrößen |
| `bedarf.freigabe` | optional: `sofort` (Standard) oder `bei_freiem_traeger` (A-22) |
| `zeiten.stoerungen` | optional: Faktor auf die beobachtete Häufigkeit von Störungen, 0 = keine (A-21) |
| `zeiten.faktoren` | optional: streckt oder kürzt einzelne schwankende Zeiten, z. B. `{kommissionierplatz.vorlauf_s: 0.5}` |
| `zeiten.quellboxwechsel` | optional: `je_wechsel` (Standard, A-11) oder `nach_boxgroesse` (A-20) |
| `anlage_abweichungen` | Punktpfade aus `config/anlage.yaml` mit abweichendem Wert |
| `verfahren`, `verfahren_parameter` | Kurznamen und Parameter je Verfahren |

## 4. Festlegungen der Kampagne

1. **Bestand:** 12 Produkte des Arbeitsplans WPNo 1000, 36 vollständige Sätze, 60 Teile. Je 12 freie Teile der PNo 800, 811, 813, 814 und 831 sind eine kontrollierte Abweichung vom Snapshot (dort nur vier vollständige Produkte). Keine Nachlieferung. So vergleichen wir Losbildung und nicht Fehlteile.
2. **Bedarf:** Freigabe = Bedarfseingang; zu diesem Zeitpunkt sind alle drei Sätze des einen Produkts bekannt, künftige Produkte nicht. Zufahrt vom Ende der Auslagerung bis RASS1: 35 s als unterer Szenarioansatz laut [Modellbauplan](simulationskern.md), nicht als gemessener Mittelwert. Bei der Spitze zählen die sechs Produkte im Abstand von 20 s ab Sekunde 1.200 zum gleichen Vorrat von zwölf.
3. **Ende:** Endlicher Vorrat einschließlich letzter Montage und Leerboxrückführung. Keine Einschwingphase: Auch das erste und letzte Los sind Teil der Entscheidung. Harte Zeitgrenze 43.200 s; unvollständige Läufe sind kein Erfolg und dürfen nicht durch einen günstigen Mittelwert der bereits belieferten Sätze gewinnen.
4. **Vorauswahl:** Nur auf dem 360-s-Takt. V2: 2/4/6/8 belegte Positionen × 600/900/1.200/1.500/1.800 s Restfrist; V3: 60/120/240/300/480/600/900/1.080/1.200/1.500/1.800/2.400/3.600 s oder Produktionsdringlichkeit mit 468 s Vorlauf; V4: 600/900/1.200/1.800/2.400/3.600 s Sicherheitsfrist. Der erste V3-Vergleich endete bei 1.200 s mit dem besten Kalibrierwert am Rasterrand, deshalb wurden dort weitere Fristen geprüft. Je Regel gewinnt unter den vollständig abgeschlossenen Kandidaten zuerst die geringste mittlere materialbedingte Verzögerung (K5), bei Gleichstand K8, K1, mittlere K4, zuletzt die deklarierte Rasterreihenfolge. Keine Gewichte und keine Parameterauswahl anhand der Prüfbedingungen.
5. **Unsicherheit:** Ziehen mit Zurücklegen aus 169 bereinigten beobachteten Fahrauftragsdauern (AP1, B-22); 60 Seed-Paare (11–70). Der n-te beladene Fahrauftrag bekommt bei allen fünf Verfahren dieselbe Dauer. Alle übrigen Zeiten einschließlich Rückfahrt bleiben fest. Die Intervalle der Differenzen sind 95-%-Perzentilintervalle aus 5.000 Bootstrap-Stichproben ganzer Seed-Paare. Sie erfassen keine Modell- oder Übertragungsunsicherheit.
6. **RASS1–3:** Boxfüllung = belegte Positionen / angebotene Positionen auf den Hinfahrten zum jeweiligen Ziel. Flottenanteil = Fahrzeugbindungssekunden für Hin- und Rückfahrten dieses Ziels / (Zahl gemeinsamer Fahrzeuge × Laufdauer). Das ist kein eigener Fahrzeugpool pro Station. Mittelwerte, Fahrtzahlen und absolute Bindungszeiten zusammen lesen.

## 5. Ergebnisablage

`python -m matsim.experimente.kampagne` führt die komplette Kalibrierung, den historischen V0-Abgleich und alle Abschlussläufe aus. Unter `results/ap5/` liegen Parameter, Kalibrierungsraster, Einzelprotokolle, Prüfergebnisse, Kennzahlen, `vergleich.csv` (gesamt und je Station) und `paarvergleich.csv`. Einzelne YAML-Szenarien lassen sich mit `python -m matsim.experimente.runner basis` ausführen. Die Ergebnisse können lokal neu erzeugt werden; die entscheidungsrelevanten Tabellen stehen im [Ergebnisbericht](ap5-ergebnisse.md).
