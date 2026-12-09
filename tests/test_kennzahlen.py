"""K1–K9: kontrollierte Messwerte und echte, teilweise noch offene Simulationsläufe."""

import pytest

from matsim.experimente.szenario import lade_alle
from matsim.kennzahlen.ereignisprotokoll import Ereignisprotokoll
from matsim.kennzahlen.ereignisprotokoll import Ereignistyp as T
from matsim.kennzahlen.kennzahlen import berechne_kennzahlen
from matsim.kennzahlen.pruefung import pruefe_protokoll
from matsim.modell.anlage import lade_anlage
from matsim.modell.simulation import Simulation
from matsim.regeln.verfahren import erzeuge


def messereignisse():
    """Relevante Messereignisse: gemeinsam genutztes Fzg., Box 1 fährt erst RASS1, dann RASS2."""
    p = Ereignisprotokoll()

    def s(t, typ, a="", c="", r="", n=0):
        p.schreibe(t, typ, anforderung_id=a, charge_id=c, box_id="1", ressource=r, menge=n)

    for a, ziel in (("A", "RASS1"), ("B", "RASS1"), ("C", "RASS2")):
        s(0, T.BEDARF_EINGANG, a, r=ziel)
    for a in ("A", "B"):
        s(0, T.CHARGE_GEBUNDEN, a, "X", "RASS1")
    f = "fahrzeug_1"
    s(1, T.WERKSTUECK_ANKUNFT, "A", r="RASS1")
    s(1, T.WEITERFAHRT_MATERIALMANGEL, "A", r="RASS1")
    s(2, T.RESERVIERT, c="X", r=f)
    s(3, T.TRANSPORT_BEGINN, c="X", r=f, n=4)
    s(9, T.TRANSPORT_ENDE, c="X", r=f)
    s(9, T.LIEFERUNG, c="X", r="RASS1.platz_1")
    s(10, T.RESERVIERUNG_AUFGELOEST, c="X", r=f)
    s(15, T.WERKSTUECK_ANKUNFT, "B", r="RASS1")
    s(15, T.MONTAGE_BEGINN, "B", r="RASS1")
    s(16, T.WERKSTUECK_ANKUNFT, "A", r="RASS1")
    s(23, T.MONTAGE_ENDE, "B", r="RASS1")
    s(23, T.MONTAGE_BEGINN, "A", r="RASS1")
    s(26, T.MONTAGE_ENDE, "A", r="RASS1")
    s(26, T.RESERVIERT, r=f)
    s(27, T.LEERBOX_RUECK_BEGINN, r=f)
    s(32, T.LEERBOX_RUECK_ENDE, r=f)
    s(32, T.RESERVIERUNG_AUFGELOEST, r=f)
    s(33, T.CHARGE_GEBUNDEN, "C", "Y", "RASS2")
    s(35, T.RESERVIERT, c="Y", r=f)
    s(35, T.TRANSPORT_BEGINN, c="Y", r=f, n=2)
    s(40, T.TRANSPORT_ENDE, c="Y", r=f)
    s(40, T.LIEFERUNG, c="Y", r="RASS2.platz_1")
    s(41, T.RESERVIERUNG_AUFGELOEST, c="Y", r=f)
    s(42, T.WERKSTUECK_ANKUNFT, "C", r="RASS2")
    s(42, T.MONTAGE_BEGINN, "C", r="RASS2")
    s(46, T.MONTAGE_ENDE, "C", r="RASS2")
    s(46, T.RESERVIERT, r=f)
    s(46, T.LEERBOX_RUECK_BEGINN, r=f)
    s(50, T.LEERBOX_RUECK_ENDE, r=f)
    s(50, T.RESERVIERUNG_AUFGELOEST, r=f)
    s(50, T.LAUF_ENDE)
    return p.ereignisse


def test_boxzyklen_dauer_der_bindung_und_gemeinsamer_flottennenner():
    k = berechne_kennzahlen(messereignisse(), lade_anlage())
    r1, r2, r3 = (k["je_station"][s] for s in ("RASS1", "RASS2", "RASS3"))
    assert [(s["hintransporte"], s["ruecktransporte"]) for s in (r1, r2, r3)] == [
        (1, 1),
        (1, 1),
        (0, 0),
    ]
    assert [
        (s["saetze_je_hintransport_mittel"], s["boxauslastung_mittel"]) for s in (r1, r2, r3)
    ] == [(2, 4 / 8), (1, 2 / 8), (None, None)]
    assert k["gesamt"]["boxfuellung_positionen_histogramm"] == {"2": 1, "4": 1}
    assert k["flottenkapazitaet_s"] == 2 * 50
    assert (r1["fahrzeugbindung_hin_s"], r1["fahrzeugbindung_rueck_s"]) == (8, 6)
    assert (r2["fahrzeugbindung_hin_s"], r2["fahrzeugbindung_rueck_s"]) == (6, 4)
    assert (r1["flottenanteil"], r2["flottenanteil"]) == (0.14, 0.10)
    assert k["gesamt"]["flottenanteil"] == 0.24


def test_materialbedingter_zusatzumlauf_ist_weder_warteschlange_noch_stillstand():
    k = berechne_kennzahlen(messereignisse(), lade_anlage())
    r1 = k["je_station"]["RASS1"]
    assert k["je_anforderung"]["A"]["montageverzoegerung_s"] == 15  # 16–1, nicht 23–1
    assert k["je_anforderung"]["B"]["montageverzoegerung_s"] == 0
    assert r1["bereitstellung_s"] == dict(anzahl=2, summe=18, median=9, mittel=9, p90=9)
    assert r1["verpasste_moeglichkeiten"] == 1
    assert r1["stationsstillstand_s"] == 39  # 50 − (8 + 3)
    assert r1["materialbedingter_stillstand_s"] is None
    assert k["je_station"]["RASS3"]["stationsstillstand_s"] == 50


def test_einschwingfenster_schneidet_intervalle_aber_nicht_die_flottenbilanz():
    k = berechne_kennzahlen(messereignisse(), lade_anlage(), einschwingphase_s=17)
    r1 = k["je_station"]["RASS1"]
    assert r1["fahrzeugbindung_hin_messfenster_s"] == 0
    assert r1["fahrzeugbindung_rueck_messfenster_s"] == 6
    assert r1["stationsstillstand_s"] == 24  # [17,50] abzüglich [17,26]
    assert r1["bereitstellung_s"]["anzahl"] == 0
    assert k["gesamt"]["flottenanteil"] == 0.24


def test_echter_zeitabbruch_zaehlt_nur_beobachtete_zeit_und_keine_fiktive_lieferung():
    szenario = lade_alle()["basis"]
    szenario["laufzeit"]["max_laufzeit_s"] = 400
    sim = Simulation(lade_anlage(), szenario, erzeuge("V1"), seed=1)
    log = sim.laufe().ereignisse
    assert not pruefe_protokoll(log, sim.anlage)
    k = berechne_kennzahlen(log, sim.anlage)
    assert k["laufende"] == "max_laufzeit"
    assert k["gesamt"]["fahrzeugbindung_hin_s"] == 28
    assert k["gesamt"]["flottenanteil_hin"] == pytest.approx(28 / 800)
    assert k["gesamt"]["restbedarf"] == 6
    assert "unterwegs" in k["offener_restbedarf"].values()
    assert k["gesamt"]["bereitstellung_s"]["anzahl"] == 0
    assert k["gesamt"]["montageverzoegerung_s"]["anzahl"] == 0
    assert k["gesamt"]["warten_s"]["kommissionierung"] > 0
