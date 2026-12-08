"""Szenario-Runner (AP5).

Jedes Verfahren läuft in jedem Szenario mit denselben Seeds und denselben vorab erzeugten
Eingangs- und Dauerverläufen. Zwischen den Läufen eines Vergleichs ändern sich nur das
Verfahren und die ausgewiesenen Parameter.

Aufruf (ein Befehl erzeugt alle Läufe eines Szenarios neu)::

    python -m matsim.experimente basis
    python -m matsim.experimente alle

Ablage je Lauf: ``results/<szenario>/<verfahren>/seed_<seed>/`` mit ``ereignisse.csv``,
``kennzahlen.json`` und ``pruefbericht.json``; je Szenario zusätzlich ``verlauf_seed_<seed>.json``
und ``uebersicht.csv``.
"""

from __future__ import annotations

import csv
import json
import random
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from matsim.daten.zeiten import lade_verteilungen
from matsim.kennzahlen.ereignisprotokoll import Ereignis
from matsim.kennzahlen.kennzahlen import berechne_kennzahlen
from matsim.kennzahlen.pruefung import pruefe_protokoll
from matsim.modell.anlage import lade_anlage, mit_abweichungen, wert
from matsim.modell.typen import Produktauftrag
from matsim.pfade import ERGEBNISSE

#: Länge der vorab erzeugten Dauerfolge je verteiltem Parameter. Reicht für jeden Lauf der
#: Szenarien (höchstens rund 60 Chargen bzw. 150 Teile); längere Läufe ziehen aus demselben
#: Strom weiter, die ersten Werte bleiben gleich.
DAUERFOLGE_LAENGE = 500


def dauerstrom(seed: int, pfad: str) -> random.Random:
    """Zufallsstrom je Parameter, identisch mit ``Simulation._strom`` (Bauplan, Abschnitt 4)."""
    return random.Random(f"{seed}/{pfad}")


def _bedarfszeiten(bedarf: Mapping[str, Any]) -> list[float]:
    """Bedarfseingänge in Sekunden nach dem Bedarfsmuster des Szenarios.

    ``gleichmaessig``: Produkt k kommt bei (k − 1) × ``zwischenankunft_s``.
    ``spitze``: wie ``gleichmaessig``, zusätzlich ``spitze.produkte`` Produkte ab
    ``spitze.beginn_s`` im Abstand ``spitze.zwischenankunft_s`` (A-22: die Spitze kommt
    hinzu, sie ersetzt keine Grundlast).
    """
    produkte = int(bedarf["produkte"])
    takt = float(bedarf["zwischenankunft_s"])
    if produkte < 1 or takt < 0:
        raise ValueError("bedarf.produkte muss ≥ 1 und zwischenankunft_s ≥ 0 sein")
    zeiten = [k * takt for k in range(produkte)]
    if bedarf["muster"] == "spitze":
        spitze = bedarf["spitze"]
        beginn, anzahl = float(spitze["beginn_s"]), int(spitze["produkte"])
        abstand = float(spitze["zwischenankunft_s"])
        if beginn < 0 or anzahl < 1 or abstand < 0:
            raise ValueError("bedarf.spitze: beginn_s ≥ 0, produkte ≥ 1, zwischenankunft_s ≥ 0")
        zeiten += [beginn + i * abstand for i in range(anzahl)]
    elif bedarf["muster"] != "gleichmaessig":
        raise ValueError(f"Bedarfsmuster {bedarf['muster']!r} unbekannt")
    return sorted(zeiten)


