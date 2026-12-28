---
name: sichere-entwicklung
description: Regeln für sicheren Code beim Umsetzen. Für den Coder, sobald eine Änderung Eingaben, Anmeldung, Daten, Schnittstellen, Pakete oder Konfiguration berührt.
---

# Sichere Entwicklung

Wende nur an, was deine Änderung berührt. Nutze zuerst, was Framework und Projekt schon mitbringen, statt eigene Schutzmechanismen zu bauen. Die Regeln erweitern den Auftrag nicht: Eine Lücke in Code, den du nicht anfasst, meldest du in `changes.md` unter „Abweichungen und eigene Entscheidungen“.

1. **Datenbank und Befehle:** Abfragen nur mit Platzhaltern oder dem ORM, nie aus Text zusammengesetzt. Programme mit Argumentliste starten, nicht über eine Shell.
2. **Ausgabe:** Die automatische Maskierung des Frameworks bleibt an. Kein `innerHTML`, `dangerouslySetInnerHTML` oder `v-html` mit Daten von außen.
3. **Eingaben:** Auf dem Server prüfen: Typ, Länge, erlaubte Werte. Nur ausdrücklich erlaubte Felder übernehmen, nie Rolle, Preis oder Besitzer aus der Anfrage.
4. **Berechtigung:** Jede Aktion prüft auf dem Server Anmeldung, Rolle und Besitz. Die Nutzer-ID kommt aus der Sitzung, nicht aus der Anfrage. Im Zweifel ablehnen.
5. **Anmeldung:** Fertige Lösung des Frameworks verwenden. Passwörter mit Argon2id, scrypt oder bcrypt hashen. Cookies mit `HttpOnly`, `Secure` und `SameSite`. Ändernde Anfragen mit Cookie-Anmeldung brauchen CSRF-Schutz, Anmeldeversuche eine Grenze.
6. **Geheimnisse:** Nur aus Umgebungsvariablen oder einem Geheimnisspeicher. Namen ohne Werte in `.env.example`. Fehlt ein nötiger Wert, startet die Anwendung nicht. Nie in Code, Tests, Logs oder im Browser.
7. **Dateien und Adressen:** Pfade auflösen und auf den erlaubten Ordner begrenzen. Hochgeladenes nach Typ und Größe prüfen und selbst benennen. Vom Nutzer bestimmte Adressen nur aus einer Erlaubnisliste abrufen.
8. **Pakete:** Nur bei echtem Bedarf, gepflegt und genau geschrieben. Lockdatei mit committen.
9. **Fehler und Logs:** Nach außen eine allgemeine Meldung, Einzelheiten nur ins Log und ohne sensible Daten. Fehlgeschlagene Anmeldungen und abgelehnte Zugriffe protokollieren.
10. **Voreinstellungen:** Kein Debug-Modus im Betrieb, keine Standardpasswörter, CORS nur für bekannte Adressen, lokal an `127.0.0.1` binden.

Stehen die Regeln im Widerspruch zur Spezifikation, setz sie nicht still um und umgeh sie nicht: `Status: ANGEHALTEN` mit der Frage.
