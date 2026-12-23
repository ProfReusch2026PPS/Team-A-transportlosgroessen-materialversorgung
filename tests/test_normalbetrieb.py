"""MES-Filter, reproduzierbare Laufzeitziehungen und Auftragsabschluss."""

import json
from statistics import NormalDist, mean, stdev

import pytest

from matsim.daten.materialpfad import umsetzungen
from matsim.daten.normalmodell import PROFIL, normalprofil, trainingsauftraege
from matsim.daten.zeiten import wechselpausen_pfad
from matsim.experimente.normalbetrieb import REFERENZ, studie
from matsim.experimente.szenario import lade_alle
from matsim.kennzahlen.ereignisprotokoll import Ereignistyp as T
from matsim.kennzahlen.kennzahlen import auftragsbilanz
from matsim.kennzahlen.pruefung import pruefe_protokoll
from matsim.modell.anlage import lade_anlage
from matsim.modell.simulation import Simulation
from matsim.modell.verlauf import Normalzeiten, bedarfsverlauf
from matsim.regeln.verfahren import erzeuge


@pytest.mark.dumps
def test_profil_nur_aus_gueltigen_auftraegen_vor_referenztag(snapshots):
    db = snapshots["1557"]
    produkte, chargen = trainingsauftraege(db)
    assert not {8554, 9002, 9176, 9178}.intersection(produkte)
    assert not {9177, 9179, 9180}.intersection(chargen)
    fehler = {nr for (nr,) in db.execute("SELECT ONo FROM tblfinorderpos WHERE State <> 100")}
    assert not fehler.intersection(produkte.keys() | chargen)
    picks = [u for u in umsetzungen(db) if u.ono in chargen]
    assert all(u.prod_ono in produkte for u in picks)
    profil = normalprofil(db)
    assert profil == json.loads(PROFIL.read_bytes())
    assert profil["zeiten"]["kommissionierplatz.pickzeit_je_teil_s"]["n_roh"] == len(picks)
    assert db.execute("SELECT COUNT(*) FROM tblfinstep WHERE ONo=9002").fetchone()[0] > 0


def test_positive_normalziehung_und_echte_nullpausen():
    zeiten = Normalzeiten(101, lade_anlage(), 35)
    name = wechselpausen_pfad(2)
    p = zeiten.parameter[name]
    werte = [zeiten.ziehe(name) for _ in range(20000)]
    assert werte.count(0) / len(werte) == pytest.approx(p["nullen"] / p["n"], abs=0.015)
    positiv = [x for x in werte if x != 0]
    assert min(positiv) > 0
    normal = NormalDist(p["mittel_s"], p["sigma_s"])
    for grenze in (25, 75, 150):
        anteil = mean(x <= grenze for x in positiv)
        erwartet = (normal.cdf(grenze) - normal.cdf(0)) / (1 - normal.cdf(0))
        assert anteil == pytest.approx(erwartet, abs=0.015)
    picks = [zeiten.ziehe("kommissionierplatz.pickzeit_je_teil_s") for _ in range(10000)]
    pick = zeiten.parameter["kommissionierplatz.pickzeit_je_teil_s"]
    assert mean(picks) == pytest.approx(pick["mittel_s"], abs=0.1)
    assert stdev(picks) == pytest.approx(pick["sigma_s"], abs=0.1)


def test_auftrag_erst_nach_letzter_position_fertig():
    basis = lade_alle()["normalbetrieb"]
    basis["bedarf"].update(auftragsgroessen=[8], produkte=8)
    anlage = lade_anlage()

    def lauf(seed, horizont=43200.0):
        basis["laufzeit"]["max_laufzeit_s"] = horizont
        sim = Simulation(anlage, basis, erzeuge("V0"), seed)
        p = sim.laufe().ereignisse
        assert not pruefe_protokoll(p, sim.anlage)
        return p

    p = lauf(101)
    assert p == lauf(101) and p != lauf(102)
    assert [e.menge for e in p if e.ereignis == T.TRANSPORT_BEGINN] == [8] * 5
    starts = [e.zeit_s for e in p if e.ereignis == T.PRODUKT_START]
    assert len(set(starts)) == 8 and starts[0] == 0
    enden = [e.zeit_s for e in p if e.ereignis == T.PRODUKT_ENDE]
    assert len(enden) == 8
    assert auftragsbilanz(p)[0]["durchlauf_s"] == enden[-1]
    (offen,) = auftragsbilanz(lauf(101, enden[-2]))
    assert offen["fertig"] == 7 and offen["durchlauf_s"] is None
    ohne_ende = [e for e in p if e.ereignis != T.PRODUKT_ENDE]
    assert any("Produktende" in str(f) for f in pruefe_protokoll(ohne_ende, anlage))


def test_referenz_verwendet_iststarts_ohne_neue_freigabeverzoegerung():
    s = lade_alle()["normalbetrieb"]
    sim = Simulation(lade_anlage(), s, erzeuge("V0"), 101, REFERENZ)
    p = sim.laufe().ereignisse
    assert [e.zeit_s for e in p if e.ereignis == T.PRODUKT_START] == [153, 194, 243]
    assert [a["produkte"] for a in auftragsbilanz(p)] == [1, 2]
    assert all(a.freigabe_s == a.eingang_s for a in REFERENZ)
    s["bedarf"]["auftragsgroessen"] = [1, 2]
    with pytest.raises(ValueError, match="Auftragsgrößen"):
        bedarfsverlauf(s["bedarf"])


def test_studie_schuetzt_vorhandene_ausgabe(tmp_path):
    with pytest.raises(FileExistsError):
        studie(tmp_path)
