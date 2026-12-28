"""AP5: gepaarter Vergleich vollständiger Aufträge bei einer und drei Schichten."""

from __future__ import annotations

import argparse
import json
import random
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from statistics import fmean

import pandas as pd

from matsim.daten.normalmodell import PROFIL
from matsim.experimente.ap5_csv import exportiere_tabellen
from matsim.experimente.kampagne import _intervall, _json, _kennzeile
from matsim.experimente.normalbetrieb import BEOBACHTET, REFERENZ
from matsim.experimente.szenario import lade_alle
from matsim.experimente.tageslauf import mit_variante, schreibe_csv
from matsim.kennzahlen.ereignisprotokoll import Ereignistyp as T
from matsim.kennzahlen.kennzahlen import auftragsbilanz, berechne_kennzahlen
from matsim.kennzahlen.pruefung import pruefe_protokoll
from matsim.kennzahlen.tageskennzahlen import tageskennzahlen
from matsim.modell.anlage import lade_anlage
from matsim.modell.simulation import Simulation
from matsim.modell.verlauf import bedarfsverlauf
from matsim.pfade import ERGEBNISSE
from matsim.regeln.verfahren import erzeuge

SCHICHT = 8 * 3600
SEEDS = range(201, 261)


def faelle() -> dict[str, dict]:
    profil = json.loads(PROFIL.read_bytes())
    basis = lade_alle()["tagesbetrieb_normal"]
    basis["replikationen"] = dict(anzahl=len(SEEDS), seeds=list(SEEDS))
    basis["bedarf"]["groessenverteilung"] = {
        int(k): v for k, v in profil["auftragsgroessen"].items()
    }
    basis["zeiten"]["stoerungen"] = 0
    basis["anlage_abweichungen"]["box.transportboxen_frei"] = 7
    for pfad in basis["anlage_abweichungen"]:
        if pfad.startswith("materiallager."):
            basis["anlage_abweichungen"][pfad] = 400
    basis["verfahren_parameter"]["V2"]["fuellschwelle_positionen"] = 4
    varianten = {}
    for h in (8, 24):
        for name, takt in (
            ("gering", 1800),
            ("normal", 900),
            ("spitze", 900),
            ("hoch", 360),
            ("normal_stoerungen", 900),
            ("hoch_stoerungen", 360),
        ):
            varianten[f"{name}_{h}h"] = dict(
                laufzeit={"max_laufzeit_s": h * 3600},
                bedarf={"zwischenankunft_s": takt},
                zeiten={"stoerungen": int(name.endswith("_stoerungen"))},
            )
    varianten.update(
        takt_8h=dict(bedarf=dict(muster="gleichmaessig", produkte=32, zwischenankunft_s=900)),
        drei_boxen_8h=dict(anlage={"box.transportboxen_frei": 3}),
        ein_platz_8h=dict(anlage={f"stationen.RASS{i}.uebergabeplaetze": 1 for i in (1, 2, 3)}),
        ueberlast_8h=dict(bedarf={"zwischenankunft_s": 240}),
        basis_12=dict(
            bedarf=dict(muster="gleichmaessig", produkte=12, zwischenankunft_s=240),
            laufzeit={"max_laufzeit_s": 43200},
        ),
        referenz=dict(anlage={"fahrzeuge.anzahl": 2}),
    )
    for gruppe in ("fahrzeuge", "kommissionierplatz"):
        varianten[f"probe_{gruppe}_8h"] = dict(
            bedarf={"zwischenankunft_s": 360}, zeiten={"schneller": gruppe}
        )
    ergebnis = {}
    for name, variante in varianten.items():
        fall = mit_variante(basis, variante)
        fall["name"] = name
        if name == "referenz":
            fall["verfahren"] = ["V0"]
            fall["bedarf"] = dict(
                muster="auftraege",
                produkte=3,
                auftragsgroessen=[1, 2],
                zwischenankunft_s=0,
                zufahrt_s=35,
                freigabe="bei_freiem_traeger",
            )
        elif name.startswith("probe_"):
            fall["verfahren"] = ["V4"]
        ergebnis[name] = fall
    return ergebnis


