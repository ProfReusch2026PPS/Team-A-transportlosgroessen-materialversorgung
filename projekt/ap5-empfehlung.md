# AP5 – Welche Transportlosgröße ist wann sinnvoll?

**Wir empfehlen V4 als Ausgangspunkt für den simulierten Betrieb.**
Ist der Kommissionierplatz frei, sollte die dringendste versorgbare Station
nicht allein wegen einer halb leeren Box warten. Ist der Platz belegt,
kann V4 die Wartezeit nutzen, um weitere vollständige Sätze derselben
Station mitzunehmen. Die Sicherheitsfrist von 60 Minuten ist kein Liefertermin.

Grundlage: [dynamische Auswertung](ap5-auswertung-dynamisch.md) mit
[vorab festgelegten Einstellungen](ap5-versuchsplan-dynamisch.md).
Die Empfehlung gilt für das Standardprodukt und die untersuchten Lasten.

| Situation | Empfehlung | Begründung |
|---|---|---|
| Wenig Bedarf, kurze Reaktionszeit wichtig | V4 | Bei geringer Last in 8 h dauert ein Auftrag 40,7 statt 59,8 Minuten unter V3. Auf eine volle Box zu warten lohnt sich zeitlich nicht. |
| Mittlerer Bedarf oder kurze Spitze | V4 | Bei gleicher Eingangsmenge bleibt die mittlere Auftragsdauer mit 49,1 bzw. 57,2 Minuten am niedrigsten. Die Spitze zeigt sich vor allem in den Wartezeiten. |
| Wenige Fahrten wichtiger als schnelle Versorgung | V3 | Bei mittlerer Last spart V3 gegenüber V4 rund 26 % der Hinfahrten in 8 h, benötigt aber rund 15 Minuten länger je Auftrag. Im Grundfall reichen acht statt durchschnittlich 10,25 Fahrten. |
| Einfacher Schwellenwert gewünscht | V2 | Vier belegte Plätze als Auslöser ergeben bei mittlerer Last 26,05 Produkte mit 36,9 Fahrten. Die Menge ist gegenüber V4 statistisch nicht eindeutig schlechter; die Durchlaufzeit ist länger. |
| Hohe Last | V4, bei extremer Überlast auch V3 abwägen | V4 nutzt bei hoher Last in 24 h schon 95,5 % der Boxplätze. Bei Überlast ist der Unterschied in der materialbedingten Verzögerung zu V3 nicht eindeutig. Beide bauen Rückstände auf. |
| Nur drei Transportboxen | V4 oder V2 statt V0 | V0 zeigt in 23 von 60 Läufen ein Warnsignal. V4 und V2 liefern im Mittel rund 26 Produkte statt 19,3 bei V0. |

**V0** bleibt der Bezug zum beobachteten Laborablauf. Für die zyklische
Einzellieferung ergibt sich kein allgemeiner Vorteil. **V1** ist der
Vergleich ohne Bündelung: Bei mittlerer Last in 8 h fallen über 66
Hinfahrten an, obwohl nur rund 21 Produkte fertig werden. Selbst bei
geringer Last ist V1 im Mittel nicht schneller als V4.

## Welche Tagesmenge ist realistisch einzuordnen?

Bei mittlerer Last werden in drei Schichten unter V4 von rund 95 angebotenen
Produkten etwa 91 fertig. Bei hoher Last sind es etwa 181 von 243, mit
zusätzlichen Verzögerungen rund 131 von 243. Diese beiden hohen Mengen sind
**keine dauerhaft lieferbare Kapazität**. Mit zunehmendem Rückstand warten
Aufträge länger. Auf die höchste Stückzahl allein sollte man daher nicht planen.

Der erste Ansatzpunkt für eine spätere Verbesserung ist der
Kommissionierplatz einschließlich Vorlauf und Wechselpausen. Die Gegenprobe
mit kürzeren Zeiten zeigt dort einen größeren Effekt als bei den Fahrten.
Aus diesen Daten lässt sich weder die Anschaffung weiterer Fahrzeuge noch
eine universell optimale Losgröße ableiten.
