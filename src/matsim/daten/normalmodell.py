"""Zeitparameter für den Normalbetrieb aus einem abgeschlossenen MES-Snapshot."""

from __future__ import annotations

import argparse
import json
import sqlite3
import statistics
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from matsim.daten import materialpfad, zeiten
from matsim.daten.dump_import import dump_nach_sqlite
from matsim.pfade import PROCESSED

PROFIL = PROCESSED / "normalmodell.json"
REFERENZTAG = "2026-11-09"


def trainingsauftraege(db: sqlite3.Connection) -> tuple[dict[int, int], set[int]]:
    """Keine Teilchargen rekonstruieren: Alle Positionen und Pick-Verweise müssen passen."""
    gueltig = {
        nr
        for (nr,) in db.execute(
            """
            SELECT o.ONo FROM tblfinorder o
            WHERE o.State = 100 AND datetime(o.End) > datetime(o.Start)
              AND date(o.Start) = date(o.End) AND date(o.Start) < ?
              AND NOT EXISTS (
                SELECT 1 FROM tblfinorderpos p WHERE p.ONo = o.ONo AND
                (p.State IS NOT 100 OR p.Error IS NOT 0 OR datetime(p.Start) IS NULL
                 OR datetime(p.End) IS NULL OR p.End < p.Start
                 OR NOT EXISTS (SELECT 1 FROM tblfinstep s WHERE s.ONo=p.ONo AND s.OPos=p.OPos)
                 OR date(p.Start) <> date(o.Start) OR date(p.End) <> date(o.End)))
              AND NOT EXISTS (
                SELECT 1 FROM tblfinstep s WHERE s.ONo = o.ONo AND
                (s.ErrorRetVal IS NOT 0 OR datetime(s.Start) IS NULL OR datetime(s.End) IS NULL
                 OR s.End < s.Start OR date(s.Start) <> date(o.Start) OR date(s.End) <> date(o.End)))
            """,
            (REFERENZTAG,),
        )
    }
    positionen = defaultdict(dict)
    for nr, pos, plan in db.execute("SELECT ONo, OPos, WPNo FROM tblfinorderpos"):
        if nr in gueltig:
            positionen[nr][pos] = plan
    produkte = {nr: len(pos) for nr, pos in positionen.items() if set(pos.values()) == {1000}}
    picks = defaultdict(list)
    montage = set(
        db.execute(
            "SELECT ONo,OPos,StepNo FROM tblfinstep WHERE WPNo=1000 AND OpNo IN (323,324,325)"
        )
    )
    for u in materialpfad.umsetzungen(db):
        picks[u.ono].append(u)
    chargen = {
        nr
        for nr, teile in picks.items()
        if nr in positionen
        and len(set(positionen[nr].values())) == 1
        and set(positionen[nr].values()) <= {1, 2, 3}
        and len({u.zielbox for u in teile}) == 1
        and len(teile) == len(positionen[nr])
        and {u.opos for u in teile} == positionen[nr].keys()
        and all(
            u.prod_ono in produkte
            and u.prod_opos in positionen[u.prod_ono]
            and (u.prod_ono, u.prod_opos, u.prod_stepno) in montage
            for u in teile
        )
    }
    return produkte, chargen


def _restzeiten(db: sqlite3.Connection, station: str) -> list[float]:
    """Stationsbelegung abzüglich der Montagezeiten desselben Werkstücks."""
    op, res, _ = zeiten.MONTAGE[station]
    werte = []
    for start, ende, montage in db.execute(
        """SELECT MIN(Start), MAX(End),
                  SUM(CASE WHEN OpNo=? THEN strftime('%s',End)-strftime('%s',Start) ELSE 0 END)
           FROM tblfinstep WHERE ResourceID=? GROUP BY ONo,OPos
           HAVING SUM(OpNo=?)=? AND SUM(OpNo=320)=1 AND SUM(OpNo=321)=1""",
        (op, res, op, len(zeiten.MATERIALSATZ_WPNO_1000[station])),
    ):
        rest = zeiten._sekunden(start, ende) - montage
        if rest > 0:
            werte.append(rest)
    return werte


