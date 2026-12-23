"""SimPy-Modell der Materialversorgung (AP3).

Die Simulation verarbeitet die Entscheidungen eines Planungsverfahrens mit begrenzten
Ressourcen. Sie übernimmt keine geplanten Fertigstellungen als Ergebnis und ruft das
Verfahren nur zu den drei festgelegten Planungsanlässen auf.
"""

from __future__ import annotations

from collections.abc import Generator, Iterable, Mapping, Sequence
from math import isfinite
from typing import Any

import simpy
from simpy.events import Event
from simpy.resources.resource import Request

from matsim.daten.zeiten import wechselpausen_pfad
from matsim.kennzahlen.ereignisprotokoll import (
    Ereignis,
    Ereignisprotokoll,
    Ereignistyp,
    Warteursache,
)
from matsim.kennzahlen.pruefung import satz_vollstaendig_in_box
from matsim.modell.anlage import mit_abweichungen, wert
from matsim.modell.typen import (
    Anforderung,
    Box,
    Boxplatz,
    BoxZustand,
    Charge,
    Materialsatz,
    Produktauftrag,
    Werkstueck,
)
from matsim.modell.verlauf import (
    JE_WECHSEL,
    MONTAGEFOLGE,
    NACH_BOXGROESSE,
    Normalzeiten,
    bandsegmente,
    bedarfsverlauf,
    dauerverlaeufe,
    sekunden,
)
from matsim.referenz.regeln import (
    auftragsfreigabe,
    montageprioritaet,
    weiterfahrt_bei_materialmangel,
)
from matsim.regeln.basis import Anlass, Planungsanlass, Planungsverfahren, Planungszustand
from matsim.regeln.verfahren import CHARGEN_IN_VERSORGUNG

from . import typen
from .planung import Planungsfehler, bereite_chargen_vor, endliche_zeit, lesekopie

