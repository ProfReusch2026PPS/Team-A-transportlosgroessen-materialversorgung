"""Realitätsabgleich: echte Versorgungsrunden mit V0 nachspielen und mit dem MES vergleichen.

Eine Versorgungsrunde sind drei aufeinanderfolgende Kommissionieraufträge für RASS1, RASS2 und
RASS3 mit Sätzen für dieselben Produkte (V0-Ablauf, B-08). Verglichen wird die Zeit von der Anlage
des ersten Auftrags bis zur Ablieferung an jeder Station.

Damit das Modell nicht mit seinen eigenen Daten geprüft wird, fehlen beim Nachspielen einer Runde
alle Aufträge desselben Tages in der Datenbasis. Braucht den importierten Snapshot
(``python -m matsim.daten importiere``)::

    python -m matsim.experimente.realitaetsabgleich
"""

from __future__ import annotations

import argparse
import sqlite3
import statistics
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from matsim.daten.materialpfad import ablieferungen, umsetzungen
from matsim.daten.zeiten import LABORPAUSE_AB_S, leite_verteilungen_ab
from matsim.experimente.szenario import lade_alle
from matsim.experimente.tageslauf import schreibe_csv
from matsim.kennzahlen.ereignisprotokoll import Ereignistyp
from matsim.modell.anlage import lade_anlage, mit_abweichungen
from matsim.modell.simulation import Simulation
from matsim.modell.typen import Produktauftrag
from matsim.modell.verlauf import dauerverlaeufe
from matsim.pfade import ERGEBNISSE, INTERIM
from matsim.regeln.verfahren import erzeuge

SNAPSHOT = "2026-11-09_1557"
STATIONEN = ("RASS1", "RASS2", "RASS3")
_FORMAT = "%Y-%m-%d %H:%M:%S"


@dataclass(frozen=True)
class Runde:
    auftraege: tuple[int, int, int]  # Kommissionieraufträge für RASS1, RASS2, RASS3
    beginn: datetime  # Anlage des ersten Auftrags
    produkte: int
    lieferung_s: tuple[float, float, float]  # ab Beginn, je Station
    laborpause: bool  # ein Vorgang dauerte mindestens eine Stunde (A-21)


def versorgungsrunden(verbindung: sqlite3.Connection) -> list[Runde]:
    """Alle vollständigen Runden der Historie in zeitlicher Folge."""
    angelegt = {
        ono: datetime.strptime(zeit, _FORMAT)
        for ono, zeit in verbindung.execute(
            "SELECT ONo, PlannedStart FROM tblfinorder WHERE PlannedStart > '2000'"
        )
    }
    geliefert = {a.ono: a.start for a in ablieferungen(verbindung)}
    picks: dict[int, list] = {}
    for u in umsetzungen(verbindung):
        if u.start is not None and u.ende is not None:
            picks.setdefault(u.ono, []).append(u)
    nummern = sorted(picks.keys() & geliefert.keys() & angelegt.keys())
    produkte = {o: {(u.prod_ono, u.prod_opos) for u in picks[o]} for o in nummern}
    runden = []
    for drei in zip(nummern, nummern[1:], nummern[2:], strict=False):
        a, b, c = drei
        if [picks[o][0].wpno for o in drei] != [1, 2, 3]:
            continue
        if not produkte[a] == produkte[b] == produkte[c]:
            continue
        beginn = angelegt[a]
        # Alle Zeitpunkte der Runde; liegt dazwischen eine Stunde, stand das Labor still.
        zeiten = [t for o in drei for u in picks[o] for t in (u.start, u.ende)]
        zeiten = sorted([*zeiten, *(angelegt[o] for o in drei), *(geliefert[o] for o in drei)])
        laengste = max((y - x).total_seconds() for x, y in zip(zeiten, zeiten[1:], strict=False))
        runden.append(
            Runde(
                drei,
                beginn,
                len(produkte[a]),
                tuple((geliefert[o] - beginn).total_seconds() for o in drei),
                laengste > LABORPAUSE_AB_S,
            )
        )
    return runden


def verteilungen_ohne_tag(verbindung: sqlite3.Connection, tag: str) -> dict:
    """Zeitverteilungen ohne die Aufträge, die an ``tag`` angelegt wurden.

    ``verbindung`` muss eine beschreibbare Kopie sein; die Löschung wird zurückgerollt.
    """
    for tabelle in ("tblfinstepparameter", "tblfinstep", "tblfinorderpos", "tblfinorder"):
        verbindung.execute(
            f"DELETE FROM {tabelle} WHERE ONo IN "  # noqa: S608 - feste Tabellennamen
            "(SELECT ONo FROM _anlagetag WHERE tag = ?)",
            (tag,),
        )
    try:
        return leite_verteilungen_ab(verbindung)
    finally:
        verbindung.rollback()


