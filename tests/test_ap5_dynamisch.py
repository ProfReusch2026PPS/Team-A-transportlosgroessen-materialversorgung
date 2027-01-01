"""Vergleichbare Auftragskohorten, Schichtgrenzen und Schutz der früheren Ergebnisse."""

import codecs
import csv

import pytest

from matsim.experimente import ap5_dynamisch as ap5
from matsim.experimente.kampagne import kampagne
from matsim.kennzahlen.ereignisprotokoll import Ereignisprotokoll
from matsim.kennzahlen.ereignisprotokoll import Ereignistyp as T
from matsim.modell.anlage import lade_anlage


def test_spitze_verschiebt_nur_eingaenge_und_erhaelt_die_schicht():
    faelle = ap5.faelle()
    normal = ap5.eingaben(faelle["normal_24h"], 201)
    spitze = ap5.eingaben(faelle["spitze_24h"], 201)
    assert normal != spitze
    for a, b in zip(normal, spitze, strict=True):
        assert (a.nr, a.position) == (b.nr, b.position)
        assert a.eingang_s // ap5.SCHICHT == b.eingang_s // ap5.SCHICHT
        assert b.freigabe_s == b.eingang_s
        if a != b:
            assert 7200 <= b.eingang_s % ap5.SCHICHT < 8100
    assert ap5.eingaben(faelle["spitze_8h"], 201) == tuple(
        a for a in spitze if a.eingang_s < ap5.SCHICHT
    )


def test_schichtgrenze_zaehlt_produkt_nur_einmal_und_nicht_schon_nach_montage():
    p = Ereignisprotokoll()
    for nr in ("001", "001.002", "002"):
        p.schreibe(0, T.BEDARF_EINGANG, anforderung_id=f"A{nr}-RASS1", ressource="RASS1")
        p.schreibe(0, T.BEDARF_EINGANG, anforderung_id=f"A{nr}-RASS3", ressource="RASS3")
        p.schreibe(0, T.PRODUKT_START, werkstueck_id=f"W{nr}")
    for i, nr in enumerate(("001", "001.002", "002")):
        ids = dict(anforderung_id=f"A{nr}-RASS3", werkstueck_id=f"W{nr}", ressource="RASS3")
        p.schreibe(100 * i, T.MONTAGE_BEGINN, **ids)
        p.schreibe(100 * i + 60, T.MONTAGE_ENDE, **ids)
    p.schreibe(ap5.SCHICHT, T.PRODUKT_ENDE, werkstueck_id="W001")
    p.schreibe(ap5.SCHICHT + 1, T.PRODUKT_ENDE, werkstueck_id="W001.002")
    p.schreibe(3 * ap5.SCHICHT, T.LAUF_ENDE)
    lauf, bilanzen, _ = ap5._bilanz(p.ereignisse, lade_anlage(), 3 * ap5.SCHICHT)
    assert [lauf[f"schicht_{i}"] for i in (1, 2, 3)] == [1, 1, 0]
    assert (lauf["rass3"], lauf["produkte"], lauf["offen"]) == (3, 2, 1)
    assert lauf["auftraege"] == 1 and bilanzen[1]["durchlauf_s"] is None
    assert lauf["beobachtet_2h"] == 2 and lauf["binnen_2h"] == 0
    assert lauf["warnung"] == 1


def test_dynamische_basis_vollstaendig_und_reproduzierbar():
    job = (ap5.faelle()["basis_12"], 201, lade_anlage())
    laeufe, auftraege, stationen, _ = ap5._vergleich(job)
    assert ap5._vergleich(job)[0] == laeufe
    assert len(auftraege) == 5 * 12
    assert len(stationen) == 5 * 3
    for lauf in laeufe:
        assert lauf["produkte"] == lauf["auftraege"] == 12
        assert lauf["k6"] == lauf["offen"] == 0
        assert (
            sum(s["hin"] for s in stationen if s["verfahren"] == lauf["verfahren"]) == lauf["hin"]
        )


@pytest.mark.parametrize("funktion", [kampagne, ap5.studie])
def test_bestehendes_ergebnisverzeichnis_geschuetzt(tmp_path, funktion):
    with pytest.raises(FileExistsError):
        funktion(tmp_path)


def test_studie_exportiert_excel_tabellen_ohne_aenderung_der_rechenwerte(tmp_path, monkeypatch):
    faelle = ap5.faelle()
    monkeypatch.setattr(ap5, "faelle", lambda: {k: faelle[k] for k in ("normal_8h", "referenz")})
    monkeypatch.setattr(ap5, "SEEDS", range(201, 203))
    ziel = tmp_path / "studie"
    ap5.studie(ziel, prozesse=1)

    def lese(datei, trenner=";"):
        with datei.open(encoding="utf-8-sig", newline="") as quelle:
            return list(csv.DictReader(quelle, delimiter=trenner))

    vergleich = ziel / "ergebnisse" / "vergleich.csv"
    assert vergleich.read_bytes().startswith(codecs.BOM_UTF8)
    original = lese(ziel / "vergleich.csv", ",")[0]
    excel = lese(vergleich)[0]
    assert excel["Boxfüllung (K3) [%]"] == f"{float(original['fuellung']) * 100:.2f}".replace(
        ".", ","
    )
    laeufe = lese(ziel / "details" / "laeufe.csv")
    assert all(lauf["Produkte fertig in Schicht 2"] == "" for lauf in laeufe)
    auftraege = lese(ziel / "details" / "auftraege.csv")
    assert any(a["Endzeit [s]"] == a["Auftragsdauer [s]"] == "" for a in auftraege)
    assert any("," in a["Auftragsdauer [s]"] for a in auftraege)
    assert all("Produkte je Auftrag" in a and "Produkte fertig" in a for a in auftraege)
