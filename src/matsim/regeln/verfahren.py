"""Planungsverfahren V0 bis V4 (AP4).

Stand: V0 bis V4 umgesetzt. V4 ist Kandidat K3 (engpassabhängige Bündelung), die
Teamentscheidung zu V4 steht noch aus (Issue #12).
Steckbriefe und Begründungen: projekt/planungsverfahren.md.
"""

from __future__ import annotations

from collections.abc import Mapping

from matsim.modell.typen import Anforderung
from matsim.regeln.basis import Anlass, Chargenentscheidung, Planungsverfahren, Planungszustand


def _in_eingangsfolge(anforderungen: tuple[Anforderung, ...]) -> list[Anforderung]:
    """Sortiert nach Eingangszeit; bei gleicher Zeit entscheidet die kleinere Identität.

    Die Gleichstandsregel folgt projekt/logikstruktur.md, Abschnitt „Gleichzeitige
    Ereignisse“.
    """
    return sorted(anforderungen, key=lambda anforderung: (anforderung.eingang_s, anforderung.id))


def _satz_zulaessig(anforderung: Anforderung, zustand: Planungszustand) -> bool:
    """Prüft, ob der Satz für sich allein überhaupt eine zulässige Charge bilden kann.

    Dieselben Bedingungen wie ``pruefe_charge``: Satz passt in eine Box, alle Teile sind für
    die Station zulässig, jede Menge ist positiv.
    """
    satz = anforderung.satz
    erlaubt = zustand.zulaessige_teile.get(anforderung.station, frozenset())
    return (
        satz.station == anforderung.station
        and 0 < satz.positionen <= zustand.box_positionen
        and all(menge > 0 and pno in erlaubt for pno, menge in satz.komponenten)
    )


def _bestand_reicht(anforderung: Anforderung, bestand: Mapping[int, int]) -> bool:
    """Reicht der noch freie, nicht reservierte Bestand für den vollständigen Satz?"""
    return all(bestand.get(pno, 0) >= menge for pno, menge in anforderung.satz.komponenten)


def _bestand_abziehen(anforderung: Anforderung, bestand: dict[int, int]) -> None:
    """Zieht den Satz vom lokal mitgeführten Bestand ab (keine Doppelvergabe im selben Aufruf)."""
    for pno, menge in anforderung.satz.komponenten:
        bestand[pno] -= menge


#: Schlüssel in ``Planungszustand.zusatz``: Anzahl gebundener Chargen, deren Box noch nicht am
#: Übergabeplatz abgeliefert ist (vom Ereignis ``charge_gebunden`` bis ``lieferung``).
#: Dokumentiert in projekt/logikstruktur.md, Abschnitt 4. Wird nur von V0 gelesen.
CHARGEN_IN_VERSORGUNG = "chargen_in_versorgung"


def _chargen_in_versorgung(zustand: Planungszustand) -> int:
    """Liest die Zahl der noch nicht abgelieferten Chargen; fehlt der Wert, ist das ein Fehler.

    Ohne diese Angabe kann V0 das beobachtete Nacheinander nicht einhalten. Ein stiller
    Ersatzwert würde einen anderen Ablauf als den beobachteten vortäuschen.
    """
    if CHARGEN_IN_VERSORGUNG not in zustand.zusatz:
        raise ValueError(
            f"V0 braucht zusatz[{CHARGEN_IN_VERSORGUNG!r}] im Planungszustand "
            "(siehe projekt/logikstruktur.md, Abschnitt 4)"
        )
    wert = zustand.zusatz[CHARGEN_IN_VERSORGUNG]
    if isinstance(wert, bool) or not isinstance(wert, int) or wert < 0:
        raise ValueError(f"zusatz[{CHARGEN_IN_VERSORGUNG!r}] muss eine Zahl >= 0 sein: {wert!r}")
    return wert


