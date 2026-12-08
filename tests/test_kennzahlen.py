"""Kennzahlen K1 bis K9 an einem handgeschriebenen Protokoll (AP5).

Ein RASS1-Satz allein, Zeiten wie in ``config/anlage.yaml``. Erwartete Werte von Hand gerechnet
(Bauplan, Abschnitt 10, Kontrollrechnung): Vorlauf 264 s, zwei Picks zu 23 s, ein Quellbox-
wechsel 62 s, Fahrt 96 s, also Bereitstellung nach 468 s. Das Werkstück ist ab 16 s an RASS1,
fährt viermal ohne Satz weiter (Umlauf 140 s) und wird bei 576 s montiert (Belegung 136 s).
"""

from __future__ import annotations

import math

import pytest

from matsim.kennzahlen import kennzahlen as k
from matsim.kennzahlen.ereignisprotokoll import Ereignisprotokoll
from matsim.kennzahlen.ereignisprotokoll import Ereignistyp as E
from matsim.kennzahlen.ereignisprotokoll import Warteursache as U
from matsim.kennzahlen.pruefung import pruefe_protokoll

A = "A001-RASS1"
C = {"charge_id": "C001", "box_id": "2"}
W = {"werkstueck_id": "W001", "anforderung_id": A, "ressource": "RASS1"}


def handprotokoll() -> list:
    p = Ereignisprotokoll()
    s = p.schreibe
    s(0, E.BEDARF_EINGANG, anforderung_id=A, ressource="RASS1", bemerkung="bedarfszeitpunkt_s=16")
    s(0, E.SATZ_GEBILDET, anforderung_id=A, ressource="RASS1")
    s(0, E.PLANUNG_AUFRUF, menge=1)
    s(0, E.RESERVIERT, ressource="box", zustand_alt="frei", zustand_neu="in_kommissionierung", **C)
    s(0, E.CHARGE_GEBUNDEN, anforderung_id=A, ressource="RASS1", **C)
    s(0, E.RESERVIERT, anforderung_id=A, ressource="lager", pno=800, menge=1, **C)
    s(0, E.RESERVIERT, anforderung_id=A, ressource="lager", pno=814, menge=1, **C)
    s(0, E.RESERVIERT, ressource="kommissionierplatz", **C)
    s(0, E.KOMMISSIONIERUNG_BEGINN, ressource="kommissionierplatz", **C)
    s(0, E.WARTEN_BEGINN, anforderung_id=A, ursache=U.KOMMISSIONIERUNG)
    s(16, E.WERKSTUECK_ANKUNFT, **W)
    s(16, E.WEITERFAHRT_MATERIALMANGEL, **W)
    s(156, E.WERKSTUECK_ANKUNFT, **W)
    s(156, E.WEITERFAHRT_MATERIALMANGEL, **W)
    s(264, E.WARTEN_ENDE, anforderung_id=A, ursache=U.KOMMISSIONIERUNG)
    s(287, E.TEIL_GEPICKT, anforderung_id=A, ressource="kommissionierplatz", pno=800, menge=1, **C)
    s(296, E.WERKSTUECK_ANKUNFT, **W)
    s(296, E.WEITERFAHRT_MATERIALMANGEL, **W)
    s(310, E.TEIL_GEPICKT, anforderung_id=A, ressource="kommissionierplatz", pno=814, menge=1, **C)
    s(310, E.WARTEN_BEGINN, anforderung_id=A, ursache=U.KOMMISSIONIERUNG)
    s(372, E.KOMMISSIONIERUNG_ENDE, ressource="kommissionierplatz", **C)
    s(372, E.RESERVIERUNG_AUFGELOEST, ressource="kommissionierplatz", **C)
    s(372, E.RESERVIERT, ressource="RASS1.platz_1", **C)
    s(372, E.RESERVIERT, ressource="fahrzeug_1", **C)
    s(372, E.TRANSPORT_BEGINN, ressource="fahrzeug_1", menge=2, **C)
    s(372, E.WARTEN_ENDE, anforderung_id=A, ursache=U.KOMMISSIONIERUNG)
    s(436, E.WERKSTUECK_ANKUNFT, **W)
    s(436, E.WEITERFAHRT_MATERIALMANGEL, **W)
    s(468, E.TRANSPORT_ENDE, ressource="fahrzeug_1", **C)
    s(468, E.LIEFERUNG, ressource="RASS1.platz_1", **C)
    s(468, E.RESERVIERUNG_AUFGELOEST, ressource="fahrzeug_1", **C)
    s(576, E.WERKSTUECK_ANKUNFT, **W)
    s(576, E.RESERVIERT, box_id="2", **W)
    s(576, E.MONTAGE_BEGINN, box_id="2", **W)
    s(576, E.KOMPONENTE_VERBRAUCHT, box_id="2", pno=800, menge=1, **W)
    s(615, E.KOMPONENTE_VERBRAUCHT, box_id="2", pno=814, menge=1, **W)
    s(615, E.RESERVIERT, ressource="fahrzeug_2", box_id="2")
    s(615, E.LEERBOX_RUECK_BEGINN, ressource="fahrzeug_2", box_id="2")
    s(615, E.RESERVIERUNG_AUFGELOEST, ressource="RASS1.platz_1", box_id="2")
    s(711, E.LEERBOX_RUECK_ENDE, ressource="fahrzeug_2", box_id="2")
    s(711, E.RESERVIERUNG_AUFGELOEST, ressource="box", box_id="2")
    s(711, E.RESERVIERUNG_AUFGELOEST, ressource="fahrzeug_2", box_id="2")
    s(712, E.MONTAGE_ENDE, box_id="2", **W)
    s(712, E.RESERVIERUNG_AUFGELOEST, box_id="2", **W)
    s(712, E.LAUF_ENDE, zustand_neu="endkriterium", bemerkung="grund=endkriterium; letzter_fortschritt_s=712")
    return p.ereignisse


