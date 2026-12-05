"""V4 Engpassabhängige Bündelung (Kandidat K3) auf handgebauten Planungszuständen (AP4).

Materialsätze wie in config/anlage.yaml: RASS1 800 + 814, RASS2 811 + 813, RASS3 831.
Jede gelieferte Charge wird zusätzlich mit der unabhängigen Prüfung ``pruefe_charge`` geprüft.
"""

from __future__ import annotations

import pytest

from matsim.kennzahlen.pruefung import pruefe_charge
from matsim.modell.typen import Anforderung, Charge, Materialsatz
from matsim.regeln.basis import Anlass, Chargenentscheidung, Planungsanlass, Planungszustand
from matsim.regeln.verfahren import V3WartezeitDringlichkeit, V4EngpassBuendelung, erzeuge

ZULAESSIG = {
    "RASS1": frozenset({800, 814}),
    "RASS2": frozenset({811, 812, 813}),
    "RASS3": frozenset({831, 832, 833, 834}),
}
SATZ = {
    "RASS1": ((800, 1), (814, 1)),
    "RASS2": ((811, 1), (813, 1)),
    "RASS3": ((831, 1),),
}
VOLLER_BESTAND = {800: 20, 814: 20, 811: 20, 812: 20, 813: 20, 831: 20}
BEDARF = Anlass(Planungsanlass.BEDARFSEINGANG, 1000.0, "A1")
PLATZ_FREI = Anlass(Planungsanlass.KAPAZITAET_FREI, 1000.0, "kommissionierplatz")
FRIST = 900.0


def anforderung(
    id_: str,
    station: str,
    eingang_s: float,
    bedarf_s: float | None = None,
    komponenten: tuple | None = None,
) -> Anforderung:
    satz = Materialsatz(id_, station, komponenten or SATZ[station])
    bedarf = eingang_s + 10_000.0 if bedarf_s is None else bedarf_s
    return Anforderung(id_, station, 1, 1, eingang_s, bedarf, satz)


def zustand(
    anforderungen: list[Anforderung],
    bestand: dict[int, int] | None = None,
    freie_boxen: int = 10,
    zeit_s: float = 1000.0,
    platz_frei: int = 1,
) -> Planungszustand:
    return Planungszustand(
        zeit_s=zeit_s,
        offene_anforderungen=tuple(anforderungen),
        freier_bestand=dict(VOLLER_BESTAND if bestand is None else bestand),
        freie_boxen=freie_boxen,
        freie_kommissionierplaetze=platz_frei,
        freie_fahrzeuge=1,
        freie_uebergabeplaetze={"RASS1": 2, "RASS2": 2, "RASS3": 2},
        box_positionen=8,
        zulaessige_teile=ZULAESSIG,
    )


def v4() -> V4EngpassBuendelung:
    return V4EngpassBuendelung(hoechstwartezeit_s=FRIST)


def ids(chargen: list[Chargenentscheidung]) -> list[tuple[str, ...]]:
    return [charge.anforderung_ids for charge in chargen]


def pruefe_alle(chargen: list[Chargenentscheidung], z: Planungszustand) -> None:
    """Unabhängige Prüfung jeder Charge und Bestandsdeckung über alle Chargen zusammen."""
    nach_id = {a.id: a for a in z.offene_anforderungen}
    verbrauch: dict[int, int] = {}
    for nr, entscheidung in enumerate(chargen):
        saetze = tuple(nach_id[i].satz for i in entscheidung.anforderung_ids)
        charge = Charge(
            f"C{nr}", entscheidung.station, nr, saetze, entscheidung.versand_fruehestens_s
        )
        assert pruefe_charge(charge, z.box_positionen, z.zulaessige_teile) == []
        assert entscheidung.versand_fruehestens_s == z.zeit_s
        for satz in saetze:
            for pno, menge in satz.komponenten:
                verbrauch[pno] = verbrauch.get(pno, 0) + menge
    assert all(menge <= z.freier_bestand.get(pno, 0) for pno, menge in verbrauch.items())
    assert len(chargen) <= z.freie_boxen


def rass1(anzahl: int, start_s: float = 900.0) -> list[Anforderung]:
    return [anforderung(f"R1-{nr}", "RASS1", start_s + nr) for nr in range(anzahl)]


# Engpass frei: sofort versenden


def test_freier_platz_einzelner_satz_wird_sofort_versendet():
    z = zustand([anforderung("A1", "RASS3", 1000.0)])
    chargen = v4().entscheide(z, BEDARF)
    assert ids(chargen) == [("A1",)]
    pruefe_alle(chargen, z)


