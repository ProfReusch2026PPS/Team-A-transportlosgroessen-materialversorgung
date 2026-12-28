# Anforderungsmatrix

Aktueller Nachweis der Versuche: [dynamische AP5-Auswertung](ap5-auswertung-dynamisch.md) und [Empfehlung](ap5-empfehlung.md). Verweise auf `ap5-ergebnisse.md` bezeichnen den historischen Vergleich mit festen Prozesszeiten.

Verantwortlich: AP2. Jede Anforderung aus [aufgabenstellung.md](aufgabenstellung.md) steht in genau einem Arbeitspaket. R-01 bis R-43 stammen aus dem Text zu Team A, R-44 bis R-53 aus den gemeinsamen Anforderungen und Abgaben.

Stand: 10.12.2026, geprüft am Code, an den Tests (`pytest`) und an einem vollständigen Lauf der AP5-Kampagne (`python -m matsim.experimente.kampagne`: 366 Läufe, alle Prüfberichte ohne Verstoß). Frühere Statusangaben („Gerüst“, „Schnittstelle“, „Entwurf“) beschrieben den Stand vor dem Durchstich und sind ersetzt.

Status:

- **erfüllt**: im Code umgesetzt und durch Tests oder Kampagnenläufe belegt, bzw. dokumentiert.
- **erfüllt mit Annahme**: umgesetzt; die Regel beruht auf einer dokumentierten Annahme, weil das Referenzpaket fehlt (L-01). Nach Auskunft des Teams dürfen diese Annahmen verwendet werden; als reale Anlagenregeln sind sie nicht bestätigt.
- **entfällt**: nach Vermerk vom 10.12.2026 nicht mehr gefordert.

## Ziel und Datenanalyse

| Nr. | Anforderung | AP | Nachweis | Status |
|---|---|---|---|---|
| R-01 | Über Anzahl und zulässige Kombination vollständiger Sätze je Box sowie Bereitstellungs- und Versandzeitpunkt entscheiden | AP2 | Entscheidungsmodell in `planungsverfahren.md`, Abschnitt 2; Umsetzung `src/matsim/regeln/verfahren.py` (Chargenentscheidung mit frühestem Versand) | erfüllt |
| R-02 | Transportaufwand, Bündelungswarten und verzögerte Montage abwägen | AP2 | Gegenüberstellung je Verfahren und Szenario und bedingte Handlungsempfehlung in `ap5-ergebnisse.md`, Abschnitte 2 bis 4 und 7; Zielhierarchie in `zielsetzung.md`, Abschnitt 5.2 (nach Auskunft des Teams gültig) | erfüllt |
| R-03 | Materialsatz nur vollständig in derselben Box; Teillieferungen erfüllen den Bedarf nicht | AP4 | `satz_vollstaendig_in_box`, `tests/test_pruefregeln.py`; Einhaltung durch V0 bis V4, `pruefe_charge` in `tests/test_regeln_v0.py` bis `test_regeln_v4.py`; `test_unvollstaendige_box_wird_nicht_transportiert` | erfüllt |
| R-04 | Mehrere Sätze nur gemeinsam, soweit Boxbelegung und Anlagenregeln es erlauben | AP4 | `pruefe_charge`; Unit-Tests je Verfahren (`tests/test_regeln_v*.py`) | erfüllt |
| R-05 | Regeln anhand des Materialpfads prüfen und belegen | AP2 | `datenmodell-mes.md`, Abschnitte 5.1 bis 5.4 (Beladungsregeln mit MES-Beleg, B-23, B-24); `tests/test_materialpfad.py`; Stationsreinheit als abgeleitete Regel A-06 | erfüllt |
| R-06 | Komponentenbedarfe untersuchen | AP1 | Befund B-04, `config/anlage.yaml` | erfüllt |
| R-07 | Box- und Pufferbelegungen untersuchen | AP1 | Befunde B-03, B-09 bis B-11, `matsim.daten.bestand` | erfüllt |
| R-08 | Reservierungen untersuchen | AP1 | Befund B-12, Abschnitt 7 in `datenmodell-mes.md` | erfüllt |
| R-09 | Doppelzählungen von Box und Inhalt vermeiden | AP1 | Zählregeln, `tests/test_dump_import.py` | erfüllt |
| R-10 | Reservierungen ohne zuordenbaren Auftrag bleiben ungeklärt, kein freier Bestand | AP1 | `reservierungen_ohne_auftrag`, Lücke L-05 | erfüllt |
| R-11 | Historische Bestandsfolgen nur bei geeigneten Aufzeichnungen; sonst Datenlücke ausweisen | AP1 | Lücke L-04 | erfüllt |

