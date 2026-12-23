"""Kennzahlen eines Tageslaufs aus dem Ereignisprotokoll: Durchsatz, Durchlaufzeit, Auslastung.

Ein Tageslauf beginnt mit leerer Anlage und endet mit der Schicht. Beides entspricht dem
Laborbetrieb, deshalb gibt es keine Einschwingphase; alle Größen gelten für die ganze Schicht.
"""

from __future__ import annotations

import statistics
from collections.abc import Hashable, Mapping, Sequence
from typing import Any

from matsim.kennzahlen.ereignisprotokoll import Ereignis
from matsim.kennzahlen.ereignisprotokoll import Ereignistyp as T

LETZTE_STATION = "RASS3"
#: Bearbeitende Ressourcen; nur unter ihnen wird der Engpass gesucht. Boxen sind Hilfsmittel.
KOMMISSIONIERPLATZ, ROBOTINOS, BOXEN = "Kommissionierplatz", "Robotinos", "Transportboxen"


def _belegung(protokoll: Sequence[Ereignis], ende_s: float) -> dict[str, float]:
    """Belegte Sekunden je Ressourcengruppe; am Schichtende noch laufende Vorgänge zählen mit."""
    offen: dict[tuple[str, Hashable], float] = {}
    summe: dict[str, float] = {}
    for e in protokoll:
        ressource = e.ressource or ""
        if e.ereignis in (T.KOMMISSIONIERUNG_BEGINN, T.KOMMISSIONIERUNG_ENDE):
            schluessel = (KOMMISSIONIERPLATZ, e.charge_id)
            beginn = e.ereignis == T.KOMMISSIONIERUNG_BEGINN
        elif e.ereignis in (T.MONTAGE_BEGINN, T.MONTAGE_ENDE):
            schluessel = (ressource, e.werkstueck_id)
            beginn = e.ereignis == T.MONTAGE_BEGINN
        elif e.ereignis in (T.RESERVIERT, T.RESERVIERUNG_AUFGELOEST) and (
            ressource == "box" or ressource.startswith("fahrzeug_")
        ):
            schluessel = (BOXEN, e.box_id) if ressource == "box" else (ROBOTINOS, ressource)
            beginn = e.ereignis == T.RESERVIERT
        else:
            continue
        if beginn:
            offen[schluessel] = e.zeit_s
        else:
            summe[schluessel[0]] = summe.get(schluessel[0], 0.0) + e.zeit_s - offen.pop(schluessel)
    for (gruppe, _), start in offen.items():
        summe[gruppe] = summe.get(gruppe, 0.0) + ende_s - start
    return summe


def tageskennzahlen(
    protokoll: Sequence[Ereignis], anlage: Mapping[str, Any], schicht_s: float
) -> dict[str, Any]:
    """Kennzahlen einer Schicht. Vorher ``pruefe_protokoll`` mit derselben Anlage ausführen.

    * ``bestand_mittel``: Produkte, die eingegangen, aber noch nicht fertig sind, im Zeitmittel
    * ``auslastung``: belegte Zeit / (Anzahl x Schicht), je Ressource
    * ``engpass``: am stärksten ausgelastete bearbeitende Ressource (ohne Transportboxen)
    """
    if schicht_s <= 0:
        raise ValueError("schicht_s muss positiv sein")
    eingang: dict[str, float] = {}
    fertig: dict[str, float] = {}
    for e in protokoll:
        produkt = (e.anforderung_id or "").partition("-")[0]
        if e.ereignis == T.BEDARF_EINGANG:
            eingang.setdefault(produkt, e.zeit_s)
        elif e.ereignis == T.MONTAGE_ENDE and e.ressource == LETZTE_STATION:
            fertig[produkt] = e.zeit_s
    durchlauf = sorted(fertig[p] - eingang[p] for p in fertig)
    im_bestand = sum(fertig.get(p, schicht_s) - t for p, t in eingang.items())

    anzahl = {
        KOMMISSIONIERPLATZ: anlage["kommissionierplatz"]["gleichzeitige_chargen"]["wert"],
        ROBOTINOS: anlage["fahrzeuge"]["anzahl"]["wert"],
        **dict.fromkeys(anlage["stationen"], 1),
        BOXEN: anlage["box"]["transportboxen_frei"]["wert"],
    }
    belegt = _belegung(protokoll, schicht_s)
    auslastung = {r: belegt.get(r, 0.0) / (n * schicht_s) for r, n in anzahl.items()}
    return {
        "produkte_eingegangen": len(eingang),
        "produkte_fertig": len(fertig),
        "produkte_offen": len(eingang) - len(fertig),
        "durchlaufzeit_mittel_s": statistics.fmean(durchlauf) if durchlauf else None,
        "durchlaufzeit_p90_s": durchlauf[int(0.9 * (len(durchlauf) - 1))] if durchlauf else None,
        "bestand_mittel": im_bestand / schicht_s,
        "auslastung": auslastung,
        "engpass": max((r for r in auslastung if r != BOXEN), key=auslastung.__getitem__),
    }
