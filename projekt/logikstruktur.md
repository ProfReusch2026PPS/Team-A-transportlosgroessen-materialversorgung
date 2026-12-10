# Logikstruktur

Verantwortlich: AP3 (Pflege), abgestimmt mit AP4 und AP5. Dieses Dokument beschreibt die Architektur der Daten-, Planungs- und Simulationslogik. Stand 10.12.2026: Versorgungskette, Werkstückumlauf, Montage, Planungsanbindung und Laufsteuerung sind umgesetzt; alle Invarianten werden unabhängig geprüft. Die Referenzregeln sind dokumentierte Annahmen, weil das Referenzpaket fehlt (L-01).

## 1. Schichten

```mermaid
flowchart TB
  subgraph D[Datenschicht · src/matsim/daten]
    D1[MES-Snapshots] --> D2[SQLite je Snapshot]
    D0[Live-Datenbank, nur lesend] --> D2
    D2 --> D3[Bestand, Reservierungen, Zeitansätze]
  end
  D3 --> K[config/anlage.yaml]
  S[config/szenarien/*.yaml] --> M
  K --> M
  subgraph M[Modellschicht · src/matsim/modell]
    M1[Materiallager] --- M2[Kommissionierplatz]
    M2 --- M3[Boxbestand]
    M3 --- M4[Fahrzeuge]
    M4 --- M5[Stationen mit Übergabeplätzen]
    M5 --- M6[Werkstückumlauf]
  end
  M -- Planungszustand, Anlass --> P[Planungsschicht · src/matsim/regeln<br/>V0 bis V4]
  P -- Chargenentscheidungen --> M
  R[Referenzregeln · src/matsim/referenz] --> M
  M -- Ereignisprotokoll --> A[Auswertungsschicht · src/matsim/kennzahlen, experimente]
  A --> E[Kennzahlen, Prüfbericht, Vergleich]
```

| Schicht | Aufgabe | Regel |
|---|---|---|
| Datenschicht | MES-Snapshots und Live-Datenbank in bereinigte Tabellen, `config/anlage.yaml` und Zeitansätze überführen | einzige Schicht, die MES-Tabellennamen kennt |
| Modellschicht | Materiallager, begrenzter Kommissionierplatz, endlicher Boxbestand, Fahrzeuge, Montagestationen mit begrenzten Übergabeplätzen, Werkstückumlauf | verarbeitet Entscheidungen, übernimmt keine geplanten Fertigstellungen |
| Planungsschicht | entscheidet nur über Satzanzahl und Kombination je Box sowie Bereitstellungs- und Versandzeitpunkt | austauschbar über `entscheide(zustand, anlass)`; verändert keinen Zustand |
| Referenzregeln | Montagepriorität, Auftragsfreigabe, Fahrzeugzuordnung, Leerboxrückführung, Warte- und Übergaberegel, Weiterfahrt bei Materialmangel | in allen Vergleichsläufen identisch |
| Auswertungsschicht | Kennzahlen, Wartezeit-Zerlegung, unabhängige Prüfung, Vergleich | rechnet nur auf dem Ereignisprotokoll |

Planung, Simulation und Ergebnisprüfung sind getrennt aufrufbar: Verfahren sind reine Funktionen des Zustands, die Simulation schreibt ein Protokoll, die Prüfung liest nur das Protokoll.

## 2. Objekte und Invarianten

Definiert in `src/matsim/modell/typen.py`.

| Objekt | Inhalt | Regel |
|---|---|---|
| `Anforderung` | Station, Auftrag, Position, Eingang, Bedarfszeitpunkt | erzeugt genau einen `Materialsatz` |
| `Werkstueck` | Produktauftrag, Identität, Anzahl beendeter Stationsmontagen | durchläuft RASS1 → RASS2 → RASS3; Weiterfahrt bei Materialmangel überspringt keinen Arbeitsschritt |
| `Materialsatz` | Komponenten mit Stückzahlen | nur vollständig lieferbar; bleibt seiner Anforderung zugeordnet |
| `Charge` | vollständige Sätze einer Station in genau einer Box, frühester Versandzeitpunkt | nach Bindung nicht mehr umplanbar |
| `Box` | 8 Positionen, Inhalt je Position | Zustände siehe unten |
| `Reservierung` | bindet Bestand, Box, Kommissionierplatz, Fahrzeug oder Übergabeplatz an eine Anforderung | erhöht den Bestand nie |

