"""Tageslauf: zufälliger Bedarf, Störungen, Werkstückträger, Kennzahlen, Testreihen, Abgleich."""

import sqlite3
import statistics

import pytest

from matsim.daten.zeiten import LABORPAUSE_AB_S, lade_verteilungen
from matsim.experimente import realitaetsabgleich, tageslauf
from matsim.experimente.runner import erzeuge_verlaeufe
from matsim.experimente.szenario import SzenarioFehler, lade_alle, pruefe_szenario
from matsim.kennzahlen.ereignisprotokoll import Ereignistyp as E
from matsim.modell.anlage import lade_anlage
from matsim.modell.simulation import Simulation
from matsim.modell.verlauf import bedarfsverlauf
from matsim.regeln.verfahren import erzeuge

VORLAUF = "kommissionierplatz.vorlauf_s"


@pytest.fixture(scope="module")
def anlage():
    return lade_anlage()


@pytest.fixture
def szenario():
    return lade_alle()["tagesbetrieb"]


def simuliere(szenario, anlage, verfahren, seed):
    v = erzeuge_verlaeufe(szenario, seed, anlage)
    parameter = szenario["verfahren_parameter"].get(verfahren, {})
    regel = erzeuge(verfahren, **parameter)
    sim = Simulation(anlage, szenario, regel, seed, v["bedarf"], dauern=v["dauern"])
    return sim.laufe().ereignisse


# --- Bedarf -----------------------------------------------------------------------------------


def test_zufaelliger_bedarf_ist_reproduzierbar_und_endet_mit_der_schicht(szenario):
    bedarf = szenario["bedarf"]
    plan = bedarfsverlauf(bedarf, 11)
    assert plan == bedarfsverlauf(bedarf, 11) != bedarfsverlauf(bedarf, 12)
    zeiten = [a.eingang_s for a in plan]
    assert zeiten == sorted(zeiten) and zeiten[-1] <= bedarf["bis_s"]
    assert all(a.freigabe_s == a.eingang_s for a in plan)


def test_mittlerer_abstand_gilt_je_produkt(szenario):
    """Größere Aufträge kommen seltener, die Last bleibt gleich."""
    bedarf = szenario["bedarf"] | {"bis_s": 2_000_000}
    for groessen in ({1: 1}, {4: 1}, bedarf["groessenverteilung"]):
        n = len(bedarfsverlauf(bedarf | {"groessenverteilung": groessen}, 1))
        assert 2_000_000 / n == pytest.approx(bedarf["zwischenankunft_s"], rel=0.08)


def test_szenario_prueft_zufaelligen_bedarf_und_stoerungen(szenario):
    ohne_ende = dict(szenario, bedarf={"muster": "zufaellig", "zwischenankunft_s": 900})
    with pytest.raises(SzenarioFehler, match="bis_s"):
        pruefe_szenario(ohne_ende)
    fest = lade_alle()["basis"]
    fest["zeiten"]["stoerungen"] = 1.0
    with pytest.raises(SzenarioFehler, match="erfordern schwankende Zeiten"):
        pruefe_szenario(fest)


# --- Störungen und Faktoren -------------------------------------------------------------------


def test_stoerungen_ersetzen_nur_einen_teil_der_zeiten(anlage, szenario):
    def vorlauf(faktor):
        szenario["zeiten"]["stoerungen"] = faktor
        return erzeuge_verlaeufe(szenario, 11, anlage)["dauern"][VORLAUF]

    ohne, wie_historie, doppelt = vorlauf(0), vorlauf(1.0), vorlauf(2.0)
    v = lade_verteilungen()[VORLAUF]
    gestoert = [b for a, b in zip(ohne, wie_historie, strict=True) if a != b]
    assert gestoert and set(gestoert) <= set(v.stoerungen)
    assert len(gestoert) / len(ohne) == pytest.approx(v.stoerungsanteil, abs=0.08)
    # Mehr Störungen kommen hinzu, die bisherigen bleiben: Varianten sind gepaart vergleichbar.
    assert sum(a != b for a, b in zip(ohne, doppelt, strict=True)) > len(gestoert)


def test_laborpausen_werden_nie_simuliert():
    mit = [v for v in lade_verteilungen().values() if v.stoerungen]
    assert len(mit) == 6  # Vorlauf, Pick, Fahrauftrag und drei Klassen der Wechselpausen
    assert all(v.stoerungen[-1] <= LABORPAUSE_AB_S and 0 < v.stoerungsanteil < 0.1 for v in mit)


