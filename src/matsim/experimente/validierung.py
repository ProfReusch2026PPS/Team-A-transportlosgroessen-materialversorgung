"""Validierung von V0 gegen den beobachteten Ablauf vom 09.11.2026 (AP5, Zielsetzung T5).

Beobachtung (Quellen im Repo, keine neue Datenabfrage):

* Ablieferungen und erste Montagen je Station: ``projekt/logikstruktur.md``, Abschnitt 5.
* Tageswerte der drei Kommissionieraufträge 9177 (RASS1), 9179 (RASS2), 9180 (RASS3):
  Vorlauf 240/386/269 s und Fahrauftrag 109/113/109 s (``config/anlage.yaml``, Belege),
  Quellboxen 3/4/3 (``kommissionierplatz.quellboxen_je_auftrag``, Beleg), 6/6/3 Teile
  (3 Produkte), 81 s Warten auf Robotino 25 bei 9177 (``projekt/datenmodell-mes.md``, B-22).

Nullpunkt: Anlage des ersten Kommissionierauftrags 9177. Er ist nicht direkt belegt; erster
Pick von 9177 um 15:09:15 minus beobachteter Vorlauf 240 s und eine Pickzeit ergibt rund
15:05:00 (Unsicherheit etwa ±30 s). Gemessen wird deshalb vor allem die Abfolge und der Abstand
zwischen den Ablieferungen, der vom Nullpunkt nicht abhängt.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from matsim.experimente.runner import laufe_einmal
from matsim.experimente.szenario import lade_alle
from matsim.kennzahlen.ereignisprotokoll import Ereignistyp as E
from matsim.kennzahlen.kennzahlen import saetze_je_charge
from matsim.modell.anlage import lade_anlage, wert

NULLPUNKT = "15:05:00"
STATIONEN = ("RASS1", "RASS2", "RASS3")
BEOBACHTET = {
    "lieferung": {"RASS1": "15:17:47", "RASS2": "15:34:58", "RASS3": "15:45:09"},
    "erste_montage": {"RASS1": "15:17:56", "RASS2": "15:35:31", "RASS3": "15:46:07"},
}
#: Tageswerte je Kommissionierauftrag (Quellen im Modulkopf).
TAGESWERTE = {
    "RASS1": {"vorlauf_s": 240, "teile": 6, "quellboxen": 3, "fahrauftrag_s": 109, "fahrzeugwarten_s": 81},
    "RASS2": {"vorlauf_s": 386, "teile": 6, "quellboxen": 4, "fahrauftrag_s": 113, "fahrzeugwarten_s": 0},
    "RASS3": {"vorlauf_s": 269, "teile": 3, "quellboxen": 3, "fahrauftrag_s": 109, "fahrzeugwarten_s": 0},
}


def sekunden(uhrzeit: str, nullpunkt: str = NULLPUNKT) -> float:
    fmt = "%H:%M:%S"
    return (datetime.strptime(uhrzeit, fmt) - datetime.strptime(nullpunkt, fmt)).total_seconds()


def nachrechnung_mit_tageswerten(anlage: dict[str, Any]) -> dict[str, float]:
    """Ablieferzeit je Station, wenn die Medianwerte durch die Tageswerte ersetzt werden.

    Die Kette ist wie bei V0 sequenziell: Der nächste Auftrag entsteht erst nach der
    Ablieferung der vorherigen Box (B-08). Zwischen Ablieferung und nächster Anlage wird die
    beobachtete Ablieferung als Start genommen; Pick- und Wechselzeit bleiben Medianwerte.
    """
    pick = wert(anlage, "kommissionierplatz.pickzeit_je_teil_s")
    wechsel = wert(anlage, "kommissionierplatz.quellboxwechsel_s")
    start = 0.0
    ergebnis = {}
    for station in STATIONEN:
        t = TAGESWERTE[station]
        dauer = (
            t["vorlauf_s"] + t["teile"] * pick + (t["quellboxen"] - 1) * wechsel
            + t["fahrzeugwarten_s"] + t["fahrauftrag_s"]
        )
        ergebnis[station] = start + dauer
        start = sekunden(BEOBACHTET["lieferung"][station])
    return ergebnis


def validiere() -> dict[str, Any]:
    """Läuft V0 auf ``validierung_0911`` und stellt Modell, Nachrechnung und Beobachtung gegenüber."""
    anlage = lade_anlage()
    szenario = lade_alle()["validierung_0911"]
    lauf = laufe_einmal(anlage, szenario, "V0", {}, szenario["replikationen"]["seeds"][0])
    p = lauf.ereignisse
    je_charge = saetze_je_charge(p)
    lieferung, montage, reihenfolge_montage = {}, {}, {s: [] for s in STATIONEN}
    for e in p:
        if e.ereignis == E.LIEFERUNG:
            station = e.ressource.split(".")[0]
            lieferung.setdefault(station, e.zeit_s)
        elif e.ereignis == E.MONTAGE_BEGINN:
            montage.setdefault(e.ressource, e.zeit_s)
            reihenfolge_montage[e.ressource].append(e.werkstueck_id)
    nachrechnung = nachrechnung_mit_tageswerten(anlage)
    zeilen = []
    for station in STATIONEN:
        beobachtet = sekunden(BEOBACHTET["lieferung"][station])
        zeilen.append(
            {
                "station": station,
                "lieferung_modell_s": lieferung.get(station),
                "lieferung_nachrechnung_tageswerte_s": nachrechnung[station],
                "lieferung_beobachtet_s": beobachtet,
                "abweichung_modell_s": lieferung.get(station, float("nan")) - beobachtet,
                "erste_montage_modell_s": montage.get(station),
                "erste_montage_beobachtet_s": sekunden(BEOBACHTET["erste_montage"][station]),
                "saetze_in_der_box": max(
                    (len(v) for c, v in je_charge.items() if v[0].endswith(station)), default=0
                ),
            }
        )
    abstaende_modell = [
        lieferung["RASS2"] - lieferung["RASS1"], lieferung["RASS3"] - lieferung["RASS2"]
    ]
    abstaende_beob = [
        sekunden(BEOBACHTET["lieferung"]["RASS2"]) - sekunden(BEOBACHTET["lieferung"]["RASS1"]),
        sekunden(BEOBACHTET["lieferung"]["RASS3"]) - sekunden(BEOBACHTET["lieferung"]["RASS2"]),
    ]
    return {
        "zeilen": zeilen,
        "reihenfolge_gleich": sorted(lieferung, key=lieferung.get) == list(STATIONEN),
        "eine_box_je_station": all(z["saetze_in_der_box"] == 3 for z in zeilen),
        "abstaende_modell_s": abstaende_modell,
        "abstaende_beobachtet_s": abstaende_beob,
        "montagereihenfolge_modell": reihenfolge_montage,
        "montagereihenfolge_beobachtet_rass1": ["9178/2", "9176/1", "9178/1"],
        "pruefung_bestanden": lauf.pruefbericht["bestanden"],
        "transporte": lauf.kennzahlen["K1_transportzahl"]["hintransporte"],
    }