## Planungsverfahren

| Nr. | Anforderung | AP | Nachweis | Status |
|---|---|---|---|---|
| R-12 | Komponentenstückzahlen, freie Bestände, Reservierungen, Boxkapazitäten und zulässige Inhalte als Daten bereitstellen | AP1 | `config/anlage.yaml` mit Herkunft | erfüllt |
| R-13 | Zeitansätze für Kommissionierung, Transport und Montage ableiten | AP1 | Befunde B-13, B-14, B-22, `matsim.daten.zeiten`, `data/processed/zeitverteilungen.json` | erfüllt |
| R-14 | Vergleich: Einzelversorgung, Füllschwelle, Wartezeit oder Dringlichkeit | AP4 | V1, V2, V3 in `src/matsim/regeln/verfahren.py`; Vergleichsläufe in `ap5-ergebnisse.md`, Abschnitte 2 bis 5 | erfüllt |
| R-15 | Eigene Verbesserung innerhalb mindestens einer Bündelungsregel | AP4 | V4 (K3, engpassabhängige Bündelung), vom Team bestätigt (#12); Parameter eingefroren (#14, `planungsverfahren.md`, Abschnitt 5); `tests/test_regeln_v4.py`; Vergleich in `ap5-ergebnisse.md` | erfüllt |
| R-16 | Restbedarf auch bei nicht erreichter Füllschwelle bearbeiten | AP4 | Restbedarfsregel je Bündelungsverfahren (V2 `hoechstwartezeit_s`, V3 `max_wartezeit_s`, V4 `hoechstwartezeit_s`), `naechste_wartefrist`; Tests `test_kein_restbedarf_bleibt_dauerhaft_liegen`, `test_v2_bindet_restbedarf_bei_frist_ohne_neuen_bedarf` | erfüllt |
| R-17 | Jeder Satz bleibt seiner Anforderung zugeordnet | AP2 | Typen `Anforderung`, `Materialsatz`; `test_teile_liegen_ihrer_anforderung_zugeordnet_in_der_box`; Prüfung im Protokoll (`pruefe_vorgaenger`, `pruefe_doppelbindungen`) | erfüllt |

## Erwartete Simulation

| Nr. | Anforderung | AP | Nachweis | Status |
|---|---|---|---|---|
| R-18 | Materiallager modellieren | AP3 | `src/matsim/modell/simulation.py`; `test_bestand_und_materialsaetze_aus_der_anlage` | erfüllt |
| R-19 | Begrenzter Kommissionierplatz | AP3 | wie R-18; Annahme A-04; `test_zweite_charge_wartet_auf_den_kommissionierplatz` | erfüllt |
| R-20 | Endlicher Boxbestand | AP3 | wie R-18; Annahme A-03; Szenario `knappe_boxen` | erfüllt |
| R-21 | Mindestens ein Transportfahrzeug | AP3 | wie R-18; Annahme A-05 (zwei Fahrzeuge); `test_box_wartet_auf_das_einzige_fahrzeug` | erfüllt |
| R-22 | Montagestationen des Produktionsabschnitts mit begrenzten Übergabeplätzen; mindestens zwei konkurrieren | AP3 | drei Stationen mit je zwei Plätzen in `anlage.yaml`; Szenario `knappe_uebergabeplaetze`; `test_volle_station_haelt_die_box_an_der_kommissionierung` | erfüllt |
| R-23 | Bedarfseingang, Satz- und Chargenbildung abbilden | AP3 | `Simulation.bedarfseingang`, `Simulation.plane`; `tests/test_simulation_planung.py`, `tests/test_laufsteuerung.py` | erfüllt |
| R-24 | Reservierung abbilden | AP3 | Bindung von Bestand und Box bei der Chargenbindung; `test_zwei_anforderungen_koennen_letzte_einheit_nicht_doppelt_binden` | erfüllt |
| R-25 | Kommissionierung und Hintransport abbilden | AP3 | `Simulation.kommissionierung`, `Simulation.hintransport`; `tests/test_simulation_versorgung.py` | erfüllt |
| R-26 | Lieferung und Montage mit Komponentenverbrauch abbilden | AP3 | `Simulation.montage`; `test_stationsfolge_verbrauch_und_rueckgabe_beim_letzten_teil` | erfüllt |
| R-27 | Leerboxrückführung abbilden | AP3 | `Simulation.leerboxrueckfuehrung`; Annahme A-14; `test_leere_box_ist_96_s_nach_der_abholung_wieder_frei` | erfüllt mit Annahme |
| R-28 | Fahrzeug, Boxen und Plätze bleiben während der Nutzung gebunden | AP3 | Invariante I-4, `pruefe_doppelbindungen`; `tests/test_invarianten.py` | erfüllt |
| R-29 | Warte- und Übergaberegel bei vollem Zielpuffer | AP3 | Annahme A-12; `test_volle_station_haelt_die_box_an_der_kommissionierung`, `test_frei_gewordener_platz_geht_an_die_wartende_box` | erfüllt mit Annahme |
| R-30 | Werkstückankünfte und Weiterfahrt bei Materialmangel nach Anlagenlogik | AP3 | `Simulation.werkstueckumlauf`; Annahmen A-01, A-10, A-16; `tests/test_simulation_montage.py` | erfüllt mit Annahme |
| R-31 | Lieferung beeinflusst, ob und wann montiert wird | AP3 | `test_lieferzeit_wirkt_erst_bei_ankunft`; Kennzahlen K5 und K8 in `ap5-ergebnisse.md` | erfüllt |
| R-32 | Montagepriorität, Auftragsfreigabe, Fahrzeugzuordnung, Leerboxrückführung als feste Referenzregeln | AP3 | Montagepriorität (A-15) und Auftragsfreigabe (A-16) in `src/matsim/referenz/regeln.py`; Fahrzeugzuordnung (A-13) und Leerboxrückführung (A-14) in `Simulation.hintransport` und `Simulation.leerboxrueckfuehrung` | erfüllt mit Annahme |
| R-33 | Neuplanung nur bei Bedarfseingang, Ablauf einer Wartefrist, Freigabe relevanter Kapazität | AP3 | `Planungsanlass`, `Simulation.melde_anlass`; `tests/test_simulation_planung.py` | erfüllt |
| R-34 | Gebundene Chargen und beauftragte Transporte werden nicht umgeplant | AP3 | Planungszustand ohne gebundene Anforderungen; `test_gebundener_satz_darf_nicht_neu_vergeben_werden` | erfüllt |
| R-35 | Vollständigkeit des Satzes in der zulässigen Box vor der Montage prüfen | AP3 | Aufruf von `satz_vollstaendig_in_box` in der Montage; `test_kein_verbrauch_ohne_zulaessige_box_mit_eigenem_satz` | erfüllt |

## Versuche und Auswertung

| Nr. | Anforderung | AP | Nachweis | Status |
|---|---|---|---|---|
| R-36 | Basisfall mit gleichmäßigen Bedarfen | AP5 | `basis_12`, `takt_8h` im [Versuchsplan](ap5-versuchsplan-dynamisch.md) | erfüllt |
| R-37 | Bedarfsspitze mit konkurrierenden Stationen | AP5 | `spitze_8h`, `spitze_24h` mit gleicher Menge wie `normal` | erfüllt |
| R-38 | Knappe Boxen oder Übergabeplätze | AP5 | `drei_boxen_8h`, `ein_platz_8h`, getrennt ausgewertet | erfüllt |
| R-39 | Unsicheren Transport- oder Kommissionierzeitansatz variieren | AP5 | `probe_fahrzeuge_8h`, `probe_kommissionierplatz_8h`, zusätzliche Störungsszenarien | erfüllt |
| R-40 | Transportzahl, Fahrzeugbelegungszeit, Boxauslastung, Zeit bis zur Materialbereitstellung, materialbedingte Montageverzögerung, offener Restbedarf | AP5 | K1 bis K6 in `kennzahlen.md` und `kennzahlen.py`; K6 = 0 im endlichen Grundfall, separat ausgewiesen an Schichtgrenzen | erfüllt |
| R-41 | Bündelungswarten von Warten auf Bestand, Boxen, Kommissionierung, Transport, Stationskapazität unterscheiden | AP5 | K7, `Warteursache`; `pruefe_zeitzerlegung`; `stationen.csv` | erfüllt |
| R-42 | Verpasste Bearbeitungsmöglichkeiten getrennt von tatsächlichem Stationsstillstand | AP5 | K8 und K9 in `laeufe.csv` und `stationen.csv` | erfüllt |
| R-43 | Mengenbilanz bleibt erhalten; Reservierung ist kein zusätzlicher Bestand | AP5 | `pruefe_mengenbilanz`, Invariante I-1; `tests/test_invarianten.py`; Prüfberichte aller Kampagnenläufe | erfüllt |

## Gemeinsame Anforderungen und Abgaben

| Nr. | Anforderung | AP | Nachweis | Status |
|---|---|---|---|---|
| R-44 | Datenqualitätsanalyse mit Befundregister, ausführbaren Prüfungen und manueller Stichprobe; Rohdaten unverändert | AP1 | `datenmodell-mes.md`, Abschnitt 4; `stichprobe-auftrag-9178.md`; Prüfsummen | erfüllt |
| R-45 | MES-Werte, abgeleitete Werte, Beobachtungen und Szenarioannahmen unterscheiden | AP1 | `herkunft` in `anlage.yaml` | erfüllt |
| R-46 | Entscheidungsgrößen, Ziele, Nebenbedingungen, Modellgrenzen und Entscheidungshorizont definieren | AP2 | `planungsverfahren.md`, Abschnitt 2; Zielhierarchie in `zielsetzung.md`, Abschnitt 5.2; Kennzahlen in `kennzahlen.md` | erfüllt |
| R-47 | Hausarbeit mit Handlungsempfehlung und Gültigkeitsbedingungen | AP2 | Hausarbeit entfällt (Vermerk in `aufgabenstellung.md`); Handlungsempfehlung mit Gültigkeitsbedingungen in `ap5-ergebnisse.md`, Abschnitt 7; Leseweg in `report/gliederung.md` | entfällt |
| R-48 | Überarbeitungen von Datenanalyse oder Modell dokumentieren und begründen | AP2 | `annahmen-und-datenluecken.md` (Abweichungen D-01 bis D-12, Nachträge); Nachträge in `simulationskern.md` und `planungsverfahren.md` | erfüllt |
| R-49 | Vollständige Enumeration eines kleinen Falls | AP4 | `src/matsim/regeln/enumeration.py`, `notebooks/04_regeln_enumeration.ipynb` mit den eingefrorenen Parametern, `planungsverfahren.md`, Abschnitt 4 | erfüllt |
| R-50 | Planung, Simulation und Ergebnisprüfung getrennt aufrufbar; unabhängige Prüfregeln mit Nachweis an fehlerhaften Ergebnissen | AP5 | `src/matsim/regeln/basis.py`, `src/matsim/modell/simulation.py`, `src/matsim/kennzahlen/pruefung.py`; `tests/test_pruefregeln.py`, `tests/test_protokollpruefung.py` | erfüllt |
| R-51 | Gleiche Eingangsdaten je Vergleich; vorab erzeugte Eingangs- und Dauerverläufe; feste Dauern im ursprünglichen Hauptvergleich | AP5 | Fester Vergleich im [Archiv](versuchsplan.md); dynamische Erweiterung mit vorab erzeugtem Bedarf und identischen Zufallsströmen je Prozess | erfüllt |
| R-52 | Sensitivitätsanalyse zu einer Datenunsicherheit oder Bereinigungsentscheidung; Parameterwahl und Abschlussprüfung auf getrennten Szenarien | AP5 | A-27 und A-28, neue Prüfseeds 201–260; ursprüngliche Kalibrierung im Archiv | erfüllt |
| R-53 | Ereignisprotokoll mit Zeit, Ereignis, Identität, Ressource, Zustandsänderung; Endkriterium und maximale Laufzeit; offene Arbeit berichten | AP5 | `ereignisprotokoll.py`; `Simulation.laufe`, `tests/test_laufsteuerung.py`, `tests/test_ap5_dynamisch.py`, `auftraege.csv` | erfüllt |

## Zusammenfassung

| Status | Anzahl |
|---|---:|
| erfüllt | 48 |
| erfüllt mit Annahme (L-01) | 4 |
| entfällt | 1 |
| **Summe** | **53** |