class V0Referenz(Planungsverfahren):
    """Beobachtetes MES-Verhalten zur Validierung gegen den Ablauf vom 09.11.2026 (B-08).

    Ein Kommissionierauftrag je Station, alle offenen Sätze der Station in einer Box, Stationen
    nacheinander (nächster Auftrag erst nach Ablieferung der vorherigen Box).

    Regel je Planungsaufruf:

    1. Ist noch eine gebundene Charge nicht abgeliefert
       (``zusatz["chargen_in_versorgung"] > 0``) oder ist keine Box frei, wird gewartet.
    2. Sonst werden die Stationen in fester Folge zyklisch durchsucht, beginnend bei der
       Station nach der zuletzt bedienten (Start: erste Station der Folge). Bedient wird die
       erste Station mit mindestens einem versorgbaren Satz; Stationen ohne versorgbaren Satz
       werden übersprungen.
    3. Die Box dieser Station wird mit ihren offenen Sätzen in Eingangsfolge gefüllt
       (Gleichstand: kleinere Identität), solange Boxpositionen und freier Bestand den jeweils
       vollständigen Satz decken. Ein Satz ohne ausreichenden Bestand wird übersprungen.
    4. Passen nicht alle Sätze in die Box, bleibt der Rest offen und wird in der nächsten Runde
       des Zyklus versorgt (Annahme A-17; der beobachtete Ablauf zeigt keine Aufträge mit mehr
       als 8 Positionen, B-15).
    5. Je Aufruf entsteht höchstens eine Charge, mit sofortigem Versand.

    Sätze, die für sich allein keine zulässige Charge bilden können, werden wie bei V1 nie
    gebunden. Der Anlass ändert die Regel nicht.

    Parameter: ``stationsfolge`` (optional, Folge der Stationsschlüssel). Ohne Angabe gilt die
    alphabetische Folge der Stationen in ``zulaessige_teile``, also RASS1, RASS2, RASS3 wie
    am 09.11.2026. ``nur_freie_plaetze`` (optional, Standard ``False``): Stationen ohne freien
    Übergabeplatz überspringen. Sonst bleibt V0 im Tageslauf stehen, sobald eine Box auf einen
    Platz wartet, der erst durch Material für eine andere Station frei würde (A-23).

    V0 merkt sich die zuletzt bediente Station. Deshalb gilt: eine Instanz je Simulationslauf
    (``erzeuge`` liefert jeweils eine neue).
    """

    name = "V0"

    def __init__(self, **parameter) -> None:
        super().__init__(**parameter)
        folge = parameter.get("stationsfolge")
        if folge is not None:
            folge = tuple(folge)
            if not folge or len(set(folge)) != len(folge):
                raise ValueError(f"stationsfolge muss Stationen ohne Wiederholung nennen: {folge}")
        self._stationsfolge: tuple[str, ...] | None = folge
        self._nur_freie_plaetze = bool(parameter.get("nur_freie_plaetze", False))
        self._zuletzt_bedient: str | None = None

    def _folge(self, zustand: Planungszustand) -> tuple[str, ...]:
        if self._stationsfolge is not None:
            return self._stationsfolge
        return tuple(sorted(zustand.zulaessige_teile))

    def _reihum(self, zustand: Planungszustand) -> list[str]:
        """Stationsfolge, beginnend bei der Station nach der zuletzt bedienten."""
        folge = list(self._folge(zustand))
        if self._zuletzt_bedient in folge:
            start = folge.index(self._zuletzt_bedient) + 1
            folge = folge[start:] + folge[:start]
        return folge

    def _fuelle_box(
        self, station: str, offene: list[Anforderung], zustand: Planungszustand
    ) -> tuple[str, ...]:
        """Sätze der Station in Eingangsfolge, solange Positionen und Bestand reichen."""
        bestand = dict(zustand.freier_bestand)
        frei = zustand.box_positionen
        gewaehlt: list[str] = []
        for anforderung in offene:
            if anforderung.station != station or not _satz_zulaessig(anforderung, zustand):
                continue
            if anforderung.satz.positionen > frei or not _bestand_reicht(anforderung, bestand):
                continue
            _bestand_abziehen(anforderung, bestand)
            frei -= anforderung.satz.positionen
            gewaehlt.append(anforderung.id)
        return tuple(gewaehlt)

    def entscheide(self, zustand: Planungszustand, anlass: Anlass) -> list[Chargenentscheidung]:
        if _chargen_in_versorgung(zustand) > 0 or zustand.freie_boxen <= 0:
            return []
        offene = _in_eingangsfolge(zustand.offene_anforderungen)
        for station in self._reihum(zustand):
            if self._nur_freie_plaetze and zustand.freie_uebergabeplaetze[station] <= 0:
                continue
            saetze = self._fuelle_box(station, offene, zustand)
            if saetze:
                self._zuletzt_bedient = station
                return [Chargenentscheidung(station, saetze, zustand.zeit_s)]
        return []

    def naechste_wartefrist(self, zustand: Planungszustand) -> float | None:
        """V0 wartet nie bewusst auf eine Frist.

        Bleibt ein Satz offen, wartet V0 auf die Ablieferung der laufenden Charge, auf eine Box
        oder auf Bestand. Die Ablieferung gibt das Fahrzeug frei und löst damit den Anlass
        „Kapazität frei“ aus; eine frei werdende Box ebenso. Eine Frist würde nichts ändern.
        """
        return None


