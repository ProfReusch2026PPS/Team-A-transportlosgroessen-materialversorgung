# AP5 – Welche Materialsätze zusammen versenden, wie lange warten?

> **Archiv – früherer, überwiegend statischer Simulationsstand.** Die Annahme fester Prozesszeiten im Hauptvergleich bildete die tatsächlichen Schwankungen unzureichend ab. Die damaligen Antworten und die separate Unsicherheitsreihe bleiben ausschließlich zum Vergleich erhalten. Maßgeblich sind die [dynamische AP5-Auswertung](ap5-auswertung-dynamisch.md) und die [neue Empfehlung](ap5-empfehlung.md).

**Ergebnis für WPNo 1000 in der modellierten Laborfabrik:** Nicht auf eine feste Zahl von Sätzen warten, unabhängig davon, was im Werk passiert. Bei gleichmäßigem Bedarf sind zwei Lösungen sinnvoll: **acht gut gefüllte Lieferungen**, wenn Fahrten knapp sind, oder **zehn bedarfsgerechter gebildete Lieferungen**, wenn das Material möglichst früh an den Stationen liegen soll. Bei einer Bedarfsspitze oder nur drei freien Boxen war die stärkere Bündelung auch für die Montage besser. Bei einem Produkt je 30 Minuten brachte absichtliches Warten dagegen **keine einzige eingesparte Fahrt**.

Das ist eine bedingte Empfehlung aus einer Offline-Simulation, keine Freigabe für eine Umstellung des MES. Insbesondere bildet das Modell die historischen Lieferzeiten zu optimistisch ab (Abschnitt 6).

## 1. Was verglichen wurde

- **Entscheidung:** Pro Zielstation vollständige, noch nicht gebundene Materialsätze auswählen und die Charge freigeben. Ein Satz bleibt seinem Auftrag zugeordnet. RASS1 und RASS2 benötigen je zwei Teile, RASS3 ein Teil. Maximal acht Positionen je Box: also höchstens **4 / 4 / 8 Sätze**. Keine Mischung verschiedener Zielstationen.
- **Versuch:** Je Abschlusslauf zwölf Produkte, 36 Sätze, 60 Teile; ein Kommissionierplatz, zwei gemeinsame Fahrzeuge, normalerweise sieben freie Boxen und zwei Übergabeplätze je Station. Für diesen Vergleich sind zwölf Einheiten jeder benötigten PNo verfügbar. Das ist eine Versuchsannahme, **nicht** der reale Anfangsbestand, der nur vier vollständige Produkte deckt. Die Modellanlage selbst wurde dafür nicht umgeschrieben.
- **Faire Eingaben:** Verfahren eines Szenarios erhalten dieselben vorab erzeugten Bedarfe und Dauerfolgen. Freigabe und Bedarfseingang fallen im Hauptversuch zusammen. Der erste und der letzte Auftrag zählen; reguläres Ende erst nach abgeschlossener Montage und Rückkehr der Boxen. Harte Grenze: 43.200 s.
- **Parameterwahl:** 40 Kandidaten auf einem getrennten 360-s-Bedarfstakt: 20 für V2, 14 für V3, sechs für V4. Kriterium: vollständiger Abschluss, dann geringste mittlere materialbedingte Montageverzögerung; Gleichstände nach verpassten Gelegenheiten, Fahrten und Bereitstellungszeit. Details und Raster im [Versuchsplan](versuchsplan.md). Für die folgenden Vergleiche blieben die Parameter unverändert.

| Regel | Eingefrorene Ausprägung |
|---|---|
| V0 – Referenz | Stationen zyklisch; nächste Box erst nach Ablieferung der vorherigen |
| V1 – Einzelversorgung | Einen vollständigen Satz so früh wie möglich binden |
| V2 – Füllschwelle | Bei acht Positionen freigeben, sonst Restfrist **1.500 s (25 min)** ab ältestem Satz |
| V3 – Zeitgrenze | Ebenfalls **1.500 s**, bei voller Box früher. Die alternativ geprüfte Produktionsdringlichkeit gewann die Kalibrierung nicht |
| V4 – engpassabhängig | Bei freiem Kommissionierplatz die dringendste versorgbare Station sofort bedienen und ihre bereits offenen Sätze mitnehmen; bei belegtem Platz sammeln. **1.200 s (20 min)** als Sicherheitsfrist zur Bindung, nicht als vorgeschriebene Wartezeit |

