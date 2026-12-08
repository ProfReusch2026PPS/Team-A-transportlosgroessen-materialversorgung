"""Durchstich (AP3 Schritt 8): Bedarfseingang, Laufsteuerung, Laufende und Restbedarf.

Abnahme von AP3 laut projekt/arbeitspakete.md: Lauf mit V1 im Basisfall endet regulär;
eine verspätete Lieferung verschiebt nachweislich eine Montage; Werkstück ohne Material fährt
weiter und erzeugt kein wartendes Werkstück; gebundene Chargen werden nie geändert.
"""

from __future__ import annotations

import pytest

from matsim.experimente.runner import erzeuge_verlaeufe
from matsim.experimente.szenario import lade_alle
from matsim.kennzahlen.ereignisprotokoll import Ereignistyp as E
from matsim.modell.anlage import lade_anlage
from matsim.modell.simulation import Simulation, SimulationsFehler
from matsim.modell.typen import Produktauftrag
from matsim.regeln.verfahren import erzeuge


@pytest.fixture(scope="module")
def anlage():
    return lade_anlage()


@pytest.fixture(scope="module")
def basis():
    return lade_alle()["basis"]


def lauf(anlage, szenario, verfahren="V1", verlauf=None, **parameter):
    sim = Simulation(anlage, szenario, erzeuge(verfahren, **parameter), 1, verlauf)
    return sim, sim.laufe().ereignisse


def zeilen(protokoll, typ, **bedingung):
    return [
        e for e in protokoll
        if e.ereignis == typ and all(getattr(e, k) == w for k, w in bedingung.items())
    ]


def test_v1_im_basisfall_endet_regulaer(anlage, basis):
    sim, protokoll = lauf(anlage, basis)
    kopf = zeilen(protokoll, E.LAUF_ENDE)
    assert len(kopf) == 1 and kopf[0].zustand_neu == "endkriterium"
    assert len(zeilen(protokoll, E.MONTAGE_ENDE)) == 3 * basis["bedarf"]["produkte"]
    assert len(sim.boxen.items) == 7
    assert protokoll[-1].ereignis == E.LAUF_ENDE


def test_ohne_verlauf_erzeugt_der_runner_ihn(anlage, basis):
    sim, _ = lauf(anlage, basis)
    assert tuple(sim.verlauf) == erzeuge_verlaeufe(basis, 1)["auftraege"]


def test_anforderungen_tragen_den_plantermin(anlage, basis):
    _, protokoll = lauf(anlage, basis)
    eingang = zeilen(protokoll, E.BEDARF_EINGANG, anforderung_id="A001-RASS2")[0]
    # Freigabe 0 + Auslagern 16 + Belegung RASS1 136 + 2 Bandsegmente zu 14 s
    assert eingang.bemerkung == "bedarfszeitpunkt_s=180"


def test_gleicher_seed_gibt_identisches_protokoll(anlage):
    szenario = lade_alle()["unsicherheit"]
    erstes = lauf(anlage, szenario, "V4", hoechstwartezeit_s=900)[1]
    zweites = lauf(anlage, szenario, "V4", hoechstwartezeit_s=900)[1]
    assert erstes == zweites


def test_verspaetete_lieferung_verschiebt_die_montage(anlage, basis):
    eins = [Produktauftrag(1, 0, 0)]
    szenario = {**basis, "anlage_abweichungen": {}}
    langsam = {**szenario, "anlage_abweichungen": {"fahrzeuge.fahrauftrag_s": 500}}
    _, schnell_p = lauf(anlage, szenario, verlauf=eins)
    _, langsam_p = lauf(anlage, langsam, verlauf=eins)
    beginn = zeilen(schnell_p, E.MONTAGE_BEGINN, anforderung_id="A001-RASS1")[0].zeit_s
    spaeter = zeilen(langsam_p, E.MONTAGE_BEGINN, anforderung_id="A001-RASS1")[0].zeit_s
    assert spaeter > beginn


def test_werkstueck_ohne_satz_faehrt_weiter_und_wartet_nicht(anlage, basis):
    _, protokoll = lauf(anlage, basis, verlauf=[Produktauftrag(1, 0, 0)])
    ankuenfte = zeilen(protokoll, E.WERKSTUECK_ANKUNFT, anforderung_id="A001-RASS1")
    weiter = zeilen(protokoll, E.WEITERFAHRT_MATERIALMANGEL, anforderung_id="A001-RASS1")
    assert len(weiter) == len(ankuenfte) - 1 >= 1
    # zwischen zwei Ankünften liegt genau ein Umlauf (A-10), kein Warten an der Station
    assert {b.zeit_s - a.zeit_s for a, b in zip(ankuenfte, ankuenfte[1:], strict=False)} == {140}


def test_gebundene_chargen_bleiben_unveraendert(anlage, basis):
    sim, protokoll = lauf(anlage, basis, "V2", fuellschwelle_positionen=8, hoechstwartezeit_s=1200)
    for charge_id, charge in sim.chargen.items():
        gebunden = {e.anforderung_id for e in zeilen(protokoll, E.CHARGE_GEBUNDEN, charge_id=charge_id)}
        assert gebunden == {s.anforderung_id for s in charge.saetze}


def test_maximale_laufzeit_weist_restbedarf_mit_zustand_aus(anlage, basis):
    kurz = {**basis, "laufzeit": {**basis["laufzeit"], "max_laufzeit_s": 1000}}
    _, protokoll = lauf(anlage, kurz)
    kopf = zeilen(protokoll, E.LAUF_ENDE)[0]
    assert kopf.zustand_neu == "max_laufzeit" and kopf.zeit_s == 1000
    rest = {e.anforderung_id: e.zustand_neu for e in zeilen(protokoll, E.LAUF_ENDE) if e.anforderung_id}
    assert rest
    assert set(rest.values()) <= {"nicht_gebunden", "in_kommissionierung", "unterwegs", "an_station", "in_montage"}
    montiert = {e.anforderung_id for e in zeilen(protokoll, E.MONTAGE_ENDE)}
    eingegangen = {e.anforderung_id for e in zeilen(protokoll, E.BEDARF_EINGANG)}
    assert set(rest) == eingegangen - montiert


def test_lauf_nur_einmal(anlage, basis):
    sim, _ = lauf(anlage, basis, verlauf=[Produktauftrag(1, 0, 0)])
    with pytest.raises(SimulationsFehler):
        sim.laufe()


def test_doppelte_auftragsnummer_wird_gemeldet(anlage, basis):
    sim = Simulation(anlage, basis, erzeuge("V1"), 1, [Produktauftrag(1, 0, 0)] * 2)
    with pytest.raises(SimulationsFehler):
        sim.laufe()