```mermaid
stateDiagram-v2
  [*] --> frei
  frei --> in_kommissionierung: Charge gebunden, Box reserviert
  in_kommissionierung --> unterwegs: letzter Pick beendet, Fahrzeug zugeordnet
  unterwegs --> an_station: Übergabeplatz frei, Lieferung
  an_station --> leer_zurueck: letztes Teil verbraucht und Fahrzeug übernimmt
  leer_zurueck --> frei: Rückführung beendet
```

Invarianten. Jede ist eine unabhängige Prüfregel in `src/matsim/kennzahlen/pruefung.py` und ein Test in `tests/`.

| Nr. | Invariante | Prüfregel | Stand |
|---|---|---|---|
| I-1 | Je Teil gilt jederzeit: frei + reserviert + in Boxen unterwegs oder an Station + verbaut = Anfangsbestand | `pruefe_mengenbilanz` | umgesetzt; Test in `tests/test_invarianten.py` ohne `xfail`, Fehlerfälle in `tests/test_pruefregeln.py` und `tests/test_protokollpruefung.py` |
| I-2 | Kein Satz gilt als geliefert, wenn nicht alle Komponenten in derselben Box liegen und ihm zugeordnet sind | `satz_vollstaendig_in_box` | umgesetzt und getestet |
| I-3 | Eine Charge überschreitet die Boxkapazität nicht, enthält nur Sätze einer Station und nur zulässige Teile | `pruefe_charge` | umgesetzt und getestet |
| I-4 | Fahrzeug, Box und Platz sind nie doppelt belegt | `pruefe_doppelbindungen` | umgesetzt; Test in `tests/test_invarianten.py` ohne `xfail`, Fehlerfälle in `tests/test_pruefregeln.py` und `tests/test_protokollpruefung.py` |
| I-5 | Kapazitäten von Kommissionierplatz, Boxbestand, Fahrzeugen und Übergabeplätzen werden nie überschritten | `pruefe_kapazitaeten` | umgesetzt; Test in `tests/test_invarianten.py` ohne `xfail`, Fehlerfälle in `tests/test_pruefregeln.py` und `tests/test_protokollpruefung.py` |
| I-6 | Je Satz gilt die Reihenfolge Reservierung, Pick, Transport, Lieferung, Montage | `pruefe_vorgaenger` | umgesetzt; Test in `tests/test_invarianten.py` ohne `xfail`, Fehlerfälle in `tests/test_pruefregeln.py` und `tests/test_protokollpruefung.py` |
| I-7 | Jede Anforderung ist am Laufende geliefert oder als offener Restbedarf ausgewiesen | `pruefe_abschluss` | umgesetzt; Test in `tests/test_invarianten.py` ohne `xfail`, Fehlerfälle in `tests/test_pruefregeln.py` und `tests/test_protokollpruefung.py` |

Verstöße werden gemeldet und nie stillschweigend repariert.

## 3. Prozesskette

```mermaid
sequenceDiagram
  participant B as Bedarf
  participant P as Planungsverfahren
  participant L as Lager und Boxbestand
  participant K as Kommissionierplatz
  participant F as Fahrzeug
  participant S as Station
  B->>P: Bedarfseingang (Anlass)
  P->>L: Charge binden, Bestand und Box reservieren
  L->>K: Box und Teile bereitstellen
  K->>K: je Teil ein Pick
  K->>F: Box fertig, Fahrzeug nach Referenzregel
  F->>S: Hintransport
  alt Übergabeplatz frei
    F->>S: Lieferung
  else Zielpuffer voll
    F->>F: Warten nach Übergaberegel
  end
  S->>S: Werkstück da und Satz vollständig: Montage, Verbrauch
  S->>F: Leerbox nach Referenzregel
  F->>L: Box wieder frei (Anlass Kapazität)
```

