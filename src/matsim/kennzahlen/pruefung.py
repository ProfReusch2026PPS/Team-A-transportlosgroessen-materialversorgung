"""Unabhängige Prüfregeln (getrennt von Planung und Simulation aufrufbar).

Die Prüfung liest nur Fachobjekte bzw. das Ereignisprotokoll und kennt weder das
Planungsverfahren noch den Simulationscode. Verstöße werden gemeldet, nie repariert.

Zwei zustandslose Regeln prüfen Fachobjekte (Satzvollständigkeit, Chargenzulässigkeit). Die
protokollbasierten Regeln (Invarianten I-1, I-4 bis I-7 aus ``projekt/logikstruktur.md`` und die
Wartezeitbilanz aus ``projekt/kennzahlen.md``) lesen nur das Ereignisprotokoll und die
Kapazitäten der Anlage. Sie rechnen alles selbst nach und nutzen weder Kennzahlen- noch
Simulationscode. Nachweis an absichtlich fehlerhaften Protokollen: ``tests/test_pruefregeln.py``.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from matsim.kennzahlen.ereignisprotokoll import Ereignis, Ereignistyp, Warteursache
from matsim.modell.typen import Boxplatz, Charge, Materialsatz


@dataclass(frozen=True)
class Verstoss:
    regel: str
    beschreibung: str


def satz_vollstaendig_in_box(satz: Materialsatz, plaetze: Iterable[Boxplatz]) -> bool:
    """Prüft, ob alle Komponenten des Satzes in derselben Box liegen und ihm zugeordnet sind.

    Teile ohne Zuordnung zur Anforderung des Satzes zählen nicht; getrennte Teillieferungen
    erfüllen den Bedarf nicht.
    """
    vorhanden = Counter(
        platz.pno
        for platz in plaetze
        if platz.pno != 0 and platz.anforderung_id == satz.anforderung_id
    )
    return all(vorhanden[pno] >= menge for pno, menge in satz.komponenten)


def pruefe_charge(
    charge: Charge, box_positionen: int, zulaessige_teile: Mapping[str, frozenset[int]]
) -> list[Verstoss]:
    """Prüft Boxkapazität, Stationsreinheit, zulässige Inhalte und eindeutige Zuordnung."""
    verstoesse: list[Verstoss] = []
    if not charge.saetze:
        verstoesse.append(Verstoss("charge_leer", f"{charge.id} enthält keinen Satz"))
    if charge.positionen > box_positionen:
        verstoesse.append(
            Verstoss(
                "boxkapazitaet",
                f"{charge.id}: {charge.positionen} Positionen bei {box_positionen} Boxpositionen",
            )
        )
    erlaubt = zulaessige_teile.get(charge.station, frozenset())
    for satz in charge.saetze:
        if satz.station != charge.station:
            verstoesse.append(
                Verstoss(
                    "stationsreinheit",
                    f"{charge.id}: Satz {satz.anforderung_id} gehört zu {satz.station}",
                )
            )
        for pno, menge in satz.komponenten:
            if menge <= 0:
                verstoesse.append(
                    Verstoss("stueckzahl", f"{satz.anforderung_id}: Menge {menge} für Teil {pno}")
                )
            if pno not in erlaubt:
                verstoesse.append(
                    Verstoss(
                        "zulaessiger_inhalt",
                        f"{charge.id}: Teil {pno} ist für {charge.station} nicht zulässig",
                    )
                )
    doppelt = [a for a, n in Counter(s.anforderung_id for s in charge.saetze).items() if n > 1]
    for anforderung_id in doppelt:
        verstoesse.append(
            Verstoss("zuordnung", f"{charge.id}: Anforderung {anforderung_id} mehrfach enthalten")
        )
    return verstoesse


E = Ereignistyp
#: Toleranz für Zeitvergleiche in Sekunden (Gleitkommazahlen aus Summen).
EPS = 1e-6
#: Zustände einer nicht montierten Anforderung in der Zeile ``lauf_ende``.
RESTZUSTAENDE = frozenset(
    {"nicht_gebunden", "in_kommissionierung", "unterwegs", "an_station", "in_montage"}
)


def _v(regel: str, e: Ereignis | None, text: str) -> Verstoss:
    ort = f"Zeile {e.lfd_nr} ({e.zeit_s:g} s): " if e is not None else ""
    return Verstoss(regel, ort + text)


def _art(ressource: str) -> str:
    """Art einer Ressource nach der Namenskonvention des Protokolls (S3)."""
    if ressource == "kommissionierplatz":
        return "kommissionierplatz"
    if ressource == "box":
        return "box"
    if ressource == "lager":
        return "lager"
    if ressource.startswith("fahrzeug_"):
        return "fahrzeug"
    if ".platz_" in ressource:
        return "uebergabeplatz"
    return "station" if ressource else ""


def _einheit(e: Ereignis) -> str | None:
    """Belegte Einheit einer Zeile ``reserviert``/``reservierung_aufgeloest`` (ohne Lager)."""
    art = _art(e.ressource)
    if art == "box":
        return f"box:{e.box_id}"
    if art in ("kommissionierplatz", "fahrzeug", "uebergabeplatz", "station"):
        return e.ressource
    return None


def pruefe_reihenfolge(protokoll: Sequence[Ereignis]) -> list[Verstoss]:
    """Laufende Nummern lückenlos ab 1, Zeiten nicht fallend, nicht negativ."""
    verstoesse = []
    vorher = 0.0
    for nr, e in enumerate(protokoll, 1):
        if e.lfd_nr != nr:
            verstoesse.append(_v("reihenfolge", e, f"laufende Nummer {e.lfd_nr} statt {nr}"))
        if e.zeit_s < vorher - EPS or e.zeit_s < 0:
            verstoesse.append(_v("reihenfolge", e, f"Zeit {e.zeit_s} fällt gegenüber {vorher}"))
        vorher = max(vorher, e.zeit_s)
    return verstoesse


def pruefe_mengenbilanz(
    protokoll: Sequence[Ereignis], anfangsbestand: Mapping[int, int]
) -> list[Verstoss]:
    """Je Teil und Zeitpunkt: frei + reserviert + in Boxen unterwegs + verbaut = Anfangsbestand.

    Bewegungen (Bauplan, Abschnitt 10): ``reserviert`` am Lager verschiebt von frei nach
    reserviert, ``teil_gepickt`` von reserviert in die Box, ``komponente_verbraucht`` aus der Box
    nach verbaut. Kein Topf darf negativ werden, je Anforderung darf nicht mehr gepickt als
    reserviert und nicht mehr verbaut als gepickt werden (Zuordnung). Eine Reservierung erhöht
    den Bestand nie; ein unbekanntes Teil ist ein Verstoß.
    """
    verstoesse: list[Verstoss] = []
    frei = Counter({int(p): int(m) for p, m in anfangsbestand.items()})
    reserviert: Counter = Counter()
    in_box: Counter = Counter()
    verbaut: Counter = Counter()
    je_anforderung: dict[str, Counter] = defaultdict(Counter)  # (stufe, pno) -> Menge
    for e in protokoll:
        if e.ereignis == E.RESERVIERT and _art(e.ressource) == "lager":
            von, nach, stufe_alt, stufe_neu = frei, reserviert, None, "reserviert"
        elif e.ereignis == E.TEIL_GEPICKT:
            von, nach, stufe_alt, stufe_neu = reserviert, in_box, "reserviert", "gepickt"
        elif e.ereignis == E.KOMPONENTE_VERBRAUCHT:
            von, nach, stufe_alt, stufe_neu = in_box, verbaut, "gepickt", "verbaut"
        else:
            continue
        if e.pno not in anfangsbestand:
            verstoesse.append(_v("mengenbilanz", e, f"Teil {e.pno} hat keinen Anfangsbestand"))
            continue
        if e.menge <= 0:
            verstoesse.append(_v("mengenbilanz", e, f"Menge {e.menge} für Teil {e.pno}"))
            continue
        von[e.pno] -= e.menge
        nach[e.pno] += e.menge
        if von[e.pno] < 0:
            verstoesse.append(
                _v("mengenbilanz", e, f"Teil {e.pno}: Bestand der Vorstufe negativ ({von[e.pno]})")
            )
        konto = je_anforderung[e.anforderung_id]
        konto[(stufe_neu, e.pno)] += e.menge
        if stufe_alt is not None and konto[(stufe_neu, e.pno)] > konto[(stufe_alt, e.pno)]:
            verstoesse.append(
                _v(
                    "mengenbilanz",
                    e,
                    f"{e.anforderung_id}: Teil {e.pno} {stufe_neu} ohne zugeordnete Vorstufe",
                )
            )
        summe = frei[e.pno] + reserviert[e.pno] + in_box[e.pno] + verbaut[e.pno]
        if summe != anfangsbestand[e.pno]:
            verstoesse.append(
                _v("mengenbilanz", e, f"Teil {e.pno}: Summe {summe} ≠ {anfangsbestand[e.pno]}")
            )
    return verstoesse


def pruefe_doppelbindungen(protokoll: Sequence[Ereignis]) -> list[Verstoss]:
    """Fahrzeug, Box und Platz sind zu keinem Zeitpunkt doppelt belegt.

    Jede Einheit (Fahrzeug, Box, Übergabeplatz, Kommissionierplatz, Montagestation) wechselt
    streng zwischen ``reserviert`` und ``reservierung_aufgeloest``. Eine Box gehört höchstens
    einer Charge zugleich, ein Satz wird nur einmal gebunden, eine Box steht nur auf einem Platz.
    """
    verstoesse: list[Verstoss] = []
    belegt_durch: dict[str, str] = {}
    gebunden: set[str] = set()
    box_auf_platz: dict[str, str] = {}
    for e in protokoll:
        if e.ereignis == E.CHARGE_GEBUNDEN:
            if e.anforderung_id in gebunden:
                verstoesse.append(_v("doppelbindung", e, f"Satz {e.anforderung_id} zweimal gebunden"))
            gebunden.add(e.anforderung_id)
        elif e.ereignis == E.LIEFERUNG:
            platz_alt = box_auf_platz.get(e.box_id)
            if platz_alt is not None:
                verstoesse.append(
                    _v("doppelbindung", e, f"Box {e.box_id} steht schon auf {platz_alt}")
                )
            box_auf_platz[e.box_id] = e.ressource
        elif e.ereignis == E.LEERBOX_RUECK_BEGINN:
            box_auf_platz.pop(e.box_id, None)
        if e.ereignis not in (E.RESERVIERT, E.RESERVIERUNG_AUFGELOEST):
            continue
        einheit = _einheit(e)
        if einheit is None:
            continue
        halter = e.charge_id or e.werkstueck_id or f"box {e.box_id}"
        if e.ereignis == E.RESERVIERT:
            if einheit in belegt_durch:
                verstoesse.append(
                    _v(
                        "doppelbindung",
                        e,
                        f"{einheit} ist schon an {belegt_durch[einheit]} gebunden, jetzt {halter}",
                    )
                )
            belegt_durch[einheit] = halter
        elif einheit not in belegt_durch:
            verstoesse.append(_v("doppelbindung", e, f"{einheit} freigegeben, ohne gebunden zu sein"))
        else:
            del belegt_durch[einheit]
    return verstoesse


def _kapazitaeten(anlage: Mapping) -> dict[str, Any]:
    """Kapazitäten aus der Anlage (``config/anlage.yaml``) oder einer Prüfgrundlage des Runners."""
    if "kapazitaeten" in anlage:
        return dict(anlage["kapazitaeten"])

    def w(knoten: Mapping) -> Any:
        return knoten["wert"] if isinstance(knoten, Mapping) and "wert" in knoten else knoten

    return {
        "kommissionierplatz": w(anlage["kommissionierplatz"]["gleichzeitige_chargen"]),
        "fahrzeuge": w(anlage["fahrzeuge"]["anzahl"]),
        "boxen": w(anlage["box"]["transportboxen_frei"]),
        "box_positionen": w(anlage["box"]["positionen"]),
        "uebergabeplaetze": {
            s: w(d["uebergabeplaetze"]) for s, d in anlage["stationen"].items()
        },
    }


def pruefe_kapazitaeten(protokoll: Sequence[Ereignis], anlage: Mapping) -> list[Verstoss]:
    """Kommissionierplatz, Boxbestand, Fahrzeuge und Übergabeplätze werden nie überschritten.

    Gezählt werden gleichzeitig gehaltene Bindungen je Ressourcenart (Übergabeplätze je Station)
    und die Zahl verschiedener Einheiten im ganzen Lauf. Eine Montagestation bearbeitet ein
    Werkstück zur Zeit; eine Box trägt höchstens so viele Teile, wie sie Positionen hat.
    """
    kap = _kapazitaeten(anlage)
    positionen = kap.get("box_positionen")
    grenzen: dict[str, int] = {
        "kommissionierplatz": kap["kommissionierplatz"],
        "fahrzeug": kap["fahrzeuge"],
        "box": kap["boxen"],
    }
    grenzen |= {f"uebergabeplatz:{s}": n for s, n in kap["uebergabeplaetze"].items()}
    grenzen |= {f"station:{s}": 1 for s in kap["uebergabeplaetze"]}
    verstoesse: list[Verstoss] = []
    aktiv: dict[str, set[str]] = defaultdict(set)
    einheiten: dict[str, set[str]] = defaultdict(set)
    for e in protokoll:
        if e.ereignis == E.TRANSPORT_BEGINN and positionen and e.menge > positionen:
            verstoesse.append(
                _v("kapazitaet", e, f"Box {e.box_id}: {e.menge} Teile bei {positionen} Positionen")
            )
        if e.ereignis not in (E.RESERVIERT, E.RESERVIERUNG_AUFGELOEST):
            continue
        einheit = _einheit(e)
        if einheit is None:
            continue
        art = _art(e.ressource)
        if art == "uebergabeplatz":
            art = f"uebergabeplatz:{e.ressource.split('.')[0]}"
        elif art == "station":
            art = f"station:{e.ressource}"
        if e.ereignis == E.RESERVIERUNG_AUFGELOEST:
            aktiv[art].discard(einheit)
            continue
        grenze = grenzen.get(art)
        if grenze is None:
            verstoesse.append(_v("kapazitaet", e, f"unbekannte Ressource {e.ressource!r}"))
            continue
        aktiv[art].add(einheit)
        einheiten[art].add(einheit)
        if len(aktiv[art]) > grenze:
            verstoesse.append(
                _v("kapazitaet", e, f"{art}: {len(aktiv[art])} gleichzeitig belegt, Grenze {grenze}")
            )
        if not art.startswith("station") and len(einheiten[art]) > grenze:
            verstoesse.append(
                _v("kapazitaet", e, f"{art}: {len(einheiten[art])} verschiedene Einheiten, Grenze {grenze}")
            )
    return verstoesse


def _je_anforderung(protokoll: Sequence[Ereignis]) -> tuple[dict, dict]:
    """Erste Zeile je (Anforderung, Ereignistyp) und Anforderungen je Charge."""
    erste: dict[tuple[str, Ereignistyp], Ereignis] = {}
    letzte: dict[tuple[str, Ereignistyp], Ereignis] = {}
    je_charge: dict[str, list[str]] = defaultdict(list)
    for e in protokoll:
        if e.ereignis == E.CHARGE_GEBUNDEN:
            je_charge[e.charge_id].append(e.anforderung_id)
        if e.anforderung_id:
            erste.setdefault((e.anforderung_id, e.ereignis), e)
            letzte[(e.anforderung_id, e.ereignis)] = e
    for e in protokoll:  # Chargenereignisse tragen keine Anforderung: je Satz übertragen
        if e.ereignis in (E.TRANSPORT_BEGINN, E.LIEFERUNG) and e.charge_id:
            for a in je_charge.get(e.charge_id, []):
                erste.setdefault((a, e.ereignis), e)
                letzte[(a, e.ereignis)] = e
    return erste, letzte


#: Arbeitsplan WPNo 1000 (tblstepdef): Montage an RASS1, dann RASS2, dann RASS3 (B-08).
MONTAGEFOLGE = ("RASS1", "RASS2", "RASS3")


def pruefe_vorgaenger(
    protokoll: Sequence[Ereignis], montagefolge: Sequence[str] = MONTAGEFOLGE
) -> list[Verstoss]:
    """Reihenfolge je Satz: Reservierung vor Pick, Pick vor Transport, Lieferung vor Montage.

    Vollständig je Anforderung: Bedarfseingang → Bindung → Bestandsreservierung → alle Picks →
    Transportbeginn → Lieferung → Montagebeginn → Verbrauch → Montageende. Vor dem Transport sind
    alle reservierten Teile gepickt; montiert wird nur aus der eigenen, gelieferten Box; je
    Werkstück gilt die Montagefolge der Stationen (eine Station erst nach Ende der vorherigen).
    """
    verstoesse: list[Verstoss] = []
    erste, letzte = _je_anforderung(protokoll)
    kette = [
        E.BEDARF_EINGANG, E.CHARGE_GEBUNDEN, E.RESERVIERT, E.TEIL_GEPICKT, E.TRANSPORT_BEGINN,
        E.LIEFERUNG, E.MONTAGE_BEGINN, E.KOMPONENTE_VERBRAUCHT, E.MONTAGE_ENDE,
    ]
    anforderungen = sorted({a for a, _ in erste})
    for a in anforderungen:
        vorher: Ereignis | None = None
        for typ in kette:
            e = erste.get((a, typ))
            if e is None:
                continue
            if vorher is not None and e.lfd_nr < vorher.lfd_nr:
                verstoesse.append(_v("vorgaenger", e, f"{a}: {typ} vor {vorher.ereignis}"))
            vorher = letzte.get((a, typ), e) if typ in (E.TEIL_GEPICKT, E.KOMPONENTE_VERBRAUCHT) else e
        # Lückenlos: ein späterer Schritt verlangt alle früheren.
        vorhanden = [typ for typ in kette if (a, typ) in erste]
        if vorhanden:
            letzter = kette.index(vorhanden[-1])
            for typ in kette[: letzter + 1]:
                if (a, typ) not in erste:
                    verstoesse.append(
                        _v("vorgaenger", erste[(a, vorhanden[-1])], f"{a}: {typ} fehlt vor {vorhanden[-1]}")
                    )
    # Alle reservierten Teile vor dem Transport gepickt, Montage nur aus der eigenen Box.
    reserviert: Counter = Counter()
    gepickt: Counter = Counter()
    box_der_charge: dict[str, str] = {}
    charge_von: dict[str, str] = {}
    for e in protokoll:
        if e.ereignis == E.CHARGE_GEBUNDEN:
            charge_von[e.anforderung_id] = e.charge_id
            box_der_charge[e.charge_id] = e.box_id
        elif e.ereignis == E.RESERVIERT and _art(e.ressource) == "lager":
            reserviert[e.anforderung_id] += e.menge
        elif e.ereignis == E.TEIL_GEPICKT:
            gepickt[e.anforderung_id] += e.menge
            if charge_von.get(e.anforderung_id) != e.charge_id:
                verstoesse.append(_v("vorgaenger", e, f"{e.anforderung_id}: Pick in fremde Charge"))
        elif e.ereignis == E.TRANSPORT_BEGINN:
            for a, c in charge_von.items():
                if c == e.charge_id and gepickt[a] != reserviert[a]:
                    verstoesse.append(
                        _v("vorgaenger", e, f"{a}: {gepickt[a]} von {reserviert[a]} Teilen gepickt")
                    )
        elif e.ereignis == E.MONTAGE_BEGINN:
            soll = box_der_charge.get(charge_von.get(e.anforderung_id, ""))
            if soll is not None and e.box_id != soll:
                verstoesse.append(
                    _v("vorgaenger", e, f"{e.anforderung_id}: Montage aus Box {e.box_id} statt {soll}")
                )
    # Montagefolge je Werkstück nach dem Arbeitsplan: eine Station erst nach Ende der vorherigen.
    fertig: dict[str, list[str]] = defaultdict(list)
    laufend: dict[str, str] = {}
    for e in protokoll:
        if e.ereignis == E.MONTAGE_BEGINN:
            w = e.werkstueck_id
            if w in laufend:
                verstoesse.append(_v("vorgaenger", e, f"{w}: zwei Montagen zugleich"))
            if e.ressource in montagefolge:
                soll = montagefolge[: list(montagefolge).index(e.ressource)]
                if fertig[w] != list(soll):
                    verstoesse.append(
                        _v("vorgaenger", e, f"{w}: {e.ressource} nach {fertig[w]}, Arbeitsplan {list(soll)}")
                    )
            laufend[w] = e.ressource
        elif e.ereignis == E.MONTAGE_ENDE:
            fertig[e.werkstueck_id].append(laufend.pop(e.werkstueck_id, e.ressource))
    return verstoesse


def pruefe_abschluss(protokoll: Sequence[Ereignis]) -> list[Verstoss]:
    """Jede Anforderung ist am Laufende geliefert oder als offener Restbedarf ausgewiesen.

    Genauer: Es gibt genau eine Kopfzeile ``lauf_ende`` (Grund ``endkriterium`` oder
    ``max_laufzeit``), danach nur ``lauf_ende``-Zeilen. Jede Anforderung mit Bedarfseingang ist
    entweder montiert oder hat genau eine Restzeile, deren Zustand zum Protokoll passt. Endet der
    Lauf über das Endkriterium, gibt es keinen Restbedarf und alle Boxen sind zurück.
    """
    verstoesse: list[Verstoss] = []
    kopf = [e for e in protokoll if e.ereignis == E.LAUF_ENDE and not e.anforderung_id]
    if len(kopf) != 1:
        return [_v("abschluss", None, f"{len(kopf)} Kopfzeilen lauf_ende statt 1")]
    nach_kopf = protokoll[kopf[0].lfd_nr - 1 :] if kopf[0].lfd_nr - 1 < len(protokoll) else []
    for e in nach_kopf:
        if e.ereignis != E.LAUF_ENDE:
            verstoesse.append(_v("abschluss", e, f"{e.ereignis} nach dem Laufende"))
    if kopf[0].zustand_neu not in ("endkriterium", "max_laufzeit"):
        verstoesse.append(_v("abschluss", kopf[0], f"unbekannter Endgrund {kopf[0].zustand_neu!r}"))
    erste, _ = _je_anforderung(protokoll)
    rest: dict[str, list[Ereignis]] = defaultdict(list)
    for e in protokoll:
        if e.ereignis == E.LAUF_ENDE and e.anforderung_id:
            rest[e.anforderung_id].append(e)
    anforderungen = {a for (a, typ) in erste if typ == E.BEDARF_EINGANG}
    for a in sorted(anforderungen | set(rest)):
        montiert = (a, E.MONTAGE_ENDE) in erste
        zeilen = rest.get(a, [])
        if a not in anforderungen:
            verstoesse.append(_v("abschluss", zeilen[0], f"{a}: Restzeile ohne Bedarfseingang"))
            continue
        if montiert and zeilen:
            verstoesse.append(_v("abschluss", zeilen[0], f"{a}: montiert und als Rest ausgewiesen"))
        elif not montiert and len(zeilen) != 1:
            verstoesse.append(_v("abschluss", None, f"{a}: weder montiert noch genau einmal als Rest"))
        elif zeilen:
            zustand = zeilen[0].zustand_neu
            erwartet = (
                "in_montage" if (a, E.MONTAGE_BEGINN) in erste
                else "an_station" if (a, E.LIEFERUNG) in erste
                else "unterwegs" if (a, E.TRANSPORT_BEGINN) in erste
                else "in_kommissionierung" if (a, E.CHARGE_GEBUNDEN) in erste
                else "nicht_gebunden"
            )
            if zustand not in RESTZUSTAENDE or zustand != erwartet:
                verstoesse.append(
                    _v("abschluss", zeilen[0], f"{a}: Restzustand {zustand!r}, laut Protokoll {erwartet!r}")
                )
    if kopf[0].zustand_neu == "endkriterium":
        if rest:
            verstoesse.append(_v("abschluss", kopf[0], "Endkriterium trotz offenem Restbedarf"))
        rueck = Counter(e.box_id for e in protokoll if e.ereignis == E.LEERBOX_RUECK_ENDE)
        hin = Counter(e.box_id for e in protokoll if e.ereignis == E.TRANSPORT_BEGINN)
        if rueck != hin:
            verstoesse.append(_v("abschluss", kopf[0], "Endkriterium, aber nicht alle Boxen zurück"))
    return verstoesse


def pruefe_wartezeiten(protokoll: Sequence[Ereignis]) -> list[Verstoss]:
    """Warteintervalle sind wohlgeformt und die Wartezeit-Zerlegung geht auf (K4-Bilanz).

    Je Anforderung wechseln ``warten_beginn`` und ``warten_ende`` mit derselben Ursache; nach
    der Lieferung wartet ein Satz nicht mehr. Die Zeit vom Bedarfseingang bis zur Lieferung ist
    lückenlos und überschneidungsfrei durch Warteintervalle, eigene Picks und die Fahrt gedeckt:
    Eine Lücke ohne Warten ist nur zulässig, wenn in ihr eigene Teile gepickt werden (und sie
    mit dem letzten eigenen Pick endet) oder die eigene Box fährt (``transport_beginn`` bis
    ``lieferung``). So gilt K4 = Summe der Wartezeiten + eigene Pickzeit + Fahrzeit.
    """
    verstoesse: list[Verstoss] = []
    erste, _ = _je_anforderung(protokoll)
    offen: dict[str, Ereignis] = {}
    intervalle: dict[str, list[tuple[float, float]]] = defaultdict(list)
    picks: dict[str, list[float]] = defaultdict(list)
    kommissionierende: dict[str, list[float]] = defaultdict(list)
    for e in protokoll:
        a = e.anforderung_id
        if e.ereignis == E.WARTEN_ENDE and e.ursache == Warteursache.KOMMISSIONIERUNG:
            kommissionierende[a].append(e.zeit_s)
        if e.ereignis == E.WARTEN_BEGINN:
            if e.ursache not in set(Warteursache):
                verstoesse.append(_v("wartezeit", e, f"{a}: unbekannte Ursache {e.ursache!r}"))
            if a in offen:
                verstoesse.append(_v("wartezeit", e, f"{a}: Warten beginnt doppelt"))
            liefer = erste.get((a, E.LIEFERUNG))
            if liefer is not None and liefer.lfd_nr < e.lfd_nr:
                verstoesse.append(_v("wartezeit", e, f"{a}: wartet nach der Lieferung"))
            offen[a] = e
        elif e.ereignis == E.WARTEN_ENDE:
            beginn = offen.pop(a, None)
            if beginn is None or beginn.ursache != e.ursache:
                verstoesse.append(_v("wartezeit", e, f"{a}: Warteende ohne passenden Beginn"))
            elif e.zeit_s - beginn.zeit_s <= EPS:
                verstoesse.append(_v("wartezeit", e, f"{a}: Wartezeit der Länge null"))
            else:
                intervalle[a].append((beginn.zeit_s, e.zeit_s))
        elif e.ereignis == E.TEIL_GEPICKT:
            picks[a].append(e.zeit_s)
    for a in sorted({x for x, typ in erste if typ == E.LIEFERUNG}):
        t0 = erste[(a, E.BEDARF_EINGANG)].zeit_s if (a, E.BEDARF_EINGANG) in erste else None
        t1 = erste[(a, E.LIEFERUNG)].zeit_s
        fahrt0 = erste[(a, E.TRANSPORT_BEGINN)].zeit_s if (a, E.TRANSPORT_BEGINN) in erste else t1
        if t0 is None:
            continue
        zeitpunkt = t0
        eigene = sorted(picks.get(a, []))
        for beginn, ende in sorted(intervalle.get(a, [])):
            if beginn < zeitpunkt - EPS:
                verstoesse.append(_v("wartezeit", None, f"{a}: Warteintervalle überschneiden sich bei {beginn:g} s"))
            elif beginn > zeitpunkt + EPS:
                verstoesse += _luecke(a, zeitpunkt, beginn, eigene, fahrt0, t1, kommissionierende[a])
            zeitpunkt = max(zeitpunkt, ende)
        if zeitpunkt < t1 - EPS:
            verstoesse += _luecke(a, zeitpunkt, t1, eigene, fahrt0, t1, kommissionierende[a])
        elif zeitpunkt > t1 + EPS:
            verstoesse.append(_v("wartezeit", None, f"{a}: wartet über die Lieferung hinaus"))
    return verstoesse


def _luecke(
    a: str,
    beginn: float,
    ende: float,
    picks: list[float],
    fahrt0: float,
    lieferung: float,
    kommissionierende: list[float],
) -> list[Verstoss]:
    """Eine Lücke ohne Warten ist eigene Pickzeit, Fahrt der eigenen Box oder beides direkt
    nacheinander (letzter eigener Pick = Transportbeginn, z. B. ein Satz allein in der Box).

    Pickzeit beginnt dort, wo das Warten auf die Kommissionierung endet, und endet mit dem
    letzten eigenen Pick der Lücke; der Vorlauf ist Warten (kennzahlen.md, Abschnitt 2)."""
    if abs(ende - lieferung) <= EPS and fahrt0 >= beginn - EPS:
        ende = fahrt0  # die Fahrt ist erklärt; bleibt ein Rest davor, muss er Pickzeit sein
    if ende - beginn <= EPS:
        return []
    in_luecke = [t for t in picks if beginn + EPS < t <= ende + EPS]
    beginnt_mit_pick = any(abs(beginn - t) <= EPS for t in kommissionierende)
    if in_luecke and beginnt_mit_pick and abs(max(in_luecke) - ende) <= EPS:
        return []
    return [
        _v("wartezeit", None, f"{a}: {ende - beginn:g} s ohne Ursache ({beginn:g} bis {ende:g} s)")
    ]


#: Alle protokollbasierten Regeln in der Reihenfolge des Prüfberichts.
REGELN = ("reihenfolge", "mengenbilanz", "doppelbindung", "kapazitaet", "vorgaenger",
          "abschluss", "wartezeit")


def pruefe_protokoll(protokoll: Sequence[Ereignis], grundlage: Mapping[str, Any]) -> list[Verstoss]:
    """Führt alle protokollbasierten Prüfregeln aus (Prüfbericht eines Laufs).

    ``grundlage``: ``anfangsbestand`` je Teil, ``kapazitaeten`` und ``box_positionen``, wie sie
    ``matsim.experimente.runner.pruef_und_kennzahlbasis`` aus der Anlage des Szenarios bildet.
    """
    kapazitaet = {**grundlage, "kapazitaeten": {
        **grundlage["kapazitaeten"], "box_positionen": grundlage["box_positionen"]
    }}
    return [
        *pruefe_reihenfolge(protokoll),
        *pruefe_mengenbilanz(protokoll, grundlage["anfangsbestand"]),
        *pruefe_doppelbindungen(protokoll),
        *pruefe_kapazitaeten(protokoll, kapazitaet),
        *pruefe_vorgaenger(protokoll),
        *pruefe_abschluss(protokoll),
        *pruefe_wartezeiten(protokoll),
    ]
