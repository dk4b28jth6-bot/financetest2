# dev-team

Ein Entwicklungsteam aus vier KI-Agenten für Claude Code. Du sprichst mit dem Planner, er steuert die anderen drei. Außerhalb der Pipeline bewertet ein Manager das Team, und ein Security Auditor prüft die Sicherheit des Projekts.

| Agent | Aufgabe | Modell | Schreibt |
| --- | --- | --- | --- |
| Planner | Product Owner und Projektmanager: Anforderungen klären, planen, steuern, berichten | Opus 5.6 | `.pipeline/spec.md`, `.pipeline/projektplan.md`, Designentwürfe |
| Coder | Spezifikation umsetzen | Sonnet 5.6, bei schwierigen Aufgaben Opus | Code und `.pipeline/changes.md` |
| Tester | Tests schreiben und ausführen, UI/UX prüfen | Sonnet 5.6 | Tests und `.pipeline/test-results.md` |
| Reviewer | Git-Diff, Sicherheit und UI/UX prüfen, Urteil fällen | Opus 5.6 | `.pipeline/review.md` |
| Manager (außerhalb) | Team bewerten, Verbesserungen vorschlagen | Opus 5.6 | `manager-berichte/*.md` |
| Security Auditor (außerhalb) | Sicherheit prüfen, `SECURE – JA` oder `NOT SECURE – NEIN` | Opus 5.6 | `security-berichte/*.md` |

Der Effort steht bei allen auf `medium`. Modell und Effort änderst du im Kopf der Dateien in `.claude/agents/`.

## Starten

Voraussetzungen: Claude Code, Git und Python 3 (`python3 --version`).

```bash
cd dev-team
claude --agent planner
```

Bestätige beim ersten Start, dass du dem Ordner vertraust. Sonst laufen die Sperren nicht. Danach beschreibst du deine Aufgabe.

Soll jede Sitzung in diesem Ordner automatisch mit dem Planner beginnen, lege `.claude/settings.local.json` an:

```json
{ "agent": "planner" }
```

Mit dem Reviewer sprichst du direkt über `claude --agent reviewer`. In diesem Gespräch ändert er sein Urteil in `review.md` nicht.

## Ablauf

1. Der Planner schreibt die Spezifikation und legt dir den Plan vor. Du gibst ihn frei.
2. Der Coder arbeitet auf einem eigenen Branch.
3. Der Tester prüft. Sind Tests rot, geht es zurück an den Coder.
4. Der Reviewer urteilt mit `SHIP`, `NEEDS WORK` oder `BLOCK`.
5. Der Planner legt dir den Bericht vor. Hochladen und mergen machst nur du.

Nach zwei Korrekturrunden fragt der Planner dich, bei `BLOCK` sofort. `.pipeline/verlauf.log` hält fest, wie oft das vorkommt.

Ein neuer Auftrag ersetzt die Übergabedateien des vorigen automatisch.

## Sicherheit beim Entwickeln

- Der Coder arbeitet nach der Anleitung `sichere-entwicklung`, damit typische Lücken gar nicht erst entstehen.
- Geht es um Anmeldung, sensible Daten oder öffentliche Schnittstellen, schlägt der Planner vor dem Bau ein Bedrohungsmodell vor: Welche Daten und Rollen sind zu schützen? Du entscheidest, ob er es macht.
- Nach dem letzten Sprint erinnert er dich an ein Audit durch den Security Auditor.

## Design und Bedienbarkeit

Bei einer neuen Oberfläche fragt der Planner nach einem Vorbild und legt dir vor dem Bau einen Entwurf vor, ohne Vorbild zwei verschiedene. Du öffnest sie im Browser, zum Beispiel mit `open .pipeline/entwurf-a.html`, und entscheidest. Der gewählte Entwurf ist für Coder, Tester und Reviewer verbindlich.

Deine Design- und UX-Anforderungen stehen in `.claude/skills/design-anforderungen/SKILL.md`: modern und schlicht, konsistent, selbsterklärend, wenige Klicks, verständliche Fehlermeldungen. Der Coder baut danach, Tester und Reviewer prüfen dagegen. Klare Verstöße gehen im ersten Durchlauf zurück an den Coder. In einer Korrekturrunde zählen nur noch schwere Mängel, unerfüllte Kriterien, rote Tests und Sicherheitslücken. Den Rest legt dir der Planner vor. Wie etwas schön wird, steht in `.claude/skills/gestaltung/SKILL.md`.

## Große Projekte

Große Projekte teilt der Planner in Epics, Features und Sprints und hält sie in `.pipeline/projektplan.md` fest. Jeder Sprint ist ein Durchlauf der Pipeline und endet mit einer Zusammenfassung. Der Planner plant so wenige Sprints wie möglich, für eine übliche kleine Anwendung höchstens zwei. Zu Beginn wählst du:

