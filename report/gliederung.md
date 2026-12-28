# Leseweg durch das Repository

Verantwortlich: AP2 (Redaktion). Stand: 10.12.2026.

Für Team A entfällt die Hausarbeit. Bewertungsgrundlage sind dieses Repository und die [Abschlusspräsentation](../praesentation/Abschlusspraesentation_Team_A.pptx). Diese Datei war ursprünglich die Gliederung der Hausarbeit. Sie zeigt jetzt, in welcher Reihenfolge sich die Arbeit lesen lässt und wo die Inhalte stehen, die die Aufgabenstellung für Hausarbeit, Code und Nachweise nennt.

## 1. Empfohlene Lesereihenfolge

| Nr. | Thema | Inhalt | Dokument | Federführung |
|---|---|---|---|---|
| 1 | Einstieg | Problemstellung, Ergebnis in Kürze, Schnellstart | [README](../README.md) | Team |
| 2 | Aufgabe und Ziele | Originalauftrag, Zielsetzung, Zuordnung der Anforderungen und ihr Erfüllungsstand | [Aufgabenstellung](../projekt/aufgabenstellung.md), [Zielsetzung](../projekt/zielsetzung.md), [Anforderungsmatrix](../projekt/anforderungsmatrix.md) | AP2 |
| 3 | Methodische Einordnung | Materialbereitstellung, Losgröße, Reservierung, Zielkonflikte | [Planungsverfahren](../projekt/planungsverfahren.md), Abschnitt 1; [Literaturergänzung](../projekt/literatur-ergaenzung.md) | AP2 |
| 4 | System und Daten | Anlage, Materialpfad, Datenmodell, Befundregister, Stichprobe, Datenlücken, Parameterherkunft | [MES-Datenmodell und Befunde](../projekt/datenmodell-mes.md), [Stichprobe Auftrag 9178](../projekt/stichprobe-auftrag-9178.md), [Annahmen und Datenlücken](../projekt/annahmen-und-datenluecken.md), [`config/anlage.yaml`](../config/anlage.yaml) | AP1 |
| 5 | Entscheidungsmodell | Entscheidungsgrößen, Ziele, Nebenbedingungen, Modellgrenze, Entscheidungshorizont | [Planungsverfahren](../projekt/planungsverfahren.md), Abschnitt 2 | AP2 |
| 6 | Planungsverfahren | V0 bis V3, eigene Verbesserung V4, Restbedarfsregeln, Parameter, Enumeration eines kleinen Falls | [Planungsverfahren](../projekt/planungsverfahren.md), Abschnitte 3 bis 5; [Enumeration](../notebooks/04_regeln_enumeration.ipynb) | AP4 |
| 7 | Simulationsmodell | Prozessgrenze, Ressourcen, Ereignisse, Zustandsübergänge, gleichzeitige Ereignisse, Referenzregeln als Annahmen | [Logikstruktur](../projekt/logikstruktur.md), [Simulationskern](../projekt/simulationskern.md) | AP3 |
| 8 | Kennzahlen und Prüfung | K1 bis K9, Wartezeitzerlegung, verpasste Gelegenheit gegen Stillstand, unabhängige Prüfregeln | [Kennzahlen](../projekt/kennzahlen.md), [Logikstruktur](../projekt/logikstruktur.md), Abschnitt 5 | AP5 |
| 9 | Versuche | Schichtbetrieb, Stressfälle, Sensitivität, Vergleichsbedingungen | [Dynamischer Versuchsplan](../projekt/ap5-versuchsplan-dynamisch.md) | AP5 |
| 10 | Ergebnisse und Handlungsempfehlung | Schichtleistung, Durchlauf, Transportauslastung, Sensitivität, historischer Abgleich | [Auswertung](../projekt/ap5-auswertung-dynamisch.md), [Empfehlung](../projekt/ap5-empfehlung.md) | AP5 |
| 11 | Organisation | Arbeitspakete, Schnittstellen, Arbeitsweise | [Arbeitspakete](../projekt/arbeitspakete.md), [CONTRIBUTING](../CONTRIBUTING.md) | Team |

## 2. Abgabeanforderungen und ihre Fundstellen

Die Aufgabenstellung nennt drei gemeinsame Abgaben. Die Inhalte der entfallenen Hausarbeit sind im Repository wie folgt auffindbar.

| Geforderter Inhalt | Fundstelle |
|---|---|
| Datenqualitätsanalyse mit Befundregister | [datenmodell-mes.md](../projekt/datenmodell-mes.md), Abschnitt 4; ausführbare Prüfungen in `src/matsim/daten/qualitaet.py` |
| Entscheidungsmodell mit Definition aller Größen | [planungsverfahren.md](../projekt/planungsverfahren.md), Abschnitt 2; Kennzahlen in [kennzahlen.md](../projekt/kennzahlen.md) |
| Begründete Verfahren | [planungsverfahren.md](../projekt/planungsverfahren.md), Abschnitte 3 bis 5 |
| Simulationsmodell | [logikstruktur.md](../projekt/logikstruktur.md), [simulationskern.md](../projekt/simulationskern.md) |
| Ergebnisse und Handlungsempfehlung mit Gültigkeitsbedingungen | [Aktuelle Empfehlung](../projekt/ap5-empfehlung.md); nur zum Vergleich: [statischer Hauptversuch](../projekt/ap5-ergebnisse.md) |
| Lauffähiger Code: Planung, Simulation und unabhängige Prüfung mit Ein- und Ausgaben, Abhängigkeiten und Beispielaufruf | [README](../README.md), Abschnitt 4; `src/matsim/regeln/`, `src/matsim/modell/simulation.py`, `src/matsim/kennzahlen/pruefung.py`; Abhängigkeiten in `pyproject.toml` |
| Reproduzierbare Nachweise: Datenherkunft, Befundregister, Parameter, Ereignisprotokolle, Basis- und Stressvergleiche, Sensitivität | Datenherkunft in `config/anlage.yaml` (`herkunft`, `beleg`) und [Rohdaten-Hinweise](../data/raw/mes_snapshots/README.md); `python -m matsim.experimente.ap5_dynamisch` prüft die Protokolle und schreibt die [Vergleichstabellen](../results/README.md) |

## 3. Hinweise

- Eine Verbesserung im Modell belegt keine Verbesserung der realen Anlage. Ergebnisse gelten für die dokumentierte Modellgrenze.
- Überarbeitungen von Datenanalyse oder Modell sind mit Begründung dokumentiert, vor allem im [Annahmenkatalog](../projekt/annahmen-und-datenluecken.md).
- Die Zwischenpräsentation vom 18.11.2026 ([`praesentation/Präsentation_Team_A.pptx`](../praesentation/Pr%C3%A4sentation_Team_A.pptx)) ist ein historischer Stand.