def erzeuge_verlaeufe(szenario: dict[str, Any], seed: int) -> dict[str, Any]:
    """Erzeugt Bedarfseingänge und Dauern eines Laufs vorab, unabhängig vom Verfahren.

    Rückgabe:

    * ``auftraege``: Produktaufträge in Eingangsfolge, Nummer 1, 2, …; Freigabe gleich
      Bedarfseingang (A-16, Versuchsplan Punkt 2).
    * ``dauern``: je verteiltem Parameter (nur ``zeiten.modus: verteilung``) die ersten
      ``DAUERFOLGE_LAENGE`` Werte aus dem Strom ``"<seed>/<pfad>"``. Die Simulation zieht den
      n-ten Wert eines Parameters aus genau diesem Strom; alle Verfahren sehen dieselbe Folge.
      Im Hauptvergleich (feste Dauern) ist ``dauern`` leer.
    """
    auftraege = tuple(
        Produktauftrag(nr, t, t) for nr, t in enumerate(_bedarfszeiten(szenario["bedarf"]), 1)
    )
    dauern: dict[str, tuple[float, ...]] = {}
    zeiten = szenario.get("zeiten") or {}
    if zeiten.get("modus") == "verteilung":
        verteilungen = lade_verteilungen()
        for pfad in zeiten.get("verteilt", []):
            strom = dauerstrom(seed, pfad)
            dauern[pfad] = tuple(
                float(verteilungen[pfad].ziehe(strom)) for _ in range(DAUERFOLGE_LAENGE)
            )
    return {"szenario": szenario["name"], "seed": seed, "auftraege": auftraege, "dauern": dauern}


def ergebnisordner(szenario: str, verfahren: str, seed: int, wurzel: Path = ERGEBNISSE) -> Path:
    """Ablageort eines Laufs: ``results/<szenario>/<verfahren>/seed_<seed>/``."""
    return wurzel / szenario / verfahren / f"seed_{seed}"


@dataclass(frozen=True)
class Laufergebnis:
    """Ergebnis eines Laufs: ein Szenario, ein Verfahren mit Parametern, ein Seed."""

    szenario: str
    verfahren: str
    parameter: dict[str, Any]
    seed: int
    ereignisse: tuple[Ereignis, ...]
    kennzahlen: dict[str, Any]
    pruefbericht: dict[str, Any]


def auswertungsanlage(anlage: dict[str, Any], szenario: dict[str, Any]) -> dict[str, Any]:
    """Anlage mit den Abweichungen des Szenarios; Grundlage für Kennzahlen und Prüfung."""
    return mit_abweichungen(anlage, szenario.get("anlage_abweichungen") or {}, szenario["name"])


def pruef_und_kennzahlbasis(anlage_szenario: dict[str, Any]) -> dict[str, Any]:
    """Was Prüfung und Kennzahlen über die Anlage wissen dürfen (keine Simulationsinterna)."""
    stationen = list(anlage_szenario["stationen"])
    return {
        "box_positionen": wert(anlage_szenario, "box.positionen"),
        "anfangsbestand": {
            int(pno): wert(anlage_szenario, f"materiallager.anfangsbestand.{pno}")
            for pno in anlage_szenario["materiallager"]["anfangsbestand"]
        },
        "kapazitaeten": {
            "kommissionierplatz": wert(anlage_szenario, "kommissionierplatz.gleichzeitige_chargen"),
            "fahrzeuge": wert(anlage_szenario, "fahrzeuge.anzahl"),
            "boxen": wert(anlage_szenario, "box.transportboxen_frei"),
            "uebergabeplaetze": {
                s: wert(anlage_szenario, f"stationen.{s}.uebergabeplaetze") for s in stationen
            },
        },
        "stationen": stationen,
    }