| Schritt | Gebundene Ressourcen | Ereignisse im Protokoll |
|---|---|---|
| Bedarfseingang und Satzbildung | keine | `bedarf_eingang`, `satz_gebildet` |
| Chargenbildung | keine, bis zur Bindung | `planung_aufruf`, `charge_gebunden` |
| Reservierung | Bestand, Box, Kommissionierplatz | `reserviert` |
| Kommissionierung | Kommissionierplatz, Box | `kommissionierung_beginn`, `teil_gepickt`, `kommissionierung_ende` |
| Hintransport | Fahrzeug, Box | `transport_beginn`, `transport_ende` |
| Lieferung | Übergabeplatz, Box | `lieferung` |
| Montage | Station, Übergabeplatz, Box | `werkstueck_ankunft`, `montage_beginn`, `komponente_verbraucht`, `montage_ende` |
| Materialmangel | keine | `weiterfahrt_materialmangel` |
| Leerboxrückführung | Fahrzeug, Box | `leerbox_rueck_beginn`, `leerbox_rueck_ende` |

### Planungsanlässe

Neu geplant wird ausschließlich bei:

1. **Bedarfseingang**,
2. **Ablauf einer Wartefrist**, die das Verfahren über `naechste_wartefrist` angemeldet hat,
3. **Freigabe relevanter Kapazität**: Box, Kommissionierplatz, Fahrzeug oder Übergabeplatz.

Gebundene Chargen und beauftragte Transporte werden nicht umgeplant. Sie erscheinen im Planungszustand nicht mehr als offene Anforderungen.

### Lieferung beeinflusst Montage

Ein Werkstück, das an einer Station ankommt, wird nur montiert, wenn eine Box am Übergabeplatz dieser Station den vollständigen, ihm zugeordneten Satz enthält (MES-Beleg: B-07 in [datenmodell-mes.md](datenmodell-mes.md)). Fehlt der Satz, fährt das Werkstück weiter; das Ereignis `weiterfahrt_materialmangel` ist eine verpasste Bearbeitungsmöglichkeit. Beleg für die Weiterfahrt ist die Aufgabenstellung („Fehlt Material, fährt das Werkstück weiter“, Text zu Team C) zusammen mit der geschlossenen Bandschleife 10→11→12→13→2→…→7→10 in `tbltopology`. Wann das Werkstück wiederkehrt, legt das Referenzpaket fest; bis dahin ist die Regel offen (L-01, L-02 in [annahmen-und-datenluecken.md](annahmen-und-datenluecken.md)). Fehlendes Material erzeugt kein vor der Station wartendes Werkstück.