class V1Einzelversorgung(Planungsverfahren):
    """Jeder vollständige Satz frühestmöglich in eigener Box (Lot-for-Lot in Eingangsfolge).

    Regel je Planungsaufruf:

    1. Offene Anforderungen in Eingangsfolge durchgehen (Gleichstand: kleinere Identität).
    2. Je Satz genau eine Charge mit sofortigem Versand (``versand_fruehestens_s = zeit_s``),
       solange eine freie Box vorhanden ist und der freie Bestand den vollständigen Satz deckt.
    3. Reicht der Bestand für einen Satz nicht, wird er übersprungen; spätere Sätze, deren
       Bestand reicht, werden trotzdem versorgt (keine Blockade durch einen Fehlteilsatz).
    4. Sätze, die für sich allein keine zulässige Charge bilden können (zu groß für die Box,
       stationsfremde Teile), werden nie gebunden. Die Simulation weist sie als Restbedarf aus.

    Der Anlass ändert die Regel nicht: V1 bindet bei jedem Aufruf alles, was möglich ist.
    Kommissionierplatz, Fahrzeug und Übergabeplatz begrenzen V1 nicht; das Warten darauf
    bildet die Simulation ab (Warteursachen im Ereignisprotokoll). Parameter: keine.
    """

    name = "V1"

    def entscheide(self, zustand: Planungszustand, anlass: Anlass) -> list[Chargenentscheidung]:
        bestand = dict(zustand.freier_bestand)
        freie_boxen = zustand.freie_boxen
        chargen: list[Chargenentscheidung] = []
        for anforderung in _in_eingangsfolge(zustand.offene_anforderungen):
            if freie_boxen <= 0:
                break
            if not _satz_zulaessig(anforderung, zustand):
                continue
            if not _bestand_reicht(anforderung, bestand):
                continue
            _bestand_abziehen(anforderung, bestand)
            freie_boxen -= 1
            chargen.append(
                Chargenentscheidung(
                    station=anforderung.station,
                    anforderung_ids=(anforderung.id,),
                    versand_fruehestens_s=zustand.zeit_s,
                )
            )
        return chargen

    def naechste_wartefrist(self, zustand: Planungszustand) -> float | None:
        """V1 wartet nie bewusst. Bleibt ein Satz offen, fehlt eine Box oder Bestand.

        Eine frei werdende Box löst den Anlass „Kapazität frei“ aus; eine Frist würde
        nichts ändern.
        """
        return None


