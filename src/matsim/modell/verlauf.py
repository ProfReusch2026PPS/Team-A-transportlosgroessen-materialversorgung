"""Auftragspositionen, historische Dauerfolgen und Zufallsströme im Normalbetrieb."""

from __future__ import annotations

import json
import random
from itertools import pairwise
from math import ceil, isfinite, sqrt
from typing import Any

from matsim.daten.normalmodell import PROFIL
from matsim.daten.zeiten import WECHSELPAUSEN, lade_verteilungen, wechselpausen_pfad
from matsim.modell.anlage import AnlagenFehler, wert
from matsim.modell.typen import Produktauftrag

MONTAGEFOLGE = ("RASS1", "RASS2", "RASS3")  # Arbeitsplan WPNo 1000
#: ``zeiten.quellboxwechsel`` im Szenario: Wartezeit auf weitere Quellboxen je Wechsel (Standard,
#: A-11) oder als Gesamtpause passend zur Boxgröße (A-20).
JE_WECHSEL, NACH_BOXGROESSE = "je_wechsel", "nach_boxgroesse"


def _anzahl(zahl: object, name: str) -> int:
    if type(zahl) is not int or zahl < 0:
        raise ValueError(f"{name}: nichtnegative ganze Zahl erwartet")
    return zahl


def sekunden(zahl: object, name: str) -> float:
    if (
        isinstance(zahl, bool)
        or not isinstance(zahl, int | float)
        or not isfinite(zahl)
        or zahl < 0
    ):
        raise ValueError(f"{name}: endliche, nichtnegative Dauer erwartet")
    return float(zahl)


def bedarfsverlauf(bedarf: dict[str, Any]) -> tuple[Produktauftrag, ...]:
    """Die Spitze bündelt einen Teil desselben Vorrats, erzeugt also keine Zusatzprodukte."""
    n = _anzahl(bedarf["produkte"], "bedarf.produkte")
    takt = sekunden(bedarf["zwischenankunft_s"], "bedarf.zwischenankunft_s")
    if bedarf["muster"] == "auftraege":
        groessen = bedarf.get("auftragsgroessen")
        if (
            not isinstance(groessen, list)
            or not groessen
            or any(type(g) is not int or g < 1 for g in groessen)
            or sum(groessen) != n
        ):
            raise ValueError("Positive Auftragsgrößen müssen zusammen bedarf.produkte ergeben")
        return tuple(
            Produktauftrag(nr, (nr - 1) * takt, (nr - 1) * takt, pos)
            for nr, groesse in enumerate(groessen, 1)
            for pos in range(1, groesse + 1)
        )
    if bedarf["muster"] == "gleichmaessig":
        zeiten = [i * takt for i in range(n)]
    elif bedarf["muster"] == "spitze":
        spitze = bedarf["spitze"]
        k = _anzahl(spitze["produkte"], "spitze.produkte")
        if not 1 <= k <= n or takt == 0:
            raise ValueError(
                "Spitze braucht 1 bis bedarf.produkte Produkte und positiven Grundtakt"
            )
        start = sekunden(spitze["beginn_s"], "spitze.beginn_s")
        intervall = sekunden(spitze["zwischenankunft_s"], "spitze.zwischenankunft_s")
        vor = min(n - k, ceil(start / takt))
        zeiten = [i * takt for i in range(vor)] + [start + i * intervall for i in range(k)]
        ende = zeiten[-1]
        zeiten.extend(ende + i * takt for i in range(1, n - k - vor + 1))
    else:
        raise ValueError(f"Unbekanntes Bedarfsmuster: {bedarf['muster']!r}")
    return tuple(Produktauftrag(nr, t, t) for nr, t in enumerate(zeiten, 1))


def bandsegmente(anlage: dict[str, Any], von: str, nach: str) -> int:
    schleife = wert(anlage, "werkstueckumlauf.schleife")
    start = wert(anlage, f"stationen.{von}.resource_id")
    ziel = wert(anlage, f"stationen.{nach}.resource_id")
    return (schleife.index(ziel) - schleife.index(start)) % len(schleife)


