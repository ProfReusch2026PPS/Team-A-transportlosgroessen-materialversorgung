# Transportlosgrößen und Materialversorgung – Team A

Prüfungsprojekt im Modul **Produktionsplanung und -steuerung (Operations Management in der IoT Factory)**. Bewertungsgrundlage sind dieses Repository und die [Abschlusspräsentation](praesentation/Abschlusspraesentation_Team_A.pptx); eine Hausarbeit entfällt. Wir untersuchen, wie viele vollständige Materialsätze gemeinsam in einer Box zu den Montagestationen RASS1, RASS2 und RASS3 geliefert werden sollen und wann. Dazu analysieren wir sechs MES-Snapshots, vergleichen fünf Planungsverfahren in einer ereignisdiskreten SimPy-Simulation und prüfen die Ergebnisse unabhängig anhand der Ereignisprotokolle.

**Aktueller Stand: [Normalbetrieb und Laborvergleich](projekt/normalbetrieb.md).** Unser Ziel ist es, den Laborablauf so realitätsnah nachzubilden, wie es die verfügbaren MES-Daten erlauben. Dafür nutzen wir die gemessenen Prozesszeiten und ihre Schwankungen und vergleichen die Simulation mit einem separaten Laborversuch. Neue Losgrößenregeln entwickeln wir erst im nächsten Schritt. Bei einem Dreierauftrag alle 30 Minuten werden unter V0 in acht Stunden durchschnittlich 42,45 Produkte fertig. Das ist keine bestätigte Anlagenkapazität: Bei höherer Last kann sich der Ablauf blockieren.

**Darauf aufbauend: [Tageslauf mit Störungen und allen Regeln](projekt/tageslauf.md).** Er trifft 49 echte Versorgungsrunden im Mittel fast genau (letzte Box: echt 2.290 s, Modell 2.286 s). Engpass ist in jedem untersuchten Fall der Kommissionierplatz. V4 mit 60 Minuten Höchstwartezeit hat bei normaler und hoher Last die kürzeste Durchlaufzeit. Die rechnerische Kapazität liegt mit Störungen bei rund 41 Produkten je 8 Stunden. Bei der oben genannten Schicht sinken die 42,45 Produkte mit Störungen auf rund 33 (V0 ohne Blockade) oder 38 (V4).

