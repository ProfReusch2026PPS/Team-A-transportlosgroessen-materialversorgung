"""Unabhängige Prüfregeln: absichtlich fehlerhafte Fälle müssen erkannt werden.

Zwei Teile:

1. Zustandslose Regeln an handgebauten Fachobjekten (Satzvollständigkeit, Chargenzulässigkeit).
2. Protokollbasierte Regeln (I-1, I-4 bis I-7, Wartezeitbilanz): Ein fehlerfreies Protokoll aus
   einem echten Lauf wird gezielt verfälscht. Jede Verfälschung muss von der zuständigen Regel
   gemeldet werden; das unveränderte Protokoll erzeugt keinen Verstoß (Nachweis für R-50).
"""

from __future__ import annotations

from dataclasses import replace
from functools import cache

import pytest

from matsim.experimente.runner import auswertungsanlage, laufe_einmal, pruef_und_kennzahlbasis
from matsim.experimente.szenario import lade_alle
from matsim.kennzahlen.ereignisprotokoll import Ereignis
from matsim.kennzahlen.ereignisprotokoll import Ereignistyp as E
from matsim.kennzahlen.pruefung import pruefe_charge, pruefe_protokoll, satz_vollstaendig_in_box
from matsim.modell.anlage import lade_anlage
from matsim.modell.typen import Boxplatz, Charge, Materialsatz

ZULAESSIG = {
    "RASS1": frozenset({800, 814}),
    "RASS2": frozenset({811, 812, 813}),
    "RASS3": frozenset({831, 832, 833, 834}),
}


def rass1(anforderung: str) -> Materialsatz:
    return Materialsatz(anforderung, "RASS1", ((800, 1), (814, 1)))


def regeln(charge: Charge) -> set[str]:
    return {verstoss.regel for verstoss in pruefe_charge(charge, 8, ZULAESSIG)}


# --- 1. Zustandslose Regeln ---------------------------------------------------------------------


def test_vollstaendiger_satz_in_einer_box():
    assert satz_vollstaendig_in_box(rass1("A1"), [Boxplatz(1, 800, "A1"), Boxplatz(2, 814, "A1")])


def test_teillieferung_erfuellt_den_bedarf_nicht():
    assert not satz_vollstaendig_in_box(rass1("A1"), [Boxplatz(1, 800, "A1")])


def test_fremd_zugeordnetes_teil_zaehlt_nicht():
    plaetze = [Boxplatz(1, 800, "A1"), Boxplatz(2, 814, "A2")]
    assert not satz_vollstaendig_in_box(rass1("A1"), plaetze)


def test_reservierter_leerer_platz_ist_kein_teil():
    plaetze = [Boxplatz(1, 800, "A1"), Boxplatz(2, 0, "A1")]
    assert not satz_vollstaendig_in_box(rass1("A1"), plaetze)


def test_zulaessige_charge_mit_vier_rass1_saetzen():
    charge = Charge("C1", "RASS1", 1, tuple(rass1(f"A{i}") for i in range(4)), 0.0)
    assert charge.positionen == 8
    assert regeln(charge) == set()


def test_ueberfuellte_box_wird_erkannt():
    charge = Charge("C1", "RASS1", 1, tuple(rass1(f"A{i}") for i in range(5)), 0.0)
    assert regeln(charge) == {"boxkapazitaet"}


def test_stationsfremder_satz_wird_erkannt():
    fremd = Materialsatz("A9", "RASS3", ((831, 1),))
    charge = Charge("C1", "RASS1", 1, (rass1("A1"), fremd), 0.0)
    assert regeln(charge) == {"stationsreinheit", "zulaessiger_inhalt"}


def test_doppelte_anforderung_wird_erkannt():
    charge = Charge("C1", "RASS1", 1, (rass1("A1"), rass1("A1")), 0.0)
    assert regeln(charge) == {"zuordnung"}


# --- 2. Protokollbasierte Regeln: Nachweis an verfälschten Protokollen ---------------------------


@cache
def echter_lauf():
    """Fehlerfreier Lauf: V2 im Szenario knappe_boxen (Bündelung, Box- und Platzwechsel)."""
    szenario = lade_alle()["knappe_boxen"]
    szenario = {**szenario, "bedarf": {**szenario["bedarf"], "produkte": 5}}
    anlage = lade_anlage()
    lauf = laufe_einmal(anlage, szenario, "V2", szenario["verfahren_parameter"]["V2"], 1)
    return lauf.ereignisse, pruef_und_kennzahlbasis(auswertungsanlage(anlage, szenario))


def nummeriere(zeilen: list[Ereignis]) -> tuple[Ereignis, ...]:
    return tuple(replace(e, lfd_nr=i) for i, e in enumerate(zeilen, 1))


def gemeldet(protokoll) -> set[str]:
    _, grundlage = echter_lauf()
    return {v.regel for v in pruefe_protokoll(protokoll, grundlage)}


def erste(protokoll, typ, **bedingung) -> int:
    return next(
        i
        for i, e in enumerate(protokoll)
        if e.ereignis == typ and all(getattr(e, k) == w for k, w in bedingung.items())
    )