def _parameter(v: zeiten.Zeitverteilung) -> dict:
    positiv = [x for x in v.werte if x > 0]
    if len(positiv) < 2 or min(v.werte) < 0 or statistics.stdev(positiv) == 0:
        raise ValueError(f"{v.name}: keine belastbare positive Streuung")
    return dict(
        quelle=v.quelle,
        n_roh=v.n_roh,
        n=len(v.werte),
        nullen=v.werte.count(0),
        mittel_s=statistics.mean(positiv),
        sigma_s=statistics.stdev(positiv),
        median_s=v.median,
        p90_s=v.q90,
    )


def normalprofil(quelle: sqlite3.Connection) -> dict:
    """Filter nur auf einer privaten Speicherkopie anwenden, nie auf der Quelldatenbank."""
    produkte, chargen = trainingsauftraege(quelle)
    if not produkte or not chargen:
        raise ValueError("Keine vollständigen Standardaufträge und zugehörigen Chargen")
    with closing(sqlite3.connect(":memory:")) as db:
        quelle.backup(db)
        db.execute("CREATE TEMP TABLE auswahl (ONo INTEGER PRIMARY KEY)")
        db.executemany("INSERT INTO auswahl VALUES (?)", ((n,) for n in produkte.keys() | chargen))
        db.execute(
            "CREATE TEMP VIEW tblfinstep AS SELECT * FROM main.tblfinstep JOIN auswahl USING(ONo)"
        )
        verteilungen = zeiten.leite_verteilungen_ab(db)
        abstaende = [
            zeiten._sekunden(ende, start)
            for ende, start in db.execute(
                """SELECT vorher, Start FROM (
                       SELECT Start, LAG(End) OVER (PARTITION BY ONo ORDER BY Start) AS vorher
                       FROM tblfinstep WHERE OpNo=212 AND WPNo=1000 AND ResourceID=1
                   ) WHERE Start >= vorher"""
            )
        ]
        name = "werkstueckumlauf.positionspause_s"
        verteilungen[name] = zeiten.bereinige(
            name, "Ende Auslagerung bis nächste Auslagerung desselben Auftrags", abstaende
        )
        for station in zeiten.MONTAGE:
            del verteilungen[f"stationen.{station}.belegung_je_werkstueck_s"]
            name = f"stationen.{station}.rest_s"
            verteilungen[name] = zeiten.bereinige(
                name, "Stationsbelegung minus eigene Montageschritte", _restzeiten(db, station)
            )
        nachlauf = [
            zeiten._sekunden(ende, fertig)
            for ende, fertig in db.execute(
                """SELECT MAX(s.End),p.End FROM tblfinstep s
                   JOIN tblfinorderpos p USING(ONo,OPos)
                   WHERE s.ResourceID=6 AND s.WPNo=1000 AND s.OpNo=321
                   GROUP BY s.ONo,s.OPos HAVING p.End > MAX(s.End)"""
            )
        ]
        name = "werkstueckumlauf.nachlauf_s"
        verteilungen[name] = zeiten.bereinige(name, "Ende RASS3 bis Positionsende", nachlauf)
    ungenutzt = {
        "fahrzeuge.hintransport_s",
        "kommissionierplatz.quellboxen_je_auftrag",
        "kommissionierplatz.quellboxwechsel_s",
        "werkstueckumlauf.einlagern_s",
    }
    return dict(
        training_vor=REFERENZTAG,
        auftraege=len(produkte),
        produkte=sum(produkte.values()),
        auftragsgroessen={str(k): v for k, v in sorted(Counter(produkte.values()).items())},
        chargen=len(chargen),
        zeiten={k: _parameter(v) for k, v in sorted(verteilungen.items()) if k not in ungenutzt},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--ausgabe", type=Path, default=PROFIL)
    args = parser.parse_args()
    if args.ausgabe.resolve() == args.snapshot.resolve() or args.ausgabe.suffix != ".json":
        parser.error("Als Ausgabe eine separate JSON-Datei wählen")
    with TemporaryDirectory() as tmp:
        snapshot = args.snapshot.resolve(strict=True)
        if snapshot.suffix.lower() == ".sql":
            snapshot = Path(tmp) / "mes.sqlite"
            dump_nach_sqlite(args.snapshot, snapshot)
        with closing(sqlite3.connect(snapshot.as_uri() + "?mode=ro", uri=True)) as db:
            profil = normalprofil(db)
    args.ausgabe.write_text(
        json.dumps(profil, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
