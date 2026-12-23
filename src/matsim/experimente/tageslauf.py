"""Tagesläufe und Testreihen: Wie viele Produkte je Schicht, wo ist der Engpass?

Beispiele::

    python -m matsim.experimente.tageslauf tagesbetrieb
    python -m matsim.experimente.tageslauf tagesbetrieb --seeds 20
    python -m matsim.experimente.tageslauf --reihe stellschrauben

Eine Testreihe (``config/testreihen/<name>.yaml``) nennt ein Grundszenario und Varianten. Jede
Variante ändert nur, was in ihr steht; alles andere bleibt wie im Grundszenario. ``gemeinsam``
gilt für alle Varianten. Gleiche Seeds bedeuten gleiche Aufträge und Messwerte, die Varianten sind
also paarweise vergleichbar.
"""

from __future__ import annotations

import argparse
import copy
import csv
import statistics
from collections import Counter
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

import yaml

from matsim.experimente.runner import erzeuge_verlaeufe
from matsim.experimente.szenario import SzenarioFehler, lade_alle, pruefe_szenario
from matsim.kennzahlen.pruefung import pruefe_protokoll
from matsim.kennzahlen.tageskennzahlen import tageskennzahlen
from matsim.modell.anlage import lade_anlage
from matsim.modell.simulation import Simulation
from matsim.pfade import ERGEBNISSE, SZENARIEN
from matsim.regeln.verfahren import erzeuge

TESTREIHEN = SZENARIEN.parent / "testreihen"
#: Abschnitte einer Variante -> Abschnitt des Szenarios.
_ABSCHNITTE = {
    "anlage": "anlage_abweichungen",
    "bedarf": "bedarf",
    "zeiten": "zeiten",
    "laufzeit": "laufzeit",
    "verfahren_parameter": "verfahren_parameter",
}


def laufe_tag(
    szenario: dict[str, Any], anlage: dict[str, Any], verfahren: str, seed: int
) -> dict[str, Any]:
    """Eine Schicht mit einem Verfahren; das Protokoll wird wie im Runner unabhängig geprüft."""
    verlauf = erzeuge_verlaeufe(szenario, seed, anlage)
    parameter = (szenario.get("verfahren_parameter") or {}).get(verfahren, {})
    sim = Simulation(
        anlage,
        szenario,
        erzeuge(verfahren, **parameter),
        seed,
        verlauf=verlauf["bedarf"],
        dauern=verlauf["dauern"],
    )
    protokoll = sim.laufe().ereignisse
    if verstoesse := pruefe_protokoll(protokoll, sim.anlage):
        raise ValueError(f"{szenario['name']}, {verfahren}, Seed {seed}: {verstoesse[:3]}")
    return tageskennzahlen(protokoll, sim.anlage, szenario["laufzeit"]["max_laufzeit_s"])


def mit_variante(szenario: dict[str, Any], variante: dict[str, Any]) -> dict[str, Any]:
    """Kopie des Szenarios mit den Änderungen einer Variante."""
    unbekannt = set(variante) - set(_ABSCHNITTE) - {"name"}
    if unbekannt:
        raise SzenarioFehler(f"Variante {variante.get('name')}: unbekannt {sorted(unbekannt)}")
    neu = copy.deepcopy(szenario)
    for abschnitt, ziel in _ABSCHNITTE.items():
        for schluessel, wert in (variante.get(abschnitt) or {}).items():
            neu.setdefault(ziel, {})[schluessel] = wert
    # Ein kürzerer oder längerer Tag begrenzt auch den zufälligen Auftragseingang.
    if "max_laufzeit_s" in (variante.get("laufzeit") or {}) and "bis_s" in neu["bedarf"]:
        neu["bedarf"]["bis_s"] = neu["laufzeit"]["max_laufzeit_s"]
    pruefe_szenario(neu)
    return neu