def test_fehlerfreies_protokoll_hat_keinen_verstoss():
    protokoll, grundlage = echter_lauf()
    assert pruefe_protokoll(protokoll, grundlage) == []


def ohne(protokoll, *indizes):
    return nummeriere([e for i, e in enumerate(protokoll) if i not in indizes])


def mit(protokoll, index, **felder):
    zeilen = list(protokoll)
    zeilen[index] = replace(zeilen[index], **felder)
    return nummeriere(zeilen)


def fehler_doppelter_pick(p):
    i = erste(p, E.TEIL_GEPICKT)
    return nummeriere([*p[: i + 1], p[i], *p[i + 1 :]])


def fehler_falsches_teil_verbraucht(p):
    i = erste(p, E.KOMPONENTE_VERBRAUCHT, pno=814)
    return mit(p, i, pno=831)


def fehler_reservierung_ohne_bestand(p):
    i = erste(p, E.RESERVIERT, ressource="lager")
    return mit(p, i, menge=99)


def fehler_fahrzeug_nicht_freigegeben(p):
    i = erste(p, E.RESERVIERUNG_AUFGELOEST, ressource="fahrzeug_1")
    return ohne(p, i)


def fehler_box_zweimal_gebunden(p):
    erste_box = p[erste(p, E.RESERVIERT, ressource="box")].box_id
    zweite = next(
        i for i, e in enumerate(p)
        if e.ereignis == E.RESERVIERT and e.ressource == "box" and e.box_id != erste_box
    )
    return mit(p, zweite, box_id=erste_box)


def fehler_drittes_fahrzeug(p):
    i = erste(p, E.RESERVIERT, ressource="fahrzeug_2")
    zeilen = list(p)
    for j in range(i, len(zeilen)):  # die ganze Bindung auf ein Fahrzeug, das es nicht gibt
        if zeilen[j].ressource == "fahrzeug_2":
            zeilen[j] = replace(zeilen[j], ressource="fahrzeug_3")
            if zeilen[j].ereignis == E.RESERVIERUNG_AUFGELOEST:
                break
    return nummeriere(zeilen)


def fehler_ueberfuellte_box(p):
    i = erste(p, E.TRANSPORT_BEGINN)
    return mit(p, i, menge=9)


def fehler_lieferung_fehlt(p):
    return ohne(p, erste(p, E.LIEFERUNG))


def fehler_montage_aus_fremder_box(p):
    i = erste(p, E.MONTAGE_BEGINN)
    return mit(p, i, box_id="999")


def fehler_kein_laufende(p):
    return ohne(p, erste(p, E.LAUF_ENDE))


def fehler_restbedarf_verschwiegen(p):
    i = erste(p, E.MONTAGE_ENDE)
    return ohne(p, i, i + 1)


def fehler_wartezeit_ohne_ursache(p):
    i = erste(p, E.WARTEN_BEGINN, ursache="kommissionierung")
    a = p[i].anforderung_id
    j = next(
        k for k in range(i + 1, len(p))
        if p[k].ereignis == E.WARTEN_ENDE and p[k].anforderung_id == a
    )
    return ohne(p, i, j)


def fehler_falsche_warteursache(p):
    i = erste(p, E.WARTEN_ENDE, ursache="kommissionierung")
    return mit(p, i, ursache="transport")


def fehler_zeit_laeuft_rueckwaerts(p):
    i = erste(p, E.LIEFERUNG)
    return mit(p, i, zeit_s=0.0)


FEHLER = {
    fehler_doppelter_pick: "mengenbilanz",
    fehler_falsches_teil_verbraucht: "mengenbilanz",
    fehler_reservierung_ohne_bestand: "mengenbilanz",
    fehler_fahrzeug_nicht_freigegeben: "doppelbindung",
    fehler_box_zweimal_gebunden: "doppelbindung",
    fehler_drittes_fahrzeug: "kapazitaet",
    fehler_ueberfuellte_box: "kapazitaet",
    fehler_lieferung_fehlt: "vorgaenger",
    fehler_montage_aus_fremder_box: "vorgaenger",
    fehler_kein_laufende: "abschluss",
    fehler_restbedarf_verschwiegen: "abschluss",
    fehler_wartezeit_ohne_ursache: "wartezeit",
    fehler_falsche_warteursache: "wartezeit",
    fehler_zeit_laeuft_rueckwaerts: "reihenfolge",
}


@pytest.mark.parametrize("fehler,regel", FEHLER.items(), ids=[f.__name__ for f in FEHLER])
def test_eingebauter_fehler_wird_von_der_zustaendigen_regel_erkannt(fehler, regel):
    protokoll, _ = echter_lauf()
    assert regel in gemeldet(fehler(protokoll))


def test_jede_protokollregel_hat_einen_fehlernachweis():
    from matsim.kennzahlen.pruefung import REGELN

    assert set(FEHLER.values()) == set(REGELN)


def test_pruefung_kennt_weder_verfahren_noch_simulation():
    import matsim.kennzahlen.pruefung as modul

    quelle = open(modul.__file__, encoding="utf-8").read()
    for verboten in ("matsim.regeln", "matsim.modell.simulation", "matsim.kennzahlen.kennzahlen"):
        assert verboten not in quelle