class V2Fuellschwelle(Planungsverfahren):
    """Bündelung vollständiger Sätze einer Station bis zu einer festen Füllschwelle.

    Regel je Planungsaufruf:

    1. Ohne freie Box wird gewartet.
    2. Die Stationen werden in der Folge ihres ältesten offenen Satzes betrachtet
       (Eingangsfolge, Gleichstand: kleinere Identität).
    3. Je Station wird eine Box mit den offenen Sätzen in Eingangsfolge gefüllt, solange
       Boxpositionen und freier Bestand den jeweils vollständigen Satz decken. Ein Satz ohne
       ausreichenden Bestand oder ohne Platz in der Box wird übersprungen.
    4. Die Box wird als Charge mit sofortigem Versand gebunden, wenn
       a) die belegten Positionen die Füllschwelle der Station erreichen oder
       b) der älteste Satz der Box seit mindestens ``hoechstwartezeit_s`` offen ist
          (Restbedarfsregel).
       Sonst wartet die Station.
    5. Nach einer gebundenen Box wird dieselbe Station erneut geprüft, solange Boxen frei
       sind (bei mehr als einer Box Bedarf entstehen mehrere Chargen).

    Die Restbedarfsregel ist ein Sicherheitsnetz: Ohne sie bliebe ein Rest unterhalb der
    Schwelle liegen, sobald kein weiterer Bedarf der Station eingeht. Damit sie greift, meldet
    V2 über ``naechste_wartefrist`` den frühesten Zeitpunkt an, zu dem ein offener Satz die
    Höchstwartezeit erreicht. Die Höchstwartezeit soll deutlich über der üblichen
    Bündelungswartezeit liegen; sonst wird V2 faktisch zu V3.

    Sätze, die für sich allein keine zulässige Charge bilden können, werden wie bei V0 und V1
    nie gebunden und lösen keine Wartefrist aus. Der Anlass ändert die Regel nicht.

    Parameter (beide Pflicht, keine Ersatzwerte):

    * ``fuellschwelle_positionen``: belegte Boxpositionen, ab denen versendet wird. Eine Zahl
      für alle Stationen oder ein Mapping Station → Zahl. Ganzzahl von 1 bis
      ``box_positionen``. Die Schwelle ist an der Satzgröße auszurichten: Bei Sätzen mit zwei
      Positionen ist 7 nie erreichbar und wirkt wie 8.
    * ``hoechstwartezeit_s``: Höchstwartezeit des ältesten Satzes in Sekunden, größer 0.
    """

    name = "V2"

    def __init__(self, **parameter) -> None:
        super().__init__(**parameter)
        unbekannt = set(parameter) - {"fuellschwelle_positionen", "hoechstwartezeit_s"}
        if unbekannt:
            raise ValueError(f"V2 kennt diese Parameter nicht: {sorted(unbekannt)}")
        schwelle = parameter.get("fuellschwelle_positionen")
        if schwelle is not None:
            werte = schwelle.values() if isinstance(schwelle, Mapping) else (schwelle,)
            if not werte or not all(
                isinstance(w, int) and not isinstance(w, bool) and w >= 1 for w in werte
            ):
                raise ValueError(
                    f"fuellschwelle_positionen muss ganzzahlig >= 1 sein: {schwelle!r}"
                )
        frist = parameter.get("hoechstwartezeit_s")
        if frist is not None and (
            isinstance(frist, bool) or not isinstance(frist, int | float) or not frist > 0
        ):
            raise ValueError(f"hoechstwartezeit_s muss eine Zahl > 0 sein: {frist!r}")
        self._schwelle = schwelle
        self._hoechstwartezeit_s = None if frist is None else float(frist)

    def _schwelle_fuer(self, station: str, zustand: Planungszustand) -> int:
        """Füllschwelle der Station; fehlt sie oder ist sie zu groß, ist das ein Fehler."""
        if self._schwelle is None:
            raise ValueError("V2 braucht den Parameter fuellschwelle_positionen")
        if isinstance(self._schwelle, Mapping):
            if station not in self._schwelle:
                raise ValueError(f"fuellschwelle_positionen nennt Station {station!r} nicht")
            schwelle = self._schwelle[station]
        else:
            schwelle = self._schwelle
        if schwelle > zustand.box_positionen:
            raise ValueError(
                f"Füllschwelle {schwelle} für {station} übersteigt die Boxpositionen "
                f"({zustand.box_positionen}) und wäre nie erreichbar"
            )
        return schwelle

    def _frist(self) -> float:
        if self._hoechstwartezeit_s is None:
            raise ValueError(
                "V2 braucht den Parameter hoechstwartezeit_s (Restbedarfsregel, "
                "siehe projekt/planungsverfahren.md, Abschnitt V2)"
            )
        return self._hoechstwartezeit_s

    def _fuelle_box(
        self, station_saetze: list[Anforderung], bestand: Mapping[int, int], positionen: int
    ) -> list[Anforderung]:
        """Sätze in Eingangsfolge, solange Positionen und Bestand reichen (wie V0)."""
        lokal = dict(bestand)
        frei = positionen
        gewaehlt: list[Anforderung] = []
        for anforderung in station_saetze:
            if anforderung.satz.positionen > frei or not _bestand_reicht(anforderung, lokal):
                continue
            _bestand_abziehen(anforderung, lokal)
            frei -= anforderung.satz.positionen
            gewaehlt.append(anforderung)
        return gewaehlt

    def _nach_station(self, zustand: Planungszustand) -> dict[str, list[Anforderung]]:
        """Zulässige offene Sätze je Station, Stationen nach ihrem ältesten Satz geordnet."""
        je_station: dict[str, list[Anforderung]] = {}
        for anforderung in _in_eingangsfolge(zustand.offene_anforderungen):
            if _satz_zulaessig(anforderung, zustand):
                je_station.setdefault(anforderung.station, []).append(anforderung)
        return je_station

    def entscheide(self, zustand: Planungszustand, anlass: Anlass) -> list[Chargenentscheidung]:
        frist = self._frist()
        bestand = dict(zustand.freier_bestand)
        freie_boxen = zustand.freie_boxen
        chargen: list[Chargenentscheidung] = []
        for station, saetze in self._nach_station(zustand).items():
            schwelle = self._schwelle_fuer(station, zustand)
            while freie_boxen > 0 and saetze:
                box = self._fuelle_box(saetze, bestand, zustand.box_positionen)
                if not box:
                    break
                belegt = sum(anforderung.satz.positionen for anforderung in box)
                faellig = zustand.zeit_s >= box[0].eingang_s + frist
                if belegt < schwelle and not faellig:
                    break
                for anforderung in box:
                    _bestand_abziehen(anforderung, bestand)
                freie_boxen -= 1
                chargen.append(
                    Chargenentscheidung(
                        station=station,
                        anforderung_ids=tuple(anforderung.id for anforderung in box),
                        versand_fruehestens_s=zustand.zeit_s,
                    )
                )
                gebunden = {anforderung.id for anforderung in box}
                saetze = [anforderung for anforderung in saetze if anforderung.id not in gebunden]
        return chargen

    def naechste_wartefrist(self, zustand: Planungszustand) -> float | None:
        """Frühester künftiger Zeitpunkt, zu dem ein zulässiger offener Satz fällig wird.

        Bereits fällige Sätze liefern keine Frist mehr: Werden sie trotzdem nicht gebunden,
        fehlt eine Box oder Bestand. Eine frei werdende Box löst den Anlass „Kapazität frei“
        aus. Ohne zulässige offene Sätze gibt es keine Frist.
        """
        frist = self._frist()
        termine = [
            anforderung.eingang_s + frist
            for saetze in self._nach_station(zustand).values()
            for anforderung in saetze
            if anforderung.eingang_s + frist > zustand.zeit_s
        ]
        return min(termine, default=None)