**Die Frist ist kein Liefertermin.** Bestand und Box müssen verfügbar sein. Nach der Bindung können Kommissionierung, Fahrzeug oder Übergabeplatz weitere Zeit kosten. V2 und V3 haben in der gewählten Konfiguration dieselbe wirksame Auslösebedingung; ihre übereinstimmenden Ergebnisse sind kein zweiter unabhängiger Nachweis. Auch der genaue V4-Wert ist nicht eindeutig: 1.200, 1.800, 2.400 und 3.600 s erzielten auf der Kalibrierung dieselben 486,1 s mittlere Montageverzögerung und 13 Hinfahrten. Die kürzeste dieser gleichwertigen Fristen wurde gewählt.

## 2. Materialversorgung und Transportaufwand

**Basis:** ein neues Produkt alle 240 s. K4 ist die Zeit vom Bedarfseingang bis zur Lieferung. K5 zählt nur den Verlust *an der jeweiligen Station* infolge fehlenden Materials, nicht eine bereits an einer Vorgängerstation entstandene Verspätung. K8 zählt Weiterfahrten, keine unterschiedlichen Werkstücke. Alle Zeitmittel je Satz schließen die Nullwerte ein.

| Regel | Hinfahrten + Rückfahrten | Ø Boxfüllung hin | Fahrzeugbindung hin + zurück | Belegung der Flotte | Ø K4 | Ø K5 | K8 | Gesamtlauf |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| V0 | 10 + 10 | 75,0 % | 1.920 s | 15,9 % | 1.817 s | 766,1 s | 197 | 6.053 s |
| V1 | 36 + 36 | 20,8 % | 6.912 s | 27,4 % | 5.162 s | 1.726,7 s | 444 | 12.620 s |
| V2 / V3 | 8 + 8 | 93,8 % | 1.536 s | 14,8 % | 1.749 s | 587,2 s | 151 | 5.202 s |
| V4 | 10 + 10 | 75,0 % | 1.920 s | 18,6 % | 1.489 s | 583,3 s | 150 | 5.168 s |

**Was die zusätzlichen Fahrten kaufen:** V4 stellt das Material gegenüber V2/V3 im Mittel **260 s früher** bereit. Der Unterschied für die Montage ist viel kleiner: **3,9 s je Satz** und **eine** verpasste Gelegenheit weniger im gesamten Basislauf. Dafür benötigt V4 zwei zusätzliche beladene Fahrten und zwei Rückfahrten, insgesamt **384 Fahrzeugsekunden**. Gegen V0 erzielt V4 dagegen mit derselben Fahrtenzahl deutlich bessere Montageversorgung. Es wäre falsch, aus dem kleinen Basisvorteil gegenüber V2/V3 ein generelles „V4 gewinnt“ abzuleiten.

| Bedingung (jeweils zwölf Produkte) | V0 | V1 | V2 / V3 | V4 | Folgerung |
|---|---:|---:|---:|---:|---|
| Basis, alle 240 s | 766,1 | 1.726,7 | 587,2 | **583,3** | Fast gleichauf bei der Montage; 8 statt 10 Hinfahrten mit V2/V3 |
| Spitze: sechs der zwölf Produkte im 20-s-Abstand | 882,8 | 1.851,1 | **676,7** | 707,8 | V2/V3: 174 statt 182 Weiterfahrten und 8 statt 10 Hinfahrten |
| Nur drei statt sieben Boxen | 987,8 | 1.726,7 | **626,1** | 735,0 | V2/V3: 109 s weniger K5 je Satz und 28 weniger Weiterfahrten als V4 |
| Nur ein Übergabeplatz je Station | 758,3 | 1.726,7 | 587,2 | **583,3** | Gegenüber der Basis kaum Änderung; der zweite Platz war hier nicht der Hauptengpass |
| Schwacher Bedarf, alle 1.800 s | 326,7 | **280,0** | 793,3 | **280,0** | Alle brauchen 36 Hinfahrten. V1/V4 liefern früher, ohne mehr zu fahren |

