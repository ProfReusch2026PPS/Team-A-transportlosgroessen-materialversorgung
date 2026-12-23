# Tageslauf: Was schafft die Anlage an einem Tag, und wo klemmt es?

Der Tageslauf simuliert eine ganze Schicht mit unregelmäßigen Aufträgen, schwankenden Zeiten und Störungen. Er baut auf dem [Normalbetrieb](normalbetrieb.md) auf und ergänzt drei Dinge: den Abgleich mit 49 echten Abläufen statt einem, Störungen wie in der Historie und den Vergleich aller Regeln V0 bis V4. Alle Zahlen sind Modellergebnisse, keine Messungen am Labor.

## Ergebnis in Kürze

- **Realitätsnähe:** In 49 echten Versorgungsrunden kam die letzte Box im Mittel nach 2.290 s an, im Modell nach 2.286 s. Mit festen Zeiten waren es 1.408 s.
- **Störungen sind entscheidend:** 63 von 229 Kommissionieraufträgen (28 %) enthalten mindestens eine. Ohne sie liegt jedes Zeitmodell deutlich zu niedrig.
- **Engpass:** in jedem untersuchten Fall der Kommissionierplatz. Mehr Robotinos, Boxen oder Werkstückträger erhöhen die Tagesmenge nicht.
- **Rechnerische Kapazität:** rund 41 Produkte je 8 Stunden mit V4. Beobachtet wurden höchstens 13 Produkte an einem Tag.
- **Regel:** V4 mit 60 Minuten Höchstwartezeit hat bei normaler und hoher Last die kürzeste Durchlaufzeit.

## 1. Abgleich mit echten Abläufen

Eine Versorgungsrunde sind drei aufeinanderfolgende Kommissionieraufträge für RASS1, RASS2 und RASS3 mit Sätzen für dieselben Produkte, also genau der Ablauf von V0. Die Historie enthält 53 davon an 38 Tagen. Vier entfallen, weil ein Vorgang mindestens eine Stunde stillstand (A-21). Verglichen wird die Zeit von der Anlage des ersten Auftrags bis zur Ablieferung.

Beim Nachspielen einer Runde fehlen alle Aufträge desselben Tages in der Datenbasis. Das Modell wird also nicht mit den Daten geprüft, aus denen es an dieser Stelle zieht.

| Letzte Box (RASS3), Mittel über 49 Runden | Zeit | echte Zeit im 90-%-Bereich |
|---|---:|---:|
| **echt** | **2.290 s** | |
| feste Zeiten (`basis`) | 1.408 s | – |
| Messwerte ohne Störungen | 1.601 s | 59 % |
| Normalverteilung ohne Störungen (`normalbetrieb`) | 1.626 s | 55 % |
| Messwerte mit Störungen (`tagesbetrieb`) | 2.286 s | 82 % |
| Normalverteilung mit Störungen (`tagesbetrieb_normal`) | 2.327 s | 84 % |

1.000 Läufe je Runde. Ideal wären 90 %. RASS1 (echt 796 s, `tagesbetrieb` 808 s) und RASS2 (1.607 s, 1.603 s) passen ebenfalls. In den 26 Runden ohne Störung treffen beide Zeitmodelle auch ohne Störungen gut (echt 1.524 s, Messwerte 1.485 s, Normalverteilung 1.481 s). Die Parameter der Normalverteilung wurden für diesen Vergleich nicht je Tag neu geschätzt. Mit weniger Läufen schwanken die Mittelwerte spürbar: Der Befehl in Abschnitt 8 rechnet 200 Läufe je Runde und liefert für `tagesbetrieb` 2.269 s.

**Messwerte oder Normalverteilung?** Mit Störungen beschreiben beide die Realität ähnlich gut, und beide führen zur selben Rangfolge der Regeln. Entscheidend ist, ob Störungen vorkommen, weniger die Form der Verteilung.

## 2. Was ein Tageslauf enthält

