---
name: gestaltung
description: Wie eine Oberfläche schön und modern wird. Für den Planner beim Designentwurf und für den Coder bei jeder sichtbaren Änderung.
---

# Gestaltung

`design-anforderungen` sagt, was nicht falsch sein darf. Diese Anleitung sagt, wie es gut aussieht. Eine Oberfläche ohne Regelverstoß kann trotzdem langweilig sein, und das reicht nicht.

## Richtung festlegen

Entscheide, bevor du etwas baust, und zwar passend zum Thema und zu den Nutzern:

- **Charakter in einem Satz.** Zum Beispiel „ruhig und präzise wie ein gutes Messgerät“. „Modern und sauber“ ist keine Richtung.
- **Ein Blickfang.** Je Anwendung ein Element, das in Erinnerung bleibt, möglichst das wichtigste für den Nutzer: eine große Zahl, ein besonderes Diagramm, eine ungewöhnliche Zeitleiste. Alles andere bleibt ruhig.
- **Farben mit Aufgabe.** Eine Grundfläche, eine Textfarbe, zwei Abstufungen, eine Akzentfarbe für Handlungen. Bedeutungsfarben (gut, Warnung, Fehler) getrennt davon. Neutrale Töne bekommen einen leichten Stich, passend zum Akzent.
- **Schrift.** Eine Familie, höchstens zwei. Deutliche Sprünge zwischen den Größen, zum Beispiel 13, 15, 20, 32, 56. Zahlen in Tabellen mit gleich breiten Ziffern (`tabular-nums`). Schriften lokal einbinden, nicht von fremden Servern laden.
- **Raum.** Feste Abstände aus einer Reihe (4, 8, 12, 16, 24, 32, 48, 72). Zusammengehöriges eng, Getrenntes weit. Gleiche Abstände überall wirken leblos.

## Umsetzen

- **Rangfolge:** Beim Blick mit zusammengekniffenen Augen muss klar sein, was zuerst kommt. Größe und Raum ordnen, nicht Rahmen und Farbe.
- **Aufteilung nach Inhalt:** Wichtiges bekommt mehr Platz. Nicht jeder Inhalt braucht eine Karte. Oft genügen Abstand oder eine feine Linie.
- **Diagramme gehören zur Gestaltung:** Farben der Anwendung statt der Vorgaben der Bibliothek, wenige Hilfslinien, Werte direkt beschriftet, der wichtige Verlauf hervorgehoben.
- **Bedienelemente:** eigene, einheitliche Gestaltung für Ruhe, Darüberfahren, Fokus, Gedrückt und Gesperrt. Nichts sieht nach Browser-Vorgabe aus.
- **Bewegung** nur als Antwort auf eine Handlung, 120 bis 200 ms, und abschaltbar über `prefers-reduced-motion`.
- **Echte Inhalte:** glaubwürdige Beispieldaten, keine Platzhaltertexte.
- **Erster Start ohne Daten** ist das Erste, was Tarek sieht, und wird genauso gestaltet wie die volle Ansicht. Der Blickfang bleibt sichtbar, zum Beispiel als angedeutetes Diagramm, das klar als Vorschau erkennbar ist. Statt mehrerer Karten mit „0,00“ gibt es einen einladenden ersten Schritt.
- **Fläche nutzen:** Der Inhalt schließt an die Navigation an, ohne zufällige Leerfläche dazwischen. Karten sind nicht höher als ihr Inhalt es braucht.
- **Handy** ist eine eigene Aufteilung, nicht die gestauchte Desktop-Ansicht. Beträge, Daten und Knopftexte brechen nicht um, lange Wörter passen auch bei 375 Pixeln.
- **Text liegt ruhig:** nie über der Kante einer Füllung, eines Balkens oder Bildes.

## Woran man Gestaltung von der Stange erkennt

Nur verwenden, wenn das Thema es wirklich verlangt:

- eine Reihe gleich großer Kennzahlenkarten, alle mit Symbol, abgerundet und mit demselben grauen Schatten
- weiße Karten mit dünnem Rahmen auf hellgrauem Grund, dazu ein Standardblau als einzige Farbe
- Blau-Violett-Verläufe, Glaseffekte, bunte Symbolkreise
- beigefarbener Grund mit Serifenschrift und Terrakotta, oder fast Schwarz mit einer Neonfarbe
- kleine Überzeilen in Großbuchstaben über jeder Überschrift
- unveränderte Vorgaben einer Komponentenbibliothek

## Selbst ansehen

Wer eine Anwendung starten kann, macht vor der Übergabe Bildschirmfotos der Hauptansichten bei 375 und 1280 Pixeln in einem temporären Ordner und sieht sie sich an. Benenne die drei schwächsten Stellen und verbessere sie. Ein Durchgang genügt.