Tabellenwerte: Ø K5 in Sekunden. Bei der Spitze ist die mittlere **Bereitstellung** mit V4 trotzdem schneller (1.856 statt 2.062 s): Eine schnellere Durchschnittslieferung gewährleistet nicht, dass die richtigen Sätze vor der jeweiligen Werkstückankunft da sind.

```mermaid
xychart-beta
    title "Materialbedingte Montageverzögerung – Basisfall"
    x-axis ["V0", "V1", "V2", "V3", "V4"]
    y-axis "Sekunden pro Satz" 0 --> 1800
    bar [766, 1727, 587, 587, 583]
```

## 3. Transportauslastung und tatsächliche Lose je RASS

Die **Boxfüllung** zählt belegte Positionen nur auf beladenen Hinfahrten. Der **Flottenanteil** zählt die Fahrzeugbindungszeit für Hin- und Rückfahrten der betreffenden Station, dividiert durch `2 Fahrzeuge × Laufdauer`. Die drei Anteile addieren sich zur Belegung der gemeinsamen Flotte. Es sind **keine** drei separaten Fahrzeugpools. Die modellierten Fahrten enthalten keine eigenständigen Quellboxaufträge; die Prozente sind **nicht** die gesamte reale Robotino-Auslastung.

| Basisregel | Station | Hin / zurück | Sätze je Box in zeitlicher Folge | Ø Füllung | Bindung hin / zurück | Anteil Flotte | Ø lokale K5 / K8 gesamt |
|---|---|---:|---|---:|---:|---:|---:|
| V2/V3 | RASS1 | 3 / 3 | 4, 4, 4 | 100 % | 288 / 288 s | 5,54 % | 1.377 s / 118 |
| V2/V3 | RASS2 | 3 / 3 | 4, 4, 4 | 100 % | 288 / 288 s | 5,54 % | 210 s / 18 |
| V2/V3 | RASS3 | 2 / 2 | 7, 5 | 75 % | 192 / 192 s | 3,69 % | 175 s / 15 |
| V4 | RASS1 | 4 / 4 | **1, 3, 4, 4** | 75 % | 384 / 384 s | 7,43 % | 1.458 s / 125 |
| V4 | RASS2 | 4 / 4 | **2, 4, 4, 2** | 75 % | 384 / 384 s | 7,43 % | 175 s / 15 |
| V4 | RASS3 | 2 / 2 | **6, 6** | 75 % | 192 / 192 s | 3,72 % | 117 s / 10 |

Die Ø-Füllung von 75 % bedeutet bei RASS1/2 **drei**, bei RASS3 **sechs** Sätze. V4 verbessert im Basisfall RASS2 und RASS3, aber **nicht RASS1**: Dort verpasst es sieben Gelegenheiten mehr als V2/V3. Die Systemempfehlung ist also nicht automatisch das Beste für jede Station. Einzelversorgung belegt dagegen nur 25 % der Positionen nach RASS1/2 und 12,5 % nach RASS3; sie benötigt zwölf Hinfahrten je Station.

**Wie lange wurde wirklich gesammelt?** Bei V2/V3 war die RASS1-/RASS2-Box jedes Mal nach **720 s (12 min)** ab dem ältesten Satz voll: vier Sätze im Abstand von 240 s. An RASS3 griff nach **1.500 s** zweimal die Restfrist, deshalb 7 und 5 statt 8 Sätze. V4 band seine erste RASS1-Box **sofort**, die zweite nach **550 s**, danach nach je **1.200 s**. An RASS2 waren es **372, 1.200, 1.200, 1.200 s**; an RASS3 zweimal **1.200 s**. Das sind beobachtete Zeiten **bis zur Bindung**, keine Lieferzeiten und keine Soll-Losgrößen.

## 4. Warum sich die Regeln unterschiedlich verhalten

