"""Normalbetrieb mit V0: Einzelaufträge, Schichten, Engpassprobe und MES-Abgleich."""

from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path
from statistics import fmean, median, quantiles, stdev
from typing import Any

from matsim.daten.normalmodell import PROFIL
from matsim.experimente.kampagne import _csv, _json
from matsim.experimente.szenario import lade_alle, pruefe_szenario
from matsim.kennzahlen.ereignisprotokoll import Ereignistyp as T
from matsim.kennzahlen.kennzahlen import berechne_kennzahlen
from matsim.kennzahlen.pruefung import pruefe_protokoll
from matsim.modell.anlage import lade_anlage, wert
from matsim.modell.simulation import Simulation
from matsim.modell.typen import Produktauftrag
from matsim.pfade import ERGEBNISSE
from matsim.regeln.verfahren import erzeuge

REFERENZ = (
    Produktauftrag(9176, 0, 0, 1, 153),
    Produktauftrag(9178, 0, 0, 1, 194),
    Produktauftrag(9178, 0, 0, 2, 243),
)
BEOBACHTET = {
    "RASS1": 749,
    "RASS2": 1779,
    "RASS3": 2392,
    "letzte_montage": 2642,
    "letztes_produkt": 3019,
}


def _fall(
    basis: dict[str, Any],
    name: str,
    groessen: list[int],
    takt: int,
    stunden: int,
    schneller: str | None = None,
) -> dict[str, Any]:
    n = sum(groessen)
    anlage = {
        k: n if k.startswith("materiallager.") else v
        for k, v in basis["anlage_abweichungen"].items()
    }
    if name == "mes":
        anlage = {"fahrzeuge.anzahl": 2}
    fall: dict[str, Any] = dict(
        basis,
        name=name,
        anlage_abweichungen=anlage,
        bedarf=dict(basis["bedarf"], produkte=n, auftragsgroessen=groessen, zwischenankunft_s=takt),
        laufzeit=dict(basis["laufzeit"], max_laufzeit_s=stunden * 3600),
        zeiten=dict(basis["zeiten"], schneller=schneller),
    )
    pruefe_szenario(fall)
    return fall


def _faelle(basis):
    yield _fall(basis, "mes", [1, 2], 0, 12)
    for n in range(1, 9):
        yield _fall(basis, f"einzel_{n}", [n], 0, 12)
    for h in (8, 16, 24):
        yield _fall(basis, f"schicht_{h}", [3] * (2 * h), 1800, h)
    yield _fall(basis, "stress_8", [3] * 24, 1200, 8)
    for ressource in (
        "kommissionierplatz",
        "fahrzeuge",
        "stationen.RASS1",
        "stationen.RASS2",
        "stationen.RASS3",
    ):
        yield _fall(basis, f"probe_{ressource}", [3] * 16, 1800, 8, ressource)


def _statistik(werte):
    grenzen = quantiles(werte, n=10, method="inclusive")
    return dict(
        n=len(werte),
        mittel=fmean(werte),
        sd=stdev(werte),
        p10=grenzen[0],
        median=median(werte),
        p90=grenzen[-1],
    )


