"""Versuche ausführen: ``python -m matsim.experimente <ziel>``.

Ziele:

* ``<szenario>`` (z. B. ``basis``): alle Verfahren und Seeds dieses Szenarios neu rechnen und
  unter ``results/<szenario>/`` ablegen.
* ``kalibrierung``: Parameterstudie für V2 bis V4 auf dem Szenario ``kalibrierung``, Auswahl nach
  dem festgelegten Kriterium (``matsim.experimente.kalibrierung``).
* ``validierung``: V0 gegen den Ablauf vom 09.11.2026.
* ``alle``: Kalibrierung, alle Abschluss-Szenarien, Validierung; schreibt zusätzlich die kleinen
  Ergebnistabellen nach ``data/processed/`` (versuchsplan.md, Abschnitt 7).

Ein Lauf mit Prüfverstoß wird gemeldet und führt zu Exitcode 1; seine Kennzahlen werden nicht
berichtet (kennzahlen.md, Abschnitt 4).
"""

from __future__ import annotations

import csv
import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from matsim.experimente.kalibrierung import RASTER, kalibrierungslaeufe, waehle
from matsim.experimente.runner import (
    UEBERSICHT,
    Laufergebnis,
    laufe_szenario,
    schreibe_uebersicht,
    uebersichtszeile,
)
from matsim.experimente.szenario import lade_alle
from matsim.experimente.validierung import validiere
from matsim.pfade import ERGEBNISSE, PROCESSED

TABELLEN = PROCESSED
HAUPTVERGLEICH = ("basis", "bedarfsspitze", "knappe_boxen", "knappe_uebergabeplaetze")
#: Kennzahlen für die Unsicherheitsangaben der Sensitivitätsanalyse.
SENSITIV = ("K1_transporte", "K4_mittel_s", "K5_mittel_s", "K8_verpasst", "laufzeit_s")
#: t-Quantile (zweiseitig 95 %) für kleine Stichproben; Index = Freiheitsgrade.
T_975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306,
         9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179, 14: 2.145, 19: 2.093, 29: 2.045}


def _t(freiheitsgrade: int) -> float:
    kleiner = [f for f in T_975 if f <= freiheitsgrade]
    return T_975[max(kleiner)] if kleiner else math.nan


def _runde(wert: Any) -> Any:
    return round(wert, 3) if isinstance(wert, float) else wert


def _schreibe_csv(pfad: Path, zeilen: list[dict[str, Any]]) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    with pfad.open("w", encoding="utf-8", newline="") as datei:
        schreiber = csv.DictWriter(datei, fieldnames=list(zeilen[0]), lineterminator="\n")
        schreiber.writeheader()
        for zeile in zeilen:
            schreiber.writerow({k: _runde(v) for k, v in zeile.items()})


def melde_verstoesse(ergebnisse: list[Laufergebnis]) -> int:
    fehler = [e for e in ergebnisse if not e.pruefbericht["bestanden"]]
    for e in fehler:
        print(f"  PRÜFVERSTOSS {e.szenario} {e.verfahren} seed {e.seed}: "
              f"{e.pruefbericht['anzahl_verstoesse']} Verstöße", file=sys.stderr)
    return len(fehler)


def sensitivitaet(ergebnisse: list[Laufergebnis]) -> list[dict[str, Any]]:
    """Mittelwert, Standardabweichung und gepaarter Vergleich je Seed gegen V0 (95-%-Intervall)."""
    werte: dict[tuple[str, str], dict[int, float]] = defaultdict(dict)
    for e in ergebnisse:
        zeile = uebersichtszeile(e)
        for kennzahl in SENSITIV:
            werte[(e.verfahren, kennzahl)][e.seed] = float(zeile[kennzahl])
    zeilen = []
    for (verfahren, kennzahl), je_seed in sorted(werte.items()):
        liste = list(je_seed.values())
        bezug = werte[("V0", kennzahl)]
        differenzen = [je_seed[s] - bezug[s] for s in je_seed if s in bezug]
        n = len(differenzen)
        mittel_diff = statistics.mean(differenzen) if differenzen else math.nan
        sd_diff = statistics.stdev(differenzen) if n > 1 else math.nan
        halb = _t(n - 1) * sd_diff / math.sqrt(n) if n > 1 else math.nan
        zeilen.append({
            "verfahren": verfahren,
            "kennzahl": kennzahl,
            "replikationen": len(liste),
            "mittel": statistics.mean(liste),
            "standardabweichung": statistics.stdev(liste) if len(liste) > 1 else math.nan,
            "min": min(liste),
            "max": max(liste),
            "differenz_zu_V0_mittel": mittel_diff,
            "differenz_zu_V0_ki95_unten": mittel_diff - halb,
            "differenz_zu_V0_ki95_oben": mittel_diff + halb,
            "seeds_besser_als_V0": sum(1 for d in differenzen if d < 0),
        })
    return zeilen