def spiele_nach(
    runde: Runde, verteilungen: dict, szenario: dict[str, Any], anlage: dict[str, Any], laeufe: int
) -> list[tuple[float, ...]]:
    """Lieferzeitpunkte RASS1 bis RASS3 je Simulationslauf."""
    effektiv = mit_abweichungen(anlage, szenario["anlage_abweichungen"], szenario["name"])
    bedarf = tuple(Produktauftrag(nr, 0.0, 0.0) for nr in range(1, runde.produkte + 1))
    ergebnis = []
    for seed in range(1, laeufe + 1):
        dauern = dauerverlaeufe(szenario["zeiten"], seed, effektiv, len(bedarf), verteilungen)
        sim = Simulation(anlage, szenario, erzeuge("V0"), seed, bedarf, dauern=dauern)
        ergebnis.append(
            tuple(e.zeit_s for e in sim.laufe().ereignisse if e.ereignis == Ereignistyp.LIEFERUNG)
        )
    return ergebnis


def vergleiche(
    verbindung: sqlite3.Connection, szenario: dict[str, Any], anlage: dict[str, Any], laeufe: int
) -> list[dict[str, Any]]:
    """Je Runde und Station: echte Zeit, Mittel und 90-%-Bereich des Modells, Rang der echten."""
    kopie = sqlite3.connect(":memory:")
    verbindung.backup(kopie)
    kopie.execute(
        "CREATE TABLE _anlagetag AS SELECT ONo, substr(PlannedStart, 1, 10) AS tag FROM tblfinorder"
    )
    kopie.commit()
    je_tag: dict[str, dict] = {}
    zeilen = []
    for runde in versorgungsrunden(verbindung):
        if runde.laborpause:
            continue
        tag = runde.beginn.strftime("%Y-%m-%d")
        if tag not in je_tag:
            je_tag[tag] = verteilungen_ohne_tag(kopie, tag)
        simuliert = spiele_nach(runde, je_tag[tag], szenario, anlage, laeufe)
        for i, station in enumerate(STATIONEN):
            werte = sorted(lauf[i] for lauf in simuliert)
            echt = runde.lieferung_s[i]
            zeilen.append(
                {
                    "beginn": runde.beginn.strftime(_FORMAT),
                    "produkte": runde.produkte,
                    "station": station,
                    "echt_s": echt,
                    "modell_mittel_s": round(statistics.fmean(werte), 1),
                    "modell_q05_s": werte[int(0.05 * (laeufe - 1))],
                    "modell_q95_s": werte[round(0.95 * (laeufe - 1))],
                    "rang": sum(w <= echt for w in werte) / laeufe,
                }
            )
    return zeilen


def fasse_zusammen(zeilen: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Je Station: Mittel echt gegen Modell und Anteil der Runden im 90-%- und 50-%-Bereich."""
    ergebnis = []
    for station in STATIONEN:
        z = [zeile for zeile in zeilen if zeile["station"] == station]
        ergebnis.append(
            {
                "station": station,
                "runden": len(z),
                "echt_mittel_s": statistics.fmean(x["echt_s"] for x in z),
                "modell_mittel_s": statistics.fmean(x["modell_mittel_s"] for x in z),
                "echt_median_s": statistics.median(x["echt_s"] for x in z),
                "im_90_bereich": sum(0.05 <= x["rang"] <= 0.95 for x in z) / len(z),
                "im_50_bereich": sum(0.25 <= x["rang"] <= 0.75 for x in z) / len(z),
            }
        )
    return ergebnis


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m matsim.experimente.realitaetsabgleich",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--szenario", default="tagesbetrieb")
    parser.add_argument("--laeufe", type=int, default=200, help="Simulationsläufe je Runde")
    parser.add_argument("--ausgabe", type=Path, default=ERGEBNISSE / "realitaetsabgleich")
    args = parser.parse_args(argv)
    quelle = INTERIM / f"{SNAPSHOT}.sqlite"
    if not quelle.exists():
        raise SystemExit(f"{quelle} fehlt. Zuerst: python -m matsim.daten importiere")
    verbindung = sqlite3.connect(quelle)
    try:
        zeilen = vergleiche(verbindung, lade_alle()[args.szenario], lade_anlage(), args.laeufe)
        gesamt = len(versorgungsrunden(verbindung))
    finally:
        verbindung.close()
    zusammen = fasse_zusammen(zeilen)
    schreibe_csv(zeilen, args.ausgabe / "runden.csv")
    schreibe_csv(zusammen, args.ausgabe / "zusammenfassung.csv")
    tage = len({z["beginn"][:10] for z in zeilen})
    print(
        f"{zusammen[0]['runden']} von {gesamt} echten Runden an {tage} Tagen, "
        f"{args.laeufe} Läufe je Runde (ohne Runden mit Laborpause)"
    )
    print(f"{'Station':<9}{'echt':>8}{'Modell':>9}{'im 90-%-Bereich':>18}{'im 50-%-Bereich':>18}")
    for z in zusammen:
        print(
            f"{z['station']:<9}{z['echt_mittel_s']:>6.0f} s{z['modell_mittel_s']:>7.0f} s"
            f"{z['im_90_bereich']:>18.0%}{z['im_50_bereich']:>18.0%}"
        )
    print(f"\nTabellen: {args.ausgabe}")


if __name__ == "__main__":
    main()