def eingaben(fall, seed):
    if fall["name"] == "referenz":
        return REFERENZ
    plan = tuple(
        a
        for a in bedarfsverlauf(fall["bedarf"], seed)
        if a.eingang_s < fall["laufzeit"]["max_laufzeit_s"]
    )
    if not fall["name"].startswith("spitze_"):
        return plan
    spitze = []
    for a in plan:
        t = a.eingang_s
        seit_beginn = t % SCHICHT
        if 7200 <= seit_beginn < 14400:
            t -= (seit_beginn - 7200) * 7 / 8
        spitze.append(replace(a, eingang_s=t, freigabe_s=t))
    return tuple(spitze)


def _bilanz(p, anlage, horizont):
    k = berechne_kennzahlen(p, anlage)
    tag = tageskennzahlen(p, anlage, horizont)
    auftraege = k["auftraege"] if "auftraege" in k else auftragsbilanz(p)
    fertig = [a["durchlauf_s"] for a in auftraege if a["ende_s"] is not None]
    offen = [a for a in auftraege if a["ende_s"] is None]
    beobachtet = [a for a in auftraege if a["eingang_s"] <= horizont - 7200]
    enden = [e.zeit_s for e in p if e.ereignis == T.PRODUKT_ENDE]
    if sum(a["fertig"] for a in auftraege) != len(enden) or len(enden) > tag["produkte_fertig"]:
        raise ValueError("Produktbilanz widerspricht Montage- oder Auftragsbilanz")
    alt = max((horizont - a["eingang_s"] for a in offen), default=0)
    pause = horizont - (k["letzter_fortschritt_s"] or 0)
    lauf = dict(
        eingang=tag["produkte_eingegangen"],
        rass3=tag["produkte_fertig"],
        produkte=len(enden),
        offen=tag["produkte_eingegangen"] - len(enden),
        auftraege=len(fertig),
        offene_auftraege=len(offen),
        durchlauf_s=fmean(fertig) if fertig else None,
        beobachtet_2h=len(beobachtet),
        binnen_2h=sum(
            a["durchlauf_s"] is not None and a["durchlauf_s"] <= 7200 for a in beobachtet
        ),
        warnung=int(min(alt, pause) > 3600),
        **{
            f"schicht_{i + 1}": sum(i * SCHICHT < t <= (i + 1) * SCHICHT for t in enden)
            if horizont > i * SCHICHT
            else None
            for i in range(3)
        },
        **tag["auslastung"],
    )
    gruppen = {}
    for station, g in {"gesamt": k["gesamt"], **k["je_station"]}.items():
        zeile = _kennzeile(g)
        zeile["flottenanteil"] = (zeile["fahrzeug_hin_s"] + zeile["fahrzeug_rueck_s"]) / (
            horizont * anlage["fahrzeuge"]["anzahl"]["wert"]
        )
        zeile["k9_s"] += (horizont - p[-1].zeit_s) * (
            len(k["je_station"]) if station == "gesamt" else 1
        )
        gruppen[station] = zeile
    return lauf, auftraege, gruppen


def _vergleich(auftrag):
    fall, seed, anlage = auftrag
    name = fall["name"]
    plan = eingaben(fall, seed)
    horizont = fall["laufzeit"]["max_laufzeit_s"]
    laeufe, auftraege, stationen, referenz = [], [], [], []
    for v in fall["verfahren"]:
        schluessel = dict(fall=name, seed=seed, verfahren=v)
        regel = erzeuge(v, **fall["verfahren_parameter"].get(v, {}))
        sim = Simulation(anlage, fall, regel, seed, plan)
        p = sim.laufe().ereignisse
        if fehler := pruefe_protokoll(p, sim.anlage):
            raise ValueError(f"{schluessel}: {fehler[:3]}")
        if name in ("basis_12", "referenz") and p[-1].zustand_neu != "endkriterium":
            raise ValueError(f"{schluessel}: endlicher Auftragssatz nicht abgeschlossen")
        if name == "referenz":
            messung = {
                e.ressource.partition(".")[0]: e.zeit_s for e in p if e.ereignis == T.LIEFERUNG
            }
            if list(messung) != ["RASS1", "RASS2", "RASS3"]:
                raise ValueError(f"{schluessel}: falsche Lieferfolge")
            for key, typ in (
                ("letzte_montage", T.MONTAGE_ENDE),
                ("letztes_produkt", T.PRODUKT_ENDE),
            ):
                messung[key] = max(e.zeit_s for e in p if e.ereignis == typ)
            referenz.extend(
                dict(seed=seed, messpunkt=k, mes_s=BEOBACHTET[k], modell_s=t)
                for k, t in messung.items()
            )
            continue
        lauf, bilanzen, gruppen = _bilanz(p, sim.anlage, horizont)
        if lauf["eingang"] != len(plan) or gruppen["gesamt"]["warten_bestand_satzsekunden"]:
            raise ValueError(f"{schluessel}: unerwarteter Eingang oder Materialmangel im Lager")
        laeufe.append({**schluessel, **lauf, **gruppen["gesamt"]})
        auftraege.extend({**schluessel, **a} for a in bilanzen)
        stationen.extend(
            dict(**schluessel, station=s, **g) for s, g in gruppen.items() if s != "gesamt"
        )
    return laeufe, auftraege, stationen, referenz


