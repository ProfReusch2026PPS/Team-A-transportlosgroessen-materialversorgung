# Literaturergänzung

Verantwortlich: AP2. Die Literaturrecherche dient ausschliesslich als Zuarbeit: wissenschaftliche Belegverweise zu vorhandenen Projektentscheidungen, Methoden und Ergebnissen; keine eigenen neuen Projekterkenntnisse, Empfehlungen oder Aufgaben. Hier stehen Quellen, die über [docs/literatur.md](../literatur.md) hinausgehen. Der jeweilige Prüfstatus ist in den Tabellen ausgewiesen. Seitenangaben beziehen sich auf geprüfte Fundstellen.

## Regeln

- Quellen aus `docs/literatur.md` werden im Kurzbelegformat der Lehrunterlagen zitiert, zum Beispiel `[Schmidt/Nyhuis 2021, S. 141-151]`. Seitenangaben werden nur übernommen, wenn sie so in `docs/` stehen.
- Neue Quellen erhalten hier einen Eintrag mit Status. Erst mit Status „geprüft“ dürfen sie in der Hausarbeit mit Seitenangabe erscheinen.
- Herstellerquellen dienen nur als Beleg für Produktfunktionen.

## Kandidaten

| Kurzbeleg | Angabe | Wofür | Status |
|---|---|---|---|
| Law 2015 | Law, A. M.: Simulation Modeling and Analysis. 5. Aufl., McGraw-Hill, 2015 | ereignisdiskrete Simulation, Replikationen, Einschwingphase, Vergleich von Systemvarianten mit gemeinsamen Zufallszahlen | vom Team am Volltext zu prüfen |
| Banks et al. 2010 | Banks, J.; Carson, J. S.; Nelson, B. L.; Nicol, D. M.: Discrete-Event System Simulation. 5. Aufl., Pearson, 2010 | Grundbegriffe, Ereignisliste, Verifikation und Validierung | vom Team am Volltext zu prüfen |
| Rabe et al. 2008 | Rabe, M.; Spieckermann, S.; Wenzel, S.: Verifikation und Validierung für die Simulation in Produktion und Logistik. Springer, 2008 | Vorgehensmodell für Verifikation und Validierung | vom Team am Volltext zu prüfen |
| Sargent 2013 | Sargent, R. G.: Verification and validation of simulation models. Journal of Simulation 7 (2013) 1 | Begriffe und Techniken der Validierung | vom Team am Volltext zu prüfen |
| VDI 3633 Blatt 1 | VDI-Richtlinie 3633 Blatt 1: Simulation von Logistik-, Materialfluss- und Produktionssystemen – Grundlagen | Ablauf einer Simulationsstudie, Begriffe | vom Team am Volltext zu prüfen (Ausgabestand klären) |
| SimPy-Dokumentation | Team SimPy: SimPy – Discrete event simulation for Python, Online-Dokumentation | Funktionen des Werkzeugs (Ressourcen, Prozesse, Ereignisse); kein Wirksamkeitsnachweis | vom Team zu prüfen (Version und Abrufdatum angeben) |
| Festo-MES4-Dokumentation | Herstellerdokumentation zum MES4 der CP Factory | Bedeutung von Tabellen und Feldern | beim Dozenten erfragen; nur für Produktfunktionen |

## Bereits in den Lehrunterlagen, für uns zu vertiefen

Diese Quellen stehen in `docs/literatur.md`. Die Lehrunterlagen zitieren daraus bestimmte Seitenbereiche; weitere Stellen (zum Beispiel zu Transportlosen oder Transferlosen) dürfen erst nach Prüfung am Volltext mit Seitenangabe zitiert werden.

| Kurzbeleg | In `docs/` belegter Bereich | Thema für uns |
|---|---|---|
| [Schmidt/Nyhuis 2021, S. 141-151] | Zielkonflikte Nr. 14 bis 16 | Losgröße gegen Bestand und Logistikleistung, Auslastung gegen Durchlaufzeit |
| [Schmidt/Nyhuis 2021, S. 165-208] | Aufgabensteckbriefe | Schema der Steckbriefe |
| [Scheer 2025, S. 97-99] und [Scheer 2025, S. 99-106] | dispositives Konto, Bedarfsverfolgung | Reservierung, Zuordnung Satz zu Anforderung |
| [Schönsleben 2024, S. 293-334] | JIT, Wiederholproduktion, bedarfssynchrone Versorgung | Einordnung der Versorgungsprinzipien |
| [Lödding 2016, S. 213-243] | Kanban | Pull-Nachschub als Vergleichsmaßstab |
| [Hopp/Spearman 2011, Kap. 8] | Variabilität, Auslastung, Durchlaufzeit | Wirkung unsicherer Zeiten; Aussagen zu Transferlosen am Volltext prüfen |
| [ISO 22400] | Kennzahlen | Kennzahlendefinition |


