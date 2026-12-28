---
name: security-audit
description: Prüfkatalog des Security Auditors mit Tests und Werkzeugen je Technologie. Nur für den Agenten security-auditor, nicht für Reviews einzelner Änderungen.
---

# Prüfkatalog für das Sicherheitsaudit

Wähle nach dem tatsächlichen Artefakt aus. Was nicht passt, wird im Bericht kurz als „nicht zutreffend“ genannt. Was passt, aber nicht ging, steht dort unter „nicht durchführbar“.

## Auswahl

| Vorhanden | Prüfungen |
| --- | --- |
| Jedes Projekt | Quellcode, Abhängigkeiten, Secrets mit Git-Verlauf, Konfiguration |
| Web-Oberfläche | XSS, CSRF, Clickjacking, Header, Cookies, offene Weiterleitungen, DAST |
| API oder Server | Berechtigung je Endpunkt und Objekt, Injection, SSRF, Massenzuweisung, Grenzen für Anfragen, CORS, DAST |
| Anmeldung | Passwortspeicherung, Sitzungen, Tokens, Zurücksetzen, Aufzählen von Konten |
| Datei-Upload oder Dateipfade | Typ, Größe, Pfadausbruch, Auslieferung |
| Datenbank | SQL- und NoSQL-Injection, Zugriffsregeln, Rechte des Benutzers |
| Mobile oder Desktop | Lokale Speicherung, Deep Links, Zertifikatsprüfung, eingebaute Schlüssel |
| KI-Funktionen | Prompt Injection, Rechte der Werkzeuge, Ausgabe als HTML oder Befehl |
| Docker, Cloud, CI | Benutzer, offene Ports, Rechte, ungepinnte Images und Actions, Secrets im Build |

## Werkzeuge

Prüfe mit `command -v`, was da ist, und notiere die Version. Installiere nichts auf Tareks Rechner. Fehlt etwas, prüfe von Hand weiter und nenne die Einschränkung samt Installationsbefehl im Bericht.

| Prüfung | Befehl |
| --- | --- |
| SAST | `semgrep scan --metrics=off --config p/default --config p/owasp-top-ten --config p/secrets .` |
| Dependencies | `osv-scanner scan source -r .`, sonst `npm audit --json`, `pip-audit --no-deps --disable-pip -r requirements.txt` |
| Veraltete Pakete | `npm outdated`, `pip list --outdated` |
| Secrets | `gitleaks dir --redact .` und `gitleaks git --redact .` |
| Konfiguration | Semgrep mit `p/dockerfile`, `p/github-actions`, `p/terraform`, dazu von Hand |
| DAST | OWASP ZAP Baseline, siehe unten, dazu gezielte Anfragen mit `curl` |

- Exit-Code ungleich 0 heißt bei Scannern oft „Treffer gefunden“, nicht „Fehler“. Lies die Ausgabe. Ein Scanner, der keine Regeln laden, keine Datenbank erreichen oder keine Dateien finden konnte, hat nicht geprüft.
- `npm audit` braucht eine Lockdatei. `pip-audit` prüft mit diesen Optionen nur die genannten, genau festgelegten Pakete und führt keinen fremden Code aus. Indirekte Pakete, die nicht in der Datei stehen, bleiben ungeprüft: als Einschränkung vermerken.
- Ohne Scanner: Direkte Abhängigkeiten mit genauer Version in Datenbanken wie osv.dev oder den GitHub Advisories nachschlagen. Das deckt indirekte Pakete nicht ab und ist eine Einschränkung.

## Testinstanz

Dynamische Tests laufen nie im Projektordner, sondern in einem Klon:

```bash
work=$(mktemp -d "${TMPDIR:-/tmp}/security-audit-XXXXXX") && git clone --no-hardlinks . "$work/app" && echo "$work"
```