class V3WartezeitDringlichkeit(Planungsverfahren):
    """Bündelung bis zu einer Zeitschranke: Höchstwartezeit oder Dringlichkeit.

    Jeder offene Satz hat einen Fälligkeitszeitpunkt. Er ist das Minimum der eingestellten
    Grenzen:

    * Höchstwartezeit: ``eingang_s + max_wartezeit_s``,
    * Dringlichkeit: ``bedarfszeitpunkt_s - vorlauf_s``. Der Bedarfszeitpunkt stammt aus dem
      Produktionsbedarf (Anforderung), der Vorlauf deckt Kommissionierung und Transport ab.
      Frei gesetzte Dringlichkeitspunkte gibt es nicht.

    Regel je Planungsaufruf:

    1. Ohne freie Box wird gewartet.
    2. Die Stationen werden in der Folge ihres ältesten offenen Satzes betrachtet
       (Eingangsfolge, Gleichstand: kleinere Identität).
    3. Je Station wird eine Box mit den offenen Sätzen in Eingangsfolge gefüllt, solange
       Boxpositionen und freier Bestand den jeweils vollständigen Satz decken. Ein Satz ohne
       ausreichenden Bestand oder ohne Platz in der Box wird übersprungen.
    4. Die Box wird als Charge mit sofortigem Versand gebunden, wenn
       a) ein Satz in der Box fällig ist (Zeit >= Fälligkeitszeitpunkt) oder
       b) alle Boxpositionen belegt sind (weiteres Warten kann nichts mehr bündeln).
       Sonst wartet die Station.
    5. Nach einer gebundenen Box wird dieselbe Station erneut geprüft, solange Boxen frei sind.

    Damit gilt die Steckbrief-Regel „Charge mit allen bis dahin offenen Sätzen der Station“,
    soweit sie in eine Box passen. Sätze, die für sich allein keine zulässige Charge bilden
    können, werden wie bei V1 nie gebunden und lösen keine Wartefrist aus. Der Anlass ändert
    die Regel nicht.

    Parameter (mindestens einer Pflicht, keine Ersatzwerte):

    * ``max_wartezeit_s``: Höchstwartezeit eines Satzes in Sekunden, größer 0.
    * ``vorlauf_s``: Vorlauf vor dem Bedarfszeitpunkt in Sekunden, mindestens 0. Er ist aus den
      Zeitansätzen in ``config/anlage.yaml`` abzuleiten (Kommissionierung und Hintransport).

    Sind beide gesetzt, gilt die zuerst erreichte Grenze.
    """

    name = "V3"

    @staticmethod
    def _zeitparameter(
        parameter: Mapping[str, object], name: str, null_erlaubt: bool
    ) -> float | None:
        """Liest einen optionalen Zeitparameter in Sekunden; ungültige Werte sind ein Fehler."""
        wert = parameter.get(name)
        if wert is None:
            return None
        gueltig = isinstance(wert, int | float) and not isinstance(wert, bool)
        if not gueltig or wert < 0 or (wert == 0 and not null_erlaubt):
            grenze = ">= 0" if null_erlaubt else "> 0"
            raise ValueError(f"{name} muss eine Zahl {grenze} sein: {wert!r}")
        return float(wert)

    def __init__(self, **parameter) -> None:
        super().__init__(**parameter)
        unbekannt = set(parameter) - {"max_wartezeit_s", "vorlauf_s"}
        if unbekannt:
            raise ValueError(f"V3 kennt diese Parameter nicht: {sorted(unbekannt)}")
        self._max_wartezeit_s = self._zeitparameter(
            parameter, "max_wartezeit_s", null_erlaubt=False
        )
        self._vorlauf_s = self._zeitparameter(parameter, "vorlauf_s", null_erlaubt=True)

    def _faellig_ab(self, anforderung: Anforderung) -> float:
        """Fälligkeitszeitpunkt des Satzes: die zuerst erreichte eingestellte Grenze."""
        if self._max_wartezeit_s is None and self._vorlauf_s is None:
            raise ValueError("V3 braucht max_wartezeit_s, vorlauf_s oder beide")
        grenzen = []
        if self._max_wartezeit_s is not None:
            grenzen.append(anforderung.eingang_s + self._max_wartezeit_s)
        if self._vorlauf_s is not None:
            grenzen.append(anforderung.bedarfszeitpunkt_s - self._vorlauf_s)
        return min(grenzen)

    @staticmethod
    def _nach_station(zustand: Planungszustand) -> dict[str, list[Anforderung]]:
        """Zulässige offene Sätze je Station, Stationen nach ihrem ältesten Satz geordnet."""
        je_station: dict[str, list[Anforderung]] = {}
        for anforderung in _in_eingangsfolge(zustand.offene_anforderungen):
            if _satz_zulaessig(anforderung, zustand):
                je_station.setdefault(anforderung.station, []).append(anforderung)
        return je_station

    @staticmethod
    def _fuelle_box(
        saetze: list[Anforderung], bestand: Mapping[int, int], positionen: int
    ) -> list[Anforderung]:
        """Sätze in Eingangsfolge, solange Positionen und Bestand reichen."""
        lokal = dict(bestand)
        frei = positionen
        gewaehlt: list[Anforderung] = []
        for anforderung in saetze:
            if anforderung.satz.positionen > frei or not _bestand_reicht(anforderung, lokal):
                continue
            _bestand_abziehen(anforderung, lokal)
            frei -= anforderung.satz.positionen
            gewaehlt.append(anforderung)
        return gewaehlt

    def entscheide(self, zustand: Planungszustand, anlass: Anlass) -> list[Chargenentscheidung]:
        bestand = dict(zustand.freier_bestand)
        freie_boxen = zustand.freie_boxen
        chargen: list[Chargenentscheidung] = []
        for station, saetze in self._nach_station(zustand).items():
            while freie_boxen > 0 and saetze:
                box = self._fuelle_box(saetze, bestand, zustand.box_positionen)
                if not box:
                    break
                voll = sum(a.satz.positionen for a in box) >= zustand.box_positionen
                faellig = any(zustand.zeit_s >= self._faellig_ab(a) for a in box)
                if not voll and not faellig:
                    break
                for anforderung in box:
                    _bestand_abziehen(anforderung, bestand)
                freie_boxen -= 1
                chargen.append(
                    Chargenentscheidung(
                        station=station,
                        anforderung_ids=tuple(a.id for a in box),
                        versand_fruehestens_s=zustand.zeit_s,
                    )
                )
                gebunden = {a.id for a in box}
                saetze = [a for a in saetze if a.id not in gebunden]
        return chargen

    def naechste_wartefrist(self, zustand: Planungszustand) -> float | None:
        """Frühester künftiger Fälligkeitszeitpunkt eines zulässigen offenen Satzes.

        Bereits fällige Sätze liefern keine Frist mehr: Werden sie trotzdem nicht gebunden,
        fehlt eine Box oder Bestand. Eine frei werdende Box löst den Anlass „Kapazität frei“
        aus. Ohne zulässige offene Sätze gibt es keine Frist.
        """
        termine = [
            self._faellig_ab(anforderung)
            for saetze in self._nach_station(zustand).values()
            for anforderung in saetze
        ]
        return min((t for t in termine if t > zustand.zeit_s), default=None)