def _messung(sim, fall, seed, boxen, referenz, auftraege):
    p = sim.laufe().ereignisse
    name = fall["name"]
    fehler = pruefe_protokoll(p, sim.anlage)
    if fehler:
        raise ValueError(f"{name}, Seed {seed}: {fehler[:3]}")
    k = berechne_kennzahlen(p, sim.anlage)
    if (name == "mes" or name.startswith("einzel_")) and k["laufende"] != "endkriterium":
        raise ValueError(f"{name}, Seed {seed}: unvollständiger Lauf")
    for a in k["auftraege"]:
        auftraege.append(dict(fall=name, seed=seed, **a))
    dauer = k["laufzeit_s"]
    beginn, kommissioniert, geliefert = {}, {}, {}
    letzte_montage = None
    for e in p:
        if e.ereignis == T.KOMMISSIONIERUNG_BEGINN:
            beginn[e.charge_id] = e.zeit_s
        elif e.ereignis == T.KOMMISSIONIERUNG_ENDE:
            kommissioniert[e.charge_id] = e.zeit_s
        elif e.ereignis == T.LIEFERUNG:
            geliefert[e.ressource.partition(".")[0]] = e.zeit_s
            if name.startswith("einzel_"):
                charge = sim.chargen[e.charge_id]
                boxen.append(
                    dict(
                        fall=name,
                        seed=seed,
                        station=charge.station,
                        teile=charge.positionen,
                        fuellung=charge.positionen / sim.box_positionen,
                        kommissionierung_s=kommissioniert[charge.id] - beginn[charge.id],
                        bis_lieferung_s=e.zeit_s - beginn[charge.id],
                    )
                )
        elif e.ereignis == T.MONTAGE_ENDE and e.ressource == "RASS3":
            letzte_montage = e.zeit_s
    enden = [a["ende_s"] for a in k["auftraege"] if a["ende_s"] is not None]
    if name == "mes":
        if tuple(geliefert) != ("RASS1", "RASS2", "RASS3") or len(beginn) != 3:
            raise ValueError("Abweichende Lieferfolge im MES-Vergleich")
        referenz.append(
            dict(seed=seed, **geliefert, letzte_montage=letzte_montage, letztes_produkt=max(enden))
        )
    gesamt = k["gesamt"]
    belegt = sum(kommissioniert.get(c, dauer) - t for c, t in beginn.items())
    kap = wert(sim.anlage, "kommissionierplatz.gleichzeitige_chargen")
    fertig = sum(a["fertig"] for a in k["auftraege"])
    return dict(
        fall=name,
        seed=seed,
        laufzeit_s=dauer,
        produkte_fertig=fertig,
        produkte_offen=sum(a["produkte"] for a in k["auftraege"]) - fertig,
        auftraege_fertig=len(enden),
        auftraege_offen=len(k["auftraege"]) - len(enden),
        rass3_fertig=k["je_station"]["RASS3"]["montagen_abgeschlossen"],
        restbedarf_saetze=gesamt["restbedarf"],
        boxfuellung=gesamt["boxauslastung_mittel"],
        kommissionierplatz=belegt / (dauer * kap),
        flotte=gesamt["flottenanteil"],
        **{s: 1 - g["stationsstillstand_s"] / dauer for s, g in k["je_station"].items()},
        ohne_fortschritt_s=dauer - k["letzter_fortschritt_s"],
        **{f"warten_{u}_satz_s": t for u, t in gesamt["warten_s"].items()},
    )


def studie(ziel: Path) -> None:
    ziel.mkdir(parents=True, exist_ok=False)
    basis = lade_alle()["normalbetrieb"]
    anlage = lade_anlage()
    faelle = list(_faelle(basis))
    _json(ziel / "faelle.json", faelle)
    (ziel / "normalmodell.json").write_bytes(PROFIL.read_bytes())
    laeufe, boxen, referenz, auftraege, statistik = [], [], [], [], []
    vergleich = {}
    for fall in faelle:
        name = fall["name"]
        werte = []
        for seed in fall["replikationen"]["seeds"]:
            sim = Simulation(anlage, fall, erzeuge("V0"), seed, REFERENZ if name == "mes" else None)
            lauf = _messung(sim, fall, seed, boxen, referenz, auftraege)
            laeufe.append(lauf)
            werte.append(lauf)
            if name == "schicht_8":
                vergleich[seed] = lauf["produkte_fertig"]
        for feld in (
            "produkte_fertig",
            "auftraege_fertig",
            "produkte_offen",
            "kommissionierplatz",
            "flotte",
            "RASS1",
            "RASS2",
            "RASS3",
        ):
            statistik.append(dict(fall=name, groesse=feld, **_statistik([w[feld] for w in werte])))
        if name.startswith("probe_"):
            delta = [w["produkte_fertig"] - vergleich[w["seed"]] for w in werte]
            statistik.append(dict(fall=name, groesse="delta_produkte", **_statistik(delta)))
        if name.startswith("einzel_"):
            zeiten = [a["durchlauf_s"] for a in auftraege if a["fall"] == name]
            statistik.append(dict(fall=name, groesse="durchlauf_s", **_statistik(zeiten)))
    fuellungen = defaultdict(list)
    for b in boxen:
        # RASS3 hat genau eine Box je Einzelversuch, für jede Füllung von 1 bis 8.
        if b["station"] == "RASS3":
            fuellungen[b["teile"]].append(b)
    for teile, gruppe in sorted(fuellungen.items()):
        for feld in ("kommissionierung_s", "bis_lieferung_s"):
            statistik.append(
                dict(fall=f"box_{teile}", groesse=feld, **_statistik([b[feld] for b in gruppe]))
            )
    _csv(ziel / "laeufe.csv", laeufe)
    _csv(ziel / "auftraege.csv", auftraege)
    _csv(ziel / "boxen.csv", boxen)
    _csv(ziel / "statistik.csv", statistik)
    _csv(ziel / "referenz_seeds.csv", referenz)
    _csv(
        ziel / "referenz.csv",
        [
            dict(messpunkt=k, beobachtet_s=v, **_statistik([r[k] for r in referenz]))
            for k, v in BEOBACHTET.items()
        ],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ausgabe", type=Path, default=ERGEBNISSE / "normalstudie")
    studie(parser.parse_args().ausgabe)
