"""Unabhängige Prüfregeln (getrennt von Planung und Simulation aufrufbar).

Die Prüfung liest nur Fachobjekte bzw. das Ereignisprotokoll und kennt weder das
Planungsverfahren noch den Simulationscode. Verstöße werden gemeldet, nie repariert.

Die Prüfung spielt fachliche Übergänge nach. Sie verwendet weder gemeldete Kennzahlen
noch private Informationen der Simulation. Ein Zeitlimit ist kein regulärer Abschluss.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from math import isclose, isfinite

from matsim.kennzahlen.ereignisprotokoll import Ereignis, Warteursache
from matsim.kennzahlen.ereignisprotokoll import Ereignistyp as T
from matsim.modell.typen import Boxplatz, Charge, Materialsatz


@dataclass(frozen=True)
class Verstoss:
    regel: str
    beschreibung: str


def satz_vollstaendig_in_box(satz: Materialsatz, plaetze: Iterable[Boxplatz]) -> bool:
    """Prüft, ob alle Komponenten des Satzes in derselben Box liegen und ihm zugeordnet sind.

    Teile ohne Zuordnung zur Anforderung des Satzes zählen nicht; getrennte Teillieferungen
    erfüllen den Bedarf nicht.
    """
    vorhanden = Counter(
        platz.pno
        for platz in plaetze
        if platz.pno != 0 and platz.anforderung_id == satz.anforderung_id
    )
    return all(vorhanden[pno] >= menge for pno, menge in satz.komponenten)


def pruefe_charge(
    charge: Charge, box_positionen: int, zulaessige_teile: Mapping[str, frozenset[int]]
) -> list[Verstoss]:
    """Prüft Boxkapazität, Stationsreinheit, zulässige Inhalte und eindeutige Zuordnung."""
    verstoesse: list[Verstoss] = []
    if not charge.saetze:
        verstoesse.append(Verstoss("charge_leer", f"{charge.id} enthält keinen Satz"))
    if charge.positionen > box_positionen:
        verstoesse.append(
            Verstoss(
                "boxkapazitaet",
                f"{charge.id}: {charge.positionen} Positionen bei {box_positionen} Boxpositionen",
            )
        )
    erlaubt = zulaessige_teile.get(charge.station, frozenset())
    for satz in charge.saetze:
        if satz.station != charge.station:
            verstoesse.append(
                Verstoss(
                    "stationsreinheit",
                    f"{charge.id}: Satz {satz.anforderung_id} gehört zu {satz.station}",
                )
            )
        for pno, menge in satz.komponenten:
            if menge <= 0:
                verstoesse.append(
                    Verstoss("stueckzahl", f"{satz.anforderung_id}: Menge {menge} für Teil {pno}")
                )
            if pno not in erlaubt:
                verstoesse.append(
                    Verstoss(
                        "zulaessiger_inhalt",
                        f"{charge.id}: Teil {pno} ist für {charge.station} nicht zulässig",
                    )
                )
    doppelt = [a for a, n in Counter(s.anforderung_id for s in charge.saetze).items() if n > 1]
    for anforderung_id in doppelt:
        verstoesse.append(
            Verstoss("zuordnung", f"{charge.id}: Anforderung {anforderung_id} mehrfach enthalten")
        )
    return verstoesse


def pruefe_mengenbilanz(
    protokoll: Sequence[Ereignis], anfangsbestand: Mapping[int, int]
) -> list[Verstoss]:
    """Jede Umbuchung braucht positive Stückzahlen und Deckung im richtigen Quellkonto."""
    fehler = []
    frei = Counter(anfangsbestand)
    reserviert, beladen, boxinhalt = Counter(), Counter(), Counter()
    for e in protokoll:
        typ, a, b, p, n = e.ereignis, e.anforderung_id, e.box_id, e.pno, e.menge
        if typ == T.LEERBOX_RUECK_BEGINN and boxinhalt[b] != 0:
            fehler.append(_fehler("mengenbilanz", e, f"Rückfahrt mit {boxinhalt[b]} Teilen"))
        if typ not in (T.TEIL_GEPICKT, T.KOMPONENTE_VERBRAUCHT) and not (
            typ == T.RESERVIERT and e.ressource == "lager"
        ):
            continue
        if not a or not b or p not in anfangsbestand or type(n) is not int or n <= 0:
            fehler.append(_fehler("mengenbilanz", e, "unzulässige Bestandsbewegung"))
            continue
        if typ == T.RESERVIERT:
            quelle, key = frei, p
            reserviert[a, e.charge_id, b, p] += n
        elif typ == T.TEIL_GEPICKT:
            quelle, key = reserviert, (a, e.charge_id, b, p)
            beladen[a, b, p] += n
            boxinhalt[b] += n
        else:
            quelle, key = beladen, (a, b, p)
            boxinhalt[b] -= n
        quelle[key] -= n
        if quelle[key] < 0:
            fehler.append(_fehler("mengenbilanz", e, f"negativer Quellbestand für {key}"))
    return fehler


def _fehler(regel, e, text):
    return Verstoss(regel, f"#{e.lfd_nr} bei {e.zeit_s:g}s ({e.ereignis}): {text}")


def _ressourcenschluessel(r, b):
    # Der Kommissionierplatz kann mehrere unabhängige Chargenplätze haben.
    return (r, b if r in {"box", "kommissionierplatz"} else "")


def _passend(inhaber, e):
    return bool(
        inhaber
        and inhaber.box_id == e.box_id
        and (not e.charge_id or inhaber.charge_id == e.charge_id)
        and (not inhaber.anforderung_id or inhaber.anforderung_id == e.anforderung_id)
    )


def pruefe_doppelbindungen(protokoll: Sequence[Ereignis]) -> list[Verstoss]:
    """Besitzer jedes Tokens, einschließlich Boxzyklus, Fahrzeug und Montageplatz."""
    fehler = []
    belegt = {}
    platz_je_box = {}
    fahrt = {}
    fahrzeug_je_box = {}
    for e in protokoll:
        typ, r, b = e.ereignis, e.ressource, e.box_id
        key = _ressourcenschluessel(r, b)
        if typ == T.RESERVIERT and r != "lager":
            if not b:
                fehler.append(_fehler("ressourcenbindung", e, "physische Box-ID fehlt"))
            if key in belegt:
                fehler.append(_fehler("doppelbindung", e, f"{key} bereits belegt"))
            belegt[key] = e
            if ".platz_" in r:
                if b in platz_je_box:
                    fehler.append(_fehler("doppelbindung", e, f"Box {b} belegt zwei Plätze"))
                platz_je_box[b] = r
            if r.startswith("fahrzeug_"):
                if b in fahrzeug_je_box:
                    fehler.append(_fehler("doppelbindung", e, f"Box {b} bindet zwei Fahrzeuge"))
                if b not in platz_je_box:
                    fehler.append(
                        _fehler("ressourcenbindung", e, "Fahrzeugbindung vor Platzbindung")
                    )
                fahrzeug_je_box[b] = r
                fahrt[r] = "reserviert"
        elif typ == T.RESERVIERUNG_AUFGELOEST:
            if not _passend(belegt.pop(key, None), e):
                fehler.append(_fehler("ressourcenbindung", e, f"falsche Freigabe von {key}"))
            if ".platz_" in r:
                platz_je_box.pop(b, None)
            if r.startswith("fahrzeug_"):
                if fahrt.pop(r, None) != "beendet":
                    fehler.append(
                        _fehler("ressourcenbindung", e, "Fahrzeugfreigabe ohne Fahrtende")
                    )
                fahrzeug_je_box.pop(b, None)
        elif typ in {
            T.KOMMISSIONIERUNG_BEGINN,
            T.KOMMISSIONIERUNG_ENDE,
            T.TEIL_GEPICKT,
            T.LIEFERUNG,
            T.TRANSPORT_BEGINN,
            T.TRANSPORT_ENDE,
            T.LEERBOX_RUECK_BEGINN,
            T.LEERBOX_RUECK_ENDE,
            T.MONTAGE_BEGINN,
            T.MONTAGE_ENDE,
            T.KOMPONENTE_VERBRAUCHT,
        }:
            if not _passend(belegt.get(key), e):
                fehler.append(_fehler("ressourcenbindung", e, f"{key} nicht passend reserviert"))
            if typ in {T.TRANSPORT_BEGINN, T.LEERBOX_RUECK_BEGINN} and b not in platz_je_box:
                fehler.append(_fehler("ressourcenbindung", e, "Übergabeplatz fehlt"))
            if typ in {T.TRANSPORT_BEGINN, T.LEERBOX_RUECK_BEGINN}:
                if fahrt.get(r) != "reserviert":
                    fehler.append(_fehler("ressourcenbindung", e, "Fahrt ohne neue Bindung"))
                fahrt[r] = "unterwegs"
            if typ in {T.TRANSPORT_ENDE, T.LEERBOX_RUECK_ENDE}:
                if fahrt.get(r) != "unterwegs":
                    fehler.append(_fehler("ressourcenbindung", e, "Fahrtende ohne Fahrtbeginn"))
                fahrt[r] = "beendet"
        if typ in {T.CHARGE_GEBUNDEN, T.TRANSPORT_BEGINN, T.LIEFERUNG, T.LEERBOX_RUECK_ENDE}:
            if not _passend(belegt.get(("box", b)), e):
                fehler.append(_fehler("ressourcenbindung", e, "Box nicht passend gebunden"))
        if typ == T.LAUF_ENDE and e.zustand_neu == "endkriterium" and belegt:
            fehler.append(_fehler("ressourcenbindung", e, f"{len(belegt)} Ressourcen noch belegt"))
        if typ == T.LAUF_ENDE and "reserviert" in fahrt.values():
            fehler.append(_fehler("ressourcenbindung", e, "gebundenes Fahrzeug ohne Fahrauftrag"))
    return fehler


def pruefe_kapazitaeten(protokoll: Sequence[Ereignis], anlage: Mapping) -> list[Verstoss]:
    """Prüft die zulässigen physischen Ressourcen-IDs sowie die Zahl aktiver Reservierungen."""
    fehler = []
    boxen = {str(i + 1) for i in range(anlage["box"]["transportboxen_frei"]["wert"])}
    fahrzeuge = {f"fahrzeug_{i + 1}" for i in range(anlage["fahrzeuge"]["anzahl"]["wert"])}
    gruppen = {r: "fahrzeug" for r in fahrzeuge}
    kap = {
        "box": len(boxen),
        "fahrzeug": len(fahrzeuge),
        "kommissionierplatz": anlage["kommissionierplatz"]["gleichzeitige_chargen"]["wert"],
    }
    gruppen.update(box="box", kommissionierplatz="kommissionierplatz")
    for station, daten in anlage["stationen"].items():
        gruppen[station] = station
        kap[station] = 1
        plaetze = daten["uebergabeplaetze"]["wert"]
        kap[f"platz_{station}"] = plaetze
        for nr in range(1, plaetze + 1):
            gruppen[f"{station}.platz_{nr}"] = f"platz_{station}"
    aktiv = Counter()
    for e in protokoll:
        if e.box_id and e.box_id not in boxen:
            fehler.append(_fehler("kapazitaet", e, f"unbekannte Box {e.box_id}"))
        if (
            e.ereignis == T.TRANSPORT_BEGINN
            and not 0 < e.menge <= anlage["box"]["positionen"]["wert"]
        ):
            fehler.append(_fehler("boxkapazitaet", e, f"{e.menge} belegte Boxpositionen"))
        if e.ereignis not in (T.RESERVIERT, T.RESERVIERUNG_AUFGELOEST) or e.ressource == "lager":
            continue
        gruppe = gruppen.get(e.ressource)
        if not gruppe:
            fehler.append(_fehler("kapazitaet", e, f"unbekannte Ressource {e.ressource}"))
            continue
        aktiv[gruppe] += 1 if e.ereignis == T.RESERVIERT else -1
        if not 0 <= aktiv[gruppe] <= kap[gruppe]:
            fehler.append(_fehler("kapazitaet", e, f"{gruppe}: {aktiv[gruppe]} von {kap[gruppe]}"))
    return fehler


def pruefe_vorgaenger(
    protokoll: Sequence[Ereignis], anlage: Mapping | None = None
) -> list[Verstoss]:
    """Reihenfolge und Eigentümer von Teilen, Sätzen, Chargen und wiederverwendeten Boxen."""
    fehler = []
    bedarf, zuordnung, box, station, phase, box_charge, fahrzeug = {}, {}, {}, {}, {}, {}, {}
    mitglieder = defaultdict(list)
    gebildet, begonnen, fertig = set(), set(), set()
    reserviert, gepickt, verbaut = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    ankunft, werkstueck, letzte_montage = {}, {}, {}
    gestartet, produziert = set(), set()
    material_bei_ankunft = {}
    arbeitsplan = ("RASS1", "RASS2", "RASS3")
    soll = {}
    bestand = Counter()
    freie_boxen = 0
    plaetze = set()
    if anlage is not None:
        soll = {
            s: Counter({int(p): v["wert"] for p, v in d["materialsatz"].items()})
            for s, d in anlage["stationen"].items()
        }
        bestand.update(
            {int(p): v["wert"] for p, v in anlage["materiallager"]["anfangsbestand"].items()}
        )
        freie_boxen = anlage["box"]["transportboxen_frei"]["wert"]
    for e in protokoll:
        typ, a, r, b = e.ereignis, e.anforderung_id, e.ressource, e.box_id
        # Rücktransport und Montage führen im Ereignis keine Chargennummer.
        c = e.charge_id or (zuordnung.get(a) if a else box_charge.get(b))

        def meldung(text, ereignis=e):
            fehler.append(_fehler("vorgaenger", ereignis, text))

        if a and a not in bedarf and typ != T.BEDARF_EINGANG:
            meldung("Bedarfseingang fehlt")
        transition = _BOXWECHSEL.get(typ)
        if typ == T.RESERVIERT and r == "box":
            transition = ("frei", "in_kommissionierung")
        if transition and (e.zustand_alt, e.zustand_neu) != transition:
            meldung("gemeldeter Boxzustandswechsel passt nicht zum Vorgang")
        if typ == T.RESERVIERT:
            if r == "box":
                freie_boxen -= 1
            elif ".platz_" in r:
                plaetze.add(b)
            elif r == "lager":
                bestand[e.pno] -= e.menge
        elif typ == T.RESERVIERUNG_AUFGELOEST:
            if r == "box":
                freie_boxen += 1
            elif ".platz_" in r:
                plaetze.discard(b)
        if typ == T.WARTEN_BEGINN and anlage is not None:
            if c is None:
                rezept = soll.get(bedarf.get(a), {})
                if any(bestand[p] < n for p, n in rezept.items()):
                    moeglich = {Warteursache.BESTAND}
                elif freie_boxen == 0:
                    moeglich = {Warteursache.BOX}
                else:
                    moeglich = {Warteursache.BUENDELUNG}
            elif phase.get(c) == "gebunden":
                moeglich = {Warteursache.BUENDELUNG, Warteursache.KOMMISSIONIERUNG}
            elif phase.get(c) == "kommissioniert_wird":
                moeglich = {Warteursache.KOMMISSIONIERUNG}
            elif phase.get(c) == "fertig":
                moeglich = {
                    Warteursache.TRANSPORT if box[c] in plaetze else Warteursache.STATIONSKAPAZITAET
                }
            else:
                moeglich = set()
            if e.ursache not in moeglich:
                fehler.append(
                    _fehler("warteursache", e, f"{a}: {e.ursache} passt nicht zum Zustand")
                )
        if typ == T.PRODUKT_START:
            w = e.werkstueck_id
            if not w or w in gestartet or f"A{w[1:]}-RASS1" not in bedarf:
                meldung("Produktstart ohne Bedarf oder doppelt")
            gestartet.add(w)
        elif typ == T.PRODUKT_ENDE:
            w = e.werkstueck_id
            if w not in gestartet or w in produziert or letzte_montage.get(w) != 2:
                meldung("Produktende ohne Start, vor RASS3 oder doppelt")
            produziert.add(w)
        elif typ == T.BEDARF_EINGANG:
            if not a or a in bedarf or r not in arbeitsplan:
                meldung("fehlende/doppelte Anforderung oder ungültiges Ziel")
            bedarf[a] = r
        elif typ == T.SATZ_GEBILDET:
            if a in gebildet or r != bedarf.get(a):
                meldung("Satz mehrfach gebildet oder am falschen Ziel")
            gebildet.add(a)
        elif typ == T.CHARGE_GEBUNDEN:
            if not e.charge_id or not b or a not in gebildet or a in zuordnung:
                meldung("Bindung ohne vollständige Identitäten, doppelt oder vor Satzbildung")
            if r != bedarf.get(a) or station.get(c, r) != r or box.get(c, b) != b:
                meldung("Ziel/Box einer Charge oder Anforderung widersprüchlich")
            if phase.get(c, "gebunden") != "gebunden":
                meldung("nachträgliche Chargenänderung")
            phase[c], station[c], box[c] = "gebunden", r, b
            box_charge[b], zuordnung[a] = c, c
            mitglieder[c].append(a)
        elif (typ == T.RESERVIERT and r == "lager") or typ == T.TEIL_GEPICKT:
            pick = typ == T.TEIL_GEPICKT
            if not a or not e.charge_id or zuordnung.get(a) != c or box.get(c) != b:
                meldung("Teil ohne passende Satz-, Chargen- und Boxbindung")
            if phase.get(c) != ("kommissioniert_wird" if pick else "gebunden"):
                meldung("Bestandsbewegung in falscher Phase")
            if pick:
                gepickt[a][e.pno] += e.menge
                if r != "kommissionierplatz" or gepickt[a][e.pno] > reserviert[a][e.pno]:
                    meldung("Pick vor Reservierung bzw. am falschen Platz")
            else:
                reserviert[a][e.pno] += e.menge
            if soll and (
                e.pno not in soll.get(bedarf.get(a), {})
                or reserviert[a][e.pno] > soll.get(bedarf.get(a), {}).get(e.pno, 0)
            ):
                meldung("unzulässiges Teil oder zu viele Teile für den Satz")
        elif typ in _CHARGENFOLGE:
            alt, neu = _CHARGENFOLGE[typ]
            if c is None or phase.get(c) != alt or box.get(c) != b:
                meldung(f"Charge/Box nicht im erwarteten Zustand {alt}")
            if typ not in {T.LEERBOX_RUECK_BEGINN, T.LEERBOX_RUECK_ENDE} and not e.charge_id:
                meldung("Chargen-ID der Versorgung fehlt")
            phase[c] = neu
            if (
                typ in {T.KOMMISSIONIERUNG_BEGINN, T.KOMMISSIONIERUNG_ENDE}
                and r != "kommissionierplatz"
            ):
                meldung("falscher Kommissionierplatz")
            if typ in {T.TRANSPORT_BEGINN, T.LEERBOX_RUECK_BEGINN}:
                if not r.startswith("fahrzeug_"):
                    meldung("Fahrt ohne Fahrzeug")
                fahrzeug[c] = r
            if typ in {T.TRANSPORT_ENDE, T.LEERBOX_RUECK_ENDE} and r != fahrzeug.get(c):
                meldung("Fahrzeugwechsel während der Fahrt")
            if typ == T.TRANSPORT_BEGINN:
                if not mitglieder[c] or e.menge != sum(gepickt[i].total() for i in mitglieder[c]):
                    meldung("gemeldete Beladung stimmt nicht mit tatsächlichen Picks überein")
                for i in mitglieder[c]:
                    if (
                        not gepickt[i]
                        or gepickt[i] != reserviert[i]
                        or (soll and gepickt[i] != soll.get(bedarf.get(i)))
                    ):
                        meldung(f"Satz {i} unvollständig in der Box")
            if typ == T.LIEFERUNG and r.partition(".platz_")[0] != station.get(c):
                meldung("Lieferung nicht am Ziel der Charge")
            if typ == T.LEERBOX_RUECK_BEGINN and any(
                verbaut[i] != gepickt[i] for i in mitglieder[c]
            ):
                meldung("Rücktransport vor Leerung der Box")
        elif typ == T.RESERVIERT and r.startswith("fahrzeug_"):
            if box.get(c) != b or phase.get(c) not in {"fertig", "geliefert"}:
                meldung("Fahrzeug ohne passende fertige Charge/abzuholende Leerbox")
        elif typ == T.RESERVIERUNG_AUFGELOEST and r == "box" and phase.get(c) != "zurueck":
            meldung("Box vor Rückkehr freigegeben")
        elif typ in {
            T.WERKSTUECK_ANKUNFT,
            T.WEITERFAHRT_MATERIALMANGEL,
            T.MONTAGE_BEGINN,
            T.MONTAGE_ENDE,
            T.KOMPONENTE_VERBRAUCHT,
        }:
            w = e.werkstueck_id
            if r != bedarf.get(a) or not w or werkstueck.setdefault(a, w) != w:
                meldung("Werkstück oder Montagestation passt nicht zur Anforderung")
            if gestartet and (w not in gestartet or a != f"A{w[1:]}-{r}"):
                meldung("Auftragsposition passt nicht zum gestarteten Werkstück")
            if typ == T.WERKSTUECK_ANKUNFT:
                if a in ankunft or a in begonnen:
                    meldung("erneute Ankunft ohne Weiterfahrt")
                erwartete = letzte_montage.get(w, -1) + 1
                if erwartete >= len(arbeitsplan) or r != arbeitsplan[erwartete]:
                    meldung("Stationsfolge des Werkstücks verletzt")
                ankunft[a] = e.zeit_s
                material_bei_ankunft[a] = phase.get(c) == "geliefert"
            elif typ == T.WEITERFAHRT_MATERIALMANGEL:
                if ankunft.pop(a, None) != e.zeit_s or material_bei_ankunft.get(a):
                    meldung("Weiterfahrt ohne passende Ankunft/fehlenden Satz")
            elif typ == T.MONTAGE_BEGINN:
                if (
                    a in begonnen
                    or a not in ankunft
                    or not material_bei_ankunft.get(a)
                    or phase.get(c) != "geliefert"
                    or box.get(c) != b
                ):
                    meldung("Montage ohne Ankunft/passende Lieferung oder doppelt")
                begonnen.add(a)
            elif typ == T.KOMPONENTE_VERBRAUCHT:
                verbaut[a][e.pno] += e.menge
                if (
                    a not in begonnen
                    or a in fertig
                    or b != box.get(c)
                    or verbaut[a][e.pno] > gepickt[a][e.pno]
                ):
                    meldung("Verbrauch außerhalb der Montage oder aus falschem Satz")
            else:
                if a not in begonnen or a in fertig or verbaut[a] != gepickt[a] or b != box.get(c):
                    meldung("Montageende ohne vollständige Montage")
                fertig.add(a)
                if r in arbeitsplan:
                    letzte_montage[w] = arbeitsplan.index(r)
        elif typ == T.LAUF_ENDE and e.zustand_neu == "endkriterium":
            if gestartet and (produziert != gestartet or produziert != set(werkstueck.values())):
                meldung("fehlendes Produktende")
            if any(letzte_montage.get(w) != len(arbeitsplan) - 1 for w in set(werkstueck.values())):
                meldung("nicht alle Werkstücke haben ihren Arbeitsplan abgeschlossen")
    return fehler


_CHARGENFOLGE = {
    T.KOMMISSIONIERUNG_BEGINN: ("gebunden", "kommissioniert_wird"),
    T.KOMMISSIONIERUNG_ENDE: ("kommissioniert_wird", "fertig"),
    T.TRANSPORT_BEGINN: ("fertig", "unterwegs"),
    T.TRANSPORT_ENDE: ("unterwegs", "angekommen"),
    T.LIEFERUNG: ("angekommen", "geliefert"),
    T.LEERBOX_RUECK_BEGINN: ("geliefert", "rueckfahrt"),
    T.LEERBOX_RUECK_ENDE: ("rueckfahrt", "zurueck"),
}

_BOXWECHSEL = {
    T.TRANSPORT_BEGINN: ("in_kommissionierung", "unterwegs"),
    T.LIEFERUNG: ("unterwegs", "an_station"),
    T.LEERBOX_RUECK_BEGINN: ("an_station", "leer_zurueck"),
    T.LEERBOX_RUECK_ENDE: ("leer_zurueck", "frei"),
}


def pruefe_abschluss(protokoll: Sequence[Ereignis]) -> list[Verstoss]:
    """Rekonstruiert Restbedarf unabhängig vom Ausweis des Kerns; prüft Ende und Zeitfolge."""
    fehler = []
    if not protokoll or protokoll[-1].ereignis != T.LAUF_ENDE:
        fehler.append(Verstoss("abschluss", "finales lauf_ende fehlt"))
    offen, gemeldet = {}, {}
    saetze = defaultdict(list)
    bedarf, montiert, gebunden, zurueck = set(), set(), set(), set()
    box_charge = {}
    zeit = 0.0
    for nr, e in enumerate(protokoll, 1):
        if e.lfd_nr != nr or not isfinite(e.zeit_s) or e.zeit_s < zeit:
            fehler.append(_fehler("zeitfolge", e, "Zeit oder laufende Nummer ungültig"))
        zeit = e.zeit_s
        typ, a, c = e.ereignis, e.anforderung_id, e.charge_id
        if typ == T.BEDARF_EINGANG:
            bedarf.add(a)
            offen[a] = "nicht_gebunden"
        elif typ == T.CHARGE_GEBUNDEN:
            offen[a] = "in_kommissionierung"
            saetze[c].append(a)
            gebunden.add(c)
            box_charge[e.box_id] = c
        elif typ == T.TRANSPORT_BEGINN:
            for aid in saetze[c]:
                offen[aid] = "unterwegs"
        elif typ == T.LIEFERUNG:
            for aid in saetze[c]:
                offen.pop(aid, None)
        elif typ == T.MONTAGE_ENDE:
            montiert.add(a)
        elif typ == T.LEERBOX_RUECK_ENDE:
            zurueck.add(box_charge.get(e.box_id))
        elif typ == T.RESTBEDARF:
            if a in gemeldet or e.zeit_s != protokoll[-1].zeit_s:
                fehler.append(_fehler("abschluss", e, "Restbedarf doppelt oder vor Laufende"))
            gemeldet[a] = e.zustand_neu
        elif typ == T.LAUF_ENDE:
            if nr != len(protokoll) or e.zustand_neu not in {"endkriterium", "max_laufzeit"}:
                fehler.append(_fehler("abschluss", e, "vorzeitiges/unbekanntes Laufende"))
            if e.zustand_neu == "endkriterium" and (
                offen or bedarf != montiert or gebunden != zurueck
            ):
                fehler.append(_fehler("abschluss", e, "reguläres Endkriterium nicht erreicht"))
    if gemeldet != offen:
        fehler.append(
            Verstoss("abschluss", f"Restbedarf falsch: ausgewiesen {gemeldet}, erwartet {offen}")
        )
    return fehler


def pruefe_zeitzerlegung(protokoll: Sequence[Ereignis]) -> list[Verstoss]:
    """Für gelieferte Sätze partitionieren Warteintervalle, eigene Picks und Fahrt exakt K4."""
    fehler = []
    warten, eingang, lieferung, fahrt, fahrtende = {}, {}, {}, {}, {}
    intervalle, mitglieder = defaultdict(list), defaultdict(list)
    for e in protokoll:
        typ, a, c, t = e.ereignis, e.anforderung_id, e.charge_id, e.zeit_s
        if typ == T.BEDARF_EINGANG:
            eingang[a] = t
        elif typ == T.CHARGE_GEBUNDEN:
            mitglieder[c].append(a)
        elif typ in (T.WARTEN_BEGINN, T.WARTEN_ENDE):
            if e.ursache not in _URSACHEN or not a:
                fehler.append(_fehler("zeitzerlegung", e, "fehlende/unbekannte Warteursache"))
            if typ == T.WARTEN_BEGINN:
                if a in warten or a in lieferung:
                    fehler.append(_fehler("zeitzerlegung", e, "Doppelwarten/Warten nach Lieferung"))
                warten[a] = (e.ursache, t)
            else:
                alt, beginn = warten.pop(a, (None, t))
                if alt != e.ursache:
                    fehler.append(_fehler("zeitzerlegung", e, "Warteende passt nicht zum Beginn"))
                intervalle[a].append((beginn, t))
        elif typ == T.TEIL_GEPICKT:
            if e.dauer_s is None or not isfinite(e.dauer_s) or e.dauer_s < 0:
                fehler.append(_fehler("zeitzerlegung", e, "beobachtete Pickdauer fehlt/ungültig"))
            else:
                intervalle[a].append((t - e.dauer_s, t))
        elif typ == T.TRANSPORT_BEGINN:
            fahrt[c] = t
        elif typ == T.TRANSPORT_ENDE:
            fahrtende[c] = t
        elif typ == T.LIEFERUNG:
            for aid in mitglieder[c]:
                lieferung[aid] = t
                if c in fahrt and c in fahrtende:
                    intervalle[aid].append((fahrt[c], fahrtende[c]))
    for a, ende in lieferung.items():
        cursor = eingang.get(a)
        if cursor is None or a in warten:
            fehler.append(Verstoss("zeitzerlegung", f"{a}: Bedarf fehlt oder noch wartend"))
            continue
        for b, e in sorted(intervalle[a]):
            if not isclose(b, cursor, rel_tol=0, abs_tol=1e-7):
                fehler.append(Verstoss("zeitzerlegung", f"{a}: Lücke/Überlappung bei {cursor:g}s"))
                break
            cursor = e
        else:
            if not isclose(cursor, ende, rel_tol=0, abs_tol=1e-7):
                fehler.append(
                    Verstoss("zeitzerlegung", f"{a}: Zeitzerlegung endet nicht bei Lieferung")
                )
    return fehler


_URSACHEN = set(Warteursache)


def pruefe_protokoll(protokoll: Sequence[Ereignis], anlage: Mapping) -> list[Verstoss]:
    """Unabhängige Prüfung ohne erneuten Simulationslauf, mit effektiven Szenario-Kapazitäten."""
    bestand = {int(p): v["wert"] for p, v in anlage["materiallager"]["anfangsbestand"].items()}
    return [
        *pruefe_abschluss(protokoll),
        *pruefe_mengenbilanz(protokoll, bestand),
        *pruefe_doppelbindungen(protokoll),
        *pruefe_kapazitaeten(protokoll, anlage),
        *pruefe_vorgaenger(protokoll, anlage),
        *pruefe_zeitzerlegung(protokoll),
    ]
