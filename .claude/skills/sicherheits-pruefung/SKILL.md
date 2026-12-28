---
name: sicherheits-pruefung
description: Checkliste für die Sicherheitsprüfung eines Diffs. Für den Reviewer bei jeder Änderung.
---

# Sicherheitsprüfung

Verfolge jede Eingabe von außen (Formulare, URL, Dateien, fremde Schnittstellen) bis dorthin, wo sie benutzt wird. Prüfe nur, was der Diff berührt oder neu erreichbar macht.

1. **Eingaben:** Landen sie ungeprüft in SQL, Shell-Befehlen, HTML, Dateipfaden oder abgerufenen URLs?
2. **Zugriff:** Prüft der Server bei jeder Aktion Anmeldung und Berechtigung, auch für fremde IDs?
3. **Geheimnisse:** Keine Schlüssel oder Passwörter in Code, Tests, Logs oder im Browser.
4. **Daten:** Werden personenbezogene Daten nur so weit wie nötig gespeichert, übertragen und geloggt?
5. **Anmeldung:** Passwörter mit einem dafür gedachten Verfahren gehasht, Sitzungen ablaufend, Cookies `HttpOnly`, `Secure` und `SameSite`.
6. **Abhängigkeiten:** Sind neue Pakete nötig, gepflegt und richtig geschrieben?
7. **Fehlerfälle:** Führt ein Fehler zu Verweigerung statt zu Zugriff? Verrät die Meldung Interna?

Ein ausnutzbarer Fehler mit Zugriff auf fremde Daten, Konten oder das System führt zu `BLOCK`. Andere belegte Schwachstellen führen zu `NEEDS WORK`. Theoretische Schwächen ohne Angriffsweg sind Hinweise.