Bei V1 fällt der Vorlauf des Kommissionierplatzes für jede der 36 Einzelboxen an. Er war **12.372 von 12.620 s (98,0 %)** belegt, die Transportflotte nur **27,4 %**. Mehr Fahrzeuge zu fordern, nur weil die Versorgung langsam ist, träfe hier nicht den beobachteten Engpass. Bei V2/V3 sind es acht Kommissionierungen mit insgesamt 3.988 s Belegungszeit, bei V4 zehn mit 4.640 s.

| Basis: freiwilliges und erzwungenes Warten, Ø s je Satz | Bündelung | Bestand | freie Box | Kommissionierung | Fahrzeug | Zielplatz |
|---|---:|---:|---:|---:|---:|---:|
| V0 | 1.242 | 0 | 0 | 440 | 1 | 0 |
| V1 | 0 | 0 | 3.123 | 1.905 | 0 | 0 |
| V2/V3 | 533 | 0 | 0 | 1.082 | 0 | 0 |
| V4 | 673 | 0 | 0 | 672 | 10 | 0 |

Eigene Pick- und Fahrzeit kommen hinzu. K7 klassifiziert freiwilliges **Nichtbinden** auch dann als Bündelung, wenn der Kommissionierplatz noch belegt ist. Deshalb ist nicht jede so gezählte Sekunde vermeidbare Lieferverzögerung. Mit nur drei Boxen mussten V2/V3 im Mittel **667 s** und V4 **765 s** je Satz auf eine freie Box warten. Mit nur einem Übergabeplatz wartete V4 dagegen im Mittel **12 s** je Satz auf Stationskapazität, V2/V3 **0 s**.

**Verpasste Gelegenheit ≠ Stationsstillstand:** Im V4-Basislauf lauten K8 und tatsächliche unbelegte Zeit K9: RASS1 **125 / 3.536 s**, RASS2 **15 / 3.716 s**, RASS3 **10 / 4.412 s**. RASS3 hat die wenigsten verpassten Gelegenheiten, aber die meiste unbelegte Zeit. Die Station hat auch dann nichts zu tun, wenn kein Werkstück ankommt. Welcher Teil ihrer gesamten unbelegten Zeit *allein* durch fehlendes Material verursacht wurde, ist ohne einen kontrafaktischen Verlauf nicht eindeutig messbar; dafür wird kein Schätzwert als Messung ausgegeben. Durch die feste Wiederkehrzeit von 140 s sind K5 und K8 in diesen Versuchen eng gekoppelt, also keine zwei unabhängigen Belege für denselben Vorteil.

## 5. Hält das Ergebnis bei unterschiedlich langen Fahrten?

**60 gepaarte Bedarfs-/Dauerverläufe × fünf Regeln = 300 Simulationsläufe.** Der Bedarf blieb im 240-s-Basistakt. Nur der beladene Fahrauftrag wurde aus 169 bereinigten empirischen Werten gezogen (52–243 s, Median 96 s). Beim n-ten Auftrag bekam jede Regel dieselbe Ziehung; nicht genutzte Ziehungen ändern die anderen Verfahren nicht. Die 96 s Rückfahrtdauer sind weiterhin eine Annahme. Mittel ± Stichprobenstandardabweichung über die 60 Läufe:

| Regel | Ø Hinfahrten | Ø K4 in s | Ø K5 in s | Ø K8 | Ø Anteil Flotte |
|---|---:|---:|---:|---:|---:|
| V0 | 10,03 | 1.855 ± 72 | 775,4 ± 27,1 | 199,4 | 16,55 % |
| V1 | 36 | 5.171 ± 6 | 1.730,5 ± 5,5 | 445,0 | 28,60 % |
| V2/V3 | 8 | 1.761 ± 13 | 594,1 ± 8,5 | 152,8 | 15,67 % |
| V4 | 10 | 1.495 ± 14 | 584,6 ± 10,4 | 150,3 | 19,49 % |

