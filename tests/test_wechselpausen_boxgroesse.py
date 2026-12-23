"""Wechselpausen der Kommissionierung passend zur Boxgröße (A-20)."""

import statistics

import pytest

from matsim.daten import zeiten
from matsim.experimente.runner import erzeuge_verlaeufe
from matsim.experimente.szenario import SzenarioFehler, lade_alle, pruefe_szenario
from matsim.kennzahlen.ereignisprotokoll import Ereignistyp as E
from matsim.modell.anlage import lade_anlage, wert
from matsim.modell.simulation import Simulation
from matsim.regeln.verfahren import erzeuge

PAUSEN = "kommissionierplatz.wechselpausen_je_auftrag"


@pytest.fixture(scope="module")
def anlage():
    return lade_anlage()


@pytest.fixture
def szenario():
    return lade_alle()["zeiten_boxgroesse"]


def kommissionierungen(sim):
    """Je Charge: Teilezahl und Zeit am Platz ohne Picks (Vorlauf und Pausen)."""
    beginn, ende, picks = {}, {}, {}
    for e in sim.laufe().ereignisse:
        if e.ereignis == E.KOMMISSIONIERUNG_BEGINN:
            beginn[e.charge_id] = e.zeit_s
        elif e.ereignis == E.KOMMISSIONIERUNG_ENDE:
            ende[e.charge_id] = e.zeit_s
        elif e.ereignis == E.TEIL_GEPICKT:
            picks.setdefault(e.charge_id, []).append(e.dauer_s)
    return [(len(picks[c]), ende[c] - beginn[c] - sum(picks[c])) for c in beginn]


@pytest.mark.parametrize(
    ("teile", "klasse"),
    [(2, "teile_2_s"), (3, "teile_3_bis_5_s"), (5, "teile_3_bis_5_s"), (6, "teile_ab_6_s")]
    + [(8, "teile_ab_6_s")],
)
def test_boxgroesse_waehlt_den_passenden_parameter(anlage, teile, klasse):
    assert zeiten.wechselpausen_pfad(teile) == f"{PAUSEN}.{klasse}"
    assert wert(anlage, zeiten.wechselpausen_pfad(teile)) >= 0


def test_ein_teil_hat_keinen_wechsel(anlage, szenario):
    with pytest.raises(ValueError, match="keinen Quellboxwechsel"):
        zeiten.wechselpausen_pfad(1)
    assert Simulation(anlage, szenario, erzeuge("V1"), 11).wechselpausen(1) == []


def test_ohne_schalter_gilt_die_bisherige_formel(anlage):
    sim = Simulation(anlage, lade_alle()["basis"], erzeuge("V1"), 1)
    assert sim.wechselpausen(1) == []
    assert sim.wechselpausen(2) == ["kommissionierplatz.quellboxwechsel_s"]
    assert sim.wechselpausen(8) == ["kommissionierplatz.quellboxwechsel_s"]


@pytest.mark.parametrize("verfahren", ["V0", "V1", "V3"])
def test_lauf_verwendet_je_charge_vorlauf_und_pause_ihrer_boxgroesse(anlage, szenario, verfahren):
    """Die n-te Charge einer Boxgröße bekommt bei jedem Verfahren dieselbe gezogene Pause."""
    v = erzeuge_verlaeufe(szenario, 11, anlage)
    parameter = szenario["verfahren_parameter"].get(verfahren, {})
    sim = Simulation(
        anlage, szenario, erzeuge(verfahren, **parameter), 11, v["bedarf"], dauern=v["dauern"]
    )
    vorlaeufe = iter(v["dauern"]["kommissionierplatz.vorlauf_s"])
    pausen = {p: iter(folge) for p, folge in v["dauern"].items() if p.startswith(PAUSEN)}
    ergebnis = kommissionierungen(sim)
    assert ergebnis
    for teile, ohne_picks in ergebnis:
        pause = next(pausen[zeiten.wechselpausen_pfad(teile)]) if teile > 1 else 0
        assert ohne_picks == pytest.approx(next(vorlaeufe) + pause)


def test_feste_zeiten_nach_boxgroesse(anlage):
    szenario = lade_alle()["basis"]
    szenario["zeiten"]["quellboxwechsel"] = "nach_boxgroesse"
    pruefe_szenario(szenario)
    sim = Simulation(anlage, szenario, erzeuge("V1"), 1)
    assert set(kommissionierungen(sim)) == {(1, 264), (2, 264 + 53.5)}


@pytest.mark.parametrize(
    ("wechsel", "verteilt", "meldung"),
    [
        ("nach_teilen", ["kommissionierplatz.vorlauf_s"], "quellboxwechsel unbekannt"),
        ("nach_boxgroesse", ["kommissionierplatz.quellboxwechsel_s"], "ohne Wirkung"),
        ("je_wechsel", [f"{PAUSEN}.teile_2_s"], "ohne Wirkung"),
    ],
)
def test_szenario_mit_wirkungsloser_angabe_wird_abgelehnt(szenario, wechsel, verteilt, meldung):
    szenario["zeiten"].update(quellboxwechsel=wechsel, verteilt=verteilt)
    with pytest.raises(SzenarioFehler, match=meldung):
        pruefe_szenario(szenario)


@pytest.mark.dumps
def test_festwerte_und_auftragszahlen_passen_zu_den_daten(snapshots, anlage):
    auftraege = zeiten.wechselpausen_je_auftrag(snapshots["1557"])
    assert [len(a) for a in auftraege.values()] == [90, 31, 58]
    for pfad, luecken in auftraege.items():
        assert wert(anlage, pfad) == statistics.median(map(sum, luecken))


def test_pausen_wachsen_mit_der_boxgroesse():
    verteilungen = zeiten.lade_verteilungen()
    klein, mittel, gross = (
        statistics.fmean(verteilungen[zeiten.wechselpausen_pfad(teile)].werte)
        for teile in (2, 4, 8)
    )
    assert klein < mittel < gross