| Baustein | Umsetzung | Grundlage |
|---|---|---|
| Schicht | 8 Stunden, Start und Ende mit der Schicht, keine Einschwingphase | Annahme A-24, einstellbar |
| Aufträge | zufällige Abstände, im Mittel 1 Produkt je 15 min, Größen wie bei 67 Aufträgen des Standardprodukts | Annahme A-24; Abstände hängen laut Labor vom Versuch ab |
| Zeiten | aus den Messwerten gezogen, Wechselpausen nach Boxgröße (A-20) | MES |
| Störungen | mit beobachteter Häufigkeit und Dauer in Vorlauf, Pick, Wechselpausen und Transport | MES, A-21 |
| Ressourcen | 3 Robotinos, 6 Transportboxen ohne die doppelt verortete Box 11, 20 Werkstückträger | Team, B-11, MES (A-22) |
| Material | immer ausreichend | Nachschub nicht aufgezeichnet (L-11) |

„Fertig“ heißt: Montage an RASS3 abgeschlossen. V0 überspringt hier Stationen ohne freien Übergabeplatz (`nur_freie_plaetze`, A-23). Ohne diese Option bleibt V0 bei hoher Last stehen, wie im [Normalbetrieb](normalbetrieb.md) beschrieben.

## 3. Wie viel schafft die Anlage?

Fertige Produkte je 8-Stunden-Schicht, Mittel über 60 Zufallstage (Seeds 11 bis 70):

| Nachfrage | V0 | V1 | V2/V3 | V4 | Durchlaufzeit V3 / V4 |
|---|---:|---:|---:|---:|---:|
| 1 Produkt je 20 min | 18,5 | 14,8 | 18,6 | 19,0 | 71 / 60 min |
| **1 Produkt je 15 min** | 23,5 | 16,4 | 23,7 | **24,5** | 78 / 68 min |
| 1 Produkt je 12 min | 27,5 | 17,4 | 28,1 | 29,8 | 86 / 76 min |
| 1 Produkt je 9 min | 30,9 | 18,1 | 34,1 | 36,1 | 104 / 95 min |
| 1 Produkt je 6 min | 34,3 | 18,4 | 39,6 | 40,6 | 136 / 131 min |
| 1 Produkt je 4 min | 35,6 | 18,5 | 42,8 | 42,6 | 168 / 167 min |

Einzelne Tage schwanken stark: Bei 1 Produkt je 15 min liegen 90 % der Tage mit V4 zwischen 13 und 34 Produkten. Ab etwa 1 Produkt je 9 min steigt die Menge nur noch wenig, dafür wachsen Bestand und Durchlaufzeit stark.

## 4. Welche Regel?

Die Parameter wurden auf den Seeds 101 bis 140 bei drei Nachfragen gewählt (kleinster mittlerer Bestand) und auf den Seeds 11 bis 70 geprüft. Für V4 bringen mehr als 3.600 s Höchstwartezeit kaum noch etwas.

| V4 (3.600 s) gegenüber | Durchlaufzeit | fertige Produkte | V4 schneller an |
|---|---:|---:|---:|
| V3 (1.500 s) | −10,0 ± 3,0 min | +0,8 ± 0,6 | 49 von 60 Tagen |
| V0 | −12,4 ± 3,3 min | +1,0 ± 0,5 | 52 von 60 Tagen |
| V3, mit Normalverteilung | −12,5 ± 2,5 min | +0,7 ± 0,5 | 53 von 60 Tagen |

(1 Produkt je 15 min, gepaarte Differenzen mit 95-%-Bereich)

V4 bildet eine Charge erst, wenn der Kommissionierplatz frei wird. Bis dahin sammelt es Sätze, ohne den Engpass warten zu lassen. Bei starker Überlast (1 Produkt je 4 min) sind V3 und V4 gleichauf. Die [früheren AP5-Ergebnisse](ap5-ergebnisse.md) galten für feste Zeiten und 12 Produkte. Die endgültige Wahl der Regel trifft das Team.

## 5. Was bringt am meisten?

Eine Änderung nach der anderen, V4, 1 Produkt je 6 min, 60 Tage. Ausgangslage: 40,6 Produkte.

