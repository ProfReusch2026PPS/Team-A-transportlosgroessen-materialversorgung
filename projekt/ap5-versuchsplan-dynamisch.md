# AP5 – Versuchsplan für den dynamischen Verfahrensvergleich

**Fragestellung:** Wann lohnt es sich, weitere Sätze für dieselbe Station
abzuwarten, statt die nächste Box sofort zu versenden? Wir vergleichen die
fünf bestehenden Verfahren bei identischen Eingängen. Ein Arbeitstag besteht
aus einer oder drei Schichten. Der Vergleich ist eine Modellrechnung und
keine Zusage, wie viele Produkte das Labor an einem Tag herstellen kann.

[Auswertung](ap5-auswertung-dynamisch.md) · [Handlungsempfehlung](ap5-empfehlung.md) ·
[Ergebnisdateien](../results/README.md) · [Annahmen A-25 bis A-29](annahmen-und-datenluecken.md)

## 1. Reproduktion

Im Repo nach der [Installation](../README.md#4-schnellstart):

```powershell
.\.venv\Scripts\python.exe -m matsim.experimente.ap5_dynamisch
```

Der Standardordner `results/ap5_lauf/` ist von den [veröffentlichten Tabellen](../results/README.md)
getrennt. Jeder Lauf erzeugt die Excel-Fassungen unter `ergebnisse/` und `details/`.
Für weitere Läufe einen neuen Ordner angeben, z. B. `--ausgabe results\wiederholung`.
`--prozesse 4` bestimmt nur, wie viele Prozesse gleichzeitig rechnen. Der
[Versuchscode](../src/matsim/experimente/ap5_dynamisch.py) leitet die Fälle aus
[tagesbetrieb_normal.yaml](../config/szenarien/tagesbetrieb_normal.yaml) ab.
Die Fallnamen steuern zusätzlich die zeitliche Verdichtung der Spitze und die
historischen Iststarts. Die Ausführung braucht die beiden versionierten Zeitprofile,
keine SQL-Dumps, keine Verbindung zum Labor und keinen neuen Laborversuch.

## 2. Welche Daten und welche Regeln?

Wir verwenden die [AP3-Zeitparameter](../data/processed/normalmodell.json) für
das Standardprodukt WPNo 1000. Ihre Herleitung, die Ausscheidung mehrtägiger
und fehlerhafter Aufträge sowie die Grenzen der Normalannahme stehen im
[Normalbetrieb](normalbetrieb.md). Aus 54 geeigneten Aufträgen stammen die
Gewichte für 1/2/3/5/7 Produkte: 46/2/4/1/1. Seltene Größen sind damit
unsicher. Wir ziehen **keine** normalverteilten Stückzahlen.

Die simulierten Auftragsabstände sind exponentialverteilt. Der mittlere
Abstand zwischen Aufträgen ist der angegebene Produkttakt × 74/54.
Die Nachfrage ist eine Versuchsannahme, nicht aus `PlannedStart` abgeleitet.
Die manuelle Freigabe erfolgt unmittelbar; ohne freien Träger kann sich der
physische Start verzögern. Die Prozesszeiten entstehen bei jedem Vorgang
aus positiven, bei null abgeschnittenen Normalverteilungen. Ausbleibende
Wechselpausen werden separat modelliert.

| Verfahren | Vorab festgelegte Einstellung |
|---|---|
| V0 | Bestehende zyklische Referenz, eine Lieferung zur Zeit; Ziele ohne freien Übergabeplatz überspringen (A-23). |
| V1 | Einen vollständigen Satz pro Box sofort binden, sobald möglich. |
| V2 | Ab vier belegten Positionen oder nach 25 Minuten auslösen. Vier ist eine Auslöseschwelle, keine Obergrenze. |
| V3 | Bis zur vollen Box warten, höchstens 25 Minuten. |
| V4 | Bei freier Kommissionierung die dringendste versorgbare Station bedienen und passende Sätze mitnehmen. Sonst bis zur Freigabe des Platzes sammeln, spätestens nach 60 Minuten zur Bindung vorsehen. |

Die Fristen betreffen die **Bindung**, nicht die Lieferung. Fehlende Boxen
oder Teile können den Versand weiter verzögern. V2 mit acht Positionen wäre
in der bisherigen Einstellung funktional kaum von V3 zu unterscheiden.
Vier Positionen machen den Unterschied zwischen halber und voller Box prüfbar.
Wir vergleichen diese Konfigurationen, keine nachträglich ausgewählten
Optimalwerte. Die Verfahren selbst bleiben unverändert.

## 3. Fälle

Ein Kommissionierplatz, drei Robotinos, sieben Transportboxen zu je acht
Teilen, zwei Übergabeplätze je Montagestation und 20 Werkstückträger.
Die sieben Boxen sind der Versuchsaufbau, keine nachträgliche Zuordnung der
doppelt gebuchten Box 11. Der Szenariobestand von 400 je benötigtem Teil
deckt die Eingänge ab. Getestet wird die Materialversorgung, nicht der Nachschub.

| Fall | Dauer | Änderung |
|---|---|---|
| `gering`, `normal`, `hoch` | 8 und 24 h | 30, 15 und 6 Minuten je Produkt im Mittel, also rechnerisch 16, 32 und 80 Produkte je 8 h |
| `spitze` | 8 und 24 h | Dieselben Aufträge wie `normal`, je Schicht Eingänge von Stunde 3 und 4 auf die ersten 15 Minuten der dritten Stunde verdichtet |
| `normal_stoerungen`, `hoch_stoerungen` | 8 und 24 h | Wie `normal` bzw. `hoch`, zusätzlich empirische Verzögerungen aus dem AP3-Tageslauf (A-21) |
| `takt_8h` | 8 h | 32 Einzelaufträge im Abstand von 15 Minuten ab Zeit null |
| `drei_boxen_8h`, `ein_platz_8h` | 8 h | Wie `normal`, aber nur drei Boxen bzw. ein Übergabeplatz je Station; jeweils nur eine Änderung |
| `ueberlast_8h` | 8 h | Rechnerisch 120 Produkte angeboten, kein Anspruch auf vollständigen Abschluss |
| `basis_12` | bis 12 h | Zwölf Einzelaufträge alle 240 s, analog zum früheren Grundfall; vollständiger Abschluss einschließlich Boxrückgabe erforderlich |
| `probe_fahrzeuge_8h`, `probe_kommissionierplatz_8h` | 8 h | Nur V4 bei hoher Nachfrage; Zeiten der betreffenden Gruppe um 10 % verkürzt, keine Änderung der Regel |
| `referenz` | bis 8 h | Nur V0, zwei am 09.11. beobachtete Robotinos, zwei bekannte Aufträge mit drei Positionen und Auslagerstarts 153/194/243 s ab 15:05:15 |

**Störungen getrennt ausweisen:** Im Hauptvergleich schwanken alle Zeiten,
ohne zusätzliche Störungsziehungen. Der [Tageslauf](tageslauf.md) bietet
außerdem Ersatzwerte für ungewöhnlich lange Vorgänge aus der breiteren
Historie. Diese zweite Quelle hat nicht denselben Auftragsfilter wie das
Normalprofil. Das Labor kann Pausen und Störungen nicht zuverlässig trennen.
Deshalb dienen diese Varianten der Sensitivitätsanalyse; sie sind keine
Messung der Ausfallwahrscheinlichkeit.

## 4. Zählen und vergleichen

- 60 neue Zufallsstarts (Seeds 201–260) je Fall. Je Seed verwenden alle
  Verfahren denselben vorab erzeugten Auftragseingang. Jeder Prozess hat seinen
  eigenen reproduzierbaren Zufallsstrom. Der n-te Vorgang desselben Typs
  erhält dieselbe Ziehung, nicht zwingend dasselbe Werkstück. Es gibt keine
  Nachkalibrierung an diesen Seeds.
- 17 Fälle × 5 Verfahren, zwei V4-Gegenproben und ein V0-Abgleich ergeben
  88 × 60 = 5.280 Läufe. Die [Protokollprüfung](../src/matsim/kennzahlen/pruefung.py)
  kontrolliert jeden Lauf vor der Auswertung. Verstöße brechen die Studie ab.
  Die [Kennzahlen K1–K9](kennzahlen.md) basieren ausschließlich auf Ereignissen.
- 24 Stunden sind **ein** durchgehender Lauf mit leerem Start. Die zweite
  und dritte Schicht übernehmen Aufträge, Material und belegte Ressourcen.
  Kein geplantes Pausen- oder Personalmodell. Eingänge am Ende des Horizonts
  gehören nicht mehr zum Lauf, Abschlüsse genau zur Grenze noch zur endenden
  Schicht. Die 8-h-Reihe dient auch zur Kontrolle der ersten Schicht.
- Ein Produkt zählt erst nach dem Nachlauf ab RASS3. Ein Auftrag zählt
  erst mit seiner letzten Position. Offene Aufträge bleiben im Rückstand;
  für ihre Durchlaufzeit wird weder null noch die Zeitgrenze eingesetzt.
  Der Mittelwert der abgeschlossenen Aufträge kann unter Last zu günstig
  ausfallen. Deshalb zusätzlich: Anteil binnen zwei Stunden abgeschlossener
  Aufträge unter **allen** Eingängen mit mindestens zwei Stunden Beobachtung.
- Auslastung ist belegte Zeit geteilt durch die verfügbare Kapazitätszeit
  des gesamten Fensters, einschließlich ungenutzter Zeit nach frühem Ende.
  Die Fahrzeugquote enthält keine separaten Quellboxfahrten. K5 misst nur
  begonnene Montagen. K8 zählt auch erfolglose Ankünfte; K9 ist unbelegte
  Stationszeit, nicht automatisch materialbedingter Stillstand.
- Die Streuung der Tagesmengen beschreiben Stichprobenstandardabweichung
  und 10./90. Perzentil. Für Differenzen V4 minus Vergleichsverfahren
  ziehen wir 5.000 Stichproben ganzer Seed-Paare mit Zurücklegen und berichten
  die 2,5- und 97,5-Prozent-Grenzen der Mittelwerte. Diese Intervalle
  quantifizieren Simulationsstreuung, nicht die Unsicherheit der Modellannahmen.
  Zeitvergleiche enthalten nur Paare mit Beobachtungen auf beiden Seiten.
- Maßgeblich ist die [Zielhierarchie](zielsetzung.md): Umsetzbarkeit,
  materialbedingte Verzögerung und verpasste Gelegenheiten, dann Transportaufwand.
  Wir betrachten abgeschlossene Mengen, Rückstände und Durchlaufzeiten
  gemeinsam statt einen Gesamtscore zu bilden. Weder eine kleine Zahl an
  Fahrten bei Stillstand noch kurze Zeiten für wenige fertige Aufträge
  begründen eine Empfehlung.
