"""Alle Verfahren im realen Basislauf mit dessen effektiven Beständen und Kapazitäten."""

import pytest

from matsim.experimente.szenario import lade_alle
from matsim.kennzahlen import pruefung
from matsim.modell.anlage import lade_anlage
from matsim.modell.simulation import Simulation
from matsim.regeln.verfahren import VERFAHREN, erzeuge


@pytest.fixture(scope="module", params=sorted(VERFAHREN))
def lauf(request):
    szenario = lade_alle()["basis"]
    regel = erzeuge(request.param, **szenario["verfahren_parameter"].get(request.param, {}))
    sim = Simulation(lade_anlage(), szenario, regel, seed=1)
    return sim.laufe().ereignisse, sim.anlage


def test_mengenbilanz_bleibt_erhalten(lauf):
    log, anlage = lauf
    bestand = {p: v["wert"] for p, v in anlage["materiallager"]["anfangsbestand"].items()}
    assert pruefung.pruefe_mengenbilanz(log, bestand) == []


def test_keine_doppelbindung_von_fahrzeug_box_und_platz(lauf):
    assert pruefung.pruefe_doppelbindungen(lauf[0]) == []


def test_kapazitaeten_werden_eingehalten(lauf):
    assert pruefung.pruefe_kapazitaeten(*lauf) == []


def test_vorgaengerfolge_je_satz(lauf):
    assert pruefung.pruefe_vorgaenger(*lauf) == []


def test_jede_anforderung_geliefert_oder_als_restbedarf_ausgewiesen(lauf):
    assert lauf[0][-1].zustand_neu == "endkriterium"
    assert pruefung.pruefe_abschluss(lauf[0]) == []


def test_warten_pick_und_fahrt_zerlegen_bereitstellungszeit(lauf):
    assert pruefung.pruefe_zeitzerlegung(lauf[0]) == []
