"""Historischer AP5-Vergleich mit überwiegend festen Zeiten. Aktuell: ap5_dynamisch."""

from __future__ import annotations

import argparse
import csv
import json
import random
from dataclasses import asdict
from itertools import product
from pathlib import Path
from statistics import fmean, quantiles, stdev

from matsim.experimente.runner import laufe_szenario
from matsim.experimente.szenario import lade_alle
from matsim.kennzahlen.ereignisprotokoll import Ereignistyp, lade_csv
from matsim.kennzahlen.kennzahlen import berechne_kennzahlen
from matsim.kennzahlen.pruefung import pruefe_protokoll
from matsim.modell.anlage import lade_anlage
from matsim.modell.simulation import Simulation
from matsim.modell.typen import Produktauftrag
from matsim.pfade import ERGEBNISSE
from matsim.regeln.verfahren import erzeuge


def _csv(ziel, zeilen):
    ziel.parent.mkdir(parents=True, exist_ok=True)
    with ziel.open("w", encoding="utf-8", newline="") as datei:
        ausgabe = csv.DictWriter(datei, fieldnames=zeilen[0], lineterminator="\n")
        ausgabe.writeheader()
        ausgabe.writerows(zeilen)


def _json(datei, daten):
    datei.write_text(
        json.dumps(daten, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8"
    )


def kandidaten():
    return {
        "V2": [
            {"fuellschwelle_positionen": p, "hoechstwartezeit_s": t}
            for p, t in product((2, 4, 6, 8), (600, 900, 1200, 1500, 1800))
        ],
        "V3": [
            {"max_wartezeit_s": t}
            for t in (60, 120, 240, 300, 480, 600, 900, 1080, 1200, 1500, 1800, 2400, 3600)
        ]
        + [{"vorlauf_s": 468}],
        "V4": [{"hoechstwartezeit_s": t} for t in (600, 900, 1200, 1800, 2400, 3600)],
    }


def _vollstaendig(k, produkte):
    return (
        k["laufende"] == "endkriterium"
        and not k["offener_restbedarf"]
        and all(s["montagen_abgeschlossen"] == produkte for s in k["je_station"].values())
    )


def kalibriere(szenario, anlage, ziel):
    if szenario["zweck"] != "parameterwahl":
        raise ValueError("Keine Kalibrierung auf Abschlussdaten")
    gewaehlt = {}
    tabelle = []
    for v, raster in kandidaten().items():
        rangliste = []
        for i, parameter in enumerate(raster, 1):
            fall = dict(
                szenario, name=f"{v}_{i:02}", verfahren=[v], verfahren_parameter={v: parameter}
            )
            [pfad] = laufe_szenario(fall, anlage, wurzel=ziel / "kalibrierung")
            k = json.loads((pfad / "kennzahlen.json").read_bytes())
            ok = _vollstaendig(k, fall["bedarf"]["produkte"])
            g = k["gesamt"]
            kriterium = (
                g["montageverzoegerung_s"]["mittel"],
                g["verpasste_moeglichkeiten"],
                g["hintransporte"],
                g["bereitstellung_s"]["mittel"],
                i,
            )
            tabelle.append(
                dict(
                    verfahren=v,
                    kandidat=i,
                    parameter=json.dumps(parameter),
                    regulaer=ok,
                    k5_mittel_s=kriterium[0],
                    k8=kriterium[1],
                    k1=kriterium[2],
                    k4_mittel_s=kriterium[3],
                )
            )
            if ok:
                rangliste.append((kriterium, parameter))
        if not rangliste:
            raise ValueError(f"{v}: kein regulär abgeschlossener Kalibrierungslauf")
        gewaehlt[v] = min(rangliste, key=lambda eintrag: eintrag[0])[1]
    _csv(ziel / "kalibrierung.csv", tabelle)
    _json(ziel / "parameter.json", gewaehlt)
    return gewaehlt


def _kennzeile(gruppe):
    return dict(
        hin=gruppe["hintransporte"],
        rueck=gruppe["ruecktransporte"],
        saetze_pro_box=gruppe["saetze_je_hintransport_mittel"],
        fuellung=gruppe["boxauslastung_mittel"],
        fahrzeug_hin_s=gruppe["fahrzeugbindung_hin_s"],
        fahrzeug_rueck_s=gruppe["fahrzeugbindung_rueck_s"],
        flottenanteil=gruppe["flottenanteil"],
        k4_s=gruppe["bereitstellung_s"]["mittel"],
        k4_p90_s=gruppe["bereitstellung_s"]["p90"],
        k5_s=gruppe["montageverzoegerung_s"]["mittel"],
        k8=gruppe["verpasste_moeglichkeiten"],
        k9_s=gruppe["stationsstillstand_s"],
        k6=gruppe["restbedarf"],
        montagen=gruppe["montagen_abgeschlossen"],
        **{f"warten_{u}_satzsekunden": t for u, t in gruppe["warten_s"].items()},
    )


def _intervall(differenzen, rng):
    # Resampling ganzer Seed-Paare, nicht einzelner Aufträge aus demselben Lauf.
    bootstrap = [fmean(rng.choices(differenzen, k=len(differenzen))) for _ in range(5000)]
    q = quantiles(bootstrap, n=40, method="inclusive")
    return q[0], q[-1]


def paarvergleich(zeilen, seeds, verfahren):
    werte = {(z["seed"], z["verfahren"]): z for z in zeilen if z["station"] == "gesamt"}
    if set(werte) != set(product(seeds, verfahren)):
        raise ValueError("Unsicherheitsvergleich enthält nicht alle vorgesehenen Seed-Paare")
    ergebnis = []
    for referenz in ("V0", "V3"):
        for v in verfahren:
            if v == referenz:
                continue
            for messung in ("k5_s", "hin", "k4_s", "k8", "flottenanteil"):
                deltas = [werte[s, v][messung] - werte[s, referenz][messung] for s in seeds]
                lo, hi = _intervall(deltas, random.Random(f"AP5:{v}:{referenz}:{messung}"))
                ergebnis.append(
                    dict(
                        verfahren=v,
                        referenz=referenz,
                        groesse=messung,
                        n=len(seeds),
                        delta_mittel=fmean(deltas),
                        delta_sd=stdev(deltas),
                        ki95_unten=lo,
                        ki95_oben=hi,
                        kleiner=sum(x < 0 for x in deltas),
                        gleich=deltas.count(0),
                        groesser=sum(x > 0 for x in deltas),
                    )
                )
    return ergebnis


def referenzabgleich(basis, anlage, ziel):
    # MES 09.11.: Nullpunkt PlannedStart von Kommissionierauftrag 9177 (15:05:15).
    # V0 braucht die drei am Anfang bekannten Sätze je Ziel; das ist eine Modellannahme.
    verlauf = tuple(Produktauftrag(nr, 0, t) for nr, t in enumerate((153, 194, 243), 1))
    fall = dict(
        basis,
        name="referenz_0911",
        bedarf=dict(basis["bedarf"], produkte=3),
        anlage_abweichungen={},
    )
    sim = Simulation(anlage, fall, erzeuge("V0"), seed=1, verlauf=verlauf)
    ordner = ziel / "referenz_0911" / "V0" / "seed_1"
    datei = ordner / "ereignisse.csv"
    sim.laufe().speichere_csv(datei)
    p = lade_csv(datei)
    fehler = pruefe_protokoll(p, sim.anlage)
    _json(
        ordner / "pruefbericht.json",
        {"gueltig": not fehler, "verstoesse": list(map(asdict, fehler))},
    )
    if fehler:
        raise ValueError(f"V0-Abgleich: {fehler}")
    k = berechne_kennzahlen(p, sim.anlage)
    _json(ordner / "kennzahlen.json", k)
    if not _vollstaendig(k, len(verlauf)):
        raise ValueError("V0-Referenzlauf nicht abgeschlossen")
    lieferungen = [e for e in p if e.ereignis == Ereignistyp.LIEFERUNG]
    stationen = ["RASS1", "RASS2", "RASS3"]
    if [e.ressource.split(".")[0] for e in lieferungen] != stationen:
        raise ValueError("V0 bildet die beobachtete Lieferfolge nicht nach")
    # Start der Ablieferung (OpNo 215), nicht deren Ende.
    messwerte = [749, 1779, 2392]
    _csv(
        ziel / "referenz_0911.csv",
        [
            dict(
                station=s,
                saetze=k["je_station"][s]["saetze_je_hintransport_mittel"],
                beobachtet_s=t,
                simuliert_s=e.zeit_s,
                abweichung_s=e.zeit_s - t,
            )
            for s, t, e in zip(stationen, messwerte, lieferungen, strict=True)
        ],
    )


def kampagne(ziel: Path):
    ziel.mkdir(parents=True, exist_ok=False)
    szenarien = lade_alle()
    anlage = lade_anlage()
    parameter = kalibriere(szenarien["kalibrierung"], anlage, ziel)
    basis = szenarien["basis"]
    szenarien["schwacher_bedarf"] = dict(
        basis,
        name="schwacher_bedarf",
        bedarf=dict(basis["bedarf"], zwischenankunft_s=1800),
    )
    referenzabgleich(basis, anlage, ziel)
    zeilen = []
    nicht_abgeschlossen = []
    for name in (
        "basis",
        "bedarfsspitze",
        "knappe_boxen",
        "knappe_uebergabeplaetze",
        "schwacher_bedarf",
        "unsicherheit",
    ):
        s = dict(szenarien[name], verfahren_parameter=parameter)
        for pfad in laufe_szenario(s, anlage, wurzel=ziel):
            seed = int(pfad.name.removeprefix("seed_"))
            k = json.loads((pfad / "kennzahlen.json").read_bytes())
            if not _vollstaendig(k, s["bedarf"]["produkte"]):
                nicht_abgeschlossen.append(str(pfad))
            for station, g in {"gesamt": k["gesamt"], **k["je_station"]}.items():
                zeilen.append(
                    dict(
                        szenario=name,
                        verfahren=pfad.parent.name,
                        seed=seed,
                        station=station,
                        laufende=k["laufende"],
                        laufzeit_s=k["laufzeit_s"],
                        **_kennzeile(g),
                    )
                )
        print(
            f"{name}: {len(s['replikationen']['seeds'])} Seed(s) × {len(s['verfahren'])} Verfahren",
            flush=True,
        )
    _csv(ziel / "vergleich.csv", zeilen)
    if nicht_abgeschlossen:
        raise ValueError(
            f"Unvollständige Läufe, keine abschließende Rangfolge: {nicht_abgeschlossen}"
        )
    u = szenarien["unsicherheit"]
    _csv(
        ziel / "paarvergleich.csv",
        paarvergleich(
            [z for z in zeilen if z["szenario"] == u["name"]],
            u["replikationen"]["seeds"],
            u["verfahren"],
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ausgabe", type=Path, default=ERGEBNISSE / "ap5")
    kampagne(parser.parse_args().ausgabe)
