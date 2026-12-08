"""Runner, vorab erzeugte Verläufe, Parameterwahl und Validierung (AP5)."""

from __future__ import annotations

import json

import pytest

from matsim.experimente.kalibrierung import waehle
from matsim.experimente.runner import (
    ergebnisordner,
    erzeuge_verlaeufe,
    laufe_einmal,
    laufe_szenario,
    uebersichtszeile,
)
from matsim.experimente.szenario import SzenarioFehler, lade_alle, pruefe_szenario
from matsim.experimente.validierung import validiere
from matsim.kennzahlen.ereignisprotokoll import lade_csv
from matsim.modell.anlage import lade_anlage
from matsim.modell.simulation import Simulation
from matsim.regeln.verfahren import erzeuge


@pytest.fixture(scope="module")
def szenarien():
    return lade_alle()


def test_gleichmaessiger_verlauf(szenarien):
    auftraege = erzeuge_verlaeufe(szenarien["basis"], 1)["auftraege"]
    assert [a.nr for a in auftraege] == list(range(1, 13))
    assert [a.eingang_s for a in auftraege] == [k * 720 for k in range(12)]
    assert all(a.freigabe_s == a.eingang_s for a in auftraege)


def test_spitze_kommt_zur_grundlast_hinzu(szenarien):
    auftraege = erzeuge_verlaeufe(szenarien["bedarfsspitze"], 1)["auftraege"]
    zeiten = [a.eingang_s for a in auftraege]
    assert len(auftraege) == 18
    assert zeiten == sorted(zeiten)
    assert [t for t in zeiten if 2880 <= t <= 3030] == [2880, 2880, 2910, 2940, 2970, 3000, 3030]


def test_verlauf_haengt_nicht_vom_verfahren_ab_und_ist_reproduzierbar(szenarien):
    s = szenarien["unsicherheit"]
    assert erzeuge_verlaeufe(s, 11) == erzeuge_verlaeufe(s, 11)
    assert erzeuge_verlaeufe(s, 11)["dauern"] != erzeuge_verlaeufe(s, 12)["dauern"]
    assert erzeuge_verlaeufe(szenarien["basis"], 1)["dauern"] == {}


def test_simulation_zieht_genau_die_vorab_erzeugte_dauerfolge(szenarien):
    s = szenarien["unsicherheit"]
    verlauf = erzeuge_verlaeufe(s, 13)
    for pfad, folge in verlauf["dauern"].items():
        sim = Simulation(lade_anlage(), s, erzeuge("V1"), 13, verlauf["auftraege"])
        assert tuple(sim.dauer(pfad) for _ in range(50)) == folge[:50]


def test_alle_verfahren_sehen_dieselben_bedarfseingaenge(szenarien):
    s = {**szenarien["basis"], "bedarf": {**szenarien["basis"]["bedarf"], "produkte": 3}}
    eingaenge = {
        e.verfahren: [(z.anforderung_id, z.zeit_s) for z in e.ereignisse if z.ereignis == "bedarf_eingang"]
        for e in laufe_szenario(s, wurzel=None)
    }
    assert len({tuple(v) for v in eingaenge.values()}) == 1


def test_ein_befehl_legt_protokoll_kennzahlen_und_pruefbericht_ab(szenarien, tmp_path):
    s = {**szenarien["basis"], "bedarf": {**szenarien["basis"]["bedarf"], "produkte": 2}}
    ergebnisse = laufe_szenario(s, wurzel=tmp_path)
    assert len(ergebnisse) == 5
    for e in ergebnisse:
        ordner = ergebnisordner("basis", e.verfahren, 1, tmp_path)
        assert lade_csv(ordner / "ereignisse.csv") == list(e.ereignisse)
        assert json.loads((ordner / "pruefbericht.json").read_text())["bestanden"] is True
        assert json.loads((ordner / "kennzahlen.json").read_text())["lauf"]["endgrund"] == "endkriterium"
    assert (tmp_path / "basis" / "uebersicht.csv").exists()
    assert (tmp_path / "basis" / "verlauf_seed_1.json").exists()


def test_gleiche_seeds_liefern_identische_protokolle_auch_ueber_die_csv(szenarien, tmp_path):
    s = {**szenarien["unsicherheit"], "replikationen": {"anzahl": 2, "seeds": [11, 12]},
         "bedarf": {**szenarien["unsicherheit"]["bedarf"], "produkte": 3}}
    laufe_szenario(s, wurzel=tmp_path / "a")
    laufe_szenario(s, wurzel=tmp_path / "b")
    for datei in (tmp_path / "a").rglob("ereignisse.csv"):
        assert datei.read_bytes() == (tmp_path / "b" / datei.relative_to(tmp_path / "a")).read_bytes()


def test_szenario_schema_prueft_spitze_und_validierung(szenarien):
    kaputt = dict(szenarien["bedarfsspitze"], bedarf={"muster": "spitze", "produkte": 3,
                                                        "zwischenankunft_s": 10})
    with pytest.raises(SzenarioFehler, match="spitze"):
        pruefe_szenario(kaputt)
    assert szenarien["validierung_0911"]["zweck"] == "validierung"


def test_eingefrorene_parameter_entsprechen_der_kalibrierung(szenarien):
    from matsim.experimente.kalibrierung import kalibrierungslaeufe

    laeufe = kalibrierungslaeufe(szenarien["kalibrierung"])
    assert all(lauf.pruefbericht["bestanden"] for lauf in laeufe)
    for name in ("basis", "bedarfsspitze", "knappe_boxen", "knappe_uebergabeplaetze", "unsicherheit"):
        parameter = szenarien[name]["verfahren_parameter"]
        for verfahren in ("V2", "V3", "V4"):
            assert json.loads(waehle(laeufe, verfahren)["zeile"]["parameter"]) == parameter[verfahren]


def test_auswahlkriterium_bevorzugt_weniger_transporte_bei_gleichwertigem_k5(szenarien):
    s = {**szenarien["kalibrierung"], "bedarf": {**szenarien["basis"]["bedarf"], "produkte": 4}}
    laeufe = [laufe_einmal(lade_anlage(), s, "V4", {"hoechstwartezeit_s": h}, 101) for h in (900, 1200)]
    gewaehlt = waehle(laeufe, "V4")["zeile"]
    zeilen = [uebersichtszeile(lauf) for lauf in laeufe]
    bester = min(z["K5_mittel_s"] for z in zeilen)
    assert gewaehlt["K5_mittel_s"] <= bester + max(10, 0.05 * bester)


def test_validierung_v0_reihenfolge_wie_am_0911():
    ergebnis = validiere()
    assert ergebnis["pruefung_bestanden"]
    assert ergebnis["reihenfolge_gleich"]
    assert ergebnis["eine_box_je_station"]
    assert ergebnis["transporte"] == 3
