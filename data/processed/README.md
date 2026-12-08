# Aufbereitete Daten (versioniert)

Kleine Eingabe- und Ergebnistabellen (CSV, Parquet oder JSON), die aus den Dumps abgeleitet sind und von der Simulation oder der Hausarbeit gebraucht werden.

Regeln:

- keine personenbezogenen Daten; `tblcustomer` und `tblusercontrol` werden nie exportiert,
- keine vollständigen Tabellenkopien, nur ausgewertete oder stark verdichtete Daten,
- jede Datei wird von einem Skript oder Notebook im Repo erzeugt; Erzeuger und Snapshot stehen in der Tabelle unten.

| Datei | Erzeugt von | Quelle | Inhalt |
|---|---|---|---|
| `zeitverteilungen.json` | `python -m matsim.daten zeiten` (`matsim.daten.zeiten.leite_verteilungen_ab`) | Snapshot 2026-11-09_1557, `tblfinstep`, `tblfinstepparameter`, `tblmachinereport` | bereinigte Stichproben der Dauern je Parameter von `config/anlage.yaml`; Laden mit `matsim.daten.zeiten.verteilung(name)` |
| `ergebnisse_hauptvergleich.csv` | `python -m matsim.experimente alle` (AP5) | Simulationsläufe, Szenarien `basis`, `bedarfsspitze`, `knappe_boxen`, `knappe_uebergabeplaetze` | eine Zeile je Szenario und Verfahren: K1 bis K9, Wartezeit je Ursache, Prüfergebnis |
| `ergebnisse_kalibrierung.csv` | wie oben | Szenario `kalibrierung` | alle Rasterpunkte der Parameterwahl für V2 bis V4 (#14) |
| `ergebnisse_sensitivitaet_laeufe.csv`, `ergebnisse_sensitivitaet.csv` | wie oben | Szenario `unsicherheit`, 10 Seeds | Kennzahlen je Lauf; Mittel, Streuung und gepaarter Vergleich gegen V0 mit 95-%-Intervall |
| `ergebnisse_validierung_0911.csv` | wie oben (`matsim.experimente.validierung`) | Szenario `validierung_0911`, Beobachtungen aus `logikstruktur.md` und `anlage.yaml` | Ablieferung und erste Montage je Station: Modell, Nachrechnung mit Tageswerten, Beobachtung |