**Direkteinstieg:** [Simulation starten](#4-schnellstart) · [Früherer AP5-Vergleich](projekt/ap5-ergebnisse.md) · [Leseweg durch das Repository](report/gliederung.md)

## Inhaltsverzeichnis

- [Dokumentationsübersicht](#dokumentationsübersicht)
- [1. Problemstellung](#1-problemstellung)
- [2. Team und Rollenverteilung](#2-team-und-rollenverteilung)
- [3. Stand des Projekts](#3-stand-des-projekts)
- [4. Schnellstart](#4-schnellstart)
- [5. Repo-Struktur](#5-repo-struktur)
- [6. Daten](#6-daten)
- [7. Logikstruktur](#7-logikstruktur)
- [8. Planungsverfahren und Versuchsplan](#8-planungsverfahren-und-versuchsplan)
- [9. Arbeitsweise](#9-arbeitsweise)
- [10. Methoden- und Literaturbasis](#10-methoden--und-literaturbasis)
- [11. Lizenz und Hinweise](#11-lizenz-und-hinweise)

## Dokumentationsübersicht

Die schriftliche Dokumentation ist auf die folgenden Dokumente verteilt. Der [Leseweg](report/gliederung.md) nennt eine Lesereihenfolge und ordnet die Abgabeanforderungen der Aufgabenstellung ihren Fundstellen zu; die Tabelle führt direkt zu den fachlichen Inhalten und Nachweisen.

| Kapitel | Dokumente |
|---|---|
| **Fragestellung und Anforderungen** | [Aufgabenstellung](projekt/aufgabenstellung.md) · [Zielsetzung](projekt/zielsetzung.md) · [Anforderungsmatrix](projekt/anforderungsmatrix.md) |
| **Anlage, MES-Daten und Datenqualität** | [Datenmodell, Materialpfad und Befundregister](projekt/datenmodell-mes.md) · [Manuelle Stichprobe zu Auftrag 9178](projekt/stichprobe-auftrag-9178.md) · [Annahmen und Datenlücken](projekt/annahmen-und-datenluecken.md) |
| **Entscheidungsmodell und Planungsverfahren** | [Entscheidungsmodell, V0–V4 und Enumeration](projekt/planungsverfahren.md) · [Literaturergänzung](projekt/literatur-ergaenzung.md) |
| **Simulationsmodell** | [Logikstruktur und Schnittstellen](projekt/logikstruktur.md) · [Simulationskern und Prozessablauf](projekt/simulationskern.md) |
| **Prüfung und Kennzahlen** | [Verifikation und Validierung](projekt/logikstruktur.md#5-verifikation-und-validierung) · [Kennzahlen K1–K9 und Wartezeitzerlegung](projekt/kennzahlen.md) · [Unabhängige Protokollprüfung im Code](src/matsim/kennzahlen/pruefung.py) |
| **Versuche, Ergebnisse und Empfehlung** | [Versuchsplan und Kalibrierung](projekt/versuchsplan.md) · [AP5-Ergebnisbericht mit MES-Abgleich und Handlungsempfehlung](projekt/ap5-ergebnisse.md) · [Ausgabeformate und Ergebnisablage](results/README.md) |
| **Präsentation** | [Abschlusspräsentation vom 16.12.2026](praesentation/Abschlusspraesentation_Team_A.pptx) · historisch: [Zwischenstand vom 18.11.2026](praesentation/Pr%C3%A4sentation_Team_A.pptx) |
| **Ergänzende Unterlagen** | [Arbeitspakete](projekt/arbeitspakete.md) · [Notebooks](notebooks/README.md) · [Arbeitsweise](CONTRIBUTING.md) |

## 1. Problemstellung

Die drei Roboter-Montagestationen erhalten ihre Komponenten in Boxen, die an einem gemeinsamen Kommissionierplatz befüllt und von Robotinos ausgeliefert werden. Bündelung kann die Zahl der Transporte und Kommissionieraufträge senken. Sie kann aber auch dazu führen, dass ein Werkstück seine Bearbeitungsmöglichkeit verpasst, weil sein Material noch nicht da ist. Einzelversorgung vermeidet bewusstes Sammeln, erzeugt jedoch mehr Aufträge für die begrenzten Ressourcen.

**Zu entscheiden ist**, welche vollständigen Materialsätze einer Zielstation gemeinsam in eine Box kommen und wann die Charge zur Versorgung freigegeben wird.

- Ein Materialsatz zählt nur, wenn alle benötigten Komponenten in derselben zulässigen Box liegen. An RASS1 sind das beispielsweise Mainboard und Display.
- Jeder Satz bleibt der zugehörigen Anforderung zugeordnet. Eine Reservierung ist kein zusätzlicher Bestand.
- Boxen, Fahrzeuge, Kommissionierplatz und Übergabeplätze sind begrenzt und bleiben während der Nutzung gebunden.
- Auch unterhalb einer Füllschwelle muss Restbedarf bearbeitet werden.
- Fehlt einem Werkstück bei der Ankunft das Material, fährt es weiter. Die modellierte Wiederkehrzeit ist eine Annahme.

Die [Aufgabenstellung](projekt/aufgabenstellung.md) beschreibt den Pflichtumfang. Die [Anforderungsmatrix](projekt/anforderungsmatrix.md) ordnet die Anforderungen den Arbeitspaketen und Nachweisen zu.

## 2. Team und Rollenverteilung

| Paket | Verantwortung | Beteiligte |
|---|---|---|
| **AP1 – Daten und MES-Modell** | Import, Datenqualität, Materialpfad, Bestände und Zeitansätze | Maher Darweesh, Mehmet Örücü |
| **AP2 – Methodik und Literatur** | Entscheidungsmodell, fachliche Einordnung, Literatur und Redaktion | Noah Fiedler |
| **AP3 – Simulationskern** | Ressourcen, Materialversorgung, Werkstückumlauf und Montage | Laurens Rüther, Mehmet Örücü |
| **AP4 – Planungsverfahren** | V0–V4, Restbedarfsregeln und Enumeration | Luis Kruse |
| **AP5 – Experimente und Auswertung** | Szenarien, Kalibrierung, unabhängige Prüfung, Kennzahlen und Ergebnisbericht | Team A |

Die Zuständigkeiten, Abnahmekriterien und Abhängigkeiten sind in den [Arbeitspaketen](projekt/arbeitspakete.md) ausgeführt.

| Schnittstelle | Datei |
|---|---|
| Anlagenbeschreibung | [Anlagenkonfiguration](config/anlage.yaml) |
| Planung: `entscheide(zustand, anlass)` | [Planungsschnittstelle](src/matsim/regeln/basis.py) |
| Ereignisse aus der Simulation | [Ereignisprotokoll](src/matsim/kennzahlen/ereignisprotokoll.py) |
| Eingaben für die Versuche | [Szenario-Dateien](config/szenarien/) |

## 3. Stand des Projekts

| Baustein | Stand |
|---|---|
| **MES-Daten** | SQLite-Import, Snapshot-Vergleich, Bestandsanalyse, Datenqualitätsprüfungen und Zeitansätze für die sechs bereitgestellten Exporte. |
| **Planungsverfahren** | V0–V4 sind umgesetzt und getestet. Die engpassabhängige Bündelung K3 wurde als V4 gewählt. Für einen kleinen Fall wurden zulässige Alternativen vollständig enumeriert. |
| **Simulation** | Materialversorgung, Werkstückumlauf bei Materialmangel, Montage, Leerboxrücklauf und Laufsteuerung sind ausführbar. |
| **Unabhängige Prüfung** | Gespeicherte Ereignisprotokolle werden unter anderem auf Mengenbilanz, Kapazitäten, Vorgängerfolge und Doppelbindungen geprüft. Tests zeigen, dass absichtlich fehlerhafte Protokolle erkannt werden. |
| **Auswertung** | [Normalstudie](projekt/normalbetrieb.md): 360 V0-Läufe. Getrennt davon bleiben die 366 früheren Läufe im [AP5-Ergebnisbericht](projekt/ap5-ergebnisse.md) dokumentiert. |
| **Referenzregeln und Modellgrenzen** | Sechs MES-Snapshots liegen vor. Das Referenzpaket des Dozenten liegt nicht vor. Für nicht bestätigte Anlagenregeln verwendet die Simulation dokumentierte Übergangsregeln, die in allen Vergleichen gleich bleiben; nach Auskunft des Teams dürfen diese Annahmen verwendet werden. Details: [Annahmen und Datenlücken](projekt/annahmen-und-datenluecken.md) und [Issue #18](https://github.com/ProfReusch2026PPS/Team-A-transportlosgroessen-materialversorgung/issues/18). |

Im früheren statischen MES-Abgleich kamen die Lieferungen **3:09 bis 13:01 Minuten zu früh**. Auch im neuen Modell ist die letzte Montage im Median 5:24 Minuten zu früh. Den Auftragsschluss vergleichen wir separat.

## 4. Schnellstart

Voraussetzung: **Python ab 3.11**. Die folgenden Befehle werden aus dem Repository-Stammverzeichnis ausgeführt. Unter macOS und Linux entspricht `./.venv/bin/python` dem unten verwendeten Windows-Interpreter.

### Installation und Ergebnisreproduktion ohne MES-Rohdaten

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m matsim.experimente.normalbetrieb --ausgabe results\normalstudie_neu
```

Die Normalstudie benötigt einen **neuen** Zielordner. Einzelne Auftragsgrößen und Eingangsabstände lassen sich in [normalbetrieb.yaml](config/szenarien/normalbetrieb.yaml) ändern und mit `python -m matsim.experimente.runner normalbetrieb --ausgabe results\eigener_versuch` separat simulieren. [Beschreibung der Versuche und CSV-Dateien](projekt/normalbetrieb.md).

### Nur zum Nachvollziehen des früheren AP5-Vergleichs

`python -m matsim.experimente.kampagne --ausgabe results\ap5_neu` kalibriert V2–V4 und startet die alten Vergleiche. Dafür einen separaten Ordner wählen, nicht `results/ap5/`. Dort entstehen unter anderem:

- `vergleich.csv`: Kennzahlen je Lauf, insgesamt und je Station
- `kalibrierung.csv` und `parameter.json`: getestete Kombinationen und gewählte Parameter
- `paarvergleich.csv`: gepaarte Unterschiede aus den Unsicherheitsläufen
- `referenz_0911.csv`: Abgleich der ersten Lieferungen mit dem MES
- `ereignisse.csv`, `kennzahlen.json` und `pruefbericht.json` in den einzelnen Laufordnern

Ein einzelnes Szenario lässt sich separat ausführen:

```powershell
.\.venv\Scripts\python.exe -m matsim.experimente.runner basis
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m matsim.smoke
```

Der Runner schreibt nach `results/<szenario>/`. Ergebnisse unter `results/` werden nicht versioniert; sie entstehen bei jedem Aufruf neu aus Code, `config/` und Seeds. Der Smoke-Test prüft die Schnittstellen ohne Simulationslauf.

Planung, Simulation und Ergebnisprüfung sind auch getrennt aufrufbar: über die [Planungsschnittstelle](src/matsim/regeln/basis.py), die [Simulationsklasse](src/matsim/modell/simulation.py) und den [Protokollprüfer](src/matsim/kennzahlen/pruefung.py). Der Prüfer kann ein gespeichertes Protokoll mit der zum Lauf passenden Anlagenkonfiguration prüfen, ohne die Simulation erneut zu starten.

### Optional: MES-Datenanalyse nachvollziehen

Die sechs SQL-Dumps aus dem Kursmaterial nach `data/raw/mes_snapshots/` kopieren. Dateinamen und Prüfsummen stehen in der [Anleitung zu den Rohdaten](data/raw/mes_snapshots/README.md).

```powershell
.\.venv\Scripts\python.exe -m matsim.daten importiere
.\.venv\Scripts\python.exe -m matsim.daten bestand 2026-11-09_1516
.\.venv\Scripts\python.exe -m matsim.daten vergleiche 2026-11-09_1516 2026-11-09_1557
.\.venv\Scripts\python.exe -m matsim.daten qualitaet 2026-11-09_1557
```

Der Import erzeugt sechs lokale SQLite-Dateien mit je 62 Tabellen. Ohne Rohdumps werden die davon abhängigen Tests übersprungen. Der optionale, lesende MariaDB-Zugriff benötigt das Extra `.[live]` und eine lokale `.env` auf Basis von [`.env.example`](.env.example). Für den Simulationsvergleich sind weder Rohdumps noch Datenbankzugriff erforderlich.

## 5. Repo-Struktur

```text
.
├── README.md                 Einstieg und Schnellstart
├── CONTRIBUTING.md           Arbeitsweise des Teams
├── projekt/                  Fachkapitel, Befunde und Ergebnisbericht
├── report/                   Leseweg durch das Repository
├── config/                   Anlagenbeschreibung und Versuchsszenarien
├── data/
│   ├── raw/mes_snapshots/    Hinweise zu den lokal abzulegenden SQL-Dumps
│   ├── interim/              Lokal erzeugte SQLite-Dateien
│   └── processed/            Versionierte, aufbereitete Eingaben
├── src/matsim/
│   ├── daten/                MES-Import und Datenanalyse
│   ├── modell/               Fachobjekte und SimPy-Modell
│   ├── regeln/               Planungsverfahren V0–V4 und Enumeration
│   ├── referenz/             Schnittstellen und Regeln für feste Modellvorgaben
│   ├── kennzahlen/           Ereignisprotokoll, Kennzahlen und unabhängige Prüfung
│   └── experimente/          Szenario-Runner und AP5-Kampagne
├── tests/                    Automatisierte Prüfungen
├── notebooks/                Ergänzende Analysen und Beispiele
├── praesentation/            Präsentationsunterlagen
└── results/                  Hinweise zu lokal erzeugten Laufergebnissen
```

## 6. Daten

Datengrundlage sind sechs Momentaufnahmen derselben Festo-MES4-Datenbank vom **09.11.2026, 15:16 bis 15:57 Uhr**. Sie zeigen einen Produktionslauf mit zwei Produktionsaufträgen und zusammen drei Produkten des Arbeitsplans **WPNo 1000**. Die [Stichprobe zu Auftrag 9178](projekt/stichprobe-auftrag-9178.md) verfolgt eine Produktposition durch den Ablauf.

Für die Auswertung ist entscheidend:

- Die Zustandstabellen zeigen Momentaufnahmen, keine lückenlose Bestands- oder Bewegungshistorie.
- Teile werden über die Boxinhalte gezählt, Boxen über ihre Standorte. Reservierungen werden nicht als zusätzlicher Bestand gezählt.
- Robotino-Fahrten fehlen in der Schritthistorie. Die Zeit für beladene Fahraufträge wird indirekt aus Maschinenmeldungen abgeleitet; die Rückfahrtdauer ist eine Annahme.
- Die Abschlussversuche nutzen einen ausreichend großen **Szenariobestand für zwölf Produkte**. Das ist kein gemessener MES-Anfangsbestand.
- Zwei Tabellen mit personenbezogenen Daten werden vom SQLite-Import ausgeschlossen. Die Rohdumps bleiben unverändert und werden nicht versioniert.

Prüfregeln, Auffälligkeiten und Parameterherkunft stehen im [MES-Datenmodell](projekt/datenmodell-mes.md). Hinweise zur Ablage finden sich bei den [Rohdaten](data/raw/mes_snapshots/README.md), den [SQLite-Zwischendaten](data/interim/README.md) und den [aufbereiteten Eingaben](data/processed/README.md).

## 7. Logikstruktur

```mermaid
flowchart LR
    A[Bedarfseingang] --> B[Satzbildung]
    B --> C[Chargenentscheidung]
    C --> D[Bestand und Box binden]
    D --> E[Kommissionieren]
    E --> F[Zielplatz reservieren]
    F --> G[Transport und Lieferung]
    G --> H[Montage mit Komponentenverbrauch]
    H --> I[Leerbox zurückführen]
    I -. Box wieder frei .-> C
    W[Werkstück kommt an] --> H
    W -. Material fehlt .-> X[Weiterfahrt und Wiederkehr]
    X --> W
```

Der Planer entscheidet über Chargenbildung und Freigabe. Neu geplant wird bei Bedarfseingang, Fristablauf oder Freigabe relevanter Kapazität. Bereits gebundene Chargen werden nicht umgeplant. Die Simulation führt den Zustand und protokolliert die tatsächlichen Abläufe. Die Auswertung prüft und verarbeitet dieses Protokoll getrennt vom Planer.

Ressourcen, Zustandsübergänge und Regeln für gleichzeitige Ereignisse stehen in der [Logikstruktur](projekt/logikstruktur.md) und in der [Beschreibung des Simulationskerns](projekt/simulationskern.md).

## 8. Planungsverfahren und Versuchsplan

| Verfahren | Regel im Abschlussvergleich |
|---|---|
| **V0 – MES-orientierte Referenz** | Die Stationen werden zyklisch bedient. Die nächste Box wird erst nach Ablieferung der vorherigen angestoßen. |
| **V1 – Einzelversorgung** | Jeweils einen vollständigen Satz möglichst früh in einer eigenen Box binden. |
| **V2 – Füllschwelle** | Bis acht belegte Boxpositionen bündeln; Restfrist von 1.500 s für den ältesten offenen Satz. |
| **V3 – Höchstwartezeit** | Spätestens bei einer Wartezeit von 1.500 s auslösen, bei voller Box früher. Die alternative Dringlichkeitsregel wurde bei der Kalibrierung geprüft, aber nicht für den Abschlussvergleich gewählt. |
| **V4 – Engpassabhängige Bündelung** | Bei freiem Kommissionierplatz die dringendste versorgbare Station sofort bedienen und weitere offene Sätze derselben Station mitnehmen. Bei belegtem Platz sammeln; 1.200 s sind die Sicherheitsfrist zur Bindung, kein Liefertermin. |

Im Abschlussvergleich haben V2 und V3 mit dieser Parameterwahl dieselbe wirksame Auslösebedingung. Ihre übereinstimmenden Ergebnisse sind daher kein zweiter unabhängiger Beleg.

| Versuch | Variation |
|---|---|
| **Basis** | Gleichmäßiger Bedarf und feste Dauern |
| **Stress 1** | Bedarfsspitze mit konkurrierenden Stationen |
| **Stress 2** | Weniger freie Boxen oder weniger Übergabeplätze, getrennt ausgewertet |
| **Schwacher Bedarf** | Größere Abstände zwischen den Bedarfseingängen |
| **Unsicherheit** | Nur die Dauer der beladenen Hinfahrt variiert; 60 gemeinsame Seed-Verläufe |
| **Kalibrierung** | Separater Bedarfstakt zur Auswahl der Parameter für V2–V4 |

Die verglichenen Verfahren erhalten pro Szenario und Seed denselben vorab erzeugten Bedarfs- und Dauerverlauf. Die Parameter werden vor den Abschlussläufen festgelegt. Fahrten, Fahrzeugbindung, Boxfüllung, Bereitstellungszeit, materialbedingte Montageverzögerung und Restbedarf werden gemeinsam betrachtet. Verpasste Bearbeitungsmöglichkeiten werden getrennt von der unbelegten Stationszeit ausgewiesen.

Details: [Planungsverfahren und Enumeration](projekt/planungsverfahren.md) · [Versuchsplan](projekt/versuchsplan.md) · [Kennzahlen](projekt/kennzahlen.md) · [Ergebnisse und Empfehlung](projekt/ap5-ergebnisse.md).

## 9. Arbeitsweise

Änderungen werden auf Arbeitsbranches vorbereitet und per Pull Request nach `main` übernommen. Vor der Freigabe laufen die relevanten Tests und der Linter. Änderungen an Schnittstellen werden mit den betroffenen Arbeitspaketen abgestimmt. Annahmen werden mit Herkunft und Auswirkung im [Annahmenkatalog](projekt/annahmen-und-datenluecken.md) festgehalten.

Die Regeln für Reviews, Daten und Zuständigkeiten stehen in [CONTRIBUTING.md](CONTRIBUTING.md).

## 10. Methoden- und Literaturbasis

Die Arbeit stützt sich auf die [Aufgabenstellung](projekt/aufgabenstellung.md), die separat bereitgestellten [Lehrunterlagen des PPS-Kurses](https://github.com/ProfReusch2026PPS/Lehrunterlagen) und die [Literaturergänzung des Teams](projekt/literatur-ergaenzung.md). Die fachlichen Bezüge zwischen Losbildung, Materialfluss und logistischen Zielkonflikten sind im Kapitel [Planungsverfahren](projekt/planungsverfahren.md) erläutert.

MES-Beobachtungen, daraus abgeleitete Größen und Annahmen des Simulationsmodells werden getrennt ausgewiesen. Die vollständige Enumeration bewertet einen kleinen, abgegrenzten Fall; sie belegt kein globales Optimum des Anlagenablaufs.

## 11. Lizenz und Hinweise

Die separat verlinkten Lehrunterlagen haben ihre eigenen [Lizenzhinweise](https://github.com/ProfReusch2026PPS/Lehrunterlagen/blob/main/LICENSE.md). Diese gelten nicht automatisch für den Projektcode.

Die MES-Rohdaten und Zugangsdaten bleiben lokal. SQL-Dumps, daraus erzeugte Datenbanken, lokale Laufergebnisse und `.env`-Dateien werden nicht versioniert. Die dokumentierten Ergebnisse lassen sich mit dem versionierten Code und den Szenario-Eingaben neu erzeugen. Die Simulation wird ausschließlich offline verwendet; sie nimmt keine Änderungen am produktiven MES vor.
