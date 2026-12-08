"""Kennzahlen aus dem Ereignisprotokoll (AP5). Definitionen: projekt/kennzahlen.md.

Alle Funktionen lesen ausschließlich das Ereignisprotokoll (Schnittstelle S3). Sie kennen weder
das Planungsverfahren noch den Simulationscode. Die Namen der Ressourcen folgen der Konvention
des Protokolls (``projekt/simulationskern.md``, Abschnitt 10): ``kommissionierplatz``, ``box``
(Box im Feld ``box_id``), ``lager``, ``fahrzeug_<n>``, ``<Station>.platz_<n>`` und der
Stationsschlüssel selbst (Montage).
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from matsim.kennzahlen.ereignisprotokoll import Ereignis, Ereignistyp, Warteursache

E = Ereignistyp


# --- Hilfen -------------------------------------------------------------------------------------


def ist_fahrzeug(ressource: str) -> bool:
    return ressource.startswith("fahrzeug_")


def ist_uebergabeplatz(ressource: str) -> bool:
    return ".platz_" in ressource


def laufende_s(protokoll: Sequence[Ereignis]) -> float:
    """Zeit der ``lauf_ende``-Zeile, sonst die Zeit des letzten Ereignisses."""
    enden = [e.zeit_s for e in protokoll if e.ereignis == E.LAUF_ENDE]
    if enden:
        return enden[0]
    return protokoll[-1].zeit_s if protokoll else 0.0


def quantil(werte: Iterable[float], p: float) -> float:
    """Quantil mit linearer Interpolation zwischen den Rängen (wie ``numpy`` „linear“)."""
    sortiert = sorted(werte)
    if not sortiert:
        return math.nan
    lage = (len(sortiert) - 1) * p
    unten = math.floor(lage)
    oben = min(unten + 1, len(sortiert) - 1)
    return sortiert[unten] + (sortiert[oben] - sortiert[unten]) * (lage - unten)


def kennwerte(werte: Iterable[float]) -> dict[str, float]:
    """Anzahl, Mittel, Median, 90-%-Quantil, Minimum und Maximum (NaN ohne Werte)."""
    liste = list(werte)
    if not liste:
        return {k: math.nan for k in ("mittel", "median", "p90", "min", "max")} | {"n": 0}
    return {
        "n": len(liste),
        "mittel": sum(liste) / len(liste),
        "median": quantil(liste, 0.5),
        "p90": quantil(liste, 0.9),
        "min": min(liste),
        "max": max(liste),
    }


def eingaenge(protokoll: Sequence[Ereignis]) -> dict[str, Ereignis]:
    """``bedarf_eingang`` je Anforderung."""
    return {e.anforderung_id: e for e in protokoll if e.ereignis == E.BEDARF_EINGANG}


def saetze_je_charge(protokoll: Sequence[Ereignis]) -> dict[str, list[str]]:
    """Anforderungen je Charge aus den Zeilen ``charge_gebunden``."""
    ergebnis: dict[str, list[str]] = defaultdict(list)
    for e in protokoll:
        if e.ereignis == E.CHARGE_GEBUNDEN:
            ergebnis[e.charge_id].append(e.anforderung_id)
    return dict(ergebnis)


def lieferzeiten(protokoll: Sequence[Ereignis]) -> dict[str, float]:
    """Zeitpunkt der Lieferung je Anforderung (über die Charge ihrer Box)."""
    je_charge = saetze_je_charge(protokoll)
    ergebnis: dict[str, float] = {}
    for e in protokoll:
        if e.ereignis == E.LIEFERUNG:
            for anforderung_id in je_charge.get(e.charge_id, []):
                ergebnis.setdefault(anforderung_id, e.zeit_s)
    return ergebnis


def _gezaehlt(protokoll: Sequence[Ereignis], einschwingphase_s: float) -> set[str]:
    """Anforderungen, deren Bedarfseingang nach der Einschwingphase liegt."""
    return {a for a, e in eingaenge(protokoll).items() if e.zeit_s >= einschwingphase_s}


# --- K1 bis K9 ----------------------------------------------------------------------------------


def transportzahl(protokoll: Sequence[Ereignis]) -> int:
    """K1: Anzahl der Hintransporte (Leerboxrückführungen werden getrennt gezählt)."""
    return sum(1 for e in protokoll if e.ereignis == E.TRANSPORT_BEGINN)


def leerboxrueckfuehrungen(protokoll: Sequence[Ereignis]) -> int:
    """Zu K1: Anzahl der Leerboxrückführungen."""
    return sum(1 for e in protokoll if e.ereignis == E.LEERBOX_RUECK_BEGINN)


def fahrzeugbindungen(protokoll: Sequence[Ereignis]) -> list[tuple[str, str, float, float]]:
    """Bindungsintervalle der Fahrzeuge: (Fahrzeug, Art, Beginn, Ende).

    Art ``hin`` bei einer Bindung mit Charge, sonst ``rueck`` (Leerbox). Eine am Laufende noch
    offene Bindung endet mit dem Laufende.
    """
    offen: dict[str, tuple[str, float]] = {}
    ergebnis: list[tuple[str, str, float, float]] = []
    for e in protokoll:
        if not ist_fahrzeug(e.ressource):
            continue
        if e.ereignis == E.RESERVIERT:
            offen[e.ressource] = ("hin" if e.charge_id else "rueck", e.zeit_s)
        elif e.ereignis == E.RESERVIERUNG_AUFGELOEST and e.ressource in offen:
            art, beginn = offen.pop(e.ressource)
            ergebnis.append((e.ressource, art, beginn, e.zeit_s))
    ende = laufende_s(protokoll)
    ergebnis += [(f, art, beginn, ende) for f, (art, beginn) in offen.items()]
    return ergebnis


def fahrzeugbelegungszeit_s(protokoll: Sequence[Ereignis]) -> float:
    """K2: Summe der Zeiten, in denen Fahrzeuge an einen Transportauftrag gebunden sind."""
    return sum(ende - beginn for _, _, beginn, ende in fahrzeugbindungen(protokoll))


def belegte_positionen_je_transport(protokoll: Sequence[Ereignis]) -> list[int]:
    """Belegte Boxpositionen je Hintransport (Feld ``menge`` bei ``transport_beginn``)."""
    return [e.menge for e in protokoll if e.ereignis == E.TRANSPORT_BEGINN]


def boxauslastung(protokoll: Sequence[Ereignis], box_positionen: int) -> float:
    """K3: mittlerer Anteil belegter Boxpositionen je Hintransport (NaN ohne Transport)."""
    belegung = belegte_positionen_je_transport(protokoll)
    if not belegung:
        return math.nan
    return sum(belegung) / (len(belegung) * box_positionen)


def zeit_bis_materialbereitstellung_s(protokoll: Sequence[Ereignis]) -> dict[str, float]:
    """K4: je gelieferter Anforderung die Zeit vom Bedarfseingang bis zur Lieferung."""
    eingang = eingaenge(protokoll)
    return {
        a: t - eingang[a].zeit_s
        for a, t in sorted(lieferzeiten(protokoll).items())
        if a in eingang
    }


def _ankuenfte(protokoll: Sequence[Ereignis]) -> dict[str, list[tuple[float, bool]]]:
    """Je Anforderung die Werkstückankünfte mit Kennzeichen „Satz fehlte“."""
    ergebnis: dict[str, list[tuple[float, bool]]] = defaultdict(list)
    for e in protokoll:
        if e.ereignis == E.WERKSTUECK_ANKUNFT:
            ergebnis[e.anforderung_id].append((e.zeit_s, False))
        elif e.ereignis == E.WEITERFAHRT_MATERIALMANGEL:
            # Die Weiterfahrt folgt der Ankunft zur selben Zeit; sie markiert die Ankunft.
            zeit, _ = ergebnis[e.anforderung_id][-1]
            ergebnis[e.anforderung_id][-1] = (zeit, True)
    return dict(ergebnis)


def montagebeginne(protokoll: Sequence[Ereignis]) -> dict[str, float]:
    return {e.anforderung_id: e.zeit_s for e in protokoll if e.ereignis == E.MONTAGE_BEGINN}


def materialbedingte_montageverzoegerung_s(protokoll: Sequence[Ereignis]) -> dict[str, float]:
    """K5: je montierter Anforderung die Verzögerung des Montagebeginns durch fehlendes Material.

    t(``montage_beginn``) − t(erste ``werkstueck_ankunft``), wenn bei der ersten Ankunft der
    Satz fehlte (Weiterfahrt); sonst 0. Warten vor einer belegten Station zählt nicht.
    """
    beginn = montagebeginne(protokoll)
    ergebnis: dict[str, float] = {}
    for anforderung_id, ankuenfte in sorted(_ankuenfte(protokoll).items()):
        if anforderung_id not in beginn:
            continue
        erste_zeit, fehlte = ankuenfte[0]
        ergebnis[anforderung_id] = beginn[anforderung_id] - erste_zeit if fehlte else 0.0
    return ergebnis


def offene_materialverzoegerung_s(protokoll: Sequence[Ereignis]) -> dict[str, float]:
    """Zu K5: nicht montierte Anforderungen, deren Werkstück ohne Satz weiterfuhr.

    Untergrenze der Verzögerung: erste Ankunft bis Laufende.
    """
    beginn = montagebeginne(protokoll)
    ende = laufende_s(protokoll)
    return {
        a: ende - ankuenfte[0][0]
        for a, ankuenfte in sorted(_ankuenfte(protokoll).items())
        if a not in beginn and ankuenfte[0][1]
    }


def offener_restbedarf(protokoll: Sequence[Ereignis]) -> dict[str, str]:
    """K6: am Laufende nicht montierte Anforderungen mit ihrem letzten Zustand.

    Quelle sind die Zeilen ``lauf_ende`` mit Anforderung (Bauplan, Abschnitt 11). Zustände:
    ``nicht_gebunden``, ``in_kommissionierung``, ``unterwegs``, ``an_station`` und
    ``in_montage`` (Montage begonnen, am Laufende nicht beendet).
    """
    return {
        e.anforderung_id: e.zustand_neu
        for e in protokoll
        if e.ereignis == E.LAUF_ENDE and e.anforderung_id
    }


@dataclass(frozen=True)
class Wartezeitbilanz:
    """K7 je Anforderung mit Bilanz gegen K4 (kennzahlen.md, Abschnitt 2)."""

    je_ursache_s: dict[Warteursache, float]
    eigene_picks_s: float
    fahrt_s: float
    zeit_bis_bereitstellung_s: float | None  # K4, None ohne Lieferung
    offen_am_laufende: bool

    @property
    def wartezeit_s(self) -> float:
        return sum(self.je_ursache_s.values())

    @property
    def rest_s(self) -> float | None:
        """K4 − Wartezeit − eigene Picks − Fahrt; 0 heißt, die Zerlegung geht auf."""
        if self.zeit_bis_bereitstellung_s is None:
            return None
        return self.zeit_bis_bereitstellung_s - self.wartezeit_s - self.eigene_picks_s - self.fahrt_s


def wartezeitbilanzen(protokoll: Sequence[Ereignis]) -> dict[str, Wartezeitbilanz]:
    """K7 mit Bearbeitungsanteilen je Anforderung.

    * Wartezeit je Ursache: Summe der Intervalle ``warten_beginn`` bis ``warten_ende``. Ein am
      Laufende noch offenes Intervall endet mit dem Laufende.
    * Eigene Picks: Zeit vom Ende des Wartens auf die Kommissionierung bis zum letzten eigenen
      ``teil_gepickt`` (der Satz wartet während seiner Picks nicht, Bauplan Abschnitt 10).
    * Fahrt: ``transport_beginn`` bis ``lieferung`` der eigenen Box.
    """
    ende = laufende_s(protokoll)
    eingang = eingaenge(protokoll)
    k4 = zeit_bis_materialbereitstellung_s(protokoll)
    je_charge = saetze_je_charge(protokoll)
    charge_von = {a: c for c, liste in je_charge.items() for a in liste}

    summen: dict[str, Counter] = {a: Counter() for a in eingang}
    laufend: dict[str, tuple[str, float]] = {}
    letztes_kommissionierende: dict[str, float] = {}
    letzter_pick: dict[str, float] = {}
    pickbeginn: dict[str, float] = {}
    transport: dict[str, float] = {}
    for e in protokoll:
        a = e.anforderung_id
        if e.ereignis == E.WARTEN_BEGINN:
            laufend[a] = (e.ursache, e.zeit_s)
        elif e.ereignis == E.WARTEN_ENDE and a in laufend:
            ursache, beginn = laufend.pop(a)
            summen.setdefault(a, Counter())[ursache] += e.zeit_s - beginn
            if ursache == Warteursache.KOMMISSIONIERUNG:
                letztes_kommissionierende[a] = e.zeit_s
        elif e.ereignis == E.TEIL_GEPICKT:
            pickbeginn.setdefault(a, letztes_kommissionierende.get(a, e.zeit_s))
            letzter_pick[a] = e.zeit_s
        elif e.ereignis == E.TRANSPORT_BEGINN:
            for anforderung_id in je_charge.get(e.charge_id, []):
                transport[anforderung_id] = e.zeit_s
    for a, (ursache, beginn) in laufend.items():
        summen.setdefault(a, Counter())[ursache] += ende - beginn

    lieferung = lieferzeiten(protokoll)
    ergebnis: dict[str, Wartezeitbilanz] = {}
    for a in sorted(summen):
        picks = letzter_pick[a] - pickbeginn[a] if a in letzter_pick else 0.0
        fahrt = lieferung[a] - transport[a] if a in lieferung and a in transport else 0.0
        ergebnis[a] = Wartezeitbilanz(
            je_ursache_s={Warteursache(u): float(t) for u, t in summen[a].items()},
            eigene_picks_s=picks,
            fahrt_s=fahrt,
            zeit_bis_bereitstellung_s=k4.get(a),
            offen_am_laufende=a in laufend or (a not in lieferung and a in charge_von),
        )
    return ergebnis


def wartezeit_zerlegung_s(protokoll: Sequence[Ereignis]) -> dict[str, dict[Warteursache, float]]:
    """K7: je Anforderung die Wartezeit je Ursache; die Summe ergibt die gesamte Wartezeit."""
    return {a: b.je_ursache_s for a, b in wartezeitbilanzen(protokoll).items()}


def verpasste_bearbeitungsmoeglichkeiten(protokoll: Sequence[Ereignis]) -> dict[str, int]:
    """K8: je Station die Zahl der Werkstückankünfte, bei denen der Satz fehlte."""
    ergebnis: Counter = Counter()
    for e in protokoll:
        if e.ereignis == E.WERKSTUECK_ANKUNFT:
            ergebnis.setdefault(e.ressource, 0)
        elif e.ereignis == E.WEITERFAHRT_MATERIALMANGEL:
            ergebnis[e.ressource] += 1
    return dict(sorted(ergebnis.items()))


def _vereinige(intervalle: Iterable[tuple[float, float]]) -> list[tuple[float, float]]:
    ergebnis: list[tuple[float, float]] = []
    for beginn, ende in sorted(i for i in intervalle if i[1] > i[0]):
        if ergebnis and beginn <= ergebnis[-1][1]:
            ergebnis[-1] = (ergebnis[-1][0], max(ergebnis[-1][1], ende))
        else:
            ergebnis.append((beginn, ende))
    return ergebnis


def _laenge(intervalle: Iterable[tuple[float, float]]) -> float:
    return sum(ende - beginn for beginn, ende in intervalle)


def _schnitt(a: list[tuple[float, float]], b: list[tuple[float, float]]) -> list[tuple[float, float]]:
    ergebnis = []
    for a0, a1 in a:
        for b0, b1 in b:
            beginn, ende = max(a0, b0), min(a1, b1)
            if ende > beginn:
                ergebnis.append((beginn, ende))
    return _vereinige(ergebnis)


def _montageintervalle(protokoll: Sequence[Ereignis]) -> dict[str, list[tuple[float, float]]]:
    beginn: dict[str, tuple[str, float]] = {}
    ergebnis: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for e in protokoll:
        if e.ereignis == E.MONTAGE_BEGINN:
            beginn[e.anforderung_id] = (e.ressource, e.zeit_s)
        elif e.ereignis == E.MONTAGE_ENDE and e.anforderung_id in beginn:
            station, t0 = beginn.pop(e.anforderung_id)
            ergebnis[station].append((t0, e.zeit_s))
    ende = laufende_s(protokoll)
    for station, t0 in beginn.values():
        ergebnis[station].append((t0, ende))
    return ergebnis


def stationsstillstand_detail(
    protokoll: Sequence[Ereignis],
    stationen: Iterable[str] = (),
    einschwingphase_s: float = 0.0,
) -> dict[str, dict[str, float]]:
    """K9 je Station: Stillstand gesamt und materialbedingter Anteil im Auswertungsfenster.

    Materialbedingt ist Stillstand, während ein Werkstück für die Station bereitstand (es fuhr
    wegen fehlenden Satzes weiter und war noch nicht montiert) und nur der Satz fehlte.
    """
    ende = laufende_s(protokoll)
    fenster = [(einschwingphase_s, ende)]
    arbeit = _montageintervalle(protokoll)
    beginn = montagebeginne(protokoll)
    bereit: dict[str, list[tuple[float, float]]] = defaultdict(list)
    station_von: dict[str, str] = {}
    for e in protokoll:
        if e.ereignis == E.WEITERFAHRT_MATERIALMANGEL and e.anforderung_id not in station_von:
            station_von[e.anforderung_id] = e.ressource
            bereit[e.ressource].append((e.zeit_s, beginn.get(e.anforderung_id, ende)))
    alle = sorted(set(stationen) | set(arbeit) | {
        e.ressource for e in protokoll if e.ereignis == E.WERKSTUECK_ANKUNFT
    })
    ergebnis: dict[str, dict[str, float]] = {}
    for station in alle:
        belegt = _schnitt(_vereinige(arbeit.get(station, [])), fenster)
        frei = _differenz(fenster, belegt)
        ergebnis[station] = {
            "stillstand_s": _laenge(frei),
            "materialbedingt_s": _laenge(_schnitt(frei, _vereinige(bereit.get(station, [])))),
            "arbeit_s": _laenge(belegt),
            "fenster_s": _laenge(fenster),
        }
    return ergebnis


def _differenz(
    a: list[tuple[float, float]], b: list[tuple[float, float]]
) -> list[tuple[float, float]]:
    ergebnis = []
    for a0, a1 in a:
        start = a0
        for b0, b1 in b:
            if b1 <= start or b0 >= a1:
                continue
            if b0 > start:
                ergebnis.append((start, b0))
            start = max(start, b1)
        if start < a1:
            ergebnis.append((start, a1))
    return ergebnis


def stationsstillstand_s(protokoll: Sequence[Ereignis]) -> dict[str, float]:
    """K9: je Station die Zeit ohne Arbeit; getrennt von K8 auszuweisen."""
    return {s: d["stillstand_s"] for s, d in stationsstillstand_detail(protokoll).items()}


def plantermintreue_s(protokoll: Sequence[Ereignis]) -> dict[str, float]:
    """Ergänzung: Montagebeginn minus fester Plantermin (Bedarfszeitpunkt) je Anforderung.

    Der Plantermin steht als ``bedarfszeitpunkt_s=…`` in der Bemerkung von ``bedarf_eingang``.
    Positiv heißt: Plantermin verletzt. Anforderungen ohne Plantermin fehlen.
    """
    termin: dict[str, float] = {}
    for a, e in eingaenge(protokoll).items():
        for teil in e.bemerkung.split(";"):
            schluessel, _, wert = teil.strip().partition("=")
            if schluessel == "bedarfszeitpunkt_s" and wert:
                termin[a] = float(wert)
    return {a: t - termin[a] for a, t in sorted(montagebeginne(protokoll).items()) if a in termin}


# --- Zusammenfassung eines Laufs ----------------------------------------------------------------


def _station(anforderung_id: str, protokoll_eingang: dict[str, Ereignis]) -> str:
    return protokoll_eingang[anforderung_id].ressource


def _laufinfo(protokoll: Sequence[Ereignis]) -> dict[str, Any]:
    kopf = next((e for e in protokoll if e.ereignis == E.LAUF_ENDE and not e.anforderung_id), None)
    fortschritt = math.nan
    if kopf is not None:
        for teil in kopf.bemerkung.split(";"):
            schluessel, _, wert = teil.strip().partition("=")
            if schluessel == "letzter_fortschritt_s":
                fortschritt = float(wert)
    ende = laufende_s(protokoll)
    return {
        "endgrund": kopf.zustand_neu if kopf is not None else "ohne_lauf_ende",
        "laufzeit_s": ende,
        "letzter_fortschritt_s": fortschritt,
        "stillstand_ohne_fortschritt_s": ende - fortschritt if kopf is not None else math.nan,
        "anforderungen": len(eingaenge(protokoll)),
        "montiert": sum(1 for e in protokoll if e.ereignis == E.MONTAGE_ENDE),
        "planungsaufrufe": sum(1 for e in protokoll if e.ereignis == E.PLANUNG_AUFRUF),
    }


def berechne_kennzahlen(
    protokoll: Sequence[Ereignis],
    *,
    box_positionen: int,
    stationen: Iterable[str] = (),
    einschwingphase_s: float = 0.0,
) -> dict[str, Any]:
    """Alle Kennzahlen eines Laufs als JSON-fähiges Wörterbuch (``kennzahlen.json``).

    Zeitkennzahlen je Anforderung (K4, K5, K7, Plantermin) zählen nur Anforderungen mit
    Bedarfseingang nach der Einschwingphase; Mengen und Zähler (K1 bis K3, K6, K8) den ganzen Lauf.
    """
    stationen = list(stationen)
    eingang = eingaenge(protokoll)
    gezaehlt = _gezaehlt(protokoll, einschwingphase_s)

    def je_station(werte: dict[str, float]) -> dict[str, dict[str, float]]:
        gruppen: dict[str, list[float]] = defaultdict(list)
        for a, w in werte.items():
            if a in gezaehlt:
                gruppen[_station(a, eingang)].append(w)
        return {s: kennwerte(gruppen.get(s, [])) for s in sorted(set(stationen) | set(gruppen))}

    k4 = zeit_bis_materialbereitstellung_s(protokoll)
    k5 = materialbedingte_montageverzoegerung_s(protokoll)
    bilanz = wartezeitbilanzen(protokoll)
    belegung = belegte_positionen_je_transport(protokoll)
    bindungen = fahrzeugbindungen(protokoll)
    k6 = offener_restbedarf(protokoll)
    k8 = verpasste_bearbeitungsmoeglichkeiten(protokoll)
    k9 = stationsstillstand_detail(protokoll, stationen, einschwingphase_s)
    termin = plantermintreue_s(protokoll)

    summe_ursache: Counter = Counter()
    for a, b in bilanz.items():
        if a in gezaehlt:
            summe_ursache.update({str(u): t for u, t in b.je_ursache_s.items()})
    reste = [b.rest_s for a, b in bilanz.items() if a in gezaehlt and b.rest_s is not None]
    k5_werte = [w for a, w in k5.items() if a in gezaehlt]

    return {
        "lauf": _laufinfo(protokoll),
        "K1_transportzahl": {
            "hintransporte": transportzahl(protokoll),
            "leerboxrueckfuehrungen": leerboxrueckfuehrungen(protokoll),
            "saetze_je_transport": (
                len(lieferzeiten(protokoll)) / transportzahl(protokoll)
                if transportzahl(protokoll) else math.nan
            ),
        },
        "K2_fahrzeugbelegungszeit_s": {
            "gesamt": sum(t1 - t0 for _, _, t0, t1 in bindungen),
            "hin": sum(t1 - t0 for _, art, t0, t1 in bindungen if art == "hin"),
            "rueck": sum(t1 - t0 for _, art, t0, t1 in bindungen if art == "rueck"),
        },
        "K3_boxauslastung": {
            "mittel": boxauslastung(protokoll, box_positionen),
            "verteilung_belegte_positionen": dict(sorted(Counter(belegung).items())),
        },
        "K4_zeit_bis_materialbereitstellung_s": {
            "gesamt": kennwerte(w for a, w in k4.items() if a in gezaehlt),
            "je_station": je_station(k4),
        },
        "K5_materialbedingte_montageverzoegerung_s": {
            **kennwerte(k5_werte),
            "summe": sum(k5_werte),
            "anzahl_verzoegert": sum(1 for w in k5_werte if w > 0),
            "je_station": je_station(k5),
            "offen_untergrenze": offene_materialverzoegerung_s(protokoll),
        },
        "K6_offener_restbedarf": {
            "anzahl": len(k6),
            "je_zustand": dict(sorted(Counter(k6.values()).items())),
            "liste": k6,
        },
        "K7_wartezeit_zerlegung": {
            "summe_je_ursache_s": dict(sorted(summe_ursache.items())),
            "mittel_je_anforderung_s": {
                u: t / len(gezaehlt) if gezaehlt else math.nan
                for u, t in sorted(summe_ursache.items())
            },
            "eigene_picks_s": sum(b.eigene_picks_s for a, b in bilanz.items() if a in gezaehlt),
            "fahrt_s": sum(b.fahrt_s for a, b in bilanz.items() if a in gezaehlt),
            "bilanz_max_abweichung_s": max((abs(r) for r in reste), default=0.0),
        },
        "K8_verpasste_bearbeitungsmoeglichkeiten": {"gesamt": sum(k8.values()), "je_station": k8},
        "K9_stationsstillstand_s": {
            "gesamt": sum(d["stillstand_s"] for d in k9.values()),
            "materialbedingt_gesamt": sum(d["materialbedingt_s"] for d in k9.values()),
            "je_station": k9,
        },
        "plantermintreue_s": {
            **kennwerte(w for a, w in termin.items() if a in gezaehlt),
            "verletzt": sum(1 for a, w in termin.items() if a in gezaehlt and w > 0),
        },
    }
