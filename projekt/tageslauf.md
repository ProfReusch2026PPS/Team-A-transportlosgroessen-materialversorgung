# Tageslauf: Modellprüfung aus AP3 und Übergang zu AP5

**Die vorläufigen Verfahrens- und Kapazitätsangaben dieses Tageslaufs sind
durch den dynamischen AP5-Vergleich ersetzt.** Die aktuellen Zahlen für eine
und drei Schichten stehen in der [Auswertung](ap5-auswertung-dynamisch.md),
die Entscheidung je Bedarfslage in der [Handlungsempfehlung](ap5-empfehlung.md).
Der [Versuchsplan](ap5-versuchsplan-dynamisch.md) beschreibt die Einstellungen.

## 1. Abgleich mit den bereitgestellten Daten

Eine Versorgungsrunde besteht hier aus drei aufeinanderfolgenden
Kommissionieraufträgen für RASS1, RASS2 und RASS3, die dieselben
Produktionspositionen versorgen. Die AP3-Voruntersuchung fand 53 Runden
an 38 Tagen. Vier Runden entfielen wegen langer Unterbrechungen (A-21).
Gemessen wurde ab `PlannedStart` des ersten Kommissionierauftrags, also
dem frühestmöglichen Start, nicht zwingend der Auftragserstellung.
Die 49 Runden stammen aus den vorhandenen Daten, nicht aus einem neuen
Laborversuch. Sie sind kein Beleg für die Leistung einer ganzen Schicht.

Bei der empirischen Variante schließt der
[Realitätsabgleich](../src/matsim/experimente/realitaetsabgleich.py)
den jeweiligen Tag aus der Schätzung aus. Das Normalprofil wird dabei
nicht je Tag neu geschätzt. AP5 nutzt für den separaten V0-Abgleich den
09.11.2026, der vollständig außerhalb des Normalprofils liegt.

## 2. Warum die Ergebnisse nicht direkt vergleichbar sind

| Merkmal | AP3-Tageslauf | Dynamische AP5-Auswertung |
|---|---|---|
| Fertigmeldung | Montageende an RASS3 | Produktende einschließlich Nachlauf; Auftrag erst nach letzter Position |
| Auftragsgrößen | Breiterer Bestand von 67 Aufträgen | 54 vollständige Standardaufträge aus dem Normalprofil |
| Transportboxen | Sechs im letzten Snapshot eindeutig freie Boxen | Sieben laut Versuchsaufbau, zusätzlich Engpassversuch mit drei |
| Zeiten | Messwerte oder Normalzeiten mit zusätzlichen Verzögerungen | Positive Normalzeiten, zusätzliche Verzögerungen als eigene Sensitivität |
| Dauer | Einzelner Tageslauf, standardmäßig 8 h | 8 h und 24 h ohne Zurücksetzen zwischen Schichten |

Aus dem Tageslauf werden die begrenzten Werkstückträger (A-22), das
Überspringen voller Ziele bei V0 (A-23) und die getrennten Zufallsströme
übernommen. Verzögerungen in Vorlauf, Pick, Wechselpausen und Transport
sind statistisch identifizierte lange Dauern. Ein historisches Protokoll,
das Störungen von Laborpausen trennt, liegt nicht vor.

## 3. Reproduktion

```powershell
# Maßgebliche AP5-Auswertung
.\.venv\Scripts\python.exe -m matsim.experimente.ap5_dynamisch
# Optional: Modellvergleich bis RASS3, keine AP5-Abschlusszahlen
.\.venv\Scripts\python.exe -m matsim.experimente.tageslauf tagesbetrieb tagesbetrieb_normal
# Optional: historische Runden nach lokalem Import der vorhandenen Dumps
.\.venv\Scripts\python.exe -m matsim.experimente.realitaetsabgleich
```

Die drei Befehle verwenden getrennte Zielordner. Hinweise zu den Ausgaben
stehen in der [Ergebnisablage](../results/README.md).