def fasse_zusammen(laeufe: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Mittelwerte über alle Seeds; für die Produkte zusätzlich Streuung und 90-%-Bereich."""
    fertig = sorted(lauf["produkte_fertig"] for lauf in laeufe)
    n = len(fertig)

    def mittel(name: str) -> float:
        werte = [lauf[name] for lauf in laeufe if lauf[name] is not None]
        return statistics.fmean(werte) if werte else float("nan")

    engpass, haeufig = Counter(lauf["engpass"] for lauf in laeufe).most_common(1)[0]
    return {
        "laeufe": n,
        "eingegangen": mittel("produkte_eingegangen"),
        "fertig_mittel": statistics.fmean(fertig),
        "fertig_std": statistics.stdev(fertig) if n > 1 else 0.0,
        "fertig_q05": fertig[int(0.05 * (n - 1))],
        "fertig_q95": fertig[round(0.95 * (n - 1))],
        "durchlaufzeit_min": mittel("durchlaufzeit_mittel_s") / 60,
        "durchlaufzeit_p90_min": mittel("durchlaufzeit_p90_s") / 60,
        "bestand": mittel("bestand_mittel"),
        **{
            f"auslastung_{r}": statistics.fmean(lauf["auslastung"][r] for lauf in laeufe)
            for r in laeufe[0]["auslastung"]
        },
        "engpass": engpass,
        "engpass_anteil": haeufig / n,
    }


def schreibe_csv(zeilen: Iterable[dict[str, Any]], pfad: Path) -> None:
    zeilen = list(zeilen)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    with pfad.open("w", encoding="utf-8", newline="") as datei:
        schreiber = csv.DictWriter(datei, fieldnames=list(zeilen[0]), lineterminator="\n")
        schreiber.writeheader()
        schreiber.writerows(zeilen)


def werte_aus(
    faelle: Sequence[tuple[str, dict[str, Any]]],
    anlage: dict[str, Any],
    verfahren: Sequence[str] | None = None,
    seeds: Sequence[int] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Alle Fälle mit allen Verfahren und Seeds; liefert (Einzelläufe, Zusammenfassung)."""
    einzeln, zusammen = [], []
    for name, szenario in faelle:
        for v in verfahren or szenario["verfahren"]:
            tage = []
            for seed in seeds or szenario["replikationen"]["seeds"]:
                tag = laufe_tag(szenario, anlage, v, seed)
                tage.append(tag)
                flach = {k: w for k, w in tag.items() if k != "auslastung"}
                flach |= {f"auslastung_{r}": w for r, w in tag["auslastung"].items()}
                einzeln.append({"fall": name, "verfahren": v, "seed": seed, **flach})
            zusammen.append({"fall": name, "verfahren": v, **fasse_zusammen(tage)})
    return einzeln, zusammen


def drucke(zusammen: Sequence[dict[str, Any]]) -> None:
    breite = max(12, *(len(z["fall"]) for z in zusammen)) + 2
    print(
        f"{'Fall':<{breite}}{'Verf.':<7}{'fertig je Schicht':>19}{'(90 %)':>10}{'Aufträge':>10}"
        f"{'Durchlauf':>11}{'Bestand':>9}{'Komm.':>7}{'Robot.':>8}{'RASS1':>7}  Engpass"
    )
    for z in zusammen:
        bereich = f"{z['fertig_q05']}-{z['fertig_q95']}"
        print(
            f"{z['fall']:<{breite}}{z['verfahren']:<7}"
            f"{z['fertig_mittel']:>11.1f} ± {z['fertig_std']:<5.1f}{bereich:>10}"
            f"{z['eingegangen']:>10.1f}{z['durchlaufzeit_min']:>7.0f} min{z['bestand']:>9.1f}"
            f"{z['auslastung_Kommissionierplatz']:>7.0%}{z['auslastung_Robotinos']:>8.0%}"
            f"{z['auslastung_RASS1']:>7.0%}  {z['engpass']} ({z['engpass_anteil']:.0%})"
        )


def lade_testreihe(name: str) -> dict[str, Any]:
    pfad = TESTREIHEN / f"{name}.yaml"
    if not pfad.exists():
        vorhanden = ", ".join(sorted(p.stem for p in TESTREIHEN.glob("*.yaml")))
        raise SystemExit(f"{pfad} fehlt; vorhanden: {vorhanden}")
    return yaml.safe_load(pfad.read_text(encoding="utf-8"))


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m matsim.experimente.tageslauf",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("szenarien", nargs="*", help="Szenarien aus config/szenarien")
    parser.add_argument("--reihe", help="Testreihe aus config/testreihen")
    parser.add_argument("--seeds", type=int, help="nur die ersten N Seeds des Szenarios")
    parser.add_argument("--ausgabe", type=Path, default=ERGEBNISSE / "tageslauf")
    args = parser.parse_args(argv)
    if bool(args.szenarien) == bool(args.reihe):
        parser.error("Entweder Szenarien oder --reihe angeben")
    alle = lade_alle()
    gesucht = args.szenarien
    if args.reihe:
        reihe = lade_testreihe(args.reihe)
        gesucht = [reihe["szenario"]]
    if unbekannt := set(gesucht) - alle.keys():
        parser.error(f"Unbekannte Szenarien: {sorted(unbekannt)}; verfügbar: {sorted(alle)}")
    verfahren = None
    if args.reihe:
        grund = alle[reihe["szenario"]]
        if "gemeinsam" in reihe:
            grund = mit_variante(grund, reihe["gemeinsam"])
        faelle = [(v["name"], mit_variante(grund, v)) for v in reihe["varianten"]]
        verfahren = reihe.get("verfahren")
    else:
        faelle = [(name, alle[name]) for name in gesucht]
    seeds = faelle[0][1]["replikationen"]["seeds"][: args.seeds] if args.seeds else None
    einzeln, zusammen = werte_aus(faelle, lade_anlage(), verfahren, seeds)
    ziel = args.ausgabe / (args.reihe or "_".join(args.szenarien))
    schreibe_csv(einzeln, ziel / "laeufe.csv")
    schreibe_csv(zusammen, ziel / "zusammenfassung.csv")
    drucke(zusammen)
    print(f"\nTabellen: {ziel}")


if __name__ == "__main__":
    main()