class V4EngpassBuendelung(Planungsverfahren):
    """Engpassabhängige Bündelung innerhalb von V3 (Kandidat K3, planungsverfahren.md, V4).

    Gebündelt wird nur, solange der Engpass belegt ist. Engpass ist der Kommissionierplatz: Er
    bearbeitet eine Charge zur Zeit (A-04), und jede Charge belegt ihn zusätzlich zu den Picks
    mit dem festen Vorlauf (A-11). Eine Charge, die bei belegtem Platz gebunden wird, steht
    ohnehin in der Warteschlange. Wird sie erst bei Freigabe des Platzes gebildet, nimmt sie
    alle bis dahin eingegangenen Sätze der Station mit, ohne dass ein Satz später ankommt als
    in der Warteschlange. Ist der Platz frei, verzögert Warten nur und es wird sofort versendet.

    Gegenüber V3 ist die Zeitschranke damit nicht fest, sondern hängt vom Zustand des Engpasses
    ab: null bei freiem Platz, bis zur Freigabe bei belegtem Platz, höchstens
    ``hoechstwartezeit_s`` (Restbedarfsregel).

    Regel je Planungsaufruf:

    1. Ohne freie Box wird gewartet.
    2. Die Stationen werden nach Dringlichkeit betrachtet: zuerst Stationen mit einem nach 4 b)
       fälligen Satz, dann frühester Bedarfszeitpunkt ihrer offenen Sätze, dann ältester
       Eingang, dann kleinere Identität. Innerhalb einer Station gilt dieselbe Folge.
    3. Je Station wird eine Box mit den offenen Sätzen in dieser Folge gefüllt, solange
       Boxpositionen und freier Bestand den jeweils vollständigen Satz decken. Ein Satz ohne
       ausreichenden Bestand oder ohne Platz in der Box wird übersprungen.
    4. Die Box wird als Charge mit sofortigem Versand gebunden, wenn
       a) ein Kommissionierplatz frei ist; je freiem Platz entsteht höchstens eine Charge, und
          zwar für die dringendste Station, oder
       b) ein Satz in der Box seit mindestens ``hoechstwartezeit_s`` offen ist
          (Restbedarfsregel; die Charge stellt sich dann am Platz an).
       Sonst wartet die Station.
    5. Nach einer gebundenen Box wird dieselbe Station erneut geprüft, solange Boxen frei sind
       und 4 a) oder 4 b) gilt.

    Der Neuaufruf bei Freigabe des Platzes kommt über den Anlass „Kapazität frei“, den die
    Simulation nach jeder Kommissionierung meldet. ``naechste_wartefrist`` meldet nur die
    Restbedarfsregel an. V4 liest ``freie_kommissionierplaetze`` aus dem Planungszustand und
    braucht keinen ``zusatz``-Schlüssel, also keine Änderung der Schnittstelle S2.

    Sätze, die für sich allein keine zulässige Charge bilden können, werden wie bei V1 nie
    gebunden und lösen keine Wartefrist aus. Der Anlass ändert die Regel nicht.

    Parameter (Pflicht, kein Ersatzwert):

    * ``hoechstwartezeit_s``: Höchstwartezeit eines Satzes in Sekunden, größer 0. Sie ist ein
      Sicherheitsnetz und soll über der üblichen Belegung des Platzes durch eine Charge liegen
      (Vorlauf 264 s plus Picks), sonst wird V4 bei Last faktisch zu V3.
    """

    name = "V4"

    def __init__(self, **parameter) -> None:
        super().__init__(**parameter)
        unbekannt = set(parameter) - {"hoechstwartezeit_s"}
        if unbekannt:
            raise ValueError(f"V4 kennt diese Parameter nicht: {sorted(unbekannt)}")
        frist = parameter.get("hoechstwartezeit_s")
        if frist is not None and (
            isinstance(frist, bool) or not isinstance(frist, int | float) or not frist > 0
        ):
            raise ValueError(f"hoechstwartezeit_s muss eine Zahl > 0 sein: {frist!r}")
        self._hoechstwartezeit_s = None if frist is None else float(frist)

    def _frist(self) -> float:
        if self._hoechstwartezeit_s is None:
            raise ValueError(
                "V4 braucht den Parameter hoechstwartezeit_s (Restbedarfsregel, "
                "siehe projekt/planungsverfahren.md, Abschnitt V4)"
            )
        return self._hoechstwartezeit_s

    def _folge(self, zustand: Planungszustand) -> list[Anforderung]:
        """Fällige Sätze zuerst, dann nach Bedarfszeitpunkt, Eingang und Identität.

        Fällige Sätze stehen vorn, damit sie bei belegtem Platz in der ersten Box der Station
        landen und die Restbedarfsregel nicht an dringenderen, aber noch nicht fälligen Sätzen
        scheitert.
        """
        frist = self._frist()
        return sorted(
            zustand.offene_anforderungen,
            key=lambda a: (
                zustand.zeit_s < a.eingang_s + frist,
                a.bedarfszeitpunkt_s,
                a.eingang_s,
                a.id,
            ),
        )

    def _nach_station(self, zustand: Planungszustand) -> dict[str, list[Anforderung]]:
        """Zulässige offene Sätze je Station, Stationen und Sätze nach ``_folge`` geordnet."""
        je_station: dict[str, list[Anforderung]] = {}
        for anforderung in self._folge(zustand):
            if _satz_zulaessig(anforderung, zustand):
                je_station.setdefault(anforderung.station, []).append(anforderung)
        return je_station

    @staticmethod
    def _fuelle_box(
        saetze: list[Anforderung], bestand: Mapping[int, int], positionen: int
    ) -> list[Anforderung]:
        """Sätze in der gegebenen Folge, solange Positionen und Bestand reichen."""
        lokal = dict(bestand)
        frei = positionen
        gewaehlt: list[Anforderung] = []
        for anforderung in saetze:
            if anforderung.satz.positionen > frei or not _bestand_reicht(anforderung, lokal):
                continue
            _bestand_abziehen(anforderung, lokal)
            frei -= anforderung.satz.positionen
            gewaehlt.append(anforderung)
        return gewaehlt

    def entscheide(self, zustand: Planungszustand, anlass: Anlass) -> list[Chargenentscheidung]:
        frist = self._frist()
        bestand = dict(zustand.freier_bestand)
        freie_boxen = zustand.freie_boxen
        freie_plaetze = max(zustand.freie_kommissionierplaetze, 0)
        chargen: list[Chargenentscheidung] = []
        for station, saetze in self._nach_station(zustand).items():
            while freie_boxen > 0 and saetze:
                box = self._fuelle_box(saetze, bestand, zustand.box_positionen)
                if not box:
                    break
                faellig = any(zustand.zeit_s >= a.eingang_s + frist for a in box)
                if freie_plaetze > 0:
                    freie_plaetze -= 1
                elif not faellig:
                    break
                for anforderung in box:
                    _bestand_abziehen(anforderung, bestand)
                freie_boxen -= 1
                chargen.append(
                    Chargenentscheidung(
                        station=station,
                        anforderung_ids=tuple(a.id for a in box),
                        versand_fruehestens_s=zustand.zeit_s,
                    )
                )
                gebunden = {a.id for a in box}
                saetze = [a for a in saetze if a.id not in gebunden]
        return chargen

    def naechste_wartefrist(self, zustand: Planungszustand) -> float | None:
        """Frühester künftiger Zeitpunkt, zu dem ein zulässiger offener Satz die
        Höchstwartezeit erreicht (Restbedarfsregel).

        Die Freigabe des Kommissionierplatzes meldet die Simulation selbst als Anlass
        „Kapazität frei“; dafür braucht es keine Frist. Bereits fällige Sätze liefern keine
        Frist mehr: Werden sie trotzdem nicht gebunden, fehlt eine Box oder Bestand.
        """
        frist = self._frist()
        termine = [
            anforderung.eingang_s + frist
            for saetze in self._nach_station(zustand).values()
            for anforderung in saetze
        ]
        return min((t for t in termine if t > zustand.zeit_s), default=None)


VERFAHREN: dict[str, type[Planungsverfahren]] = {
    klasse.name: klasse
    for klasse in (
        V0Referenz,
        V1Einzelversorgung,
        V2Fuellschwelle,
        V3WartezeitDringlichkeit,
        V4EngpassBuendelung,
    )
}


def erzeuge(name: str, **parameter) -> Planungsverfahren:
    """Erzeugt ein Verfahren über seinen Kurznamen aus der Szenario-Datei."""
    if name not in VERFAHREN:
        raise KeyError(f"Unbekanntes Verfahren {name!r}; bekannt: {sorted(VERFAHREN)}")
    return VERFAHREN[name](**parameter)