| Änderung | fertige Produkte |
|---|---:|
| 2 oder 6 Robotinos | 40,6 |
| 4 / 12 Transportboxen | 40,0 / 40,6 |
| 1 Übergabeplatz je Station | 40,7 |
| 10 / 40 Werkstückträger | 40,6 / 40,6 |
| Fahrzeiten halbiert | 40,9 |
| Störungen halbiert | 46,6 |
| Pickzeit halbiert | 46,9 |
| Vorlauf halbiert | 51,1 |
| keine Störungen | 55,2 |
| 2 Kommissionierplätze | 64,7 |

Alles, was den Kommissionierplatz entlastet, hilft. Alles andere nicht. Der zweite Kommissionierplatz ist eine Obergrenze, weil die Robotinos dann doppelt so viele Boxen holen müssten.

## 6. Einordnung zum Normalbetrieb

Der [Normalbetrieb](normalbetrieb.md) rechnet mit einem Dreierauftrag alle 30 Minuten, V0 und ohne Störungen. Dieselbe Schicht (48 Produkte in 8 Stunden) mit derselben Normalverteilung, Schritt für Schritt erweitert (60 Seeds, Testreihe `dreierauftraege`):

| | V0 | V4 |
|---|---:|---:|
| wie Normalbetrieb, ohne Störungen | 43,2 | 44,9 |
| mit Störungen | 25,9 | 38,5 |
| mit Störungen, V0 ohne Blockade (A-23) | 33,2 | 38,5 |

Die rund 43 Produkte gelten also für einen störungsfreien Tag. Der Normalbetrieb zählt Produkte erst nach dem Nachlauf (42,45), der Tageslauf nach der Montage an RASS3.

Beim Abschneiden der Normalverteilung bei null werden die Wechselpausen länger als gemessen (im Mittel 70 statt 57 s bei 2 Teilen, 253 statt 194 s ab 6 Teilen). Auf die Lieferzeiten wirkt sich das kaum aus.

## 7. Grenzen

- Die echten Runden umfassen 1 bis 4 Produkte. Einen vollen Tag mit 40 Produkten gab es im Labor nie; die Kapazität ist eine Hochrechnung.
- Störungen und Pausen lassen sich nicht sicher trennen (Auskunft des Dozenten). Die Grenze von einer Stunde ist gesetzt.
- Die Fahrten zu den Quellboxen stecken im gemessenen Vorlauf. Zwischen Tagen mit 2, 3 und mehr aktiven Robotinos gibt es dort keinen erkennbaren Unterschied (77, 45 und 79 Aufträge). Mit nur einem Robotino wird es real langsamer, das bildet das Modell nicht ab.
- Der [Normalbetrieb](normalbetrieb.md) rechnet mit sieben Transportboxen. Mit 4 bis 12 Boxen ändert sich die Tagesmenge um weniger als ein Produkt.
- Personal, Schichtwechsel, Qualität und die Stationen nach RASS3 sind nicht einzeln simuliert.

## 8. Selbst ausprobieren

```powershell
# Ein Tag mit allen Regeln (Messwerte und Normalverteilung)
.\.venv\Scripts\python.exe -m matsim.experimente.tageslauf tagesbetrieb tagesbetrieb_normal
# Testreihen; --seeds 10 für einen schnellen Blick
.\.venv\Scripts\python.exe -m matsim.experimente.tageslauf --reihe auftragslast
.\.venv\Scripts\python.exe -m matsim.experimente.tageslauf --reihe stellschrauben
.\.venv\Scripts\python.exe -m matsim.experimente.tageslauf --reihe dreierauftraege
# Abgleich mit den echten Runden (braucht die importierten Dumps)
.\.venv\Scripts\python.exe -m matsim.daten importiere
.\.venv\Scripts\python.exe -m matsim.experimente.realitaetsabgleich
```

Die Tabellen liegen danach unter `results/tageslauf/` und `results/realitaetsabgleich/`. Eigene Versuche: in [stellschrauben.yaml](../config/testreihen/stellschrauben.yaml) eine Zeile kopieren und ändern. Verstellbar sind alle Werte aus `config/anlage.yaml`, die Nachfrage, die Schichtlänge, die Häufigkeit von Störungen (`stoerungen`), einzelne Zeiten (`faktoren`) und die Parameter der Regeln.