def laufe_einmal(
    anlage: dict[str, Any],
    szenario: dict[str, Any],
    verfahren: str,
    parameter: Mapping[str, Any],
    seed: int,
    verlauf: Mapping[str, Any] | None = None,
) -> Laufergebnis:
    """Ein Lauf: Simulation, danach Kennzahlen und Prüfung nur aus dem Protokoll."""
    from matsim.modell.simulation import Simulation  # Simulation nutzt erzeuge_verlaeufe
    from matsim.regeln.verfahren import erzeuge

    verlauf = verlauf if verlauf is not None else erzeuge_verlaeufe(szenario, seed)
    simulation = Simulation(
        anlage, szenario, erzeuge(verfahren, **dict(parameter)), seed, verlauf["auftraege"]
    )
    ereignisse = tuple(simulation.laufe().ereignisse)
    basis = pruef_und_kennzahlbasis(auswertungsanlage(anlage, szenario))
    verstoesse = pruefe_protokoll(ereignisse, basis)
    pruefbericht = {
        "verstoesse": [asdict(v) for v in verstoesse],
        "anzahl_verstoesse": len(verstoesse),
        "bestanden": not verstoesse,
    }
    kennzahlen = berechne_kennzahlen(
        ereignisse,
        box_positionen=basis["box_positionen"],
        stationen=basis["stationen"],
        einschwingphase_s=float(szenario["laufzeit"].get("einschwingphase_s", 0)),
    )
    return Laufergebnis(
        szenario["name"], verfahren, dict(parameter), seed, ereignisse, kennzahlen, pruefbericht
    )