def _tabellen(ziel: Path, laeufe, auftraege):
    daten = pd.DataFrame(laeufe)
    a = pd.DataFrame(auftraege)
    gruppe = ["fall", "verfahren"]
    laufe = daten.groupby(gruppe)
    mittel = laufe.mean(numeric_only=True).drop(columns="seed")
    mittel["n"] = laufe.size()
    mittel["produkte_sd"] = laufe.produkte.std()
    mittel["produkte_p10"] = laufe.produkte.quantile(0.1)
    mittel["produkte_p90"] = laufe.produkte.quantile(0.9)
    mittel["quote_2h"] = laufe.binnen_2h.sum() / laufe.beobachtet_2h.sum()
    mittel["warnungen"] = laufe.warnung.sum()
    mittel.drop(columns="warnung").to_csv(ziel / "vergleich.csv")
    for spalten, datei in ((gruppe, "durchlauf"), ([*gruppe, "produkte"], "groessen")):
        dauer = a.groupby(spalten).durchlauf_s
        stat = dauer.agg(["size", "count", "mean", "std", "median"])
        stat.columns = ["eingegangen", "abgeschlossen", "mittel_s", "sd_s", "median_s"]
        stat["p90_s"] = dauer.quantile(0.9)
        stat.to_csv(ziel / f"{datei}.csv")
    paare = []
    for name, block in daten.groupby("fall"):
        ref = block[block.verfahren == "V4"].set_index("seed")
        for v, zeilen in block[block.verfahren != "V4"].groupby("verfahren"):
            gegner = zeilen.set_index("seed")
            for feld in ("produkte", "durchlauf_s", "hin", "k5_s"):
                delta = (ref[feld] - gegner[feld]).dropna().tolist()
                if len(delta) < 2:
                    raise ValueError(f"{name}/{v}: zu wenige Paare für {feld}")
                lo, hi = _intervall(delta, random.Random(f"AP5/{name}/{v}/{feld}"))
                paare.append(
                    dict(
                        fall=name,
                        vergleich=f"V4-{v}",
                        groesse=feld,
                        n=len(delta),
                        mittel=fmean(delta),
                        ki95_unten=lo,
                        ki95_oben=hi,
                    )
                )
    schreibe_csv(paare, ziel / "paarvergleich.csv")


def studie(ziel: Path, prozesse: int = 4):
    versuche = faelle()
    anlage = lade_anlage()
    ziel.mkdir(parents=True, exist_ok=False)
    _json(ziel / "faelle.json", versuche)
    tabellen = {k: [] for k in ("laeufe", "auftraege", "stationen", "referenz")}
    with ProcessPoolExecutor(max_workers=prozesse) as pool:
        jobs = ((fall, seed, anlage) for fall in versuche.values() for seed in SEEDS)
        for ergebnis in pool.map(_vergleich, jobs):
            for t, zeilen in zip(tabellen.values(), ergebnis, strict=True):
                t.extend(zeilen)
    for name, t in tabellen.items():
        schreibe_csv(t, ziel / f"{name}.csv")
    _tabellen(ziel, tabellen["laeufe"], tabellen["auftraege"])
    exportiere_tabellen(ziel)
    print(f"{len(tabellen['laeufe'])} Vergleichsläufe und {len(SEEDS)} Referenzläufe: {ziel}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ausgabe", type=Path, default=ERGEBNISSE / "ap5_lauf")
    parser.add_argument("--prozesse", type=int, default=4)
    args = parser.parse_args()
    studie(args.ausgabe, args.prozesse)
