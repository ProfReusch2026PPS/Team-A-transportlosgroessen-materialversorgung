"""Parameterwahl für V2 bis V4 auf dem Szenario ``kalibrierung`` (AP5 mit AP4, Issue #14).

Das Auswahlkriterium ist vor den Läufen festgelegt (projekt/versuchsplan.md, Abschnitt 5) und
folgt der Zielhierarchie in ``projekt/zielsetzung.md``, Abschnitt 5.2:

1. Nur Läufe ohne Prüfverstoß, die über das Endkriterium enden.
2. Hauptziel: kleinste mittlere materialbedingte Montageverzögerung (K5). Als gleichwertig gilt,
   was höchstens ``TOLERANZ_ANTEIL`` (mindestens ``TOLERANZ_MIN_S``) über dem besten Wert liegt.
3. Unter den gleichwertigen: wenigste Hintransporte (K1), dann kleinste mittlere Zeit bis zur
   Materialbereitstellung (K4), dann die Reihenfolge des Rasters (kleinere Werte zuerst).

Die gewählten Werte werden in alle Abschluss-Szenarien übernommen und dort nicht mehr verändert.
"""

from __future__ import annotations

import itertools
from collections.abc import Sequence
from typing import Any

from matsim.experimente.runner import Laufergebnis, laufe_szenario, uebersichtszeile

TOLERANZ_ANTEIL = 0.05
TOLERANZ_MIN_S = 10.0

#: Raster je Verfahren. Wertebereiche aus projekt/planungsverfahren.md, Abschnitt 5.
RASTER: dict[str, list[dict[str, Any]]] = {
    "V2": [
        {"fuellschwelle_positionen": f, "hoechstwartezeit_s": h}
        for f, h in itertools.product((2, 4, 6, 8), (300, 600, 900, 1200, 1800))
    ],
    "V3": [{"max_wartezeit_s": m} for m in (60, 150, 300, 600, 900)]
    + [{"vorlauf_s": 468}]
    + [{"max_wartezeit_s": m, "vorlauf_s": 468} for m in (300, 900)],
    "V4": [{"hoechstwartezeit_s": h} for h in (600, 900, 1200, 1800, 2400, 3600)],
}


def kalibrierungslaeufe(szenario: dict[str, Any]) -> list[Laufergebnis]:
    """Alle Rasterpunkte auf dem Kalibrierungsszenario (mit V0 und V1 als Bezug)."""
    if szenario["zweck"] != "parameterwahl":
        raise ValueError(f"Szenario {szenario['name']} ist nicht für die Parameterwahl bestimmt")
    varianten = [("V0", {}), ("V1", {})] + [
        (name, parameter) for name, liste in RASTER.items() for parameter in liste
    ]
    return laufe_szenario(szenario, wurzel=None, verfahrensvarianten=varianten)


def waehle(laeufe: Sequence[Laufergebnis], verfahren: str) -> dict[str, Any]:
    """Wählt die Parameter eines Verfahrens nach dem festgelegten Kriterium."""
    kandidaten = [
        uebersichtszeile(lauf)
        for lauf in laeufe
        if lauf.verfahren == verfahren
        and lauf.pruefbericht["bestanden"]
        and lauf.kennzahlen["lauf"]["endgrund"] == "endkriterium"
    ]
    if not kandidaten:
        raise ValueError(f"{verfahren}: kein zulässiger Kalibrierungslauf")
    bester = min(z["K5_mittel_s"] for z in kandidaten)
    grenze = bester + max(TOLERANZ_MIN_S, TOLERANZ_ANTEIL * bester)
    gleichwertig = [z for z in kandidaten if z["K5_mittel_s"] <= grenze]
    reihenfolge = {z["parameter"]: i for i, z in enumerate(kandidaten)}
    wahl = min(
        gleichwertig,
        key=lambda z: (z["K1_transporte"], z["K4_mittel_s"], reihenfolge[z["parameter"]]),
    )
    return {"zeile": wahl, "bester_K5_mittel_s": bester, "grenze_K5_mittel_s": grenze}