GRUNDLAGE = {
    "anfangsbestand": {800: 4, 814: 4},
    "box_positionen": 8,
    "kapazitaeten": {
        "kommissionierplatz": 1, "fahrzeuge": 2, "boxen": 7,
        "uebergabeplaetze": {"RASS1": 2, "RASS2": 2, "RASS3": 2},
    },
}


@pytest.fixture
def p():
    return handprotokoll()


def test_handprotokoll_besteht_die_unabhaengige_pruefung(p):
    assert pruefe_protokoll(p, GRUNDLAGE) == []


def test_k1_transportzahl_und_leerboxen_getrennt(p):
    assert k.transportzahl(p) == 1
    assert k.leerboxrueckfuehrungen(p) == 1


def test_k2_fahrzeugbelegung_hin_und_rueck(p):
    assert k.fahrzeugbelegungszeit_s(p) == 96 + 96
    arten = sorted((art, t1 - t0) for _, art, t0, t1 in k.fahrzeugbindungen(p))
    assert arten == [("hin", 96), ("rueck", 96)]


def test_k3_boxauslastung(p):
    assert k.boxauslastung(p, 8) == 2 / 8


def test_k4_zeit_bis_materialbereitstellung(p):
    assert k.zeit_bis_materialbereitstellung_s(p) == {A: 468}


def test_k5_zaehlt_ab_der_ersten_ankunft_ohne_satz(p):
    assert k.materialbedingte_montageverzoegerung_s(p) == {A: 576 - 16}


def test_k6_ohne_restbedarf(p):
    assert k.offener_restbedarf(p) == {}


def test_k7_zerlegung_geht_auf(p):
    bilanz = k.wartezeitbilanzen(p)[A]
    assert bilanz.je_ursache_s == {U.KOMMISSIONIERUNG: 264 + 62}
    assert bilanz.eigene_picks_s == 46
    assert bilanz.fahrt_s == 96
    assert bilanz.rest_s == 0


def test_k8_verpasste_moeglichkeiten(p):
    assert k.verpasste_bearbeitungsmoeglichkeiten(p) == {"RASS1": 4}