Der implementierte Produktionsprozess ([Bauplan, Abschnitt 8](simulationskern.md#8-werkstückumlauf-und-montage-28)) verwendet bis #18 die dokumentierten Übergangsregeln: Freigabe aus dem Produktauftrag (A-16), Wiederkehr an derselben Station nach einer Umlaufzeit (A-01/A-10) und Montagepriorität nur unter Werkstücken mit eigenem vollständigem Satz an einer belegten Station (A-15). Eine Lieferung stellt die Box ab; **nur die Werkstückankunft**, nicht die Lieferung, löst die Satzprüfung aus.

Bei Montagebeginn belegt das Werkstück die Station. Jeder Verbrauch entfernt genau eine Boxposition der eigenen Anforderung. Die einzelnen Montagezeiten sind Teil der Stationsbelegung: Bei RASS1 bleiben von 136 s nach 39 s und 28 s Montage noch 69 s Nebenzeit. Mit dem letzten Teil der Box beginnt der getrennte Rückführungsprozess, auch wenn die Station noch arbeitet. Erst nach der Rückfahrt ist die Box wieder frei. Das Ereignisprotokoll hält Werkstück, Anforderung, Station und beim Verbrauch auch Box, Teilenummer und Menge fest.

### Gleichzeitige Ereignisse

Zeiten sind Sekunden. Bei gleicher Zeit gilt die Reihenfolge: Ressourcenfreigaben, dann Lieferungen, dann Werkstückankünfte, dann Bedarfseingänge, dann Ablauf von Wartefristen, zuletzt Planungsaufrufe. Innerhalb gleicher Art entscheidet die kleinere Identität (laufende Nummer, z. B. W001 vor W002). Die laufende Nummer im Protokoll hält die tatsächliche Reihenfolge fest.

Begründung: Ein Werkstück, das in derselben Sekunde wie seine Box ankommt, soll montiert werden und nicht eine Runde umsonst fahren. Der Planungsaufruf kommt zuletzt, damit er alles sieht, was in dieser Sekunde frei geworden oder angekommen ist (für V0 etwa den schon verringerten Wert `chargen_in_versorgung`, Abschnitt 4). Bedarfseingang und Fristablauf sind gegenüber der ersten Fassung als eigene Ränge vor der Planung ergänzt (AP3, 25.11.2026).

Umsetzung: `Termin` in `src/matsim/modell/simulation.py` reiht ein Ereignis mit der Priorität seines Rangs ein (Freigabe 2, Lieferung 3, Ankunft 4, Bedarf 5, Frist 6, Planung 9) plus `nr × 10⁻⁶` für die Identität. Nach der Planung gleicht die Simulation mit Rang 10 die Warteursachen ab; das ist kein fachliches Ereignis, es schreibt nur die Wartezeiten ins Protokoll. SimPy arbeitet gleichzeitige Ereignisse nach Priorität ab, kleinere zuerst. Seine eigenen Ereignisse (Prozessstart, Zuteilung einer frei gewordenen Ressource) haben Priorität 0 oder 1 und laufen damit vor allen eigenen Rängen: Eine frei gewordene Ressource ist schon neu zugeteilt, bevor eine Lieferung derselben Sekunde verarbeitet wird. Geprüft in `tests/test_simulation_grundgeruest.py`.

## 4. Planungsschnittstelle

Definiert in `src/matsim/regeln/basis.py`.

```python
class Planungsverfahren(ABC):
    name: str
    def entscheide(self, zustand: Planungszustand, anlass: Anlass) -> list[Chargenentscheidung]: ...
    def naechste_wartefrist(self, zustand: Planungszustand) -> float | None: ...
```

| Typ | Felder |
|---|---|
| `Anlass` | Art (einer der drei Planungsanlässe), Zeit, Detail |
| `Planungszustand` | Zeit, offene Anforderungen, freier Bestand je Teil, freie Boxen, freie Kommissionierplätze, freie Fahrzeuge, freie Übergabeplätze je Station, Boxpositionen, zulässige Teile je Station, Zusatz |
| `Chargenentscheidung` | Station, Anforderungen der Charge, frühester Versandzeitpunkt |

Regeln der Schnittstelle:

- Das Verfahren sieht nur den zum Anlass bekannten Zustand, keine künftigen Ereignisse.
- Eine leere Liste bedeutet „weiter warten“. Dann muss `naechste_wartefrist` einen Zeitpunkt liefern, sofern offene Anforderungen bestehen und kein Kapazitätsanlass absehbar ist. So bleibt kein Restbedarf liegen.
- Die Simulation prüft jede Entscheidung mit `pruefe_charge` und gegen den Bestand. Eine unzulässige Entscheidung ist ein Fehler des Verfahrens und bricht den Lauf ab.
- Erweiterungen des Zustands laufen über das Feld `zusatz` und werden hier dokumentiert, bevor ein Verfahren sie nutzt.

Vereinbarte Schlüssel in `zusatz`:

| Schlüssel | Typ | Bedeutung | Gelesen von | Pflicht für die Simulation |
|---|---|---|---|---|
| `chargen_in_versorgung` | `int`, mindestens 0 | Anzahl gebundener Chargen, deren Box noch nicht am Übergabeplatz abgeliefert ist (vom Ereignis `charge_gebunden` bis `lieferung`) | V0 | ja, in jedem Planungsaufruf; fehlt der Schlüssel, bricht V0 mit `ValueError` ab |

Zu `chargen_in_versorgung`: Die Lieferung verringert den Wert. Der Planungsaufruf, der auf die Lieferung folgt, muss den bereits verringerten Wert sehen. Ausgelöst wird er durch die Freigabe des Fahrzeugs nach der Lieferung (Anlass „Kapazität frei“). Das folgt aus der Regel für gleichzeitige Ereignisse (Planungsaufrufe zuletzt). Ohne diesen Aufruf bliebe Restbedarf unter V0 liegen, weil V0 keine Wartefrist anmeldet. Die Konstante steht als `CHARGEN_IN_VERSORGUNG` in `matsim.regeln.verfahren`.

### Ablauf eines Planungsaufrufs (#27)

1. `melde_bedarf(anforderung)` erfasst einen vollständigen Bedarf erst zu seiner Eingangszeit. Die Simulation sammelt Bedarfseingänge, gültige Fristabläufe und Kapazitätsfreigaben desselben Zeitpunkts. Geplant wird im Rang `PLANUNG`, nach den fachlichen Ereignissen. Der führende Anlass ist Bedarf vor Frist vor Freigabe; alle Einzelmeldungen bleiben im Detail sichtbar.
2. Der Planer erhält eine getrennte Momentaufnahme mit offenen Anforderungen in Eingangs- und Kennungsfolge. Bestand und Ressourcenangaben sind schreibgeschützte Kopien. Geplante, aber noch nicht eingegangene Anforderungen und die Ereignisliste bleiben unsichtbar. Neben `chargen_in_versorgung` gibt es keine vereinbarte Vorschau (#11).
3. Die Simulation prüft **die gesamte Antwort**, bevor sie etwas bindet: jede offene Kennung höchstens einmal, Station und vollständiger Satz passend, Boxzahl, Kapazität und Beladungsregeln eingehalten, gemeinsamer Bestand ausreichend und Versandzeit nicht in der Vergangenheit. Bei einem Fehler endet der Lauf mit `Planungsfehler`. Es gibt eine abgelehnte Aufrufzeile, aber keine Bindung, Bestandsentnahme oder gestartete Versorgung aus dieser Antwort.
4. Bei Erfolg schreibt sie `planung_aufruf` mit der Chargenzahl, reserviert pro Charge eine konkrete freie Box und je Satz den Bestand mit Teilenummer und Menge. `charge_gebunden` verbindet Anforderung, Charge und Box. Erst die Ausführung belegt Kommissionierplatz, Fahrzeug und Übergabeplatz. Eine gebundene Anforderung wird nicht erneut angeboten.
5. Über die nächste **absolute** Frist entscheidet das Verfahren mit dem Zustand **nach** der Bindung. `None` löscht eine alte Frist; nur der aktuell vorgemerkte Termin darf neu planen. Unendliche oder nicht echt zukünftige Fristen werden als Fehler gemeldet. Eine verspätete Lieferung ist kein vierter Anlass: Ihr Fahrzeug wird frei.

Nachweis: [Planungstests](../tests/test_simulation_planung.py). Sie prüfen unter anderem V1 bei belegtem Kommissionierplatz, unveränderte Bestände nach ungültiger zweiter Entscheidung, die V2-Restfrist ohne neuen Bedarf und den V0-Aufruf nach Lieferung.

## 5. Verifikation und Validierung

Die Lehrunterlagen grenzen Simulation als eigenes Modul ab (Kapitel 00 der Lehrunterlagen, Datei `00-uebersicht-und-modulzuschnitt.md`, Abschnitt „Abgrenzung zu anderen Modulen“). Deshalb wird das Vorgehen hier festgelegt; Quellen dazu stehen in [literatur-ergaenzung.md](literatur-ergaenzung.md).

| Stufe | Frage | Mittel |
|---|---|---|
| Verifikation | Rechnet das Modell, was es soll? | Invarianten I-1 bis I-7 als unabhängige Prüfregeln; Nachweis an absichtlich fehlerhaften Protokollen; Handrechnung eines Falls mit zwei Sätzen |
| Validierung der Daten | Stimmen die Parameter? | Herkunft je Wert in `config/anlage.yaml`; Befundregister |
| Validierung des Ablaufs | Bildet V0 den beobachteten Ablauf nach? | Vergleich mit dem 09.11.2026: Ablieferung der RASS1-Box 15:17:47, RASS2-Box 15:34:58, RASS3-Box 15:45:09; erste Montagen 15:17:56, 15:35:31, 15:46:07 |
| Güte der Verfahren | Wie nah liegt das Verfahren am Bestmöglichen? | vollständige Enumeration zulässiger Chargenbildungen für einen kleinen Fall |

Ergebnisse: Verifikation über die Tests und die Prüfberichte aller Kampagnenläufe; historischer Abgleich und Enumeration im [AP5-Ergebnisbericht](ap5-ergebnisse.md), Abschnitt 6, und in [planungsverfahren.md](planungsverfahren.md), Abschnitt 4. Der Abgleich bestätigt die Stationsfolge, nicht die absoluten Lieferzeiten (Modell 3:09 bis 13:01 min zu früh).

Grenze: Der Referenzfall umfasst drei Produkte. Er prüft die Abfolge, nicht die Übertragbarkeit auf Lastfälle. Eine Verbesserung im Modell belegt keine Verbesserung der realen Anlage.
