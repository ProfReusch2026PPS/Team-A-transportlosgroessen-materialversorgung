"""Lesefassungen der dynamischen AP5-Tabellen für deutschsprachiges Excel."""

from pathlib import Path

import pandas as pd

ERGEBNISTABELLEN = ("vergleich", "durchlauf", "groessen", "paarvergleich", "referenz")
DETAILTABELLEN = ("laeufe", "stationen", "auftraege")

ANTEILE = {
    "Kommissionierplatz": "Auslastung Kommissionierplatz",
    "Robotinos": "Auslastung Robotinos",
    "RASS1": "Auslastung RASS1",
    "RASS2": "Auslastung RASS2",
    "RASS3": "Auslastung RASS3",
    "Transportboxen": "Auslastung Transportboxen",
    "fuellung": "Boxfüllung (K3)",
    "flottenanteil": "Flottenanteil",
    "quote_2h": "Abschluss binnen 2 h",
}

SPALTEN = {
    "fall": "Szenario",
    "seed": "Zufallsstart (Seed)",
    "verfahren": "Verfahren",
    "station": "Station",
    "auftrag": "Auftragsnummer",
    "eingang_s": "Eingangszeit [s]",
    "ende_s": "Endzeit [s]",
    "eingang": "Produkte eingegangen",
    "rass3": "Produkte an RASS3 montiert",
    "produkte": "Produkte fertig",
    "offen": "Produkte offen",
    "auftraege": "Aufträge abgeschlossen",
    "offene_auftraege": "Aufträge offen",
    "durchlauf_s": "Mittlere Auftragsdauer [s]",
    "beobachtet_2h": "Aufträge mit mindestens 2 h Beobachtungszeit",
    "binnen_2h": "Davon binnen 2 h abgeschlossen",
    "warnung": "Fortschrittswarnung (1 = ja)",
    "warnungen": "Läufe mit Fortschrittswarnung",
    **{f"schicht_{i}": f"Produkte fertig in Schicht {i}" for i in (1, 2, 3)},
    **{feld: f"{titel} [%]" for feld, titel in ANTEILE.items()},
    "hin": "Hinfahrten (K1)",
    "rueck": "Rückfahrten (K1)",
    "saetze_pro_box": "Mittlere Sätze je Box",
    "fahrzeug_hin_s": "Fahrzeugbindung Hinfahrt (K2) [s]",
    "fahrzeug_rueck_s": "Fahrzeugbindung Rückfahrt (K2) [s]",
    "k4_s": "Mittlere Bereitstellungszeit (K4) [s]",
    "k4_p90_s": "Bereitstellungszeit P90 (K4) [s]",
    "k5_s": "Mittlere Montageverzögerung (K5) [s]",
    "k6": "Offene Materialanforderungen (K6)",
    "k8": "Verpasste Montagemöglichkeiten (K8)",
    "k9_s": "Unbelegte Stationszeit (K9) [s]",
    "montagen": "Montagen",
    "warten_buendelung_satzsekunden": "Warten auf Bündelung (K7) [Satzsekunden]",
    "warten_bestand_satzsekunden": "Warten auf Bestand (K7) [Satzsekunden]",
    "warten_box_satzsekunden": "Warten auf Box (K7) [Satzsekunden]",
    "warten_kommissionierung_satzsekunden": "Warten auf Kommissionierung (K7) [Satzsekunden]",
    "warten_transport_satzsekunden": "Warten auf Transport (K7) [Satzsekunden]",
    "warten_stationskapazitaet_satzsekunden": "Warten auf Stationskapazität (K7) [Satzsekunden]",
    "n": "Anzahl Läufe",
    "produkte_sd": "Standardabweichung fertige Produkte",
    "produkte_p10": "Fertige Produkte P10",
    "produkte_p90": "Fertige Produkte P90",
    "eingegangen": "Aufträge eingegangen",
    "abgeschlossen": "Aufträge abgeschlossen",
    "mittel_s": "Mittlere Auftragsdauer [s]",
    "sd_s": "Standardabweichung der Auftragsdauer [s]",
    "median_s": "Median der Auftragsdauer [s]",
    "p90_s": "Auftragsdauer P90 [s]",
    "vergleich": "Vergleich (Differenz)",
    "groesse": "Kennzahl mit Einheit",
    "mittel": "Mittlere Differenz",
    "ki95_unten": "95-%-Konfidenzintervall unten",
    "ki95_oben": "95-%-Konfidenzintervall oben",
    "messpunkt": "Messpunkt",
    "mes_s": "MES-Zeit [s]",
    "modell_s": "Simulierte Zeit [s]",
}


def exportiere_tabellen(ziel: Path) -> None:
    """Die ungerundeten Quelldateien im Laufordner bleiben unverändert."""
    for ordner, namen, formatierung in (
        ("ergebnisse", ERGEBNISTABELLEN, "%.2f"),
        ("details", DETAILTABELLEN, "%.6f"),
    ):
        ausgabe = ziel / ordner
        ausgabe.mkdir()
        for name in namen:
            datei = f"{name}.csv"
            tabelle = pd.read_csv(ziel / datei, float_precision="round_trip")
            titel = SPALTEN.copy()
            for feld in tabelle.columns.intersection(list(ANTEILE)):
                tabelle[feld] *= 100
            if name in ("auftraege", "groessen"):
                titel["produkte"] = "Produkte je Auftrag"
            if name == "auftraege":
                titel.update(fertig="Produkte fertig", durchlauf_s="Auftragsdauer [s]")
            elif name == "paarvergleich":
                titel["n"] = "Anzahl Laufpaare"
                tabelle["groesse"] = tabelle["groesse"].map(titel.__getitem__)
            elif name == "laeufe":
                for feld in ("schicht_2", "schicht_3"):
                    tabelle[feld] = tabelle[feld].astype("Int64")
            tabelle.rename(columns=titel.__getitem__).to_csv(
                ausgabe / datei,
                index=False,
                encoding="utf-8-sig",
                sep=";",
                decimal=",",
                float_format=formatierung,
                lineterminator="\n",
            )