def test_k9_stillstand_und_materialbedingter_anteil(p):
    detail = k.stationsstillstand_detail(p, ["RASS1", "RASS2"])
    assert detail["RASS1"]["stillstand_s"] == 712 - 136
    assert detail["RASS1"]["materialbedingt_s"] == 576 - 16
    assert detail["RASS2"]["stillstand_s"] == 712
    assert detail["RASS2"]["materialbedingt_s"] == 0


def test_plantermin_aus_dem_bedarfseingang(p):
    assert k.plantermintreue_s(p) == {A: 576 - 16}


def test_k5_null_wenn_satz_bei_erster_ankunft_da_war(p):
    ohne_weiterfahrt = [e for e in p if e.ereignis != E.WEITERFAHRT_MATERIALMANGEL]
    ohne_weiterfahrt = [e for e in ohne_weiterfahrt if not (
        e.ereignis == E.WERKSTUECK_ANKUNFT and e.zeit_s < 576
    )]
    assert k.materialbedingte_montageverzoegerung_s(ohne_weiterfahrt) == {A: 0.0}


def test_k6_liest_den_restbedarf_aus_dem_laufende():
    prot = Ereignisprotokoll()
    prot.schreibe(0, E.BEDARF_EINGANG, anforderung_id="A1", ressource="RASS3")
    prot.schreibe(10, E.LAUF_ENDE, zustand_neu="max_laufzeit")
    prot.schreibe(10, E.LAUF_ENDE, anforderung_id="A1", zustand_neu="nicht_gebunden")
    assert k.offener_restbedarf(prot.ereignisse) == {"A1": "nicht_gebunden"}


def test_offene_wartezeit_endet_mit_dem_laufende():
    prot = Ereignisprotokoll()
    prot.schreibe(0, E.BEDARF_EINGANG, anforderung_id="A1", ressource="RASS3")
    prot.schreibe(5, E.WARTEN_BEGINN, anforderung_id="A1", ursache=U.BUENDELUNG)
    prot.schreibe(50, E.LAUF_ENDE, zustand_neu="max_laufzeit")
    bilanz = k.wartezeitbilanzen(prot.ereignisse)["A1"]
    assert bilanz.je_ursache_s == {U.BUENDELUNG: 45}
    assert bilanz.offen_am_laufende
    assert bilanz.rest_s is None


def test_zusammenfassung_ist_vollstaendig(p):
    ergebnis = k.berechne_kennzahlen(p, box_positionen=8, stationen=["RASS1", "RASS2", "RASS3"])
    assert ergebnis["lauf"]["endgrund"] == "endkriterium"
    assert ergebnis["lauf"]["stillstand_ohne_fortschritt_s"] == 0
    assert ergebnis["K4_zeit_bis_materialbereitstellung_s"]["je_station"]["RASS1"]["median"] == 468
    assert math.isnan(ergebnis["K4_zeit_bis_materialbereitstellung_s"]["je_station"]["RASS2"]["median"])
    assert ergebnis["K7_wartezeit_zerlegung"]["bilanz_max_abweichung_s"] == 0
    assert ergebnis["K9_stationsstillstand_s"]["materialbedingt_gesamt"] == 560


def test_einschwingphase_schliesst_zeitkennzahlen_aus(p):
    ergebnis = k.berechne_kennzahlen(p, box_positionen=8, einschwingphase_s=1)
    assert ergebnis["K4_zeit_bis_materialbereitstellung_s"]["gesamt"]["n"] == 0
    assert ergebnis["K1_transportzahl"]["hintransporte"] == 1  # Mengen bleiben


def test_quantil_linear():
    assert k.quantil([1, 2, 3, 4], 0.5) == 2.5
    assert k.quantil([10], 0.9) == 10
    assert math.isnan(k.quantil([], 0.5))


def test_kennzahlen_kennen_weder_verfahren_noch_simulation():
    quelle = open(k.__file__, encoding="utf-8").read()
    assert "matsim.regeln" not in quelle
    assert "matsim.modell" not in quelle