def test_freier_platz_alle_offenen_saetze_der_station_in_einer_box():
    z = zustand(rass1(3))
    chargen = v4().entscheide(z, PLATZ_FREI)
    assert ids(chargen) == [("R1-0", "R1-1", "R1-2")]
    pruefe_alle(chargen, z)


def test_je_freiem_platz_hoechstens_eine_charge_fuer_die_dringendste_station():
    offene = [
        anforderung("A1", "RASS3", 800.0, bedarf_s=2000.0),
        anforderung("B1", "RASS1", 900.0, bedarf_s=1500.0),  # dringender
        anforderung("C1", "RASS2", 950.0, bedarf_s=1800.0),
    ]
    z = zustand(offene)
    chargen = v4().entscheide(z, PLATZ_FREI)
    assert ids(chargen) == [("B1",)]
    pruefe_alle(chargen, z)


def test_zwei_freie_plaetze_zwei_chargen_in_dringlichkeitsfolge():
    offene = [
        anforderung("A1", "RASS3", 800.0, bedarf_s=2000.0),
        anforderung("B1", "RASS1", 900.0, bedarf_s=1500.0),
        anforderung("C1", "RASS2", 950.0, bedarf_s=1800.0),
    ]
    z = zustand(offene, platz_frei=2)
    chargen = v4().entscheide(z, PLATZ_FREI)
    assert ids(chargen) == [("B1",), ("C1",)]
    pruefe_alle(chargen, z)


def test_box_wird_nach_dringlichkeit_gefuellt_wenn_nicht_alles_passt():
    offene = [
        anforderung(f"R1-{nr}", "RASS1", 900.0 + nr, bedarf_s=3000.0 - 100 * nr)
        for nr in range(5)
    ]
    z = zustand(offene)
    chargen = v4().entscheide(z, PLATZ_FREI)
    assert ids(chargen) == [("R1-4", "R1-3", "R1-2", "R1-1")]
    pruefe_alle(chargen, z)


# Engpass belegt: bündeln


def test_belegter_platz_es_wird_gebuendelt():
    z = zustand(rass1(2), platz_frei=0)
    assert v4().entscheide(z, BEDARF) == []


def test_belegter_platz_auch_volle_box_wartet():
    """Eine volle Box stünde nur in der Warteschlange; gebunden wird bei Freigabe."""
    z = zustand(rass1(4), platz_frei=0)
    assert v4().entscheide(z, BEDARF) == []


def test_bei_freigabe_des_platzes_kommt_alles_gesammelte_mit():
    verfahren = v4()
    offene = [anforderung("A1", "RASS3", 1000.0)]
    assert verfahren.entscheide(zustand(offene, platz_frei=0), BEDARF) == []
    offene += [anforderung("A2", "RASS3", 1100.0), anforderung("A3", "RASS3", 1200.0)]
    z = zustand(offene, zeit_s=1250.0)
    chargen = verfahren.entscheide(z, Anlass(Planungsanlass.KAPAZITAET_FREI, 1250.0))
    assert ids(chargen) == [("A1", "A2", "A3")]
    pruefe_alle(chargen, z)


# Restbedarfsregel


def test_faelliger_satz_wird_auch_bei_belegtem_platz_gebunden():
    offene = [anforderung("A1", "RASS3", 100.0), anforderung("A2", "RASS3", 900.0)]
    z = zustand(offene, platz_frei=0)  # A1 seit 900 s offen: fällig
    chargen = v4().entscheide(z, Anlass(Planungsanlass.WARTEFRIST_ABGELAUFEN, 1000.0))
    assert ids(chargen) == [("A1", "A2")]
    pruefe_alle(chargen, z)


def test_faelliger_satz_steht_vorn_auch_wenn_juengere_dringender_sind():
    faellig = anforderung("ALT", "RASS1", 50.0, bedarf_s=9000.0)
    dringend = [
        anforderung(f"R1-{nr}", "RASS1", 950.0, bedarf_s=1100.0 + nr) for nr in range(4)
    ]
    z = zustand([faellig, *dringend], platz_frei=0)
    chargen = v4().entscheide(z, Anlass(Planungsanlass.WARTEFRIST_ABGELAUFEN, 1000.0))
    assert ids(chargen) == [("ALT", "R1-0", "R1-1", "R1-2")]
    pruefe_alle(chargen, z)


def test_wartefrist_ist_der_frueheste_kuenftige_faelligkeitszeitpunkt():
    offene = [
        anforderung("A1", "RASS1", 900.0),
        anforderung("A2", "RASS2", 800.0),
        anforderung("A3", "RASS3", 50.0),  # bereits fällig: keine Frist mehr
    ]
    assert v4().naechste_wartefrist(zustand(offene, platz_frei=0)) == 800.0 + FRIST


