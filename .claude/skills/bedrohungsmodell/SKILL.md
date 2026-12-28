---
name: bedrohungsmodell
description: Klärt vor dem Bau, welche Daten und Rollen zu schützen sind und welche Schutzmaßnahmen in die Spezifikation gehören. Für den Planner, nur nach Tareks Zustimmung.
---

# Bedrohungsmodell

Ziel sind wenige konkrete Schutzmaßnahmen in der Spezifikation, kein Sicherheitskonzept auf Vorrat. Eine halbe Seite reicht meist.

## Vorgehen

1. **Aus Projekt und Gespräch ableiten:** Welche Daten sind schützenswert? Welche Rollen gibt es, und was darf jede? Wo kommt etwas von außen herein: Formulare, Schnittstellen, Dateien, fremde Dienste?
2. **Tarek fragen,** höchstens drei Fragen und nur, was offen ist und den Bau verändert. In Alltagssprache, zum Beispiel: „Wer darf die Bestellungen anderer Kunden sehen?“ oder „Was wäre am schlimmsten: Daten sind weg, öffentlich oder verfälscht?“
3. **Angriffe durchspielen.** Je Einstiegspunkt: Kann sich jemand als ein anderer ausgeben, Daten verändern, fremde Daten lesen, den Dienst lahmlegen oder sich mehr Rechte verschaffen? Kann jemand eine Aktion abstreiten, die nachweisbar sein muss?
4. **Auswählen.** Behalte die Bedrohungen, die hier realistisch sind und spürbar schaden, meist drei bis sieben. Ordne jeder eine Maßnahme zu oder halte fest, dass Tarek das Risiko trägt. Das entscheidet nur er.
5. **Festhalten:** bei großen Projekten als Abschnitt `## Bedrohungsmodell` in `projektplan.md`, bei kleinen unter „Randfälle und Risiken“ in `spec.md`.
6. **Wirksam machen:** Jede Maßnahme wird in dem Durchlauf, der sie umsetzt, zum prüfbaren Abnahmekriterium in `spec.md`. Coder und Tester lesen nur diese Datei. Beispiel: „Ruft Konto A eine Bestellung von Konto B ab, antwortet der Server mit 404.“

## Vorlage

```markdown
## Bedrohungsmodell
Schützenswert: <Daten und Funktionen>

| Rolle | Darf | Darf nicht |

| Nr. | Bedrohung | Schaden | Maßnahme oder von Tarek akzeptiert | Sprint |
```

Kommen später Rollen, sensible Daten oder Schnittstellen dazu, ergänze die Tabelle.
