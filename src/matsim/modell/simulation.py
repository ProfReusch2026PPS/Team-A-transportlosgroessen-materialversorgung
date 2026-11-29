"""SimPy-Modell der Materialversorgung (AP3).

Grundgerüst, Versorgungskette sowie Werkstückumlauf und Montage sind umgesetzt.
Planung (Schritt 6), Bedarfseingang und Laufsteuerung (Schritt 8) sind noch offen.

Die Simulation verarbeitet die Entscheidungen eines Planungsverfahrens mit begrenzten
Ressourcen. Sie übernimmt keine geplanten Fertigstellungen als Ergebnis und ruft das
Verfahren nur zu den drei festgelegten Planungsanlässen auf.
"""

from __future__ import annotations

import random
from collections.abc import Generator, Iterable, Sequence
from math import isfinite
from typing import Any

import simpy
from simpy.events import Event
from simpy.resources.resource import Request

from matsim.daten.zeiten import Zeitverteilung, lade_verteilungen
from matsim.kennzahlen.ereignisprotokoll import (
    Ereignis,
    Ereignisprotokoll,
    Ereignistyp,
    Warteursache,
)
from matsim.kennzahlen.pruefung import satz_vollstaendig_in_box
from matsim.modell.anlage import AnlagenFehler, mit_abweichungen, wert
from matsim.modell.typen import (
    Anforderung,
    Box,
    Boxplatz,
    BoxZustand,
    Charge,
    Produktauftrag,
    Werkstueck,
)
from matsim.referenz.regeln import (
    auftragsfreigabe,
    montageprioritaet,
    weiterfahrt_bei_materialmangel,
)
from matsim.regeln.basis import Anlass, Planungsanlass, Planungsverfahren, Planungszustand

# --- Reihenfolge gleichzeitiger Ereignisse (docs/projekt/logikstruktur.md, Abschnitt 3) ---------
# SimPy arbeitet Ereignisse derselben Zeit nach Priorität ab, kleinere zuerst. Es selbst nutzt
# 0 (Prozessstart, Unterbrechung) und 1 (alles Übrige, auch die Zuteilung einer Ressource).
# Die eigenen Ränge liegen dahinter und legen die Reihenfolge fest, die das Team vereinbart hat.
FREIGABE = 2  # eine Ressource wird frei (Kommissionierung, Montage, Leerbox zurück)
LIEFERUNG = 3  # eine Box kommt am Übergabeplatz an
ANKUNFT = 4  # ein Werkstück kommt an einer Station an
BEDARF = 5  # ein Produktauftrag kommt an
FRIST = 6  # eine Wartefrist des Verfahrens läuft ab
PLANUNG = 9  # der Planungsaufruf, nach allen fachlichen Ereignissen
ABGLEICH = 10  # Warteursachen ins Protokoll, nach allem anderen (Bauplan, Abschnitt 10)

#: Name des Kommissionierplatzes im Protokoll (es gibt nur einen).
KOMMISSIONIERPLATZ = "kommissionierplatz"
#: Ressource einer Transportbox im Protokoll; welche Box es ist, steht im Feld ``box_id``.
BOX = "box"
MONTAGEFOLGE = ("RASS1", "RASS2", "RASS3")  # Arbeitsplan WPNo 1000, nicht die YAML-Reihenfolge

_NR_ZUSCHLAG = 1e-6  # je laufender Nummer; bei gleichem Rang kommt die kleinere Nummer zuerst
_NR_GRENZE = 100_000  # darüber würde der Zuschlag in den nächsten Rang reichen


class Termin(Event):
    """Wie ``env.timeout(verzoegerung)``, aber mit Rang für gleichzeitige Ereignisse.

    ``nr`` ist die laufende Nummer des betroffenen Objekts, etwa 1 für das Werkstück W001.
    Beispiel: ``yield Termin(self.env, 96, LIEFERUNG, nr=3)``.
    """

    def __init__(self, env: simpy.Environment, verzoegerung: float, rang: int, nr: int = 0) -> None:
        if verzoegerung < 0:
            raise ValueError(f"Termin in der Vergangenheit: Verzögerung {verzoegerung} s")
        if not 0 <= nr < _NR_GRENZE:
            raise ValueError(f"Laufende Nummer außerhalb von 0 bis {_NR_GRENZE - 1}: {nr}")
        super().__init__(env)
        # Wie bei simpy.Timeout steht das Ergebnis schon fest; SimPy meldet es zur Zielzeit.
        self._ok = True
        self._value = None
        env.schedule(self, rang + nr * _NR_ZUSCHLAG, verzoegerung)


