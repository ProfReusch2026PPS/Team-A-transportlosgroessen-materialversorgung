# Notebooks

Explorative Analysen. Wiederverwendbare Logik gehört nach `src/matsim/`, nicht ins Notebook.

| Präfix | Paket | Beispiel |
|---|---|---|
| `01_` | AP1 Daten | `01_daten_zeitverteilungen.ipynb` |
| `02_` | AP2 Methodik | `02_methodik_zielkonflikte.ipynb` |
| `03_` | AP3 Simulationskern | `03_modell_handrechnung.ipynb` |
| `04_` | AP4 Planungsverfahren | `04_regeln_enumeration.ipynb` |
| `05_` | AP5 Auswertung | `05_auswertung_vergleich.ipynb` |

Jedes Paket ändert nur Notebooks mit dem eigenen Präfix. Installation: `pip install -e ".[notebooks]"`. Notebooks ohne Ausgaben speichern, wenn die Ausgaben Rohdaten zeigen.

## Vorhandene Notebooks (Stand 10.12.2026)

| Notebook | Paket | Status |
|---|---|---|
| `03_modell_simpy_einstieg.ipynb` | AP3 | Lernnotebook zur SimPy-Einarbeitung (#17); kein Ergebnis für den Verfahrensvergleich, ohne gespeicherte Ausgaben |
| `04_regeln_enumeration.ipynb` | AP4 | aktuell: Enumeration eines kleinen Falls (#13) mit den eingefrorenen Parametern aus `config/szenarien/basis.yaml`; Zusammenfassung in [planungsverfahren.md](../projekt/planungsverfahren.md), Abschnitt 4 |
| `04_v4_vorabvergleich.ipynb` | AP4 | historisch: Vorab-Vergleich vor der Wahl von V4 (#12) mit Beispielparametern; nicht die Ergebnisse der Abgabe |

Die aktuellen Ergebnisse entstehen mit `python -m matsim.experimente.ap5_dynamisch` ([AP5-Auswertung](../projekt/ap5-auswertung-dynamisch.md)). Die frühere Kampagne bleibt als [historischer Vergleich](../projekt/ap5-ergebnisse.md) erhalten.
