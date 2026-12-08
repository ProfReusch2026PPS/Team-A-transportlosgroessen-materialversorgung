"""Invarianten der Simulation (docs/projekt/logikstruktur.md, Abschnitt 2).

Seit dem Durchstich (AP3 Schritt 8) und den protokollbasierten Prüfregeln (AP5) sind die Tests
scharf: Jedes Verfahren läuft in jedem Abschluss-Szenario mit festen Dauern, und die
unabhängige Prüfung meldet keinen Verstoß. Die Prüfgrundlage (Anfangsbestand, Kapazitäten)
kommt aus der Anlage mit den Abweichungen des jeweiligen Szenarios.
"""

from __future__ import annotations

from functools import cache

import pytest

from matsim.experimente.runner import auswertungsanlage, erzeuge_verlaeufe
from matsim.experimente.szenario import lade_alle
from matsim.kennzahlen import pruefung
from matsim.modell.anlage import lade_anlage, wert
from matsim.modell.simulation import Simulation
from matsim.regeln.verfahren import VERFAHREN, erzeuge

SZENARIEN = ("basis", "bedarfsspitze", "knappe_boxen", "knappe_uebergabeplaetze")


@cache
def lauf(szenario_name: str, verfahren: str):
    szenario = lade_alle()[szenario_name]
    parameter = (szenario.get("verfahren_parameter") or {}).get(verfahren) or {}
    seed = szenario["replikationen"]["seeds"][0]
    simulation = Simulation(
        lade_anlage(),
        szenario,
        erzeuge(verfahren, **parameter),
        seed,
        erzeuge_verlaeufe(szenario, seed)["auftraege"],
    )
    return tuple(simulation.laufe().ereignisse), auswertungsanlage(lade_anlage(), szenario)


ALLE = pytest.mark.parametrize(
    "szenario,verfahren", [(s, v) for s in SZENARIEN for v in sorted(VERFAHREN)]
)


@ALLE
def test_mengenbilanz_bleibt_erhalten(szenario, verfahren):
    protokoll, anlage = lauf(szenario, verfahren)
    anfangsbestand = {
        pno: wert(anlage, f"materiallager.anfangsbestand.{pno}")
        for pno in anlage["materiallager"]["anfangsbestand"]
    }
    assert pruefung.pruefe_mengenbilanz(protokoll, anfangsbestand) == []


@ALLE
def test_keine_doppelbindung_von_fahrzeug_box_und_platz(szenario, verfahren):
    protokoll, _ = lauf(szenario, verfahren)
    assert pruefung.pruefe_doppelbindungen(protokoll) == []


@ALLE
def test_kapazitaeten_werden_eingehalten(szenario, verfahren):
    protokoll, anlage = lauf(szenario, verfahren)
    assert pruefung.pruefe_kapazitaeten(protokoll, anlage) == []


@ALLE
def test_vorgaengerfolge_je_satz(szenario, verfahren):
    protokoll, _ = lauf(szenario, verfahren)
    assert pruefung.pruefe_vorgaenger(protokoll) == []


@ALLE
def test_jede_anforderung_geliefert_oder_als_restbedarf_ausgewiesen(szenario, verfahren):
    protokoll, _ = lauf(szenario, verfahren)
    assert pruefung.pruefe_abschluss(protokoll) == []


@ALLE
def test_wartezeit_zerlegung_geht_auf(szenario, verfahren):
    protokoll, _ = lauf(szenario, verfahren)
    assert pruefung.pruefe_wartezeiten(protokoll) == []


@ALLE
def test_abschluss_szenarien_enden_regulaer_ohne_restbedarf(szenario, verfahren):
    protokoll, _ = lauf(szenario, verfahren)
    kopf = [e for e in protokoll if e.ereignis == "lauf_ende" and not e.anforderung_id]
    assert kopf[0].zustand_neu == "endkriterium"
    assert not [e for e in protokoll if e.ereignis == "lauf_ende" and e.anforderung_id]