- **V4 gegenüber V0:** in **60/60** Paaren weniger Montageverzögerung, im Mittel **190,8 s je Satz weniger**. Gepaarter 95-%-Bootstrapbereich für V4 minus V0: **−196,5 bis −184,9 s**.
- **V4 gegenüber V2/V3:** in **46/60** Paaren weniger Verzögerung, in **3** Gleichstand und in **11** mehr. Im Mittel **9,5 s je Satz weniger** (95-%-Intervall **−12,4 bis −6,4 s**), aber in **allen 60** Paaren zwei zusätzliche Hinfahrten. Der stärkere Unterschied lag erneut in der Bereitstellung: im Mittel **266,0 s früher**.
- **Nach Ziel bei unsicherer Fahrzeit:** mittlere Flottenanteile RASS1 / RASS2 / RASS3: **6,03 / 5,76 / 3,88 %** mit V2/V3 gegenüber **7,84 / 7,70 / 3,95 %** mit V4. Die mittlere Zahl der Sätze je Box blieb **4 / 4 / 6** bzw. **3 / 3 / 6**. Der Anteil an der Flottenkapazität hängt auch davon ab, wie schnell der gesamte Auftrag beendet ist.

Die Intervalle beschreiben die Monte-Carlo-Unsicherheit **unter diesem Modell und dieser Zeitverteilung**. Sie sind weder ein Vorhersageintervall für die Fabrik noch ein Beweis, dass 20 oder 25 Minuten allgemein optimal sind.

## 6. Gegenprobe mit dem MES am 09.11.2026

Nullpunkt ist der geplante Start des ersten Kommissionierauftrags 9177 um **15:05:15**. Beobachtungen aus dem letzten Snapshot: Auslagerstarts der drei Werkstücke 153, 194 und 243 s später; als Lieferung zählt der **Start** von OpNo 215. Im V0-Modell sind die drei Anforderungen je Station von Anfang an bekannt, die Werkstücke werden zu den beobachteten Zeiten freigegeben. Das ist ein Struktur- und Zeitvergleich, kein vollständiger Nachbau der Auftragsentstehung.

| Ziel | Historische erste Lieferung | MES ab Nullpunkt | V0 ab Nullpunkt | V0 zu früh |
|---|---|---:|---:|---:|
| RASS1 | 15:17:44 | 749 s | 560 s | 189 s (25 %) |
| RASS2 | 15:34:54 | 1.779 s | 1.120 s | 659 s (37 %) |
| RASS3 | 15:45:07 | 2.392 s | 1.611 s | 781 s (33 %) |

**Was bestätigt ist:** dieselbe Stationsfolge, jeweils eine Box mit drei vollständigen Sätzen, steigende Lieferzeit über die drei Stationen. **Was nicht bestätigt ist:** die absolute Dauer. Das Modell liefert 3:09 bis 13:01 min zu früh. Es verwendet typische statt tagesgenauer Vorläufe/Quellboxwechsel. Robotinos transportieren real auch Quellboxen, im Modell nur indirekt als Kommissionierzeit berücksichtigt. Auftragsentstehung, Zufahrt, Wiederkehr- und Rückfahrregel sind weitere Unsicherheiten. Welcher Anteil der Abweichung auf welche Ursache entfällt, belegt dieser eine Ablauf nicht. Quellen: [MES-Befundregister B-08/B-22](datenmodell-mes.md), [Stichprobe 9178](stichprobe-auftrag-9178.md), [Annahmen und Datenlücken](annahmen-und-datenluecken.md).

## 7. Empfehlung und Reproduktion

