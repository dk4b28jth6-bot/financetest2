---
name: ui-ux-pruefung
description: Prüft eine Benutzeroberfläche auf Bedienbarkeit, Zustände, Darstellung und Barrierefreiheit. Für Tester und Reviewer, sobald eine Änderung etwas Sichtbares betrifft.
---

# UI/UX-Prüfung

Hat die Änderung keine Oberfläche, schreib „UI/UX: nicht betroffen“ und überspringe den Rest.

## Wer was prüft

- **Tester:** bedient die laufende Anwendung in einem echten Browser oder auf dem Zielgerät, möglichst mit dem Testwerkzeug des Projekts (zum Beispiel Playwright). Bildschirmfotos bei 375 und 1280 Pixel Breite, danach selbst ansehen.
- **Reviewer:** liest Code und Bildschirmfotos und prüft, ob die Befunde des Testers stimmen und was fehlt.

Lässt sich kein Browser starten, gehört das unter „Nicht geprüft“. Aus dem Code allein folgt kein bestandener Sichttest.

## Checkliste

Maßstab sind zuerst die fünf Punkte aus `design-anforderungen`. Prüfe jeden einzeln und halte das Ergebnis fest. Dazu kommt:

1. **Ablauf:** Zähle für jede Hauptaufgabe die Klicks vom Start bis zum Ergebnis. Gibt es einen kürzeren Weg, beschreibe ihn. Kommt man zurück?
2. **Zustände:** Laden, leer, Fehler, Erfolg, deaktiviert, sehr lange und sehr viele Inhalte.
3. **Rückmeldung:** Jede Aktion zeigt sichtbar, dass sie wirkt. Doppelklicks lösen nichts doppelt aus. Eingaben bleiben nach einem Fehler erhalten.
4. **Fehlermeldungen:** Löse jeden erreichbaren Fehler aus, zum Beispiel leere und falsche Eingaben oder eine unterbrochene Verbindung, und lies die Meldung als Laie. Halte den Wortlaut im Befund fest.
5. **Darstellung:** Nichts überlappt, ist abgeschnitten oder scrollt seitlich. Vergleiche neue Ansichten mit bestehenden.
   **Gesamteindruck:** Leg die Bildschirmfotos neben den Entwurf aus `spec.md` und beurteile sie als Ganzes: Stimmen Farben, Schrift, Abstände und Aufteilung überein? Ist sofort klar, was am wichtigsten ist? Wirkt es gestaltet oder wie eine Vorlage von der Stange? Sag es ehrlich, auch wenn alle Regeln erfüllt sind.
6. **Tastatur:** Alles ist mit Tab erreichbar, der Fokus ist sichtbar, Dialoge schließen mit Escape.
7. **Barrierefreiheit (WCAG 2.1 AA):** Kontrast 4,5:1 für Text und 3:1 für große Schrift und Bedienelemente. Felder haben Beschriftungen, Bilder Alternativtexte. Farbe ist nie das einzige Signal.

## Schwere

- **Schwer:** Eine Aufgabe lässt sich nicht erledigen, Daten gehen verloren oder ein Teil der Nutzer ist ausgeschlossen.
- **Mittel:** Eine Design-Anforderung ist klar verletzt, zum Beispiel ein überflüssiger Schritt, eine unverständliche Fehlermeldung oder gleiche Bedienelemente, die verschieden aussehen. Auch eine deutliche Abweichung vom Entwurf zählt dazu.
- **Leicht:** Feinschliff oder Geschmackssache. Nur als Hinweis.

Welche Mängel in dieser Runde zählen:

- **Erster Durchlauf:** Schwer und mittel führen zu `FEHLGESCHLAGEN` beziehungsweise `NEEDS WORK`, wenn die Änderung sie verursacht. Melde alle auf einmal.
- **Korrekturrunde:** Nur noch schwer. Mittlere Mängel meldest du als „offen“, und der Planner legt sie Tarek vor.

Bestand davor schon ein Mangel, ist er ein Hinweis. Ein mittlerer Befund braucht einen Beleg und einen konkreten Verbesserungsvorschlag, sonst ist er leicht.
