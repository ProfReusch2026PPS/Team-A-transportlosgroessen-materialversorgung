"""Gepaarte Simulationsläufe: ``python -m matsim.experimente.runner basis unsicherheit``."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Any, TypedDict

from matsim.experimente.szenario import lade_alle, pruefe_szenario
from matsim.kennzahlen import kennzahlen, pruefung
from matsim.kennzahlen.ereignisprotokoll import lade_csv
from matsim.modell.anlage import lade_anlage, mit_abweichungen
from matsim.modell.simulation import Simulation
from matsim.modell.typen import Produktauftrag
from matsim.modell.verlauf import bedarfsverlauf, dauerverlaeufe
from matsim.pfade import ERGEBNISSE
from matsim.regeln.verfahren import erzeuge


class Verlaeufe(TypedDict):
    bedarf: tuple[Produktauftrag, ...]
    dauern: dict[str, tuple[float, ...]]


def erzeuge_verlaeufe(
    szenario: dict[str, Any], seed: int, anlage: dict[str, Any] | None = None
) -> Verlaeufe:
    """Erzeugt Aufträge und empirische Folgen; der Normalbetrieb zieht zur Laufzeit."""
    plan = bedarfsverlauf(szenario["bedarf"], seed)
    effektiv = mit_abweichungen(
        anlage if anlage is not None else lade_anlage(),
        szenario.get("anlage_abweichungen") or {},
        szenario["name"],
    )
    return {"bedarf": plan, "dauern": dauerverlaeufe(szenario["zeiten"], seed, effektiv, len(plan))}


def ergebnisordner(szenario: str, verfahren: str, seed: int, wurzel: Path = ERGEBNISSE) -> Path:
    """Ablageort eines Laufs: ``results/<szenario>/<verfahren>/seed_<seed>/``."""
    return wurzel / szenario / verfahren / f"seed_{seed}"


def _schreibe_json(pfad: Path, daten: object) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(
        json.dumps(daten, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


def laufe_szenario(
    szenario: dict[str, Any], anlage: dict[str, Any], *, wurzel: Path = ERGEBNISSE
) -> list[Path]:
    """Führt alle Verfahren/Seeds aus; unabhängige Prüfung und Kennzahlen lesen die gespeicherte CSV.

    Geteilte Eingaben liegen in ``<szenario>/verlaeufe/seed_<seed>.json``. Eine Verletzung
    wird im Prüfbericht des Laufs festgehalten und nicht als erfolgreiche Messung ausgegeben.
    """
    pruefe_szenario(szenario)
    name = szenario["name"]
    if szenario["zeiten"]["modus"] == "normal":
        (wurzel / name).mkdir(parents=True, exist_ok=False)
    ordner = []
    fehler = []
    for seed in szenario["replikationen"]["seeds"]:
        verlauf = erzeuge_verlaeufe(szenario, seed, anlage)
        _schreibe_json(
            wurzel / name / "verlaeufe" / f"seed_{seed}.json",
            {
                "szenario": name,
                "seed": seed,
                "bedarf": [asdict(a) for a in verlauf["bedarf"]],
                "dauern": verlauf["dauern"],
            },
        )
        for verfahren in szenario["verfahren"]:
            ziel = ergebnisordner(name, verfahren, seed, wurzel)
            parameter = (szenario.get("verfahren_parameter") or {}).get(verfahren, {})
            sim = Simulation(
                anlage,
                szenario,
                erzeuge(verfahren, **parameter),
                seed,
                verlauf=verlauf["bedarf"],
                dauern=verlauf["dauern"],
            )
            datei = ziel / "ereignisse.csv"
            sim.laufe().speichere_csv(datei)
            protokoll = lade_csv(datei)
            verstoesse = pruefung.pruefe_protokoll(protokoll, sim.anlage)
            _schreibe_json(
                ziel / "pruefbericht.json",
                {
                    "szenario": name,
                    "verfahren": verfahren,
                    "parameter": parameter,
                    "seed": seed,
                    "gueltig": not verstoesse,
                    "verstoesse": [asdict(v) for v in verstoesse],
                    "laufende": protokoll[-1].zustand_neu,
                    "laufzeit_s": protokoll[-1].zeit_s,
                    "letzter_fortschritt_s": sim.letzter_fortschritt_s,
                },
            )
            if verstoesse:
                fehler.append(ziel)
                (ziel / "kennzahlen.json").unlink(missing_ok=True)
            else:
                _schreibe_json(
                    ziel / "kennzahlen.json",
                    kennzahlen.berechne_kennzahlen(
                        protokoll,
                        sim.anlage,
                        einschwingphase_s=szenario["laufzeit"]["einschwingphase_s"],
                    ),
                )
            ordner.append(ziel)
    if fehler:
        raise ValueError(f"Prüfverstöße; siehe pruefbericht.json in: {', '.join(map(str, fehler))}")
    return ordner


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("szenarien", nargs="+", help="Szenarionamen aus config/szenarien")
    parser.add_argument(
        "--ausgabe", type=Path, default=ERGEBNISSE, help="Wurzel der Ergebnisablage"
    )
    args = parser.parse_args(argv)
    szenarien = lade_alle()
    unbekannt = set(args.szenarien) - szenarien.keys()
    if unbekannt:
        parser.error(f"Unbekannte Szenarien: {sorted(unbekannt)}; verfügbar: {sorted(szenarien)}")
    anlage = lade_anlage()
    for name in args.szenarien:
        pfade = laufe_szenario(szenarien[name], anlage, wurzel=args.ausgabe)
        print(f"{name}: {len(pfade)} geprüfte Läufe unter {args.ausgabe / name}")


if __name__ == "__main__":
    main()