def _schreibe_json(pfad: Path, daten: Any) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(
        json.dumps(daten, ensure_ascii=False, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8",
    )


def speichere_lauf(ergebnis: Laufergebnis, ordner: Path) -> None:
    """Legt Protokoll, Kennzahlen und Prüfbericht eines Laufs ab."""
    from matsim.kennzahlen.ereignisprotokoll import Ereignisprotokoll

    protokoll = Ereignisprotokoll()
    protokoll.ereignisse.extend(ergebnis.ereignisse)
    protokoll.speichere_csv(ordner / "ereignisse.csv")
    kopf = {
        "szenario": ergebnis.szenario,
        "verfahren": ergebnis.verfahren,
        "parameter": ergebnis.parameter,
        "seed": ergebnis.seed,
    }
    _schreibe_json(ordner / "kennzahlen.json", {**kopf, **ergebnis.kennzahlen})
    _schreibe_json(ordner / "pruefbericht.json", {**kopf, **ergebnis.pruefbericht})


def _verlauf_als_json(verlauf: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "szenario": verlauf["szenario"],
        "seed": verlauf["seed"],
        "auftraege": [asdict(a) for a in verlauf["auftraege"]],
        "dauern": {pfad: list(werte) for pfad, werte in verlauf["dauern"].items()},
    }


#: Spalten der Übersichtstabelle je Szenario (eine Zeile je Lauf).
UEBERSICHT = (
    "szenario", "verfahren", "parameter", "seed", "pruefung_bestanden", "endgrund",
    "laufzeit_s", "montiert", "offener_restbedarf", "K1_transporte", "K2_fahrzeugbelegung_s",
    "K3_boxauslastung", "K4_mittel_s", "K4_p90_s", "K5_mittel_s", "K5_summe_s", "K5_verzoegert",
    "K8_verpasst", "K9_stillstand_material_s", "K7_buendelung_s", "K7_bestand_s", "K7_box_s",
    "K7_kommissionierung_s", "K7_transport_s", "K7_stationskapazitaet_s",
)


def uebersichtszeile(ergebnis: Laufergebnis) -> dict[str, Any]:
    """Kompakte Zeile für Tabellen; alle Werte stammen aus ``kennzahlen`` und ``pruefbericht``."""
    k = ergebnis.kennzahlen
    summe7 = k["K7_wartezeit_zerlegung"]["summe_je_ursache_s"]
    return {
        "szenario": ergebnis.szenario,
        "verfahren": ergebnis.verfahren,
        "parameter": json.dumps(ergebnis.parameter, sort_keys=True),
        "seed": ergebnis.seed,
        "pruefung_bestanden": ergebnis.pruefbericht["bestanden"],
        "endgrund": k["lauf"]["endgrund"],
        "laufzeit_s": k["lauf"]["laufzeit_s"],
        "montiert": k["lauf"]["montiert"],
        "offener_restbedarf": k["K6_offener_restbedarf"]["anzahl"],
        "K1_transporte": k["K1_transportzahl"]["hintransporte"],
        "K2_fahrzeugbelegung_s": k["K2_fahrzeugbelegungszeit_s"]["gesamt"],
        "K3_boxauslastung": k["K3_boxauslastung"]["mittel"],
        "K4_mittel_s": k["K4_zeit_bis_materialbereitstellung_s"]["gesamt"]["mittel"],
        "K4_p90_s": k["K4_zeit_bis_materialbereitstellung_s"]["gesamt"]["p90"],
        "K5_mittel_s": k["K5_materialbedingte_montageverzoegerung_s"]["mittel"],
        "K5_summe_s": k["K5_materialbedingte_montageverzoegerung_s"]["summe"],
        "K5_verzoegert": k["K5_materialbedingte_montageverzoegerung_s"]["anzahl_verzoegert"],
        "K8_verpasst": k["K8_verpasste_bearbeitungsmoeglichkeiten"]["gesamt"],
        "K9_stillstand_material_s": k["K9_stationsstillstand_s"]["materialbedingt_gesamt"],
        **{f"K7_{ursache}_s": summe7.get(ursache, 0.0) for ursache in (
            "buendelung", "bestand", "box", "kommissionierung", "transport", "stationskapazitaet"
        )},
    }


def schreibe_uebersicht(zeilen: Iterable[Mapping[str, Any]], pfad: Path) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    with pfad.open("w", encoding="utf-8", newline="") as datei:
        schreiber = csv.DictWriter(datei, fieldnames=UEBERSICHT, lineterminator="\n")
        schreiber.writeheader()
        for zeile in zeilen:
            schreiber.writerow({s: zeile[s] for s in UEBERSICHT})


def varianten(szenario: Mapping[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """Verfahren mit ihren Parametern laut Szenario, in der Reihenfolge von ``verfahren``."""
    parameter = szenario.get("verfahren_parameter") or {}
    return [(name, dict(parameter.get(name) or {})) for name in szenario["verfahren"]]


def laufe_szenario(
    szenario: dict[str, Any],
    anlage: dict[str, Any] | None = None,
    *,
    wurzel: Path | None = ERGEBNISSE,
    verfahrensvarianten: Sequence[tuple[str, Mapping[str, Any]]] | None = None,
) -> list[Laufergebnis]:
    """Führt alle Verfahren und Replikationen eines Szenarios aus und legt Protokolle ab.

    Je Seed wird der Verlauf einmal vorab erzeugt und allen Verfahren unverändert gegeben.
    ``wurzel=None`` legt nichts ab (für Tests und Notebooks). ``verfahrensvarianten`` ersetzt die
    Verfahrensliste des Szenarios, z. B. für die Parameterstudie auf ``kalibrierung``.
    """
    anlage = anlage if anlage is not None else lade_anlage()
    liste = list(verfahrensvarianten) if verfahrensvarianten is not None else varianten(szenario)
    ergebnisse: list[Laufergebnis] = []
    for seed in szenario["replikationen"]["seeds"]:
        verlauf = erzeuge_verlaeufe(szenario, seed)
        if wurzel is not None:
            _schreibe_json(
                wurzel / szenario["name"] / f"verlauf_seed_{seed}.json", _verlauf_als_json(verlauf)
            )
        for name, parameter in liste:
            ergebnis = laufe_einmal(anlage, szenario, name, parameter, seed, verlauf)
            ergebnisse.append(ergebnis)
            if wurzel is not None and verfahrensvarianten is None:
                speichere_lauf(ergebnis, ergebnisordner(szenario["name"], name, seed, wurzel))
    if wurzel is not None:
        schreibe_uebersicht(
            (uebersichtszeile(e) for e in ergebnisse),
            wurzel / szenario["name"] / "uebersicht.csv",
        )
    return ergebnisse