- Nenne den ausgegebenen Pfad danach in jedem Befehl, zum Beispiel `cd /tmp/security-audit-abc123/app && npm ci --ignore-scripts`.
- Der Klon enthält nur Committetes. Gibt es nicht committete Änderungen, decken die dynamischen Tests sie nicht ab: als Einschränkung vermerken.
- Kopiere keine echte `.env`. Setze Testwerte und eine leere lokale Datenbank. Lies vor dem Start nach, wohin sich die Anwendung verbindet. Zeigt etwas auf einen fremden Dienst und lässt sich nicht umstellen, starte sie nicht.
- Binde an `127.0.0.1`. Lege eigene Testkonten an, für Berechtigungstests mindestens zwei normale und ein Admin-Konto.
- Braucht das Projekt Installationsskripte, führe sie nur nach einem Blick darauf aus.
- Notiere die Prozessnummer und beende am Ende nur diesen Prozess.

ZAP Baseline prüft überwiegend passiv und braucht Docker:

```bash
docker run --rm -t ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t http://host.docker.internal:<port> -m 2
```

Unter Linux zusätzlich `--add-host=host.docker.internal:host-gateway`. Bindet die Anwendung nur an `127.0.0.1`, erreicht der Container sie unter Linux nicht.

## Prüfung von Hand

Folge jeder Eingabe von außen bis zur Verwendung und jeder sensiblen Aktion zurück bis zur Berechtigungsprüfung.

1. **Berechtigungen:** Liste alle Endpunkte und Aktionen auf. Wo prüft der Server Anmeldung, Rolle und Besitz? Teste mit fremder ID, ohne Anmeldung und mit niedrigerer Rolle.
2. **Injection:** SQL, NoSQL, Shell, Templates, LDAP, Kopfzeilen, Deserialisierung. Zum Nachweis harmlose Eingaben, etwa `'` oder `' OR '1'='1` auf einer Leseabfrage.
3. **XSS:** Reflektiert, gespeichert, im DOM. Suche `innerHTML`, `dangerouslySetInnerHTML`, `v-html`, abgeschaltetes Escaping. Eine unmaskierte Ausgabe in HTML ist der Beleg.
4. **CSRF:** Ändernde Anfragen mit Cookie-Anmeldung und `Origin: https://angreifer.example`, ohne Token. `SameSite` mitbewerten.
5. **Anmeldung:** Hash-Verfahren, Ablauf und Widerruf von Sitzungen, `HttpOnly`, `Secure`, `SameSite`, JWT-Signatur und Algorithmus, unterschiedliche Fehlermeldungen. Für die Begrenzung von Versuchen reichen etwa zehn Anfragen auf ein eigenes Testkonto.
6. **API:** Zu viele Felder in Antworten, Massenzuweisung wie `role=admin`, fehlende Grenzen, CORS mit Zugangsdaten, alte Versionen.
7. **SSRF und Dateien:** Kann ein Nutzer URL oder Pfad bestimmen? Nachweis nur gegen einen eigenen lokalen Port oder eine selbst angelegte Datei.
8. **Kryptografie:** Schwache Verfahren, feste Schlüssel, unsichere Zufallswerte, fehlende Verschlüsselung.
9. **Konfiguration:** Debug-Modus, Standardpasswörter, Header, offene Verwaltungsseiten, zu viele Rechte in Cloud, Container und CI.
10. **Fehler und Protokolle:** Führt ein Fehler zu Zugriff? Verraten Meldungen Interna? Stehen sensible Daten in Logs? Werden Angriffe überhaupt sichtbar?
11. **Geschäftslogik:** Reihenfolge überspringen, negative Mengen, doppelte Einlösung, gleichzeitige Anfragen.

## OWASP Top 10:2025

A01 Broken Access Control (enthält SSRF), A02 Security Misconfiguration, A03 Software Supply Chain Failures, A04 Cryptographic Failures, A05 Injection, A06 Insecure Design, A07 Authentication Failures, A08 Software or Data Integrity Failures, A09 Security Logging and Alerting Failures, A10 Mishandling of Exceptional Conditions.

Bei APIs zusätzlich die OWASP API Security Top 10:2023, vor allem Berechtigung auf Objekt-, Feld- und Funktionsebene.