- **Nach jedem Sprint fragen:** Der Planner wartet auf deine Zustimmung.
- **Alle Sprints eigenständig:** Er berichtet und macht weiter. Bei `BLOCK`, verbrauchten Korrekturrunden, offenen Anforderungen und Planänderungen fragt er trotzdem.

Jeder Sprint baut auf dem Branch des vorigen auf. Du kannst nach jedem Sprint mergen oder am Ende nur den letzten Branch, er enthält alle vorigen. Nutze auf GitHub „Create a merge commit“ und nicht „Squash“, solange noch Sprints folgen, sonst drohen Konflikte.

## Manager

```bash
claude --agent manager
```

Der Manager liest Protokolle, archivierte Übergabedateien und den Code und schreibt bei jedem Lauf einen neuen Bericht nach `manager-berichte/`. Zuerst fragt er dich nach deinem Eindruck und sieht sich das Ergebnis an, danach bewertet er Aufwand und Agenten. Er ändert nichts am Team, über seine höchstens drei Vorschläge entscheidest du. Sinnvoll ist ein Lauf nach jedem Projekt oder nach etwa drei bis fünf Durchläufen.

Damit er wiederkehrende Fehler erkennt, sammelt das Prüfskript in `.pipeline/` automatisch Kopien (`archiv/`), Läufe (`laeufe.log`) und abgelehnte Aktionen (`sperren.log`). Die Pipeline selbst liest das Archiv nie. Berichte und Archiv liegen nur auf deinem Rechner und nicht in Git.

## Security Auditor

```bash
claude --agent security-auditor
```

Schreib zum Beispiel „Prüfe das Projekt“. Der Auditor wählt passende Tests (Code, Abhängigkeiten, Secrets, Konfiguration, laufende Testinstanz) und schreibt bei jedem Lauf einen neuen Bericht nach `security-berichte/`. Er behebt nichts. Sinnvoll ist ein Lauf vor jeder Veröffentlichung und nach dem letzten Sprint.

**Übergabe an den Planner:** Starte `claude --agent planner` und schreib:

> Lies security-berichte/2026-12-25-1.md und plane die Behebung.

Jedes Finding hat eine feste ID wie `SEC-001`. Sie wandert in den Projektplan und in die Spezifikation. Beim nächsten Lauf prüft der Auditor jedes offene Finding erneut und meldet es als behoben oder weiter offen.

**Entscheidung:** `NEIN` steht auch dann im Bericht, wenn eine Kernprüfung nicht möglich war. Dann ist die Sicherheit nicht nachgewiesen.

**Werkzeuge:** Der Auditor arbeitet auch ohne Zusatzprogramme, findet mit ihnen aber mehr. Fehlende nennt er im Bericht. Auf dem Mac mit Homebrew:

```bash
brew install semgrep osv-scanner gitleaks
```

Für dynamische Scans mit OWASP ZAP braucht es Docker Desktop.

**Grenzen:** `.claude/hooks/security_audit_guard.py` läuft nur beim Security Auditor mit. Es lehnt übliche Befehle ab, die das Projekt ändern würden, und meldet am Ende, wenn sich trotzdem etwas geändert hat. Bei erkennbaren Zielen außerhalb deines Rechners fragt es dich. Stimme nur zu, wenn es keine Produktion ist und du es testen darfst. Dynamische Tests laufen in einem temporären Klon. Wie bei der Pipeline schützt das vor Versehen, nicht vor gezielter Umgehung.

Die Berichte liegen nur auf deinem Rechner und nicht in Git, weil sie offene Schwachstellen beschreiben. Lösche sie nicht, sonst beginnt die Zählung der IDs neu.

## Sperren

`.claude/hooks/pipeline_guard.py` läuft bei Werkzeugaufrufen mit und setzt die Regeln durch:

- Der Planner startet nur Coder, Tester und Reviewer, und nur in der richtigen Reihenfolge.
- Der Auftragstext wird durch einen festen Text ersetzt, der nur auf die Dateien verweist. Zurück kommt nur `FERTIG` oder `ANGEHALTEN`.
- Jeder Agent schreibt nur seine eigene Übergabedatei. Die der anderen kann er nur lesen.
- Der Tester ändert nur Tests, der Reviewer nur `review.md`.
- Coder und Tester können weder pushen noch mergen.
- Der Manager schreibt nur Berichte und startet keine Agenten. Kein Agent der Pipeline kann den Manager starten.

Ändert ein Agent über die Kommandozeile trotzdem eine gesperrte Datei, fällt das am Ende seines Laufs auf. Er muss sie zurücksetzen, sonst hält die Pipeline an. Willst du die Änderung bewusst behalten, hebst du die Sperre im Terminal auf:

```bash
python3 .claude/hooks/pipeline_guard.py freigeben
```

Die Sperren verhindern Versehen und Abkürzungen. Gegen gezielte Umgehung über die Kommandozeile schützen sie nicht vollständig.

Tests der Prüfskripte:

```bash
python3 .claude/hooks/test_pipeline_guard.py
python3 .claude/hooks/test_security_audit_guard.py
```
