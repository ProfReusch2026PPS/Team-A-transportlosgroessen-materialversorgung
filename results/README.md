# Ergebnisse (lokal, nicht versioniert)

Ablage je Lauf: `results/<szenario>/<verfahren>/seed_<seed>/` mit `ereignisse.csv`, `kennzahlen.json` und `pruefbericht.json`.

Alle Ergebnisse sind aus Code, `config/` und Seeds reproduzierbar und werden deshalb nicht versioniert (`.gitignore`). Auch die Ereignisprotokolle werden nicht mitgeliefert; sie entstehen bei jedem Aufruf neu. Ältere lokale Ordner unter `results/` aus früheren Programmständen sind keine Abgabeergebnisse; maßgeblich ist ein neuer Lauf der Kampagne.

Die komplette [AP5-Kampagne](../projekt/ap5-ergebnisse.md) schreibt nach `results/ap5/`. `vergleich.csv` enthält pro Abschlusslauf vier Zeilen (gesamt, RASS1–3); `paarvergleich.csv` enthält die gepaarten Differenzen der Unsicherheitsläufe. `kalibrierung.csv`, `parameter.json` und `referenz_0911.csv` trennen Parameterwahl und historischen Abgleich von den Abschlussdaten.
