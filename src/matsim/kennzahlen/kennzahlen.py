"""K1–K9 aus einem geprüften, zeitlich geordneten Ereignisprotokoll (kein Simulationszustand)."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from math import floor, isfinite
from statistics import mean, median

from matsim.kennzahlen.ereignisprotokoll import Ereignis, Warteursache
from matsim.kennzahlen.ereignisprotokoll import Ereignistyp as T

STATIONEN = ("RASS1", "RASS2", "RASS3")


@dataclass
class _Satz:
    station: str
    eingang: float
    zustand: str = "nicht_gebunden"
    lieferung: float | None = None
    erste_ankunft: float | None = None
    letzte_ankunft: float | None = None
    montage: float | None = None
    fertig: float | None = None
    verpasst: int = 0
    warten: Counter = field(default_factory=Counter)

    @property
    def verzoegerung(self) -> float | None:
        # Die letzte (= erfolgreiche) Ankunft geht der Stationswarteschlange voraus.
        # Vorlauf früherer Stationen und Warten auf die belegte Station zählen nicht.
        if self.montage is None or self.erste_ankunft is None or self.letzte_ankunft is None:
            return None
        return self.letzte_ankunft - self.erste_ankunft if self.verpasst else 0.0


class _Lauf:
    def __init__(self, protokoll: Sequence[Ereignis]):
        if not protokoll or protokoll[-1].ereignis != T.LAUF_ENDE:
            raise ValueError("Für die Auswertung ist ein finales lauf_ende erforderlich")
        self.ende = protokoll[-1].zeit_s
        self.saetze: dict[str, _Satz] = {}
        self.ladungen: list[tuple[str, int, int]] = []
        self.rueck: Counter = Counter()
        self.fahrten: list[tuple[str, str, float, float]] = []
        self.montagen: list[tuple[str, float, float]] = []
        self.verpasst: list[tuple[str, float]] = []
        mitglieder = defaultdict(list)
        station = {}
        box_charge = {}
        fahrzeug = {}
        weg = {}
        wartend = {}
        for e in protokoll:
            typ, t, c, a, r = e.ereignis, e.zeit_s, e.charge_id, e.anforderung_id, e.ressource
            if typ == T.BEDARF_EINGANG:
                self.saetze[a] = _Satz(r, t)
            elif typ == T.CHARGE_GEBUNDEN:
                station[c] = r
                box_charge[e.box_id] = c
                mitglieder[c].append(a)
                self.saetze[a].zustand = "in_kommissionierung"
            elif typ == T.RESERVIERT and r.startswith("fahrzeug_"):
                fahrzeug[r] = (box_charge[e.box_id], t)
            elif typ in (T.TRANSPORT_BEGINN, T.LEERBOX_RUECK_BEGINN):
                if typ == T.TRANSPORT_BEGINN:
                    self.ladungen.append((station[c], len(mitglieder[c]), e.menge))
                    for aid in mitglieder[c]:
                        self.saetze[aid].zustand = "unterwegs"
                    weg[r] = "hin"
                else:
                    self.rueck[station[box_charge[e.box_id]]] += 1
                    weg[r] = "rueck"
            elif typ == T.RESERVIERUNG_AUFGELOEST and r.startswith("fahrzeug_"):
                charge, beginn = fahrzeug.pop(r)
                self.fahrten.append((station[charge], weg.pop(r), beginn, t))
            elif typ == T.LIEFERUNG:
                for aid in mitglieder[c]:
                    self.saetze[aid].lieferung = t
                    self.saetze[aid].zustand = "geliefert"
            elif typ == T.WERKSTUECK_ANKUNFT:
                satz = self.saetze[a]
                if satz.erste_ankunft is None:
                    satz.erste_ankunft = t
                satz.letzte_ankunft = t
            elif typ == T.WEITERFAHRT_MATERIALMANGEL:
                self.saetze[a].verpasst += 1
                self.verpasst.append((r, t))
            elif typ == T.MONTAGE_BEGINN:
                self.saetze[a].montage = t
            elif typ == T.MONTAGE_ENDE:
                self.saetze[a].fertig = t
            elif typ == T.WARTEN_BEGINN:
                wartend[a] = Warteursache(e.ursache), t
            elif typ == T.WARTEN_ENDE:
                ursache, start = wartend.pop(a)
                self.saetze[a].warten[ursache] += t - start
        for a, (ursache, start) in wartend.items():
            self.saetze[a].warten[ursache] += self.ende - start
        for r, (charge, start) in fahrzeug.items():
            self.fahrten.append((station[charge], weg[r], start, self.ende))
        for satz in self.saetze.values():
            if satz.montage is not None:
                ende = self.ende if satz.fertig is None else satz.fertig
                self.montagen.append((satz.station, satz.montage, ende))


def _statistik(werte):
    """Empirisches, linear interpoliertes Quantil (R-7); leere Stichproben sind nicht null."""
    xs = sorted(werte)
    if not xs:
        return dict(anzahl=0, summe=0.0, mittel=None, median=None, p90=None)
    i = (len(xs) - 1) * 0.9
    lo = floor(i)
    q = xs[lo] + (i - lo) * (xs[min(lo + 1, len(xs) - 1)] - xs[lo])
    return dict(anzahl=len(xs), summe=sum(xs), mittel=mean(xs), median=median(xs), p90=q)


def _anteil(zaehler, nenner):
    return zaehler / nenner if nenner else None


def auftragsbilanz(protokoll: Sequence[Ereignis]) -> list[dict]:
    """Ab Eingang bis zur letzten fertigen Position; offene Aufträge bleiben zensiert."""
    positionen = defaultdict(list)
    eingang = {}
    fertig = {}
    for e in protokoll:
        if e.ereignis == T.BEDARF_EINGANG and e.ressource == "RASS1":
            kennung = e.anforderung_id[1:].partition("-")[0]
            nr = int(kennung.partition(".")[0])
            positionen[nr].append(f"W{kennung}")
            eingang[nr] = e.zeit_s
        elif e.ereignis == T.PRODUKT_ENDE:
            fertig[e.werkstueck_id] = e.zeit_s
    auftraege = []
    for nr, ids in positionen.items():
        enden = [fertig[w] for w in ids if w in fertig]
        ende = max(enden) if len(enden) == len(ids) else None
        auftraege.append(
            dict(
                auftrag=nr,
                eingang_s=eingang[nr],
                produkte=len(ids),
                fertig=len(enden),
                ende_s=ende,
                durchlauf_s=ende - eingang[nr] if ende is not None else None,
            )
        )
    return auftraege


def berechne_kennzahlen(
    protokoll: Sequence[Ereignis], anlage: Mapping, *, einschwingphase_s: float = 0
) -> dict:
    """JSON-Bericht. Vorher ``pruefe_protokoll`` mit der effektiven Anlage ausführen.

    Mengen, Restbedarf und Flottenbilanz gelten immer für den ganzen Lauf ab t=0.
    K4/K7 betrachten Bedarfe ab Ende der Einschwingphase, K5 erste Ankünfte ab dann.
    Stationszeiten und zusätzliche Fahrzeugzeiten im Messfenster werden abgeschnitten.
    K5 umfasst beobachtete materialbedingte Zusatzumläufe, nicht die anschließende
    Stationswarteschlange. Nicht begonnene Montagen haben keine abgeschlossene K5-Beobachtung.
    K9 misst Belegung direkt. Kausale Stillstandsdauern lassen sich bei verpassten
    Ankünften ohne kontrafaktischen Stationsverlauf nicht aus Umlaufzeiten ableiten.
    """
    lauf = _Lauf(protokoll)
    if not isfinite(einschwingphase_s) or einschwingphase_s < 0:
        raise ValueError("einschwingphase_s muss endlich und nichtnegativ sein")
    start = min(einschwingphase_s, lauf.ende)
    kap = lauf.ende * anlage["fahrzeuge"]["anzahl"]["wert"]
    positionen = anlage["box"]["positionen"]["wert"]
    details = {}
    for a, s in lauf.saetze.items():
        details[a] = dict(
            station=s.station,
            zustand=s.zustand,
            montage_beginn_s=s.montage,
            montage_ende_s=s.fertig,
            bereitstellung_s=None if s.lieferung is None else s.lieferung - s.eingang,
            montageverzoegerung_s=s.verzoegerung,
            verpasste_moeglichkeiten=s.verpasst,
            warten_s={u.value: s.warten[u] for u in Warteursache},
        )

    def gruppe(stationen):
        gruppe_saetze = [(a, s) for a, s in lauf.saetze.items() if s.station in stationen]
        kohorte = [(a, s) for a, s in gruppe_saetze if s.eingang >= einschwingphase_s]
        ladungen = [(n, p) for st, n, p in lauf.ladungen if st in stationen]
        hist = Counter(p for _, p in ladungen)
        fahrten = [(weg, b, e) for st, weg, b, e in lauf.fahrten if st in stationen]

        def bindung(weg, ab=0.0):
            return sum(max(0.0, e - max(ab, b)) for w, b, e in fahrten if w == weg)

        hin, rueck = bindung("hin"), bindung("rueck")
        belegt = sum(max(0, e - max(b, start)) for st, b, e in lauf.montagen if st in stationen)
        stillstand = max(0.0, (lauf.ende - start) * len(stationen) - belegt)
        verpasst = sum(st in stationen for st, _ in lauf.verpasst)
        return dict(
            hintransporte=len(ladungen),
            ruecktransporte=sum(lauf.rueck[s] for s in stationen),
            saetze_je_hintransport_mittel=_anteil(sum(n for n, _ in ladungen), len(ladungen)),
            boxauslastung_mittel=_anteil(sum(p for _, p in ladungen), len(ladungen) * positionen),
            boxfuellung_positionen_histogramm={str(p): n for p, n in sorted(hist.items())},
            fahrzeugbindung_hin_s=hin,
            fahrzeugbindung_rueck_s=rueck,
            fahrzeugbindung_hin_messfenster_s=bindung("hin", start),
            fahrzeugbindung_rueck_messfenster_s=bindung("rueck", start),
            flottenanteil_hin=_anteil(hin, kap),
            flottenanteil_rueck=_anteil(rueck, kap),
            flottenanteil=_anteil(hin + rueck, kap),
            bereitstellung_s=_statistik(
                s.lieferung - s.eingang for _, s in kohorte if s.lieferung is not None
            ),
            montageverzoegerung_s=_statistik(
                v
                for _, s in gruppe_saetze
                if s.erste_ankunft is not None
                and s.erste_ankunft >= einschwingphase_s
                and (v := s.verzoegerung) is not None
            ),
            restbedarf=sum(s.lieferung is None for _, s in gruppe_saetze),
            geliefert_nicht_fertig=sum(
                s.lieferung is not None and s.fertig is None for _, s in gruppe_saetze
            ),
            warten_s={u.value: sum(s.warten[u] for _, s in kohorte) for u in Warteursache},
            verpasste_moeglichkeiten=verpasst,
            stationsstillstand_s=stillstand,
            materialbedingter_stillstand_s=None if verpasst and stillstand else 0.0,
            montagen_abgeschlossen=sum(s.fertig is not None for _, s in gruppe_saetze),
        )

    stationen = anlage["stationen"]
    fortschritt = next(
        (
            e.zeit_s
            for e in reversed(protokoll)
            if e.ereignis in {T.CHARGE_GEBUNDEN, T.LIEFERUNG, T.MONTAGE_ENDE, T.PRODUKT_ENDE}
        ),
        None,
    )
    bericht: dict[str, object] = dict(
        laufzeit_s=lauf.ende,
        laufende=protokoll[-1].zustand_neu,
        letzter_fortschritt_s=fortschritt,
        einschwingphase_s=einschwingphase_s,
        flottenkapazitaet_s=kap,
        je_station={s: gruppe({s}) for s in stationen},
        gesamt=gruppe(stationen),
        je_anforderung=details,
        offener_restbedarf={a: s.zustand for a, s in lauf.saetze.items() if s.lieferung is None},
    )
    if any(e.ereignis == T.PRODUKT_START for e in protokoll):
        bericht["auftraege"] = auftragsbilanz(protokoll)
    return bericht


def transportzahl(protokoll: Sequence[Ereignis]) -> int:
    return sum(e.ereignis == T.TRANSPORT_BEGINN for e in protokoll)


def fahrzeugbelegungszeit_s(protokoll: Sequence[Ereignis]) -> float:
    return sum(e - b for _, _, b, e in _Lauf(protokoll).fahrten)


def boxauslastung(protokoll: Sequence[Ereignis], box_positionen: int) -> float | None:
    ladungen = [e.menge for e in protokoll if e.ereignis == T.TRANSPORT_BEGINN]
    return _anteil(sum(ladungen), len(ladungen) * box_positionen)


def zeit_bis_materialbereitstellung_s(protokoll: Sequence[Ereignis]) -> dict[str, float]:
    return {
        a: s.lieferung - s.eingang
        for a, s in _Lauf(protokoll).saetze.items()
        if s.lieferung is not None
    }


def materialbedingte_montageverzoegerung_s(protokoll: Sequence[Ereignis]) -> dict[str, float]:
    return {a: v for a, s in _Lauf(protokoll).saetze.items() if (v := s.verzoegerung) is not None}


def offener_restbedarf(protokoll: Sequence[Ereignis]) -> dict[str, str]:
    return {a: s.zustand for a, s in _Lauf(protokoll).saetze.items() if s.lieferung is None}


def wartezeit_zerlegung_s(protokoll: Sequence[Ereignis]) -> dict[str, dict[Warteursache, float]]:
    return {a: {u: s.warten[u] for u in Warteursache} for a, s in _Lauf(protokoll).saetze.items()}


def verpasste_bearbeitungsmoeglichkeiten(protokoll: Sequence[Ereignis]) -> dict[str, int]:
    zaehler = Counter(e.ressource for e in protokoll if e.ereignis == T.WEITERFAHRT_MATERIALMANGEL)
    return {s: zaehler[s] for s in STATIONEN}


def stationsstillstand_s(protokoll: Sequence[Ereignis]) -> dict[str, float]:
    lauf = _Lauf(protokoll)
    return {s: lauf.ende - sum(e - b for st, b, e in lauf.montagen if st == s) for s in STATIONEN}