class SimulationsFehler(RuntimeError):
    """Widerspruch im eigenen Zustand der Simulation. Wird gemeldet, nie stillschweigend repariert."""


class _Montageanfrage(Request):
    """Die PriorityResource sortiert wartende Anfragen nach ihrem Schlüssel (A-15)."""

    def __init__(self, station: simpy.PriorityResource, bedarf: Anforderung) -> None:
        self.key = montageprioritaet(bedarf)
        super().__init__(station)


class Simulation:
    """Ein Simulationslauf: eine Anlage, ein Szenario, ein Verfahren, eine Replikation.

    Aufbau und Begründungen: Bauplan zum Simulationskern (AP3), Abschnitte 2 bis 4.
    """

    def __init__(
        self,
        anlage: dict[str, Any],
        szenario: dict[str, Any],
        verfahren: Planungsverfahren,
        seed: int,
        verlauf: Sequence[Produktauftrag] | None = None,
    ) -> None:
        name = szenario.get("name", "ohne Namen")
        self.anlage = mit_abweichungen(anlage, szenario.get("anlage_abweichungen") or {}, name)
        self.szenario = szenario
        self.verfahren = verfahren
        self.seed = seed
        #: Vorab erzeugter Bedarfsverlauf; ohne Angabe erzeugt ihn der Runner (Schritt 8).
        self.verlauf = verlauf
        self.env = simpy.Environment()
        self.protokoll = Ereignisprotokoll()

        # --- Zeiten (Bauplan, Abschnitt 4) ----------------------------------------------------
        zeiten = szenario.get("zeiten") or {}
        verteilt = zeiten.get("verteilt", []) if zeiten.get("modus") == "verteilung" else []
        self._verteilungen: dict[str, Zeitverteilung] = {}
        if verteilt:
            alle = lade_verteilungen()
            fehlend = [pfad for pfad in verteilt if pfad not in alle]
            if fehlend:
                raise AnlagenFehler(f"Szenario {name}: keine Verteilung für {fehlend}")
            self._verteilungen = {pfad: alle[pfad] for pfad in verteilt}
        self._stroeme: dict[str, random.Random] = {}

        # --- Begrenzte Ressourcen (Bauplan, Abschnitt 3) --------------------------------------
        self.stationen: tuple[str, ...] = tuple(self.anlage["stationen"])
        self.kommissionierplatz = simpy.Resource(
            self.env, capacity=wert(self.anlage, "kommissionierplatz.gleichzeitige_chargen")
        )
        anzahl_fahrzeuge = wert(self.anlage, "fahrzeuge.anzahl")
        self.fahrzeuge = self._regal(f"fahrzeug_{i}" for i in range(1, anzahl_fahrzeuge + 1))
        self.box_positionen: int = wert(self.anlage, "box.positionen")
        anzahl_boxen = wert(self.anlage, "box.transportboxen_frei")
        self.boxen = self._regal(Box(i, self.box_positionen) for i in range(1, anzahl_boxen + 1))
        self.uebergabeplaetze: dict[str, simpy.Store] = {}
        self.montagestationen: dict[str, simpy.PriorityResource] = {}
        for station in self.stationen:
            plaetze = wert(self.anlage, f"stationen.{station}.uebergabeplaetze")
            self.uebergabeplaetze[station] = self._regal(
                f"{station}.platz_{i}" for i in range(1, plaetze + 1)
            )
            self.montagestationen[station] = simpy.PriorityResource(self.env, capacity=1)

        # --- Fachlicher Zustand (Bauplan, Abschnitt 3) ----------------------------------------
        #: Komponenten je Station als Paare (PNo, Stückzahl), in Montagereihenfolge.
        self.materialsatz: dict[str, tuple[tuple[int, int], ...]] = {
            station: tuple(
                (pno, wert(self.anlage, f"stationen.{station}.materialsatz.{pno}"))
                for pno in self.anlage["stationen"][station]["materialsatz"]
            )
            for station in self.stationen
        }
        self.zulaessige_teile: dict[str, frozenset[int]] = {
            station: frozenset(wert(self.anlage, f"stationen.{station}.zulaessige_teile"))
            for station in self.stationen
        }
        #: Freie, nicht reservierte Teile je Teilenummer.
        self.freier_bestand: dict[int, int] = {
            pno: wert(self.anlage, f"materiallager.anfangsbestand.{pno}")
            for pno in self.anlage["materiallager"]["anfangsbestand"]
        }
        self.anforderungen: dict[str, Anforderung] = {}
        self.offene: dict = {}  # noch keiner Charge zugeordnet; nur diese sieht das Verfahren
        self.chargen: dict = {}  # gebundene Chargen, unveränderlich
        self.box_an_platz: dict[str, Box] = {}  # welche Box auf welchem Übergabeplatz steht
        self.chargen_in_versorgung = 0  # gebunden, aber noch nicht abgeliefert (für V0)
        #: Worauf ein Satz gerade wartet, je Anforderung; fehlt sie, wartet der Satz nicht.
        self.warteursache: dict[str, Warteursache] = {}
        self._warten_im_protokoll: dict[str, Warteursache] = {}  # Stand laut Protokoll
        self._abzugleichen: dict[str, None] = {}  # in diesem Zeitpunkt geändert, in Reihenfolge
        #: Gemeldete Planungsanlässe; ab Schritt 6 löst der erste je Zeitpunkt die Planung aus.
        self.anlaesse: list[Anlass] = []
        self.werkstuecke: dict[str, Werkstueck] = {}

    def _regal(self, dinge: Iterable[Any]) -> simpy.Store:
        """Ein ``simpy.Store`` mit benannten Einheiten; ``get()`` liefert die vorderste."""
        regal = simpy.Store(self.env)
        regal.items.extend(dinge)
        return regal

    # --- Hilfen (Bauplan, Abschnitte 4 und 10) -------------------------------------------------

    def dauer(self, pfad: str) -> float:
        """Dauer in Sekunden zum Parameterpfad aus ``anlage.yaml``.

        Festwert, außer der Pfad steht im Szenario unter ``zeiten.verteilt``: dann ein Messwert
        aus der empirischen Verteilung, gezogen aus einem eigenen Zufallsstrom je Parameter.
        """
        if pfad in self._verteilungen:
            return float(self._verteilungen[pfad].ziehe(self._strom(pfad)))
        return float(wert(self.anlage, pfad))

    def _strom(self, pfad: str) -> random.Random:
        """Eigener Zufallsstrom je Parameter, damit V0 bis V4 dieselben Dauerfolgen sehen."""
        if pfad not in self._stroeme:
            self._stroeme[pfad] = random.Random(f"{self.seed}/{pfad}")
        return self._stroeme[pfad]

    def protokolliere(self, ereignis: Ereignistyp, **felder: Any) -> Ereignis:
        """Schreibt eine Zeile mit der aktuellen Simulationszeit ins Ereignisprotokoll."""
        return self.protokoll.schreibe(self.env.now, ereignis, **felder)

    def setze_warteursache(
        self, anforderung_ids: Iterable[str], ursache: Warteursache | None
    ) -> None:
        """Legt fest, worauf die Sätze ab jetzt warten; ``None`` heißt, sie warten nicht.

        Ins Protokoll kommt nur, was am Ende des Zeitpunkts gilt: Der Abgleich läuft nach allen
        anderen Ereignissen derselben Zeit (Rang ABGLEICH). So entstehen keine Wartezeiten der
        Länge null, und mehrere Wechsel im selben Moment ergeben höchstens ein Ende und einen
        Beginn (Bauplan, Abschnitt 10).
        """
        if not self._abzugleichen:
            Termin(self.env, 0, ABGLEICH).callbacks.append(self._gleiche_wartezeiten_ab)
        for anforderung_id in anforderung_ids:
            if ursache is None:
                self.warteursache.pop(anforderung_id, None)
            else:
                self.warteursache[anforderung_id] = ursache
            self._abzugleichen[anforderung_id] = None

    def _gleiche_wartezeiten_ab(self, _ereignis: Event) -> None:
        """Schreibt die Änderungen der Warteursachen dieses Zeitpunkts ins Protokoll."""
        for anforderung_id in self._abzugleichen:
            jetzt = self.warteursache.get(anforderung_id)
            bisher = self._warten_im_protokoll.get(anforderung_id)
            if jetzt == bisher:
                continue
            if bisher is not None:
                self.protokolliere(
                    Ereignistyp.WARTEN_ENDE, anforderung_id=anforderung_id, ursache=bisher
                )
                del self._warten_im_protokoll[anforderung_id]
            if jetzt is not None:
                self.protokolliere(
                    Ereignistyp.WARTEN_BEGINN, anforderung_id=anforderung_id, ursache=jetzt
                )
                self._warten_im_protokoll[anforderung_id] = jetzt
        self._abzugleichen.clear()

    # --- Planung (Bauplan, Abschnitt 6; Issue #27) ---------------------------------------------

    def melde_anlass(self, art: Planungsanlass, detail: str = "") -> None:
        """Merkt einen Planungsanlass vor; geplant wird je Zeitpunkt einmal, zuletzt.

        Bis Schritt 6 werden die Anlässe nur gesammelt. Den Planungsaufruf dazu ergänzt
        Schritt 6 (#27).
        """
        self.anlaesse.append(Anlass(art, self.env.now, detail))

    def planungszustand(self) -> Planungszustand:
        """Momentaufnahme für das Planungsverfahren (nur der jetzt bekannte Zustand)."""
        raise NotImplementedError("AP3 Schritt 6 (#27): Planungszustand bilden")

    def plane(self):
        """Prozess: ruft das Verfahren auf, prüft die Entscheidungen und bindet die Chargen."""
        raise NotImplementedError("AP3 Schritt 6 (#27): Planungsaufruf und Bindung")

    # --- Prozesse (Bauplan, Abschnitte 5, 7 und 8) ---------------------------------------------

    def bedarfseingang(self):
        """Prozess: legt je Produktauftrag die Anforderungen an und startet das Werkstück."""
        raise NotImplementedError("AP3 Schritt 8: Bedarfseingang")

    def versorgung(self, charge: Charge, box: Box):
        """Prozess je Charge: Kommissionierung, dann Hintransport bis zur Lieferung.

        Die Bindung startet ihn (Anschlusspunkt 1). ``yield from`` reicht die Wartepunkte der
        beiden Teilprozesse durch; so bleiben sie einzeln testbar.
        """
        yield from self.kommissionierung(charge, box)
        yield from self.hintransport(charge, box)

    def kommissionierung(self, charge: Charge, box: Box):
        """Belegt den Kommissionierplatz, pickt die Sätze der Charge und legt die Teile in die Box.

        Bauplan, Abschnitt 7, Schritte 0 bis 5. Die Charge ist schon gebunden: Box reserviert,
        Bestand vom freien Bestand abgezogen (Planung, Schritt 6). Dauer am Platz:
        Vorlauf + Teile × Pickzeit + (min(Quellboxen, Teile) − 1) × Quellboxwechsel (A-11).
        Jeder Satz wartet auf die Kommissionierung, außer während seiner eigenen Picks
        (Abschnitt 10).
        """
        saetze = [satz.anforderung_id for satz in charge.saetze]
        if box.id != charge.box_id or box.zustand != BoxZustand.IN_KOMMISSIONIERUNG or box.plaetze:
            raise SimulationsFehler(
                f"Charge {charge.id}: Box {box.id} ist nicht die leere, reservierte Box "
                f"{charge.box_id} (Zustand {box.zustand}, {len(box.plaetze)} Teile)"
            )
        if charge.positionen > box.positionen:
            raise SimulationsFehler(
                f"Charge {charge.id}: {charge.positionen} Teile passen nicht in die Box"
            )
        ids = {"charge_id": charge.id, "box_id": str(box.id)}

        # 0  Will das Verfahren erst später versenden, beginnt die Kommissionierung erst dann.
        #    Bis dahin warten die Sätze auf die Bündelung.
        if charge.versand_fruehestens_s > self.env.now:
            self.setze_warteursache(saetze, Warteursache.BUENDELUNG)
            yield self.env.timeout(charge.versand_fruehestens_s - self.env.now)

        # Ab jetzt wartet jeder Satz auf die Kommissionierung: auf den Platz, den Vorlauf und die
        # Picks der Sätze vor ihm.
        self.setze_warteursache(saetze, Warteursache.KOMMISSIONIERUNG)

        # 1  Kommissionierplatz anfordern; ist er belegt, stellt sich die Charge an.
        with self.kommissionierplatz.request() as anfrage:
            yield anfrage
            self.protokolliere(Ereignistyp.RESERVIERT, ressource=KOMMISSIONIERPLATZ, **ids)
            self.protokolliere(
                Ereignistyp.KOMMISSIONIERUNG_BEGINN, ressource=KOMMISSIONIERPLATZ, **ids
            )

            # 2  Vorlauf: Ziel- und Quellboxen werden an den Platz gebracht.
            yield self.env.timeout(self.dauer("kommissionierplatz.vorlauf_s"))

            # 3  Picks, Satz für Satz in der Reihenfolge der Charge; jedes Teil bleibt seiner
            #    Anforderung zugeordnet. Während seiner eigenen Picks wartet ein Satz nicht.
            for satz in charge.saetze:
                self.setze_warteursache([satz.anforderung_id], None)
                for pno, menge in satz.komponenten:
                    for _ in range(menge):
                        yield self.env.timeout(self.dauer("kommissionierplatz.pickzeit_je_teil_s"))
                        box.plaetze.append(Boxplatz(len(box.plaetze) + 1, pno, satz.anforderung_id))
                        self.protokolliere(
                            Ereignistyp.TEIL_GEPICKT,
                            anforderung_id=satz.anforderung_id,
                            ressource=KOMMISSIONIERPLATZ,
                            pno=pno,
                            menge=1,
                            **ids,
                        )
                self.setze_warteursache([satz.anforderung_id], Warteursache.KOMMISSIONIERUNG)

            # 4  Quellboxwechsel; eine Charge mit nur einem Teil braucht keinen.
            quellboxen = wert(self.anlage, "kommissionierplatz.quellboxen_je_auftrag")
            for _ in range(min(quellboxen, charge.positionen) - 1):
                yield self.env.timeout(self.dauer("kommissionierplatz.quellboxwechsel_s"))

            # 5  Freigabe des Platzes im Rang FREIGABE, damit gleichzeitige Lieferungen,
            #    Ankünfte und die Planung den Platz schon frei sehen (Abschnitt 9).
            yield Termin(self.env, 0, FREIGABE)
        self.protokolliere(Ereignistyp.KOMMISSIONIERUNG_ENDE, ressource=KOMMISSIONIERPLATZ, **ids)
        self.protokolliere(Ereignistyp.RESERVIERUNG_AUFGELOEST, ressource=KOMMISSIONIERPLATZ, **ids)
        self.melde_anlass(Planungsanlass.KAPAZITAET_FREI, KOMMISSIONIERPLATZ)
        # Das Warten auf die Kommissionierung ist vorbei; worauf die Box jetzt wartet, legt der
        # Hintransport fest.
        self.setze_warteursache(saetze, None)

    def hintransport(self, charge: Charge, box: Box):
        """Reserviert einen Übergabeplatz der Zielstation, holt ein Fahrzeug, fährt und liefert ab.

        Bauplan, Abschnitt 7, Schritte 6 bis 9. Übergangsregeln bis zum Referenzpaket (#18):
        erst Übergabeplatz, dann Fahrzeug (A-12); Fahrzeuge und Plätze nach dem Regalprinzip,
        das am längsten freie zuerst, wartende Aufträge in ihrer Reihenfolge (A-13).
        """
        if (
            box.id != charge.box_id
            or box.zustand != BoxZustand.IN_KOMMISSIONIERUNG
            or len(box.plaetze) != charge.positionen
        ):
            raise SimulationsFehler(
                f"Charge {charge.id}: Box {box.id} ist nicht fertig kommissioniert "
                f"(Zustand {box.zustand}, {len(box.plaetze)} von {charge.positionen} Teilen)"
            )
        ids = {"charge_id": charge.id, "box_id": str(box.id)}
        saetze = [satz.anforderung_id for satz in charge.saetze]

        # 6  Übergabeplatz der Zielstation reservieren. Sind alle belegt, wartet die fertige Box
        #    an der Kommissionierung und bindet kein Fahrzeug (A-12). Warteursache:
        #    Stationskapazität; wird der Platz sofort frei, kommt sie nicht ins Protokoll.
        self.setze_warteursache(saetze, Warteursache.STATIONSKAPAZITAET)
        platz = yield self.uebergabeplaetze[charge.station].get()
        self.protokolliere(Ereignistyp.RESERVIERT, ressource=platz, **ids)

        # 7  Fahrzeug holen; Hintransporte und Leerboxen stellen sich gemeinsam an (A-13).
        #    Warteursache: Transport. Ab dem Fahrzeug wartet der Satz nicht mehr, er fährt.
        self.setze_warteursache(saetze, Warteursache.TRANSPORT)
        fahrzeug = yield self.fahrzeuge.get()
        self.protokolliere(Ereignistyp.RESERVIERT, ressource=fahrzeug, **ids)
        self.setze_warteursache(saetze, None)

        # 8  Aufnahme, Fahrt und Übergabe als ein Fahrauftrag (A-07: ohne Warten auf ein Fahrzeug).
        box.zustand = BoxZustand.UNTERWEGS
        self.protokolliere(
            Ereignistyp.TRANSPORT_BEGINN,
            ressource=fahrzeug,
            zustand_alt=BoxZustand.IN_KOMMISSIONIERUNG,
            zustand_neu=BoxZustand.UNTERWEGS,
            menge=len(box.plaetze),  # belegte Positionen, für K3
            **ids,
        )
        yield Termin(self.env, self.dauer("fahrzeuge.fahrauftrag_s"), LIEFERUNG, nr=box.id)
        self.protokolliere(Ereignistyp.TRANSPORT_ENDE, ressource=fahrzeug, **ids)

        # 9  Lieferung: Die Box steht auf dem Platz, die Montage findet sie über box_an_platz
        #    (Anschlusspunkt 2). Der Platz bleibt belegt, bis die leere Box abgeholt ist.
        if platz in self.box_an_platz:
            raise SimulationsFehler(f"Charge {charge.id}: Übergabeplatz {platz} ist schon belegt")
        self.chargen_in_versorgung -= 1
        if self.chargen_in_versorgung < 0:
            raise SimulationsFehler(f"Charge {charge.id}: mehr Lieferungen als gebundene Chargen")
        box.zustand = BoxZustand.AN_STATION
        self.box_an_platz[platz] = box
        self.protokolliere(
            Ereignistyp.LIEFERUNG,
            ressource=platz,
            zustand_alt=BoxZustand.UNTERWEGS,
            zustand_neu=BoxZustand.AN_STATION,
            **ids,
        )

        # Das Fahrzeug ist sofort wieder frei und stellt sich hinten ins Regal.
        self.fahrzeuge.put(fahrzeug)
        self.protokolliere(Ereignistyp.RESERVIERUNG_AUFGELOEST, ressource=fahrzeug, **ids)
        self.melde_anlass(Planungsanlass.KAPAZITAET_FREI, fahrzeug)

    def leerboxrueckfuehrung(self, box: Box, platz: str):
        """Prozess: holt die leere Box ab, gibt den Platz frei und bringt sie ins Kistenlager.

        Bauplan, Abschnitt 7. Die Montage startet ihn, sobald das letzte Teil entnommen ist
        (Anschlusspunkt 3). Übergangsregel bis zum Referenzpaket (#18): Rückfahrt sofort, sobald
        ein Fahrzeug frei ist, ins Kistenlager, dort ist die Box gleich wieder frei (A-14);
        Fahrzeit wie der Hintransport (A-09).
        """
        if self.box_an_platz.get(platz) is not box or box.zustand != BoxZustand.AN_STATION:
            raise SimulationsFehler(f"Box {box.id} steht nicht auf Übergabeplatz {platz}")
        if box.plaetze:
            raise SimulationsFehler(f"Box {box.id} ist nicht leer ({len(box.plaetze)} Teile)")
        station = platz.split(".")[0]  # Platznamen haben die Form "RASS1.platz_1"
        ids = {"box_id": str(box.id)}

        # 1  Fahrzeug holen; die Rückfahrt stellt sich mit den Hintransporten an (A-13).
        #    Bis ein Fahrzeug kommt, bleibt die leere Box auf dem Platz. Hier wartet kein Satz,
        #    deshalb gibt es keine Warteursache.
        fahrzeug = yield self.fahrzeuge.get()
        self.protokolliere(Ereignistyp.RESERVIERT, ressource=fahrzeug, **ids)

        # 2  Abholung: Box aufs Fahrzeug, der Übergabeplatz ist ab jetzt frei.
        box.zustand = BoxZustand.LEER_ZURUECK
        del self.box_an_platz[platz]
        self.protokolliere(
            Ereignistyp.LEERBOX_RUECK_BEGINN,
            ressource=fahrzeug,
            zustand_alt=BoxZustand.AN_STATION,
            zustand_neu=BoxZustand.LEER_ZURUECK,
            **ids,
        )
        self.uebergabeplaetze[station].put(platz)
        self.protokolliere(Ereignistyp.RESERVIERUNG_AUFGELOEST, ressource=platz, **ids)
        self.melde_anlass(Planungsanlass.KAPAZITAET_FREI, platz)

        # 3  Fahrt ins Kistenlager; die Ankunft gibt Box und Fahrzeug frei, also Rang FREIGABE.
        yield Termin(self.env, self.dauer("fahrzeuge.leerboxruecktransport_s"), FREIGABE, nr=box.id)

        # 4  Box und Fahrzeug sind wieder frei und stellen sich hinten in ihr Regal.
        box.zustand = BoxZustand.FREI
        self.protokolliere(
            Ereignistyp.LEERBOX_RUECK_ENDE,
            ressource=fahrzeug,
            zustand_alt=BoxZustand.LEER_ZURUECK,
            zustand_neu=BoxZustand.FREI,
            **ids,
        )
        self.boxen.put(box)
        self.protokolliere(Ereignistyp.RESERVIERUNG_AUFGELOEST, ressource=BOX, **ids)
        self.fahrzeuge.put(fahrzeug)
        self.protokolliere(Ereignistyp.RESERVIERUNG_AUFGELOEST, ressource=fahrzeug, **ids)
        self.melde_anlass(Planungsanlass.KAPAZITAET_FREI, BOX)
        self.melde_anlass(Planungsanlass.KAPAZITAET_FREI, fahrzeug)

    def _box_passt(self, box: Box, bedarf: Anforderung) -> bool:
        return (
            box.zustand == BoxZustand.AN_STATION
            and box.positionen == self.box_positionen
            and all(
                1 <= p.position <= box.positionen and p.pno in self.zulaessige_teile[bedarf.station]
                for p in box.plaetze
            )
            and len({p.position for p in box.plaetze}) == len(box.plaetze)
            and satz_vollstaendig_in_box(bedarf.satz, box.plaetze)
        )

    def _box_am_uebergabeplatz(self, bedarf: Anforderung) -> tuple[str, Box] | None:
        anzahl = wert(self.anlage, f"stationen.{bedarf.station}.uebergabeplaetze")
        for nr in range(1, anzahl + 1):
            platz = f"{bedarf.station}.platz_{nr}"
            box = self.box_an_platz.get(platz)
            if box is not None and self._box_passt(box, bedarf):
                return platz, box
        return None

    def werkstueckumlauf(
        self, auftrag: Produktauftrag, *, zufahrt_s: float
    ) -> Generator[Event, None, None]:
        """Start durch den Bedarfseingang; die Zufahrt nach dem Auslagern ist noch offen (#20)."""
        werkstueck = Werkstueck(auftrag)
        freigabe = auftragsfreigabe(auftrag)
        if werkstueck.id in self.werkstuecke or freigabe < self.env.now:
            raise SimulationsFehler(f"{werkstueck.id}: doppelter Start oder verpasste Freigabe")
        if not isfinite(zufahrt_s) or zufahrt_s < 0:
            raise ValueError(f"{werkstueck.id}: ungültige Zufahrtszeit {zufahrt_s}")
        self.werkstuecke[werkstueck.id] = werkstueck
        yield self.env.timeout(freigabe - self.env.now)
        fahrt = self.dauer("werkstueckumlauf.auslagern_s") + zufahrt_s
        schleife = wert(self.anlage, "werkstueckumlauf.schleife")

        for index, station in enumerate(MONTAGEFOLGE):
            if index:
                von = wert(self.anlage, f"stationen.{MONTAGEFOLGE[index - 1]}.resource_id")
                nach = wert(self.anlage, f"stationen.{station}.resource_id")
                segmente = (schleife.index(nach) - schleife.index(von)) % len(schleife)
                fahrt = sum(self.dauer("werkstueckumlauf.bandsegment_s") for _ in range(segmente))

            kennung = f"A{auftrag.nr:03d}-{station}"
            ids = {"werkstueck_id": werkstueck.id, "anforderung_id": kennung, "ressource": station}
            while True:
                yield Termin(self.env, fahrt, ANKUNFT, nr=auftrag.nr)
                # Erst bei der Ankunft prüfen: Kommen Bedarf und Freigabe in derselben Sekunde,
                # legt melde_bedarf (#27) die Anforderung erst im Rang BEDARF an, also nach dem
                # Start des Werkstücks.
                bedarf = self.anforderungen.get(kennung)
                if (
                    bedarf is None
                    or bedarf.id != kennung
                    or bedarf.auftrag != auftrag.nr
                    or bedarf.station != station
                    or bedarf.satz.station != station
                    or bedarf.satz.anforderung_id != kennung
                    or bedarf.satz.komponenten != self.materialsatz[station]
                ):
                    raise SimulationsFehler(
                        f"{werkstueck.id}: passende Anforderung {kennung} fehlt"
                    )
                self.protokolliere(Ereignistyp.WERKSTUECK_ANKUNFT, **ids)
                bereit = self._box_am_uebergabeplatz(bedarf)
                if bereit is not None:
                    platz, box = bereit
                    yield from self.montage(bedarf, werkstueck, box, platz)
                    werkstueck.abgeschlossene_stationen += 1
                    break
                self.protokolliere(Ereignistyp.WEITERFAHRT_MATERIALMANGEL, **ids)
                fahrt = weiterfahrt_bei_materialmangel(
                    wert(self.anlage, "werkstueckumlauf.weiterfahrt_bei_materialmangel"),
                    self.dauer("werkstueckumlauf.umlaufzeit_s"),
                )

    def montage(
        self, bedarf: Anforderung, werkstueck: Werkstueck, box: Box, platz: str
    ) -> Generator[Event, None, None]:
        """Nur von der Werkstückankunft ausgelöst. Die Station bleibt bis Montageende belegt."""
        station = bedarf.station
        if (
            self.werkstuecke.get(werkstueck.id) is not werkstueck
            or werkstueck.abgeschlossene_stationen >= len(MONTAGEFOLGE)
            or MONTAGEFOLGE[werkstueck.abgeschlossene_stationen] != station
            or bedarf.auftrag != werkstueck.produktauftrag.nr
            or platz.partition(".")[0] != station
        ):
            raise SimulationsFehler(
                f"{werkstueck.id}: unpassender Montageschritt {bedarf.id} an {platz}"
            )
        ids = {
            "werkstueck_id": werkstueck.id,
            "anforderung_id": bedarf.id,
            "ressource": station,
            "box_id": str(box.id),
        }
        with _Montageanfrage(self.montagestationen[station], bedarf) as anfrage:
            yield anfrage
            if self.box_an_platz.get(platz) is not box or not self._box_passt(box, bedarf):
                raise SimulationsFehler(f"{bedarf.id}: zugeordneter Satz fehlt bei Montagebeginn")

            schritte = [
                (pno, self.dauer(f"stationen.{station}.montagezeit_s.{pno}"))
                for pno, menge in bedarf.satz.komponenten
                for _ in range(menge)
            ]
            rest = self.dauer(f"stationen.{station}.belegung_je_werkstueck_s") - sum(
                dauer for _, dauer in schritte
            )
            if rest < 0:
                raise SimulationsFehler(
                    f"{station}: Montagezeiten überschreiten die Stationsbelegung"
                )
            self.protokolliere(Ereignistyp.RESERVIERT, **ids)
            self.protokolliere(Ereignistyp.MONTAGE_BEGINN, **ids)
            for pno, dauer in schritte:
                teil = next(
                    p for p in box.plaetze if p.anforderung_id == bedarf.id and p.pno == pno
                )
                box.plaetze.remove(teil)
                self.protokolliere(Ereignistyp.KOMPONENTE_VERBRAUCHT, pno=pno, menge=1, **ids)
                if not box.plaetze:
                    self.env.process(self.leerboxrueckfuehrung(box, platz))
                yield self.env.timeout(dauer)
            yield Termin(self.env, rest, FREIGABE, nr=werkstueck.produktauftrag.nr)
            self.protokolliere(Ereignistyp.MONTAGE_ENDE, **ids)
            self.protokolliere(Ereignistyp.RESERVIERUNG_AUFGELOEST, **ids)

    def laufe(self) -> Ereignisprotokoll:
        """Startet die Prozesse und läuft bis zum Endkriterium oder zur maximalen Laufzeit."""
        raise NotImplementedError("AP3 Schritt 8: Simulationslauf")
