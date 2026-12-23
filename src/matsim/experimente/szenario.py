"""Laden und Prüfen der Szenario-Dateien (Schnittstelle AP5 → AP3).

Schema: projekt/versuchsplan.md. Alle Szenariowerte sind Szenarioannahmen, keine MES-Werte.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from matsim.daten.zeiten import WECHSELPAUSEN, wechselpausen_pfad
from matsim.modell.verlauf import JE_WECHSEL, NACH_BOXGROESSE
from matsim.pfade import SZENARIEN
from matsim.regeln.verfahren import VERFAHREN

SCHEMA_VERSION = 1
BEDARFSMUSTER = {"gleichmaessig", "spitze", "auftraege", "zufaellig"}
FREIGABEN = {"sofort", "bei_freiem_traeger"}
ZEITMODI = {"fest", "verteilung", "normal"}
ZWECKE = {"parameterwahl", "abschlusspruefung"}


class SzenarioFehler(ValueError):
    """Eine Szenario-Datei verletzt das vereinbarte Schema."""


def pruefe_szenario(daten: dict[str, Any], quelle: str = "") -> None:
    fehler: list[str] = []

    def verlange(bedingung: bool, meldung: str) -> None:
        if not bedingung:
            fehler.append(meldung)

    verlange(daten.get("schema_version") == SCHEMA_VERSION, "schema_version falsch")
    for schluessel in (
        "name",
        "beschreibung",
        "zweck",
        "laufzeit",
        "replikationen",
        "bedarf",
        "zeiten",
        "verfahren",
    ):
        verlange(schluessel in daten, f"'{schluessel}' fehlt")
    if not fehler:
        verlange(daten["zweck"] in ZWECKE, f"zweck muss eines von {sorted(ZWECKE)} sein")
        laufzeit = daten["laufzeit"]
        for schluessel in ("max_laufzeit_s", "einschwingphase_s", "endkriterium"):
            verlange(schluessel in laufzeit, f"laufzeit.{schluessel} fehlt")
        replikationen = daten["replikationen"]
        seeds = replikationen.get("seeds", [])
        verlange(
            len(seeds) == replikationen.get("anzahl"), "Anzahl der Seeds ≠ replikationen.anzahl"
        )
        verlange(len(set(seeds)) == len(seeds), "Seeds müssen verschieden sein")
        verlange(daten["bedarf"].get("muster") in BEDARFSMUSTER, "bedarf.muster unbekannt")
        if daten["bedarf"].get("muster") == "zufaellig":
            verlange("bis_s" in daten["bedarf"], "zufälliger Bedarf braucht bedarf.bis_s")
        verlange(daten["zeiten"].get("modus") in ZEITMODI, "zeiten.modus unbekannt")
        verlange(
            daten["bedarf"].get("freigabe", "sofort") in FREIGABEN, "bedarf.freigabe unbekannt"
        )
        if daten["zeiten"].get("stoerungen") or daten["zeiten"].get("faktoren"):
            verlange(
                daten["zeiten"].get("modus") in {"verteilung", "normal"},
                "zeiten.stoerungen und zeiten.faktoren erfordern schwankende Zeiten",
            )
        if daten["zeiten"].get("modus") in {"verteilung", "normal"}:
            verlange(len(seeds) > 1, "zufällige Dauern erfordern mehrere Replikationen")
        wechsel = daten["zeiten"].get("quellboxwechsel", JE_WECHSEL)
        if daten["zeiten"].get("modus") == "normal":
            verlange(wechsel == NACH_BOXGROESSE, "Normalbetrieb benötigt Pausen nach Boxgröße")
            verlange(
                not daten["zeiten"].get("verteilt"), "Normalbetrieb verteilt alle Prozesszeiten"
            )
            verlange(
                daten["zeiten"].get("schneller")
                in {
                    None,
                    "kommissionierplatz",
                    "fahrzeuge",
                    "stationen.RASS1",
                    "stationen.RASS2",
                    "stationen.RASS3",
                },
                "Unbekannte Ressource im Engpassversuch",
            )
        verlange(wechsel in {JE_WECHSEL, NACH_BOXGROESSE}, "zeiten.quellboxwechsel unbekannt")
        wirkungslos = (
            {"kommissionierplatz.quellboxwechsel_s"}
            if wechsel == NACH_BOXGROESSE
            else {wechselpausen_pfad(ab) for ab in WECHSELPAUSEN}
        ) & set(daten["zeiten"].get("verteilt") or [])
        verlange(
            not wirkungslos,
            f"zeiten.verteilt ohne Wirkung bei quellboxwechsel = {wechsel}: {sorted(wirkungslos)}",
        )
        unbekannt = [name for name in daten["verfahren"] if name not in VERFAHREN]
        verlange(not unbekannt, f"unbekannte Verfahren: {unbekannt}")
    if fehler:
        raise SzenarioFehler(f"{quelle}: " + "; ".join(fehler))


def lade_szenario(pfad: Path) -> dict[str, Any]:
    daten = yaml.safe_load(pfad.read_text(encoding="utf-8"))
    pruefe_szenario(daten, pfad.name)
    return daten


def lade_alle(ordner: Path = SZENARIEN) -> dict[str, dict[str, Any]]:
    """Lädt alle ``*.yaml`` des Szenario-Ordners, Schlüssel ist ``name``."""
    szenarien = {}
    for pfad in sorted(ordner.glob("*.yaml")):
        daten = lade_szenario(pfad)
        if daten["name"] in szenarien:
            raise SzenarioFehler(f"Szenarioname doppelt: {daten['name']}")
        szenarien[daten["name"]] = daten
    return szenarien