# --- Reihenfolge gleichzeitiger Ereignisse (projekt/logikstruktur.md, Abschnitt 3) ---------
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
        *,
        dauern: Mapping[str, Sequence[float]] | None = None,
    ) -> None:
        name = szenario.get("name", "ohne Namen")
        self.anlage = mit_abweichungen(anlage, szenario.get("anlage_abweichungen") or {}, name)
        self.szenario = szenario
        self.verfahren = verfahren
        self.seed = seed
        self.verlauf = tuple(verlauf) if verlauf is not None else None
        self.env = simpy.Environment()
        self.protokoll = Ereignisprotokoll()

        # --- Zeiten (Bauplan, Abschnitt 4) ----------------------------------------------------
        zeiten = szenario.get("zeiten") or {}
        self.normal = None
        if zeiten.get("modus") == "normal":
            if zeiten.get("quellboxwechsel") != NACH_BOXGROESSE or zeiten.get("verteilt"):
                raise ValueError("Normalbetrieb benötigt nach_boxgroesse statt einzelner Zeitpfade")
            self.normal = Normalzeiten(
                seed,
                self.anlage,
                szenario["bedarf"]["zufahrt_s"],
                zeiten.get("schneller"),
                zeiten.get("stoerungen", 0),
                zeiten.get("faktoren"),
            )
        if dauern is None:
            produkte = (
                len(self.verlauf)
                if self.verlauf is not None
                else szenario.get("bedarf", {}).get("produkte", 0)
            )
            dauern = dauerverlaeufe(zeiten, seed, self.anlage, produkte)
        verteilt = zeiten.get("verteilt", []) if zeiten.get("modus") == "verteilung" else []
        if set(dauern) != set(verteilt):
            raise ValueError(f"Szenario {name}: Dauerverläufe passen nicht zu zeiten.verteilt")
        # Je Simulation eigene Lesepositionen; die gemeinsamen Folgen werden nie verändert.
        self._dauerfolgen = {pfad: iter(tuple(folge)) for pfad, folge in dauern.items()}

        # --- Begrenzte Ressourcen (Bauplan, Abschnitt 3) --------------------------------------
        self.stationen: tuple[str, ...] = tuple(self.anlage["stationen"])
        self.auslagerung = simpy.Resource(self.env, capacity=1)
        self.kommissionierplatz = simpy.Resource(
            self.env, capacity=wert(self.anlage, "kommissionierplatz.gleichzeitige_chargen")
        )
        anzahl_fahrzeuge = wert(self.anlage, "fahrzeuge.anzahl")
        self.fahrzeuge = self._regal(f"fahrzeug_{i}" for i in range(1, anzahl_fahrzeuge + 1))
        self.box_positionen: int = wert(self.anlage, "box.positionen")
        anzahl_boxen = wert(self.anlage, "box.transportboxen_frei")
        self._alle_boxen = {i: Box(i, self.box_positionen) for i in range(1, anzahl_boxen + 1)}
        self.boxen = self._regal(self._alle_boxen.values())
        self.uebergabeplaetze: dict[str, simpy.Store] = {}
        self.montagestationen: dict[str, simpy.PriorityResource] = {}
        for station in self.stationen:
            plaetze = wert(self.anlage, f"stationen.{station}.uebergabeplaetze")
            self.uebergabeplaetze[station] = self._regal(
                f"{station}.platz_{i}" for i in range(1, plaetze + 1)
            )
            self.montagestationen[station] = simpy.PriorityResource(self.env, capacity=1)

        #: Begrenzt, wie viele Werkstücke gleichzeitig auf der Anlage sind (A-22). Gilt nur mit
        #: ``bedarf.freigabe: bei_freiem_traeger``; sonst startet jedes Werkstück sofort.
        self.traeger_begrenzt = (
            szenario.get("bedarf", {}).get("freigabe", "sofort") == "bei_freiem_traeger"
        )
        self.werkstuecktraeger = simpy.Resource(
            self.env, capacity=wert(self.anlage, "werkstueckumlauf.werkstuecktraeger")
        )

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
        self._bedarf_je_zeit: dict[float, list[typen.Anforderung]] = {}
        self._verarbeitete_anlaesse = 0
        self._letzte_planung_s: float | None = None
        self._frist: Termin | None = None
        #: Historie; alle noch nicht verarbeiteten Meldungen bilden den nächsten Sammelaufruf.
        self.anlaesse: list[Anlass] = []
        self.werkstuecke: dict[str, Werkstueck] = {}
        self._gelieferte_chargen: set[str] = set()
        self._fertige_produkte = 0
        self._gestartet = False
        self.letzter_fortschritt_s: float | None = None

    def _regal(self, dinge: Iterable[Any]) -> simpy.Store:
        """Ein ``simpy.Store`` mit benannten Einheiten; ``get()`` liefert die vorderste."""
        regal = simpy.Store(self.env)
        regal.items.extend(dinge)
        return regal

    # --- Hilfen (Bauplan, Abschnitte 4 und 10) -------------------------------------------------

    def dauer(self, pfad: str) -> float:
        """Normalbetrieb zieht beim Vorgang; Altversuche verwenden Folgen oder Festwerte."""
        if self.normal is not None:
            return self.normal.ziehe(pfad)
        if pfad in self._dauerfolgen:
            try:
                return sekunden(next(self._dauerfolgen[pfad]), pfad)
            except StopIteration:
                raise SimulationsFehler(f"Vorab erzeugte Dauerfolge für {pfad} erschöpft") from None
        return float(wert(self.anlage, pfad))

    def wechselpausen(self, teile: int) -> list[str]:
        """Parameterpfade der Pausen, in denen der Platz auf weitere Quellboxen wartet.

        Standard (A-11): je weiterer Quellbox ein Wechsel, bei jeder Boxgröße gleich viele. Mit
        ``zeiten.quellboxwechsel: nach_boxgroesse`` im Szenario (A-20) eine Gesamtpause passend
        zur Teilezahl. Eine Charge mit nur einem Teil braucht keinen Wechsel.
        """
        if teile < 2:
            return []
        zeiten = self.szenario.get("zeiten") or {}
        if zeiten.get("quellboxwechsel", JE_WECHSEL) == NACH_BOXGROESSE:
            return [wechselpausen_pfad(teile)]
        quellboxen = wert(self.anlage, "kommissionierplatz.quellboxen_je_auftrag")
        return ["kommissionierplatz.quellboxwechsel_s"] * (min(quellboxen, teile) - 1)

    def protokolliere(self, ereignis: Ereignistyp, **felder: Any) -> Ereignis:
        """Schreibt eine Zeile mit der aktuellen Simulationszeit ins Ereignisprotokoll."""
        if ereignis in (
            Ereignistyp.CHARGE_GEBUNDEN,
            Ereignistyp.LIEFERUNG,
            Ereignistyp.MONTAGE_ENDE,
            Ereignistyp.PRODUKT_ENDE,
        ):
            self.letzter_fortschritt_s = self.env.now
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

    def melde_bedarf(self, anforderung: typen.Anforderung) -> None:
        """Plant den Eingang einer Anforderung ein. Vor ihrem Eingang bleibt sie unsichtbar."""
        if not endliche_zeit(anforderung.eingang_s) or anforderung.eingang_s < self.env.now:
            raise SimulationsFehler(f"{anforderung.id}: ungültiger Bedarfseingang")

        zeit = anforderung.eingang_s
        if zeit not in self._bedarf_je_zeit:
            self._bedarf_je_zeit[zeit] = []
            Termin(self.env, zeit - self.env.now, BEDARF).callbacks.append(self._erfasse_bedarf)
        self._bedarf_je_zeit[zeit].append(anforderung)

    def _erfasse_bedarf(self, _ereignis: Event) -> None:
        for anforderung in sorted(self._bedarf_je_zeit.pop(self.env.now), key=lambda a: a.id):
            self._erfasse_anforderung(anforderung)

    def _erfasse_anforderung(self, anforderung: Anforderung) -> None:
        if anforderung.id in self.anforderungen:
            raise SimulationsFehler(f"Anforderung {anforderung.id} bereits erfasst")
        satz = anforderung.satz
        if (
            satz.anforderung_id != anforderung.id
            or satz.station != anforderung.station
            or satz.komponenten != self.materialsatz.get(anforderung.station)
        ):
            raise SimulationsFehler(f"{anforderung.id}: unpassender Materialsatz")
        self.anforderungen[anforderung.id] = self.offene[anforderung.id] = anforderung
        ids = {"anforderung_id": anforderung.id, "ressource": anforderung.station}
        self.protokolliere(Ereignistyp.BEDARF_EINGANG, **ids)
        self.protokolliere(Ereignistyp.SATZ_GEBILDET, **ids)
        self.melde_anlass(Planungsanlass.BEDARFSEINGANG, anforderung.id)

    def melde_anlass(self, art: Planungsanlass, detail: str = "") -> None:
        """Plant beim ersten Anlass einen Aufruf nach allen fachlichen Ereignissen dieser Zeit."""
        self.anlaesse.append(Anlass(Planungsanlass(art), self.env.now, detail))
        if (
            self._letzte_planung_s == self.env.now
            and not self.offene
            and art == Planungsanlass.KAPAZITAET_FREI
        ):
            # Eine nachgelagerte Nullzeit-Freigabe ohne Restbedarf ändert keine Entscheidung.
            self._verarbeitete_anlaesse = len(self.anlaesse)
        elif len(self.anlaesse) == self._verarbeitete_anlaesse + 1:
            self.env.process(self.plane())

    def planungszustand(self) -> Planungszustand:
        """Momentaufnahme für das Planungsverfahren (nur der jetzt bekannte Zustand)."""
        return Planungszustand(
            zeit_s=self.env.now,
            offene_anforderungen=tuple(
                sorted(self.offene.values(), key=lambda a: (a.eingang_s, a.id))
            ),
            freier_bestand=lesekopie(self.freier_bestand),
            freie_boxen=len(self.boxen.items),
            freie_kommissionierplaetze=int(self.kommissionierplatz.capacity)
            - self.kommissionierplatz.count,
            freie_fahrzeuge=len(self.fahrzeuge.items),
            freie_uebergabeplaetze=lesekopie(
                {s: len(p.items) for s, p in self.uebergabeplaetze.items()}
            ),
            box_positionen=self.box_positionen,
            zulaessige_teile=lesekopie(self.zulaessige_teile),
            zusatz=lesekopie({CHARGEN_IN_VERSORGUNG: self.chargen_in_versorgung}),
        )

    def plane(self):
        """Prozess: ruft das Verfahren auf, prüft die Entscheidungen und bindet die Chargen."""
        yield Termin(self.env, 0, PLANUNG)
        meldungen = self.anlaesse[self._verarbeitete_anlaesse :]
        if not meldungen:
            raise SimulationsFehler("Planungsaufruf ohne neuen Planungsanlass")
        self._verarbeitete_anlaesse = len(self.anlaesse)
        self._letzte_planung_s = self.env.now
        rang = {
            Planungsanlass.BEDARFSEINGANG: BEDARF,
            Planungsanlass.WARTEFRIST_ABGELAUFEN: FRIST,
            Planungsanlass.KAPAZITAET_FREI: PLANUNG,
        }
        fuehrend = min(meldungen, key=lambda a: rang[a.art])
        detail = "; ".join(f"{a.art}: {a.detail}" for a in meldungen)
        anlass = Anlass(fuehrend.art, self.env.now, detail)
        zustand = self.planungszustand()
        entscheidungen = self.verfahren.entscheide(zustand, anlass)
        try:
            chargen = bereite_chargen_vor(
                entscheidungen, zustand, self.boxen.items, self.anlage, len(self.chargen) + 1
            )
        except Planungsfehler as fehler:
            self.protokolliere(
                Ereignistyp.PLANUNG_AUFRUF, bemerkung=f"{detail}; abgelehnt: {fehler}"
            )
            raise

        self.protokolliere(Ereignistyp.PLANUNG_AUFRUF, bemerkung=detail, menge=len(chargen))
        # Kein yield zwischen Prüfung und letzter Bindung: Die Versorgung sieht nur den Endstand.
        for charge in chargen:
            self._binde_charge(charge)
        for a in self.offene.values():
            if any(self.freier_bestand.get(p, 0) < m for p, m in a.satz.komponenten):
                ursache = Warteursache.BESTAND
            elif not self.boxen.items:
                ursache = Warteursache.BOX
            else:
                ursache = Warteursache.BUENDELUNG
            self.setze_warteursache([a.id], ursache)
        self._merke_frist(self.verfahren.naechste_wartefrist(self.planungszustand()))

    def _binde_charge(self, charge: Charge) -> None:
        box = self.boxen.items.pop(0)
        box.zustand = BoxZustand.IN_KOMMISSIONIERUNG
        self.chargen[charge.id] = charge
        self.chargen_in_versorgung += 1
        ids = {"charge_id": charge.id, "box_id": str(box.id)}
        self.protokolliere(
            Ereignistyp.RESERVIERT,
            ressource=BOX,
            zustand_alt=BoxZustand.FREI,
            zustand_neu=box.zustand,
            **ids,
        )
        for satz in charge.saetze:
            del self.offene[satz.anforderung_id]
            self.protokolliere(
                Ereignistyp.CHARGE_GEBUNDEN,
                anforderung_id=satz.anforderung_id,
                ressource=charge.station,
                **ids,
            )
            for pno, menge in satz.komponenten:
                self.freier_bestand[pno] -= menge
                self.protokolliere(
                    Ereignistyp.RESERVIERT,
                    anforderung_id=satz.anforderung_id,
                    ressource="lager",
                    pno=pno,
                    menge=menge,
                    **ids,
                )
        self.setze_warteursache((s.anforderung_id for s in charge.saetze), None)
        self.env.process(self.versorgung(charge, box))

    def _merke_frist(self, zeit_s: float | None) -> None:
        if zeit_s is None:
            self._frist = None
            return
        if not endliche_zeit(zeit_s) or zeit_s <= self.env.now:
            raise Planungsfehler(
                f"Wartefrist {zeit_s!r} muss endlich und nach {self.env.now} s liegen"
            )
        self._frist = Termin(self.env, zeit_s - self.env.now, FRIST)
        self._frist.callbacks.append(self._frist_abgelaufen)

    def _frist_abgelaufen(self, ereignis: Event) -> None:
        # Eine inzwischen ersetzte oder gestrichene Frist löst keinen Planungsaufruf aus.
        if ereignis is self._frist:
            self._frist = None
            self.melde_anlass(Planungsanlass.WARTEFRIST_ABGELAUFEN, str(self.env.now))

    # --- Prozesse (Bauplan, Abschnitte 5, 7 und 8) ---------------------------------------------

    def bedarfseingang(self):
        """Nur eingegangene Aufträge werden für den Planer sichtbar (A-16)."""
        if self.verlauf is None:
            self.verlauf = bedarfsverlauf(self.szenario["bedarf"], self.seed)
        if not self.verlauf:
            return
        zufahrt = sekunden(self.szenario["bedarf"].get("zufahrt_s"), "bedarf.zufahrt_s")
        positionen = set()
        eingang = {}
        for auftrag in self.verlauf:
            if (
                type(auftrag.nr) is not int
                or not 1 <= auftrag.nr < _NR_GRENZE
                or type(auftrag.position) is not int
                or auftrag.position < 1
                or (auftrag.nr, auftrag.position) in positionen
            ):
                raise ValueError(f"Doppelte oder ungültige Auftragsposition: {auftrag!r}")
            positionen.add((auftrag.nr, auftrag.position))
            zeiten = (auftrag.eingang_s, auftrag.freigabe_s)
            if eingang.setdefault(auftrag.nr, zeiten) != zeiten:
                raise ValueError(f"Auftrag {auftrag.nr}: widersprüchliche Eingänge/Freigaben")
            auftragsfreigabe(auftrag)
        for auftrag in sorted(self.verlauf, key=lambda a: (a.eingang_s, a.nr, a.position)):
            yield Termin(self.env, auftrag.eingang_s - self.env.now, BEDARF, nr=auftrag.nr)
            # Plantermine sind Sollankünfte mit nominalen Zeiten, keine Vorschau auf
            # zukünftige Ziehungen, Werkstückumläufe oder Warteschlangen.
            soll = auftrag.freigabe_s + wert(self.anlage, "werkstueckumlauf.auslagern_s") + zufahrt
            for i, station in enumerate(MONTAGEFOLGE):
                if i:
                    von = MONTAGEFOLGE[i - 1]
                    soll += wert(self.anlage, f"stationen.{von}.belegung_je_werkstueck_s")
                    soll += bandsegmente(self.anlage, von, station) * wert(
                        self.anlage, "werkstueckumlauf.bandsegment_s"
                    )
                kennung = f"A{auftrag.kennung}-{station}"
                self._erfasse_anforderung(
                    Anforderung(
                        kennung,
                        station,
                        auftrag.nr,
                        auftrag.position,
                        auftrag.eingang_s,
                        soll,
                        Materialsatz(kennung, station, self.materialsatz[station]),
                    )
                )
            self.env.process(self.werkstueckumlauf(auftrag, zufahrt_s=zufahrt))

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
        Vorlauf + Teile × Pickzeit + Wechselpausen (:meth:`wechselpausen`, A-11 oder A-20).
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
                        pickzeit = self.dauer("kommissionierplatz.pickzeit_je_teil_s")
                        yield self.env.timeout(pickzeit)
                        box.plaetze.append(Boxplatz(len(box.plaetze) + 1, pno, satz.anforderung_id))
                        self.protokolliere(
                            Ereignistyp.TEIL_GEPICKT,
                            anforderung_id=satz.anforderung_id,
                            ressource=KOMMISSIONIERPLATZ,
                            pno=pno,
                            menge=1,
                            dauer_s=pickzeit,
                            **ids,
                        )
                self.setze_warteursache([satz.anforderung_id], Warteursache.KOMMISSIONIERUNG)

            # 4  Quellboxwechsel; eine Charge mit nur einem Teil braucht keinen.
            for pfad in self.wechselpausen(charge.positionen):
                yield self.env.timeout(self.dauer(pfad))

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
        self._gelieferte_chargen.add(charge.id)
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
        """Start durch den Bedarfseingang; Zufahrt nach dem Auslagern gemäß Szenario."""
        werkstueck = Werkstueck(auftrag)
        auftragsfreigabe(auftrag)
        if werkstueck.id in self.werkstuecke or auftrag.auslagerstart_s < self.env.now:
            raise SimulationsFehler(f"{werkstueck.id}: doppelter Start oder verpasste Freigabe")
        if not isfinite(zufahrt_s) or zufahrt_s < 0:
            raise ValueError(f"{werkstueck.id}: ungültige Zufahrtszeit {zufahrt_s}")
        self.werkstuecke[werkstueck.id] = werkstueck
        yield self.env.timeout(auftrag.auslagerstart_s - self.env.now)
        traeger = None
        if self.traeger_begrenzt:
            # Ohne freien Träger bleibt das Werkstück im Lager, in Reihenfolge der Freigabe.
            traeger = self.werkstuecktraeger.request()
            yield traeger
        if self.normal is not None:
            with self.auslagerung.request() as anfrage:
                yield anfrage
                if auftrag.position > 1 and auftrag.start_s is None:
                    yield self.env.timeout(self.dauer("werkstueckumlauf.positionspause_s"))
                self.protokolliere(Ereignistyp.PRODUKT_START, werkstueck_id=werkstueck.id)
                yield self.env.timeout(self.dauer("werkstueckumlauf.auslagern_s"))
            fahrt = self.dauer("werkstueckumlauf.zufahrt_s")
        else:
            fahrt = self.dauer("werkstueckumlauf.auslagern_s") + zufahrt_s

        for index, station in enumerate(MONTAGEFOLGE):
            if index:
                segmente = bandsegmente(self.anlage, MONTAGEFOLGE[index - 1], station)
                fahrt = sum(self.dauer("werkstueckumlauf.bandsegment_s") for _ in range(segmente))

            kennung = f"A{auftrag.kennung}-{station}"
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
                    or bedarf.position != auftrag.position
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
        if self.normal is not None:
            yield self.env.timeout(self.dauer("werkstueckumlauf.nachlauf_s"))
            self.protokolliere(Ereignistyp.PRODUKT_ENDE, werkstueck_id=werkstueck.id)
        self._fertige_produkte += 1
        if traeger is not None:
            self.env.process(self._traeger_zurueck(traeger))

    def _traeger_zurueck(self, traeger: Request) -> Generator[Event, None, None]:
        """Nach RASS3 ist der Träger bis zur Einlagerung des Produkts noch belegt (A-22)."""
        if self.normal is None:  # im Modus "normal" ist der Nachlauf hier schon vergangen
            yield self.env.timeout(self.dauer("werkstueckumlauf.rueckweg_s"))
        self.werkstuecktraeger.release(traeger)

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
            or bedarf.position != werkstueck.produktauftrag.position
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
            if self.normal is not None:
                rest = self.dauer(f"stationen.{station}.rest_s")
            else:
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
        """Verarbeitet auch alle Ereignisse genau auf der Zeitgrenze, einschließlich Rückgaben."""
        if self._gestartet or self.env.now != 0:
            raise SimulationsFehler("Je Replikation ist eine neue Simulation erforderlich")
        laufzeit = self.szenario["laufzeit"]
        if laufzeit["endkriterium"] != "alle_anforderungen_abgeschlossen_oder_max_laufzeit":
            raise ValueError(f"Unbekanntes Endkriterium: {laufzeit['endkriterium']!r}")
        horizont = sekunden(laufzeit["max_laufzeit_s"], "laufzeit.max_laufzeit_s")
        self._gestartet = True
        self.env.process(self.bedarfseingang())
        self.env.timeout(horizont)
        while True:
            t = self.env.peek()
            while self.env.peek() == t:
                self.env.step()
            if (
                self.verlauf is not None
                and self._fertige_produkte == len(self.verlauf)
                and len(self.boxen.items) == len(self._alle_boxen)
            ):
                grund = "endkriterium"
                break
            if t == horizont:
                grund = "max_laufzeit"
                break

        for a in self.offene.values():
            self.protokolliere(
                Ereignistyp.RESTBEDARF,
                anforderung_id=a.id,
                ressource=a.station,
                zustand_neu="nicht_gebunden",
            )
        for charge in self.chargen.values():
            if charge.id not in self._gelieferte_chargen:
                box = self._alle_boxen[charge.box_id]
                for satz in charge.saetze:
                    self.protokolliere(
                        Ereignistyp.RESTBEDARF,
                        anforderung_id=satz.anforderung_id,
                        ressource=charge.station,
                        charge_id=charge.id,
                        box_id=str(box.id),
                        zustand_neu=box.zustand,
                    )
        letzte = self.letzter_fortschritt_s
        self.protokolliere(
            Ereignistyp.LAUF_ENDE,
            zustand_neu=grund,
            bemerkung=f"letzter_fortschritt_s={letzte if letzte is not None else 'null'}",
        )
        return self.protokoll