1. **Mit gleichmäßigem Bedarf beginnen:** V2/V3 ist eine transportarme Ausgangsregel; V4 ist die Alternative, wenn die im Mittel rund vier Minuten frühere Materialbereitstellung zwei zusätzliche beladene Fahrten pro zwölf Produkte rechtfertigt. Bezogen nur auf die Montage ist der Unterschied klein.
2. **Bei Bedarfsspitze oder knappem Boxbestand:** Im getesteten Bereich V2/V3 bevorzugen. Ganze Sätze einer Station bis zur vollen Box bündeln, Rest spätestens zur Entscheidungsfrist von 25 min freigeben, sofern Material und Box verfügbar sind. Hier spart das auch gegenüber V4 Fahrten **und** Montageverzögerung.
3. **Bei langen Bedarfslücken:** Keine Mindestfüllung abwarten, wenn der Platz frei ist. Im getesteten 30-min-Takt verursachten 25 min Sammeln dieselbe Zahl von Transporten und deutlich mehr verpasste Montagen. Eine exakte Umschaltgrenze zwischen den untersuchten Takten ist **nicht** bestimmt; auch eine online zwischen Verfahren wechselnde Regel wurde nicht getestet.
4. **Vor Einsatz im Labor:** Quellboxfahrten, Ankunft/Wiederkehr der Werkstücke und Leerboxrückläufe an mehreren Tagen aufzeichnen. Danach den V0-Zeitabgleich und die Vergleiche wiederholen. Die vorliegenden Regeln bleiben überprüfbare Empfehlungen für das Modell.

**Nachweise und Wiederholung** (im Repo, nach Installation gemäß [README](../README.md)):

```powershell
.\.venv\Scripts\python.exe -m matsim.experimente.kampagne
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
```

- Eine Abschlusskampagne enthält **40 Kalibrierläufe + 1 historischen V0-Lauf + 25 deterministische Vergleichsläufe + 300 Unsicherheitsläufe = 366 Läufe**. Alle endeten regulär und ohne Prüfverstoß. In allen 325 Abschlussläufen wurden 36 Montagen abgeschlossen; kein offener Restbedarf. K6 ist dabei null, weil jeder Lauf erst nach der letzten Montage und Rückkehr aller Boxen regulär endet und alle Läufe dieses Endkriterium vor der Zeitgrenze erreichen; dass K6 bei einem Abbruch an der Zeitgrenze zählt, belegen Tests ([Kennzahlen](kennzahlen.md), Abschnitt 5). K1–K9 werden aus dem Protokoll berechnet, nicht aus internen Erfolgszählern des Planers.
- Eine vollständige Neuausführung in einem leeren Ausgabeordner erzeugte **dieselben 1.208 Dateien bytegenau** (SHA-256). Diese Wiederholung ist ein Reproduzierbarkeitsnachweis, kein zusätzliches statistisches Sample. Zusätzlich wurden für 366 Protokolle mit **520.424 Ereignissen** die Füllung, Hin-/Rückzahlen und Summen der Flottenanteile aller **1.098 Stationsauswertungen** aus den Ereignissen gegengeprüft.
- Die unabhängige Prüfung kontrolliert u. a. Mengenbilanz, Bindungen, Stationsreinheit, Satzvollständigkeit, Kapazitäten, Vorgängerfolge, K4-Zerlegung und Restbedarf. Manipulationstests verändern u. a. Menge, Pickdauer, Warteursache, Zielstation, Fahrzeugbindung und Laufende. **Tests: 330 bestanden, nur zwei Live-MariaDB-Tests mangels Verbindung übersprungen; Ruff ohne Befund.** Die sechs lokalen MES-Snapshots wurden für die Datentests nur lesend verwendet.
- Ausgaben (lokal erzeugt, nicht versioniert; siehe [Ergebnisablage](../results/README.md)): `results/ap5/vergleich.csv` (alle Abschlussläufe, gesamt und pro Station), `results/ap5/paarvergleich.csv` (gepaarte Differenzen), `results/ap5/kalibrierung.csv` und `results/ap5/parameter.json` (Parameterwahl), `results/ap5/referenz_0911.csv` (Referenzabgleich). Diese Dateien werden durch den Befehl oben erzeugt. Unter jedem Lauf liegen Ereignisse, Kennzahlen einschließlich Boxfüllungshistogramm und Prüfbericht. **SHA-256 von `vergleich.csv`:** `e6de170193c4dfd0d74b6f6739bcaca6550d500c9cb1ba15a73ee3d7f1e6c642` (Python 3.14.4, SimPy 4.1.2). Eine erneute Ausführung am 10.12.2026 auf einem frischen Klon mit Python 3.13 und SimPy 4.1.2 ergab dieselbe Prüfsumme.