def dauerverlaeufe(
    zeiten: dict[str, Any], seed: int, anlage: dict[str, Any], produkte: int
) -> dict[str, tuple[float, ...]]:
    """Der n-te Vorgang eines Typs bekommt verfahrensübergreifend denselben Messwert.

    Jeder Satz kann höchstens eine eigene Charge bilden; jedes Teil wird höchstens
    einmal gepickt. Diese oberen Grenzen hängen nicht von einer Planerentscheidung ab.
    """
    if zeiten.get("modus", "fest") in {"fest", "normal"}:
        return {}
    if zeiten["modus"] != "verteilung" or not zeiten.get("verteilt"):
        raise ValueError("Verteilte Zeiten erfordern eine nichtleere Liste von Parameterpfaden")
    pfade = zeiten["verteilt"]
    if len(set(pfade)) != len(pfade):
        raise ValueError("Zeitpfade dürfen nicht mehrfach verteilt werden")
    teile = sum(
        wert(anlage, f"stationen.{s}.materialsatz.{pno}")
        for s in MONTAGEFOLGE
        for pno in anlage["stationen"][s]["materialsatz"]
    )
    saetze = len(MONTAGEFOLGE)
    je_produkt = {
        "kommissionierplatz.vorlauf_s": saetze,
        "kommissionierplatz.pickzeit_je_teil_s": teile,
        "kommissionierplatz.quellboxwechsel_s": teile,
        "fahrzeuge.fahrauftrag_s": saetze,
        "fahrzeuge.leerboxruecktransport_s": saetze,
        "werkstueckumlauf.auslagern_s": 1,
        "werkstueckumlauf.bandsegment_s": sum(
            bandsegmente(anlage, a, b) for a, b in pairwise(MONTAGEFOLGE)
        ),
    }
    je_produkt |= {wechselpausen_pfad(ab): saetze for ab in WECHSELPAUSEN}
    for station in MONTAGEFOLGE:
        je_produkt[f"stationen.{station}.belegung_je_werkstueck_s"] = 1
        for pno in anlage["stationen"][station]["materialsatz"]:
            je_produkt[f"stationen.{station}.montagezeit_s.{pno}"] = wert(
                anlage, f"stationen.{station}.materialsatz.{pno}"
            )
    empirisch = lade_verteilungen()
    folgen = {}
    for pfad in pfade:
        if pfad not in empirisch:
            raise AnlagenFehler(f"Keine empirische Verteilung für {pfad}")
        if pfad not in je_produkt:
            raise AnlagenFehler(f"Kein verteilter Simulationsvorgang für {pfad}")
        rng = random.Random(f"{seed}/{pfad}")
        folgen[pfad] = tuple(empirisch[pfad].ziehe(rng) for _ in range(produkte * je_produkt[pfad]))
    return folgen


class Normalzeiten:
    """Eigener reproduzierbarer Strom je Prozess, auch bei unbeschränkt vielen Umläufen."""

    def __init__(self, seed: int, anlage: dict, zufahrt_s: float, schneller: str | None = None):
        self.parameter = json.loads(PROFIL.read_bytes())["zeiten"]
        self.parameter["fahrzeuge.leerboxruecktransport_s"] = self.parameter[
            "fahrzeuge.fahrauftrag_s"
        ]
        segment = self.parameter["werkstueckumlauf.bandsegment_s"]
        n = len(wert(anlage, "werkstueckumlauf.schleife"))
        self.parameter["werkstueckumlauf.umlaufzeit_s"] = dict(
            mittel_s=n * segment["mittel_s"], sigma_s=sqrt(n) * segment["sigma_s"], nullen=0
        )
        self.parameter["werkstueckumlauf.zufahrt_s"] = dict(
            mittel_s=zufahrt_s,
            sigma_s=zufahrt_s * segment["sigma_s"] / segment["mittel_s"],
            nullen=0,
        )
        self.schneller = schneller
        self.stroeme = {}
        for name, p in self.parameter.items():
            if not all(isfinite(p[k]) and p[k] > 0 for k in ("mittel_s", "sigma_s")):
                raise ValueError(f"{name}: positive endliche Normalparameter erforderlich")
            self.stroeme[name] = random.Random(f"normal/{seed}/{name}")

    def ziehe(self, pfad: str) -> float:
        p = self.parameter[pfad]
        rng = self.stroeme[pfad]
        if p["nullen"] and rng.random() < p["nullen"] / p["n"]:
            return 0.0
        while True:
            zeit = rng.normalvariate(p["mittel_s"], p["sigma_s"])
            if zeit > 0:
                return (
                    zeit * 0.9 if self.schneller and pfad.startswith(self.schneller + ".") else zeit
                )