def test_kein_restbedarf_bleibt_dauerhaft_liegen():
    """Auch wenn der Platz nie frei gemeldet würde, bindet die Frist den Satz."""
    verfahren = v4()
    offene = [anforderung("A1", "RASS3", 1000.0)]
    z = zustand(offene, platz_frei=0)
    assert verfahren.entscheide(z, BEDARF) == []
    frist = verfahren.naechste_wartefrist(z)
    assert frist == 1000.0 + FRIST
    spaeter = zustand(offene, zeit_s=frist, platz_frei=0)
    anlass = Anlass(Planungsanlass.WARTEFRIST_ABGELAUFEN, frist)
    assert ids(verfahren.entscheide(spaeter, anlass)) == [("A1",)]


# Gemeinsame Regeln


def test_ohne_freie_box_wird_gewartet():
    assert v4().entscheide(zustand(rass1(2), freie_boxen=0), PLATZ_FREI) == []


def test_fehlteilsatz_wird_uebersprungen_und_blockiert_nicht():
    bestand = {**VOLLER_BESTAND, 814: 0}
    offene = [
        anforderung("R1-0", "RASS1", 900.0, bedarf_s=1100.0),
        anforderung("R3-0", "RASS3", 950.0, bedarf_s=1200.0),
    ]
    z = zustand(offene, bestand)
    chargen = v4().entscheide(z, PLATZ_FREI)
    assert ids(chargen) == [("R3-0",)]
    pruefe_alle(chargen, z)


def test_bestand_wird_ueber_mehrere_boxen_nicht_doppelt_vergeben():
    bestand = {**VOLLER_BESTAND, 800: 5}
    z = zustand(rass1(8, start_s=50.0), bestand, platz_frei=0)  # alle fällig
    chargen = v4().entscheide(z, BEDARF)
    assert ids(chargen) == [("R1-0", "R1-1", "R1-2", "R1-3"), ("R1-4",)]
    pruefe_alle(chargen, z)


def test_unzulaessiger_satz_wird_nie_gebunden_und_setzt_keine_frist():
    zu_gross = anforderung("A1", "RASS3", 100.0, komponenten=((831, 9),))
    fremdes_teil = anforderung("A2", "RASS1", 100.0, komponenten=((800, 1), (831, 1)))
    offene = [zu_gross, fremdes_teil]
    assert v4().entscheide(zustand(offene), PLATZ_FREI) == []
    assert v4().naechste_wartefrist(zustand(offene, zeit_s=0.0)) is None


def test_ohne_offene_saetze_keine_wartefrist():
    assert v4().naechste_wartefrist(zustand([])) is None


def test_alle_anlaesse_gleich_behandelt_und_zustand_unveraendert():
    z = zustand(rass1(2))
    vorher = dict(z.freier_bestand)
    verfahren = v4()
    ergebnisse = [ids(verfahren.entscheide(z, Anlass(art, z.zeit_s))) for art in Planungsanlass]
    assert all(ergebnis == [("R1-0", "R1-1")] for ergebnis in ergebnisse)
    assert dict(z.freier_bestand) == vorher


def test_v4_versendet_frueher_als_v3_bei_freiem_platz():
    """Abgrenzung zu V3: V3 wartet die feste Frist ab, V4 nicht, wenn der Engpass frei ist."""
    z = zustand(rass1(2))
    assert V3WartezeitDringlichkeit(max_wartezeit_s=300).entscheide(z, BEDARF) == []
    assert ids(v4().entscheide(z, BEDARF)) == [("R1-0", "R1-1")]


def test_parameter_fehlen_oder_sind_ungueltig():
    verfahren = erzeuge("V4")  # erzeugbar ohne Parameter (smoke), aber nicht aufrufbar
    with pytest.raises(ValueError, match="hoechstwartezeit_s"):
        verfahren.entscheide(zustand(rass1(1)), BEDARF)
    with pytest.raises(ValueError, match="hoechstwartezeit_s"):
        verfahren.naechste_wartefrist(zustand(rass1(1)))
    for falsch in (
        {"hoechstwartezeit_s": 0},
        {"hoechstwartezeit_s": -1},
        {"hoechstwartezeit_s": True},
        {"hoechstwartezeit_s": "600"},
        {"max_wartezeit_s": 300},
    ):
        with pytest.raises(ValueError):
            V4EngpassBuendelung(**falsch)


def test_v4_ist_ueber_kurzname_mit_parametern_erzeugbar():
    verfahren = erzeuge("V4", hoechstwartezeit_s=FRIST)
    assert isinstance(verfahren, V4EngpassBuendelung)
    z = zustand(rass1(2))
    assert ids(verfahren.entscheide(z, BEDARF)) == [("R1-0", "R1-1")]