def test_faktoren_strecken_nur_die_genannte_zeit(anlage, szenario):
    vorher = erzeuge_verlaeufe(szenario, 11, anlage)["dauern"]
    szenario["zeiten"]["faktoren"] = {VORLAUF: 0.5}
    nachher = erzeuge_verlaeufe(szenario, 11, anlage)["dauern"]
    assert nachher.pop(VORLAUF) == tuple(d * 0.5 for d in vorher.pop(VORLAUF))
    assert nachher == vorher
    szenario["zeiten"]["faktoren"] = {"werkstueckumlauf.umlaufzeit_s": 0.5}
    with pytest.raises(ValueError, match="nur für verteilte Zeiten"):
        erzeuge_verlaeufe(szenario, 11, anlage)


# --- Anlage und Regeln ------------------------------------------------------------------------


@pytest.mark.parametrize("traeger", [1, 3])
def test_nie_mehr_werkstuecke_unterwegs_als_traeger(anlage, szenario, traeger):
    szenario["anlage_abweichungen"]["werkstueckumlauf.werkstuecktraeger"] = traeger
    protokoll = simuliere(szenario, anlage, "V4", 11)
    unterwegs, hoechstens = set(), 0
    for e in protokoll:
        if e.ereignis == E.WERKSTUECK_ANKUNFT:
            unterwegs.add(e.werkstueck_id)
            hoechstens = max(hoechstens, len(unterwegs))
        elif e.ereignis == E.MONTAGE_ENDE and e.ressource == "RASS3":
            unterwegs.remove(e.werkstueck_id)
    assert hoechstens == traeger


def test_v0_bleibt_im_tageslauf_nicht_stehen(anlage, szenario):
    """Ohne die Prüfung auf freie Plätze blockieren zwei volle Plätze die ganze Versorgung."""
    szenario["bedarf"] |= {"zwischenankunft_s": 240}

    def letzte_lieferung(**parameter):
        szenario["verfahren_parameter"]["V0"] = parameter
        protokoll = simuliere(szenario, anlage, "V0", 11)
        return max(e.zeit_s for e in protokoll if e.ereignis == E.LIEFERUNG)

    assert letzte_lieferung(nur_freie_plaetze=True) > 25_000
    assert letzte_lieferung() < 20_000


# --- Kennzahlen und Testreihen ----------------------------------------------------------------


def test_tageskennzahlen_sind_stimmig(anlage, szenario):
    tag = tageslauf.laufe_tag(szenario, anlage, "V4", 11)
    assert tag["produkte_eingegangen"] == len(bedarfsverlauf(szenario["bedarf"], 11))
    assert tag["produkte_fertig"] + tag["produkte_offen"] == tag["produkte_eingegangen"]
    assert all(0 <= wert <= 1 for wert in tag["auslastung"].values())
    assert tag["engpass"] == "Kommissionierplatz"
    # Little: Bestand x Schicht = Summe der Zeiten im System, also mindestens die der fertigen.
    schicht = szenario["laufzeit"]["max_laufzeit_s"]
    assert tag["bestand_mittel"] * schicht >= (
        tag["produkte_fertig"] * tag["durchlaufzeit_mittel_s"] - 1e-6
    )


def test_testreihen_sind_gueltig_und_aendern_nur_ihre_angaben(szenario):
    namen = [p.stem for p in tageslauf.TESTREIHEN.glob("*.yaml")]
    assert {"auftragslast", "stellschrauben"} <= set(namen)
    for name in namen:
        reihe = tageslauf.lade_testreihe(name)
        for variante in reihe["varianten"]:
            tageslauf.mit_variante(lade_alle()[reihe["szenario"]], variante)
    neu = tageslauf.mit_variante(szenario, {"name": "x", "anlage": {"fahrzeuge.anzahl": 1}})
    assert neu["anlage_abweichungen"].pop("fahrzeuge.anzahl") == 1
    assert szenario["anlage_abweichungen"].pop("fahrzeuge.anzahl") == 3
    assert neu == szenario
    with pytest.raises(SzenarioFehler, match="unbekannt"):
        tageslauf.mit_variante(szenario, {"name": "x", "robotinos": 1})


