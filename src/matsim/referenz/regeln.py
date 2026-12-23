"""Feste Referenzregeln (AP3). In allen Vergleichsläufen identisch, nie Teil des Verfahrens.

Die Aufgabenstellung verweist für diese Regeln auf ein Referenzpaket, das im Repo noch fehlt
(projekt/annahmen-und-datenluecken.md, L-01). Die Produktionsregeln sind dokumentierte
Übergangsregeln, keine bestätigten Anlagenregeln.
"""

from __future__ import annotations

from math import isfinite

from matsim.modell.typen import Anforderung, Produktauftrag


def montageprioritaet(anforderung: Anforderung) -> tuple[float, int, int]:
    """Sortierschlüssel der bereits wartenden Positionen nach A-15 (kleiner zuerst)."""
    return anforderung.bedarfszeitpunkt_s, anforderung.auftrag, anforderung.position


def auftragsfreigabe(auftrag: Produktauftrag) -> float:
    """A-16: Freigabe aus dem gemeinsamen Verlauf übernehmen, nicht neu disponieren."""
    if not (
        0 <= auftrag.eingang_s <= auftrag.freigabe_s <= auftrag.auslagerstart_s
        and isfinite(auftrag.auslagerstart_s)
    ):
        raise ValueError(f"Auftrag {auftrag.nr}: ungültiger Eingang oder Freigabezeitpunkt")
    return auftrag.freigabe_s


def weiterfahrt_bei_materialmangel(weiterfahrt: bool, umlaufzeit_s: float) -> float:
    """A-01/A-10: erneute Chance an derselben Station nach einem ganzen Umlauf."""
    if weiterfahrt is not True:
        raise ValueError("Keine Referenzregel ohne Weiterfahrt bei Materialmangel vereinbart")
    if not isfinite(umlaufzeit_s) or umlaufzeit_s <= 0:
        raise ValueError("Die Umlaufzeit bis zur Wiederkehr muss endlich und positiv sein")
    return umlaufzeit_s
