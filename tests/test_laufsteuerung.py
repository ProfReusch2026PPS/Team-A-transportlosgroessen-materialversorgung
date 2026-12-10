"""Durchstich der Laufsteuerung: Paarung, getrennte Freigabe und harte Zeitgrenze."""

import json

import pytest

from matsim.daten.zeiten import lade_verteilungen
from matsim.experimente.runner import erzeuge_verlaeufe, laufe_szenario
from matsim.experimente.szenario import lade_alle
from matsim.kennzahlen.ereignisprotokoll import Ereignistyp as E
from matsim.kennzahlen.ereignisprotokoll import lade_csv
from matsim.modell.anlage import lade_anlage
from matsim.modell.simulation import Simulation
from matsim.modell.typen import Produktauftrag
from matsim.regeln.verfahren import erzeuge


@pytest.fixture(scope="module")
def anlage():
    return lade_anlage()


@pytest.fixture
def szenario():
    s = lade_alle()["basis"]
    s["bedarf"].update(produkte=3, zwischenankunft_s=0, zufahrt_s=35)
    return s


def test_spitze_enthaelt_nicht_mehr_produkte_als_basis(anlage, szenario):
    szenario["bedarf"].update(
        muster="spitze",
        produkte=12,
        zwischenankunft_s=240,
        spitze={"beginn_s": 1200, "produkte": 6, "zwischenankunft_s": 20},
    )
    plan = erzeuge_verlaeufe(szenario, 1, anlage)["bedarf"]
    assert [a.eingang_s for a in plan] == [
        0,
        240,
        480,
        720,
        960,
        1200,
        1220,
        1240,
        1260,
        1280,
        1300,
        1540,
    ]
    assert all(a.eingang_s == a.freigabe_s for a in plan)


def test_gleiche_empirische_fahrzeiten_trotz_verschiedener_chargen(anlage, szenario):
    pfad = "fahrzeuge.fahrauftrag_s"
    szenario["zeiten"] = {"modus": "verteilung", "verteilt": [pfad]}
    v = erzeuge_verlaeufe(szenario, 11, anlage)
    folge = v["dauern"][pfad]
    assert set(folge) <= set(lade_verteilungen()[pfad].werte)
    assert folge == erzeuge_verlaeufe(szenario, 11, anlage)["dauern"][pfad]
    assert folge != erzeuge_verlaeufe(szenario, 12, anlage)["dauern"][pfad]
    for verfahren, anzahl in [("V0", 3), ("V1", 9)]:
        sim = Simulation(anlage, szenario, erzeuge(verfahren), 11, v["bedarf"], dauern=v["dauern"])
        p = sim.laufe().ereignisse
        start = {e.charge_id: e.zeit_s for e in p if e.ereignis == E.TRANSPORT_BEGINN}
        ende = {e.charge_id: e.zeit_s for e in p if e.ereignis == E.TRANSPORT_ENDE}
        assert len(start) == anzahl
        assert tuple(ende[c] - t for c, t in start.items()) == folge[:anzahl]


def test_bedarf_und_werkstueckfreigabe_sind_getrennt(anlage, szenario):
    plan = tuple(Produktauftrag(i, 0, t) for i, t in enumerate([153, 194, 243], 1))
    sim = Simulation(anlage, szenario, erzeuge("V0"), 1, plan)
    p = sim.laufe().ereignisse
    assert [e.zeit_s for e in p if e.ereignis == E.BEDARF_EINGANG] == [0] * 9
    erste = {}
    for e in p:
        if e.ereignis == E.WERKSTUECK_ANKUNFT:
            erste.setdefault(e.werkstueck_id, e.zeit_s)
    assert erste == {"W001": 204, "W002": 245, "W003": 294}
    assert [sim.anforderungen[f"A001-RASS{i}"].bedarfszeitpunkt_s for i in (1, 2, 3)] == [
        204,
        368,
        517,
    ]


def test_letzte_rueckfahrt_am_horizont_zaehlt(anlage, szenario):
    def lauf(horizont):
        szenario["laufzeit"]["max_laufzeit_s"] = horizont
        return Simulation(anlage, szenario, erzeuge("V0"), 1).laufe().ereignisse

    p = lauf(43200)
    ende = p[-1].zeit_s
    assert ende > max(e.zeit_s for e in p if e.ereignis == E.MONTAGE_ENDE)
    assert ende == max(e.zeit_s for e in p if e.ereignis == E.LEERBOX_RUECK_ENDE)
    assert lauf(ende)[-1].zustand_neu == "endkriterium"
    knapp = lauf(ende - 1)
    assert knapp[-1].zustand_neu == "max_laufzeit"
    assert not any(e.ereignis == E.RESTBEDARF for e in knapp)  # alles bereits geliefert


def test_zeitgrenze_weist_echten_rest_aus_und_erfindet_keinen_bestand(anlage, szenario):
    szenario["bedarf"]["produkte"] = 1
    szenario["anlage_abweichungen"]["materiallager.anfangsbestand.831"] = 0
    szenario["laufzeit"]["max_laufzeit_s"] = 372  # genau bei Beginn des ersten Transports
    sim = Simulation(anlage, szenario, erzeuge("V1"), 1)
    p = sim.laufe().ereignisse
    rest = {e.anforderung_id: e.zustand_neu for e in p if e.ereignis == E.RESTBEDARF}
    assert rest == {
        "A001-RASS1": "unterwegs",
        "A001-RASS2": "in_kommissionierung",
        "A001-RASS3": "nicht_gebunden",
    }
    assert (p[-1].ereignis, p[-1].zeit_s, p[-1].zustand_neu) == (E.LAUF_ENDE, 372, "max_laufzeit")


def test_zufahrt_muss_ausgewiesen_sein(anlage, szenario):
    del szenario["bedarf"]["zufahrt_s"]
    with pytest.raises(ValueError, match="bedarf.zufahrt_s"):
        Simulation(anlage, szenario, erzeuge("V1"), 1).laufe()


def test_runner_speichert_verlauf_pro_seed_und_gepruefte_ergebnisse(anlage, szenario, tmp_path):
    szenario["verfahren"] = ["V0", "V1"]
    pfade = laufe_szenario(szenario, anlage, wurzel=tmp_path)
    eingabe = json.loads((tmp_path / "basis" / "verlaeufe" / "seed_1.json").read_text("utf-8"))
    assert [a["nr"] for a in eingabe["bedarf"]] == [1, 2, 3]
    for ordner, hinfahrten in zip(pfade, (3, 9), strict=True):
        p = lade_csv(ordner / "ereignisse.csv")
        kennzahlen = json.loads((ordner / "kennzahlen.json").read_text("utf-8"))
        pruefung = json.loads((ordner / "pruefbericht.json").read_text("utf-8"))
        assert pruefung["gueltig"] and pruefung["verstoesse"] == []
        assert pruefung["laufzeit_s"] == p[-1].zeit_s
        assert kennzahlen["gesamt"]["hintransporte"] == hinfahrten
