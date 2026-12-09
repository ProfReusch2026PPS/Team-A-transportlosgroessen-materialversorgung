"""Manipulationen eines echten Simulationsprotokolls – ohne Abhängigkeit von internen Konten."""

from dataclasses import replace

import pytest

from matsim.experimente.szenario import lade_alle
from matsim.kennzahlen.ereignisprotokoll import Ereignistyp as T
from matsim.kennzahlen.pruefung import pruefe_protokoll
from matsim.modell.anlage import lade_anlage
from matsim.modell.simulation import Simulation
from matsim.regeln.verfahren import erzeuge


@pytest.fixture(scope="module")
def lauf():
    szenario = lade_alle()["basis"]
    szenario["bedarf"]["produkte"] = 2
    sim = Simulation(lade_anlage(), szenario, erzeuge("V1"), seed=1)
    log = sim.laufe().ereignisse
    assert not pruefe_protokoll(log, sim.anlage)
    return log, sim.anlage


@pytest.mark.parametrize(
    ("typ", "felder", "regel"),
    [
        (T.TEIL_GEPICKT, {"menge": 2}, "mengenbilanz"),
        (T.TEIL_GEPICKT, {"dauer_s": 0.125}, "zeitzerlegung"),
        (T.WARTEN_ENDE, {"ursache": "unbekannt"}, "zeitzerlegung"),
        (T.TRANSPORT_BEGINN, {"menge": 1}, "vorgaenger"),
        (T.TRANSPORT_BEGINN, {"menge": 9}, "boxkapazitaet"),
        (T.KOMPONENTE_VERBRAUCHT, {"anforderung_id": "fremd"}, "mengenbilanz"),
        (T.LIEFERUNG, {"ressource": "RASS3.platz_2"}, "vorgaenger"),
        (T.MONTAGE_BEGINN, {"lfd_nr": 1}, "zeitfolge"),
        (T.LEERBOX_RUECK_ENDE, {"box_id": "999"}, "kapazitaet"),
        (T.LAUF_ENDE, {"ereignis": T.PLANUNG_AUFRUF}, "abschluss"),
    ],
)
def test_faelschungen_sind_lokalisiert(lauf, typ, felder, regel):
    log, anlage = lauf
    index = next(i for i, e in enumerate(log) if e.ereignis == typ)
    kaputt = [*log[:index], replace(log[index], **felder), *log[index + 1 :]]
    assert regel in {v.regel for v in pruefe_protokoll(kaputt, anlage)}


def test_doppelte_fahrzeugbindung_nicht_allein_durch_flottenanzahl_geprueft(lauf):
    log, anlage = lauf
    i = next(
        i
        for i, e in enumerate(log)
        if e.ereignis == T.RESERVIERT and e.ressource.startswith("fahrzeug_")
    )
    doppelt = [replace(e, lfd_nr=j) for j, e in enumerate([*log[:i], log[i], *log[i:]], 1)]
    assert "doppelbindung" in {v.regel for v in pruefe_protokoll(doppelt, anlage)}


def test_ursache_trotz_richtiger_dauer_und_passender_zeitbilanz_falsch(lauf):
    log, anlage = lauf
    falsch = [
        replace(e, ursache="bestand")
        if e.ereignis in {T.WARTEN_BEGINN, T.WARTEN_ENDE} and e.ursache == "kommissionierung"
        else e
        for e in log
    ]
    assert {v.regel for v in pruefe_protokoll(falsch, anlage)} == {"warteursache"}


def test_fehlende_komponente_trotz_konsistenter_aber_falscher_mengenbuchungen(lauf):
    log, anlage = lauf
    a = next(e.anforderung_id for e in log if e.ereignis == T.TEIL_GEPICKT and e.pno == 814)
    # Alle Bewegungen derselben Komponente konform entfernen; Mengenbilanz allein merkt das nicht.
    c = next(e.charge_id for e in log if e.ereignis == T.CHARGE_GEBUNDEN and e.anforderung_id == a)
    log = [e for e in log if not (e.pno == 814 and e.anforderung_id == a)]
    log = [
        replace(
            e,
            lfd_nr=i,
            menge=1 if e.ereignis == T.TRANSPORT_BEGINN and e.charge_id == c else e.menge,
        )
        for i, e in enumerate(log, 1)
    ]
    fehler = pruefe_protokoll(log, anlage)
    assert any(v.regel == "vorgaenger" and "unvollständig" in v.beschreibung for v in fehler)


def test_offener_restbedarf_wird_unabhaengig_ueberprueft():
    sz = lade_alle()["basis"]
    sz["laufzeit"]["max_laufzeit_s"] = 400
    sim = Simulation(lade_anlage(), sz, erzeuge("V1"), seed=1)
    log = sim.laufe().ereignisse
    assert not pruefe_protokoll(log, sim.anlage)
    i = next(i for i, e in enumerate(log) if e.ereignis == T.RESTBEDARF)
    falsch = [*log[:i], replace(log[i], zustand_neu="geliefert"), *log[i + 1 :]]
    for daten in [falsch, [*log[:-1], replace(log[-1], zustand_neu="endkriterium")]]:
        assert "abschluss" in {v.regel for v in pruefe_protokoll(daten, sim.anlage)}