def kalibrieren(szenarien: dict[str, Any], wurzel: Path | None) -> dict[str, Any]:
    laeufe = kalibrierungslaeufe(szenarien["kalibrierung"])
    melde_verstoesse(laeufe)
    zeilen = [uebersichtszeile(lauf) for lauf in laeufe]
    wahl = {name: waehle(laeufe, name) for name in RASTER}
    if wurzel is not None:
        schreibe_uebersicht(zeilen, wurzel / "kalibrierung" / "uebersicht.csv")
    for name, w in wahl.items():
        print(f"  {name}: {w['zeile']['parameter']}  (K5 Ø {w['zeile']['K5_mittel_s']:.0f} s, "
              f"K1 {w['zeile']['K1_transporte']})")
    eingefroren = szenarien["basis"]["verfahren_parameter"]
    abweichend = [
        name for name, w in wahl.items()
        if json.loads(w["zeile"]["parameter"]) != eingefroren.get(name)
    ]
    if abweichend:
        print(f"  ACHTUNG: Szenario-Dateien weichen von der Wahl ab: {abweichend}", file=sys.stderr)
    return {"zeilen": zeilen, "wahl": wahl, "abweichend": abweichend}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__)
        return 2
    ziel = argv[0]
    szenarien = lade_alle()
    fehler = 0
    if ziel == "kalibrierung":
        return 1 if kalibrieren(szenarien, ERGEBNISSE)["abweichend"] else 0
    if ziel == "validierung":
        print(json.dumps(validiere(), ensure_ascii=False, indent=2, default=str))
        return 0
    if ziel in szenarien:
        ergebnisse = laufe_szenario(szenarien[ziel])
        print(f"{ziel}: {len(ergebnisse)} Läufe unter {ERGEBNISSE / ziel}")
        return 1 if melde_verstoesse(ergebnisse) else 0
    if ziel != "alle":
        print(f"Unbekanntes Ziel {ziel!r}; Szenarien: {', '.join(szenarien)}", file=sys.stderr)
        return 2

    print("Kalibrierung:")
    kalibrierung = kalibrieren(szenarien, ERGEBNISSE)
    fehler += len(kalibrierung["abweichend"])
    _schreibe_csv(TABELLEN / "ergebnisse_kalibrierung.csv", kalibrierung["zeilen"])

    haupt: list[dict[str, Any]] = []
    for name in HAUPTVERGLEICH:
        ergebnisse = laufe_szenario(szenarien[name])
        fehler += melde_verstoesse(ergebnisse)
        haupt += [uebersichtszeile(e) for e in ergebnisse]
        print(f"{name}: {len(ergebnisse)} Läufe")
    _schreibe_csv(TABELLEN / "ergebnisse_hauptvergleich.csv", haupt)

    unsicher = laufe_szenario(szenarien["unsicherheit"])
    fehler += melde_verstoesse(unsicher)
    _schreibe_csv(TABELLEN / "ergebnisse_sensitivitaet_laeufe.csv",
                  [uebersichtszeile(e) for e in unsicher])
    _schreibe_csv(TABELLEN / "ergebnisse_sensitivitaet.csv", sensitivitaet(unsicher))
    print(f"unsicherheit: {len(unsicher)} Läufe")

    validierung = validiere()
    _schreibe_csv(TABELLEN / "ergebnisse_validierung_0911.csv", validierung["zeilen"])
    print(f"validierung_0911: Reihenfolge gleich {validierung['reihenfolge_gleich']}, "
          f"eine Box je Station {validierung['eine_box_je_station']}")
    assert set(UEBERSICHT) <= set(haupt[0])
    return 1 if fehler else 0


if __name__ == "__main__":
    raise SystemExit(main())