## Gepruefte Literatur: Materialbereitstellung (AP2)

Stand 09.12.2026. Die sechs Volltexte wurden lokal ausgewertet; die abschliessende Quellenpruefung wurde durch Noah Fiedler bestaetigt. Die Original-PDFs und Quellensteckbriefe verbleiben ausserhalb des Repositorys. Die nachstehenden Belege beziehen sich auf die eigenen Ergebnisse der jeweiligen Veroeffentlichung, nicht auf ungepruefte darin zitierte Primaerquellen.

| Kurzbeleg | Bibliografische Angabe und DOI | Gepruefte Fundstellen und Verwendung | Status |
|---|---|---|---|
| Gianassi et al. 2025 | Gianassi, M.; Leoni, L.; Fantozzi, I. C.; De Carlo, F.; Tucci, M.: Mixed-model and multi-model assembly lines: A systematic literature review on resource management. Journal of Manufacturing Systems 82, 632-657. [DOI](https://doi.org/10.1016/j.jmsy.2025.07.005) | S. 635-636, 649-650: systematische Auswahl von 63 Studien; Raum, Verfuegbarkeit und Variabilitaet als Ressourcenmerkmale | geprueft; Reviewbefunde |
| Schmid et al. 2024 | Schmid, N. A.; Montreuil, B.; Limère, V.: Modeling and solving integrated assembly line balancing, assembly line feeding, and facility sizing problems. International Journal of Production Economics 277, 109354. [DOI](https://doi.org/10.1016/j.ijpe.2024.109354) | PDF-S. 1-3, 15-17, Tabellen 5 und 8: Bereitstellungsarten und integrierte Planung; Artikelnummer statt fortlaufender Zeitschriftenseiten | geprueft |
| Zhang et al. 2026 | Zhang, G.; Wang, Y.; Zhao, Y.; Wei, P.; Hao, Y.: A Proactive Material Delivery Method for Mobile Robot in Complex Assembly Processes. Procedia CIRP 147, 31-36. [DOI](https://doi.org/10.1016/j.procir.2026.02.116) | S. 32-36, insbesondere Tabellen 7-10: proaktive Aufgabenvergabe, Kapazitaet und Buendelauktion | geprueft |
| Simões et al. 2025 | Simões, M. J.; Pinto, T.; Silva, C.: Innovative hybrid kitting systems for automotive manufacturing: performance analysis and optimisation. International Journal of Production Research 63(19), 7013-7038. [DOI](https://doi.org/10.1080/00207543.2025.2491783) | S. 7013, 7028-7034, Tabelle 2, Abb. 4-11: Kitbildung, Kommissionierressourcen und Zykluszeit | geprueft |
| Tappia et al. 2025 | Tappia, E.; Moretti, E.; Mohring, U.; Adan, I.: Part feeding scheduling for mixed-model assembly lines with autonomous mobile robots: benefits of using real-time data. International Journal of Computer Integrated Manufacturing 38(4), 485-500; online 26.07.2024. [DOI](https://doi.org/10.1080/0951192X.2024.2380276) | S. 495-498, Tabelle 8, Abb. 4-7: dynamische Disposition, Nachschubzeit, Stillstand, Puffer und Flotte | geprueft |
| Peng et al. 2025 | Peng, Y.; Li, X.; Liao, S.; Liu, W.; Xia, B.: Scheduling the Just-in-Time Delivery of Parts for Mixed-Model Assembly Lines Considering the Electrical Energy Consumption of an Automated Guided Vehicle Trolley. Sustainability 17(1), 273. [DOI](https://doi.org/10.3390/su17010273) | S. 19-21, Abb. 16-21: Zielkonflikt zwischen liniennahem Bestand und Fahrzeugenergie | geprueft |

Die Effektgroessen der Fallstudien gelten fuer deren jeweilige Modellgrenzen. Sie werden weder als PPS-Prognosen noch als Parameter der Laborfabrik uebernommen. Fachliche Anwendung siehe [planungsverfahren.md](planungsverfahren.md) und [annahmen-und-datenluecken.md](annahmen-und-datenluecken.md).


## Gepruefte Literatur: Transportlosgroessen (AP2)

Stand 09.12.2026. Drei lokal vorhandene Volltexte ausgewertet; abschliessende Quellenpruefung durch Noah Fiedler bestaetigt. Vier weitere Recherchekandidaten waren nicht zugaenglich und werden nicht als gepruefte Quellen gefuehrt.

| Kurzbeleg | Bibliografische Angabe und DOI | Fundstellen und Verwendung | Status |
|---|---|---|---|
| Ralfs et al. 2025 | Ralfs, J.; Pham, D. T.; Kiesmüller, G. P.: Optimal outbound shipment policy for an inventory system with advance demand information. European Journal of Operational Research 324, 92-103. [DOI](https://doi.org/10.1016/j.ejor.2025.01.020) | S. 96, 99, 101-102, Tabellen 2 und 6, Abb. 6: Bedarfsvorschau, Schwellenregeln, Kapazitaet und Ladefaktor | geprueft |
| Wei et al. 2023 | Wei, B.; Çetinkaya, S.; Cline, D. B. H.: Inbound replenishment and outbound dispatch decisions under hybrid shipment consolidation policies: An analytical model and comparison. Transportation Research Part E 175, 103135. [DOI](https://doi.org/10.1016/j.tre.2023.103135) | S. 2, 12-16: Mengen-, Zeit- und Hybridregeln, mittlere und maximale Wartezeit; direkter Strukturbezug rechtfertigt aeltere Quelle | geprueft |
| Liang et al. 2025 | Liang, T.; Zhou, L.; Jiang, Z.: Integrated scheduling of production and material delivery for the intelligent manufacturing system. International Journal of Production Research 63(3), 882-903. [DOI](https://doi.org/10.1080/00207543.2024.2363435) | S. 887-888, 894-898, Tabellen 2-3 und 9-11: vollstaendige Kits, begrenzte Transportkapazitaet und integrierte Planung | geprueft |

Die Quellen ergaenzen die Literatur zur Materialbereitstellung. Keine Fallstudienwerte als Laborparameter verwenden.


## Gepruefte Literatur: Dynamische Planungsverfahren (AP2)

Stand 09.12.2026. Vier lokal ausgewertete Volltexte; abschliessende Quellenpruefung durch Noah Fiedler bestaetigt. Zwei nicht zugaengliche Kandidaten werden nicht als geprueft gefuehrt.

| Kurzbeleg | Bibliografische Angabe und DOI | Fundstellen und Verwendung | Status |
|---|---|---|---|
| Marques et al. 2025 | Marques, N.; Figueira, G.; Guimarães, L.: Dynamic dispatching rule selection for the job shop scheduling problem. Computers & Industrial Engineering 210, 111471. [DOI](https://doi.org/10.1016/j.cie.2025.111471) | PDF-S. 8, 11-12, Tabellen 3, 7-10, Abb. 3 und 5: zustandsabhaengige Regelauswahl | geprueft |
| Puka et al. 2025 | Puka, R.; Skalna, I.; Duda, J.; Derlecki, T.: EPO Extension of Dispatching Rules to Minimize Effects of Time Uncertainty in Production Scheduling. Applied Sciences 15(13), 7408. [DOI](https://doi.org/10.3390/app15137408) | S. 12-16, Tabellen 1-7: Robustheit bei Zeitunsicherheit | geprueft |
| Prabhu et al. 2025 | Prabhu, A.; Raghunandana, K.; Sadanand, R. V.; Barboza, A. B. V.: Workload control in a bottleneck-oriented flow shop with capacity adjustments. Production Engineering Archives 31(4), 455-465. [DOI](https://doi.org/10.30657/pea.2025.31.42) | S. 461, 465, Tabelle 5: Auftragsfreigabe, Kapazitaet und Durchsatz | geprueft |
| Prabhu et al. 2024 | Prabhu, A.; Raghunandana, K.; Pai, Y. P.: Workload Control in Flow Shops with Bottleneck Shifting and Process Time Variability. Production Engineering Archives 30(1), 48-56. [DOI](https://doi.org/10.30657/pea.2024.30.4) | S. 50-52, 56, Tabelle 2: Engpassposition, Freigaberegeln, Variabilitaet | geprueft |

Die beiden Prabhu-Arbeiten stammen aus einer aehnlichen Forschungsumgebung und sind nicht als unabhaengige Replikationen zu behandeln. Keine Fremdparameter uebernehmen.


## Gepruefte Literatur: Logistische Zielkonflikte (AP2)

Stand 09.12.2026. Fuenf Volltexte lokal ausgewertet; abschliessende Quellenpruefung durch Noah Fiedler bestaetigt.

| Kurzbeleg | Bibliografische Angabe und DOI | Fundstellen und Verwendung | Status |
|---|---|---|---|
| Tiacci 2024 | Tiacci, L.: Combining balancing, sequencing and buffer allocation decisions to improve the efficiency of mixed-model asynchronous assembly lines. Computers & Industrial Engineering 194, 110357. [DOI](https://doi.org/10.1016/j.cie.2024.110357) | PDF-S. 10-14: Puffer, Reihenfolge und Anlagenleistung | geprueft |
| Völker/Mönch 2027 | Völker, T.; Mönch, L.: A generalized data-driven production planning model: algorithmic foundation and simulation-based performance assessment. European Journal of Operational Research 337, 94-111; online 21.05.2026. [DOI](https://doi.org/10.1016/j.ejor.2026.05.036) | S. 94-95, 108-110: lastabhaengige Durchlaufzeiten und zeitversetzte Outputwirkungen | geprueft |
| Castiglione et al. 2025 | Castiglione, C.; Pastore, E.; Alfieri, A.: Integrating buffer "stock" and buffer loops in an assembly line with conveyors: An automotive case study. Materials Research Proceedings 57, 512-520. [DOI](https://doi.org/10.21741/9781644903735-60) | S. 515-518: Umlaufbestand, Foerderbandblockierung, Durchsatz | geprueft |
| Pihnastyi et al. 2025 | Pihnastyi, O.; Burduk, A.; Łapczyńska, D.: Risk-Based Analysis of Manufacturing Lead Time in Production Lines. Applied Sciences 15(18), 9917. [DOI](https://doi.org/10.3390/app15189917) | S. 17-19, Abb. 6: Puffer und Fristueberschreitungsrisiko | geprueft |
| Lödding et al. 2025 | Lödding, H.; Steffens, C.; Winter, M.: The strong effect of flexible capacities on achievable WIP levels and throughput times: a simple model and its implications. International Journal of Production Research 63(6), 2291-2304. [DOI](https://doi.org/10.1080/00207543.2024.2399732) | S. 2298-2299, Gl. 13-14 und Tabelle 1: logistische Kennlinien, Auslastung und Pufferbedarf | geprueft |

Die Studien betreffen unterschiedliche Produktionssysteme. Keine fremden Pufferwerte oder Durchlaufzeiten als Laborparameter uebernehmen.


## Gepruefte Literatur: Simulation und Validierung (AP2)

Stand 09.12.2026. Sechs lokal ausgewertete Volltexte; Quellenpruefung durch Noah Fiedler bestaetigt.

| Kurzbeleg | Bibliografische Angabe und DOI/Quelle | Fundstellen und Verwendung | Status |
|---|---|---|---|
| Frey et al. 2025 | Frey, A. M.; Maul, T.; Hörsting, R.; Stindt, J.; May, M. C.; Mark, P.; Lanza, G.: A method for considering aleatory and epistemic uncertainties as well as product variance in discrete event simulation of production systems. Journal of Manufacturing Systems 82, 547-560. [DOI](https://doi.org/10.1016/j.jmsy.2025.06.007) | S. 547-548, 553, 556-558: Unsicherheitsarten und Szenarien | geprueft |
| Reinhardt et al. 2025a | Reinhardt, H.; Bogdanow, B.; Arnold, R.; Prell, B.; Klimant, P.; Seifert, F.; Mahdaviasl, M.; Ihlenfeldt, S.: Objective validation for short-term material flow simulation. Procedia CIRP 134, 526-531. [DOI](https://doi.org/10.1016/j.procir.2025.02.170) | S. 528-530, Gl. 3-5: Konzept- und Ergebnisvalidierung | geprueft |
| Reinhardt et al. 2025b | Dieselben Autoren: Subjective validation for short-term material flow simulation. Procedia CIRP 134, 562-566. [DOI](https://doi.org/10.1016/j.procir.2025.02.169) | S. 564-565, Abb. 3-4: Ereignisvergleiche | geprueft |
| Law 2023 | Law, A. M.: Design and Analysis of Simulation Experiments Using Three Simple Statistical Formulas. Proceedings of the 2023 Winter Simulation Conference, 1487-1500. [DOI](https://doi.org/10.1109/WSC60868.2023.10407750) | S. 1487-1495: Replikationen, terminierende Modelle und Unsicherheitsintervalle | geprueft |
| Thiesing 2025 | Thiesing, R.: Verification and Validation in the Real World. Proceedings of the 2025 Winter Simulation Conference, Kurzbeitrag. [Volltext](https://www.informs-sim.org/wsc25papers/ccsea135.pdf) | PDF-S. 1-2: Komponentenpruefung und Plausibilitaet | geprueft; DOI im PDF nicht ausgewiesen |
| Wilsdorf et al. 2024 | Wilsdorf, P.; Zschaler, S.; Haack, F.; Uhrmacher, A. M.: Potential and Challenges of Assurance Cases for Simulation Validation. Proceedings of the 2024 Winter Simulation Conference. [Volltext](https://steffen-zschaler.de/assets/pdf/wintersim24.pdf) | PDF-S. 9-10: Belegketten und Artefakte | geprueft; DOI im PDF nicht ausgewiesen |

Die beiden Reinhardt-Arbeiten betreffen denselben Fallkontext und sind keine unabhaengigen Replikationen.


## Gepruefte Literatur: Empirische Datenquellen (AP2)

Stand 09.12.2026. Fuenf lokal ausgewertete Volltexte; abschliessende Quellenpruefung durch Noah Fiedler bestaetigt. Der nicht zugaengliche Kandidat Comuzzi et al. (2025, DOI 10.1145/3743144) wird nicht als gepruefte Quelle gefuehrt.

| Kurzbeleg | Bibliografische Angabe und DOI | Fundstellen und Verwendung | Status |
|---|---|---|---|
| Castiglione 2024 | Castiglione, C.: Automated generation of digital models for manufacturing systems: The event-centric process mining approach. Computers & Industrial Engineering 197, 110596. [DOI](https://doi.org/10.1016/j.cie.2024.110596) | PDF-S. 4, 8-9, 12-13: Ereignisarten, Beobachtungsfenster und Modellrekonstruktion | geprueft |
| Bemthuis/Anbalagan 2026 | Bemthuis, R.; Anbalagan, S. N.: Towards Standardized Manufacturing Event Logs for Process Mining using Open Manufacturing Model. Procedia Computer Science 277, 1487-1497. [DOI](https://doi.org/10.1016/j.procs.2026.02.187) | S. 1492-1496, Tabellen 1-3: Ereignisattribute und semantische Zuordnung | geprueft |
| Jericho et al. 2024 | Jericho, D.; Jagusch, K.; Sender, J.; Flügge, W.: Methods for evaluating and improving manual process data acquisition in one-of-a-kind productions. Procedia CIRP 126, 272-276. [DOI](https://doi.org/10.1016/j.procir.2024.08.338) | S. 274-275, Gl. 1: Mengenabgleich und Sequenzpruefung | geprueft |
| Inginshetty et al. 2025 | Inginshetty, A.; Bellure, S.; Sanchez de Ocaña, A.; Fathi, M.: Identifying and Prioritizing Essential Data Attributes for Discrete Event Simulation-Based Digital Twins: Implications for Manufacturing Optimization. Procedia CIRP 134, 591-596. [DOI](https://doi.org/10.1016/j.procir.2025.02.162) | S. 593-596, Tabelle 3: zweckbezogener Datenbedarf | geprueft |
| Ambe 2024 | Ambe, R.: Classification and quantification of timestamp data quality issues and its impact on data quality outcome. Data Intelligence 6(3), 812-833. [DOI](https://doi.org/10.1162/dint_a_00238) | S. 819, 824, 826-828, Tabelle 2: Zeitstempelqualitaet | geprueft |

Fallbezogene Fehlerquoten, Modellgenauigkeiten und Datengewichte sind nicht auf das PPS-MES uebertragbar.
