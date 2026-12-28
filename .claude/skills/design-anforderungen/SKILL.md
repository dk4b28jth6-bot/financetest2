---
name: design-anforderungen
description: Tareks verbindliche Design- und UX-Anforderungen für jede Oberfläche. Für Coder beim Umsetzen, für Tester und Reviewer als Maßstab.
---

# Design- und UX-Anforderungen

Sie gelten für die gesamte Anwendung, auch wenn `spec.md` sie nicht wiederholt. Hat die Änderung keine Oberfläche, gilt nur Punkt 5 für Meldungen, die Nutzer sehen.

1. **Modern und schlicht:** Klare, aufgeräumte Oberfläche. Jedes Element hat eine Aufgabe. Dekoration, doppelte Hinweise und selten gebrauchte Optionen im Hauptbereich fallen weg. Je Ansicht gibt es eine erkennbare Hauptaktion.
2. **Konsistent:** Farben, Abstände, Schriften, Komponenten und Bedienelemente sind überall gleich. Gleiches heißt gleich, sieht gleich aus und verhält sich gleich.
3. **Selbsterklärend:** Nutzer verstehen jede Funktion ohne Anleitung. Beschriftungen nennen die Aktion („Rechnung senden“ statt „OK“). Symbole ohne eindeutige Bedeutung bekommen Text. Leere Ansichten sagen, was als Erstes zu tun ist.
4. **Wenige Klicks:** Jede Aufgabe hat den kürzesten sinnvollen Weg. Sinnvolle Werte sind vorausgewählt, Bekanntes wird nicht erneut abgefragt, zusammengehörige Schritte stehen zusammen. Rückfragen gibt es nur vor Aktionen, die sich nicht rückgängig machen lassen.
5. **Verständliche Fehlermeldungen:** In einfachen Worten: was schiefgelaufen ist und was der Nutzer jetzt tun kann. Direkt an der betroffenen Stelle, ohne Fehlercodes, Fachbegriffe oder Schuldzuweisung.
   - Schlecht: „Error 422: Validation failed“
   - Gut: „Die E-Mail-Adresse ist unvollständig. Bitte ergänze den Teil nach dem @.“

Weniger Klicks gehen nie auf Kosten von Sicherheit, Barrierefreiheit oder dem Schutz vor Datenverlust.

## Für den Coder

- Verwende vorhandene Komponenten und Stilwerte wieder. Gibt es noch keine, lege Farben, Abstände und Schriften einmal zentral an und nutze nur diese.
- Wähle bei mehreren Lösungen die mit weniger Schritten und weniger Elementen.
- Geh vor der Übergabe jeden neuen Ablauf einmal als Nutzer durch: Was lässt sich weglassen?
- Verlangt die Spezifikation einen unnötig langen Ablauf, setz sie um und nenne den kürzeren Weg unter „Abweichungen und eigene Entscheidungen“.
- Gestalte bestehende Ansichten nicht ungefragt um. Fällt dir dort etwas auf, nenne es ebenfalls dort.
