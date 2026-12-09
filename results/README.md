# Ergebnisse (lokal, nicht versioniert)

Ablage je Lauf: `results/<szenario>/<verfahren>/seed_<seed>/` mit `ereignisse.csv`, `kennzahlen.json` und `pruefbericht.json`.

Alle Ergebnisse sind aus Code, `config/` und Seeds reproduzierbar und werden deshalb nicht versioniert. Für die Hausarbeit ausgewählte, kleine Tabellen kommen nach `data/processed/`.

Die komplette [AP5-Kampagne](../projekt/ap5-ergebnisse.md) schreibt nach `results/ap5/`. `vergleich.csv` enthält pro Abschlusslauf vier Zeilen (gesamt, RASS1–3); `paarvergleich.csv` enthält die gepaarten Differenzen der Unsicherheitsläufe. `kalibrierung.csv`, `parameter.json` und `referenz_0911.csv` trennen Parameterwahl und historischen Abgleich von den Abschlussdaten.