def test_laengere_schicht_verlaengert_auch_den_auftragseingang(szenario):
    neu = tageslauf.mit_variante(szenario, {"name": "x", "laufzeit": {"max_laufzeit_s": 36000}})
    assert neu["bedarf"]["bis_s"] == 36000


def test_kommandozeile_schreibt_tabellen(tmp_path, capsys):
    tageslauf.main(["tagesbetrieb", "--seeds", "2", "--ausgabe", str(tmp_path)])
    ausgabe = capsys.readouterr().out
    assert "Engpass" in ausgabe and "V4" in ausgabe
    zeilen = (tmp_path / "tagesbetrieb" / "laeufe.csv").read_text("utf-8").splitlines()
    assert len(zeilen) == 1 + 5 * 2  # Kopf, fünf Verfahren, zwei Seeds


# --- Realitätsabgleich ------------------------------------------------------------------------


@pytest.mark.dumps
def test_versorgungsrunden_der_historie(snapshots):
    runden = realitaetsabgleich.versorgungsrunden(snapshots["1557"])
    assert (len(runden), sum(r.laborpause for r in runden)) == (53, 4)
    letzte = runden[-1]
    assert letzte.auftraege == (9177, 9179, 9180)
    assert letzte.lieferung_s == (749, 1779, 2392) and letzte.produkte == 3


@pytest.mark.dumps
def test_nachspielen_ohne_die_daten_des_tages(snapshots, anlage, szenario):
    kopie = sqlite3.connect(":memory:")
    snapshots["1557"].backup(kopie)
    kopie.execute(
        "CREATE TABLE _anlagetag AS SELECT ONo, substr(PlannedStart, 1, 10) AS tag FROM tblfinorder"
    )
    kopie.commit()
    anzahl = "SELECT COUNT(*) FROM tblfinstep"
    vorher = kopie.execute(anzahl).fetchone()
    ohne = realitaetsabgleich.verteilungen_ohne_tag(kopie, "2026-11-09")
    assert kopie.execute(anzahl).fetchone() == vorher
    assert ohne[VORLAUF].n_roh == lade_verteilungen()[VORLAUF].n_roh - 3
    runde = realitaetsabgleich.versorgungsrunden(kopie)[-1]
    laeufe = realitaetsabgleich.spiele_nach(runde, ohne, szenario, anlage, 100)
    letzte_box = sorted(lauf[2] for lauf in laeufe)
    assert letzte_box[5] < runde.lieferung_s[2] < letzte_box[-6]
    assert statistics.fmean(letzte_box) == pytest.approx(runde.lieferung_s[2], rel=0.35)


# --- Zusammenspiel mit dem Normalbetrieb ------------------------------------------------------


def test_stoerungen_im_normalbetrieb_sind_abschaltbar(anlage):
    """Ohne Störungen gleicher Ablauf wie bisher, mit Störungen dieselben Messwerte als Quelle."""
    normal = lade_alle()["tagesbetrieb_normal"]

    def vorlaeufe(faktor):
        normal["zeiten"]["stoerungen"] = faktor
        sim = Simulation(anlage, normal, erzeuge("V4", hoechstwartezeit_s=3600), 11)
        return [sim.dauer(VORLAUF) for _ in range(400)]

    ohne, mit = vorlaeufe(0), vorlaeufe(1.0)
    ersetzt = [b for a, b in zip(ohne, mit, strict=True) if a != b]
    assert set(ersetzt) <= set(lade_verteilungen()[VORLAUF].stoerungen)
    assert 10 < len(ersetzt) < 60  # beobachteter Anteil 7,5 %


@pytest.mark.parametrize("name", ["tagesbetrieb", "tagesbetrieb_normal"])
def test_beide_zeitmodelle_liefern_einen_gueltigen_tag(anlage, name):
    tag = tageslauf.laufe_tag(lade_alle()[name], anlage, "V4", 12)
    assert tag["produkte_fertig"] > 0 and tag["engpass"] == "Kommissionierplatz"


def test_ohne_traegerregel_startet_jedes_werkstueck_sofort(anlage, szenario):
    del szenario["bedarf"]["freigabe"]
    szenario["anlage_abweichungen"]["werkstueckumlauf.werkstuecktraeger"] = 1
    protokoll = simuliere(szenario, anlage, "V4", 11)
    erste = {e.werkstueck_id for e in protokoll if e.ereignis == E.WERKSTUECK_ANKUNFT}
    assert len(erste) > 1
