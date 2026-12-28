"""Tests für security_audit_guard.py: python3 .claude/hooks/test_security_audit_guard.py"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).parent
GUARD = HERE / "security_audit_guard.py"
AGENT = HERE.parent / "agents" / "security-auditor.md"
REPORT = "security-berichte/2026-12-25-1.md"


def finding(number="SEC-001", severity="High", priority="P1", status="neu"):
    return (f"### {number}: Titel\n- Status: {status}\n- Schweregrad: {severity}\n"
            f"- Priorität: {priority}\n- Komponente: app.py:1\n- Beschreibung: Text\n"
            "- Belege:\n```\n## kein Abschnitt\n```\n- Angriffsszenario: Text\n"
            "- Auswirkungen: Text\n- Empfehlung: Text\n- Prüfkriterium: Text\n")


def report(findings="", decision="NOT SECURE – NEIN", coverage="vollständig", plan="SEC-001"):
    return f"""# Sicherheitsbericht 2026-12-25-1: Test

## 1. Executive Summary
Text

## 2. Sicherheitsentscheidung
Entscheidung: {decision}
Aussagekraft: {coverage}

## 3. Artefakt und Prüfungsumfang
Text

## 4. Durchgeführte Tests und Ergebnisse
Text

## 5. Security Findings
Text
{findings}
## 6. Nicht durchführbare oder eingeschränkte Tests
Text

## 7. Verbesserungsvorschläge
{plan}

## 8. Handlungsempfehlung
Text
"""


class AuditorTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.root, self.temp = base / "projekt", base / "temp"
        self.root.mkdir()
        self.temp.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "user.name", "Test")
        self.write(".gitignore", "security-berichte/\n.pipeline/\nnode_modules/\n.env\n")
        self.write("app.py", "x = 1\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "Stand")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def call(self, event, **data):
        r = subprocess.run(
            [sys.executable, str(GUARD)], capture_output=True, text=True, cwd=self.root,
            env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.root), "TMPDIR": str(self.temp)},
            input=json.dumps({"hook_event_name": event, "cwd": str(self.root),
                              "session_id": "s1", **data}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout else {}

    def bash(self, command):
        out = self.call("PreToolUse", tool_name="Bash", tool_input={"command": command})
        return out.get("hookSpecificOutput", {}).get("permissionDecision")

    def may_write(self, path):
        out = self.call("PreToolUse", tool_name="Write", tool_input={"file_path": str(path)})
        return out.get("hookSpecificOutput", {}).get("permissionDecision")

    def problems(self, text, rel=REPORT):
        self.write(rel, text)
        return self.call("PostToolUse", tool_name="Write",
                         tool_input={"file_path": str(self.root / rel)}).get("reason", "")

    # Schreibrechte
    def test_schreibt_nur_berichte_und_im_arbeitsordner(self):
        self.assertEqual(self.may_write(self.root / REPORT), "allow")
        self.assertIsNone(self.may_write(self.temp / "security-audit-abc" / "test.py"))
        for path in ("app.py", ".pipeline/spec.md", ".claude/agents/coder.md", "manager-berichte/x.md",
                     "security-berichte/notiz.md", "security-berichte/../app.md",
                     "security-audit-abc/x.py"):
            self.assertEqual(self.may_write(self.root / path), "deny", path)
        self.assertEqual(self.may_write(self.temp / "anderes" / "x.py"), "deny")

    def test_befehle_die_das_projekt_aendern(self):
        for command in ("rm app.py", "sed -i s/1/2/ app.py", "npm install", "npm audit fix",
                        "brew install semgrep", "git commit -am x", "git -C . push",
                        "ls && git checkout main", "git stash",
                        "python3 .claude/hooks/pipeline_guard.py freigeben"):
            self.assertEqual(self.bash(command), "deny", command)
        for command in ("git log -p", "git status", "npm audit --json", "npm outdated",
                        "semgrep scan --metrics=off --config p/default .", "gitleaks git --redact .",
                        "osv-scanner scan source -r .", "grep -rn git app.py", "command -v git",
                        'work=$(mktemp -d "/tmp/security-audit-XXXXXX") && git clone . "$work/app"',
                        "cd /tmp/security-audit-abc/app && npm ci --ignore-scripts",
                        "rm -rf /tmp/security-audit-abc"):
            self.assertIsNone(self.bash(command), command)

    # Ziele
    def test_fremde_ziele_fragen_nach(self):
        for command in ("curl https://meine-app.de/login", "curl meine-app.de", "nmap 10.0.0.5",
                        'curl "$ZIEL/login"', "curl http://localhost.angreifer.de/",
                        "curl http://localhost:3000 https://meine-app.de",
                        "curl http://nutzer@meine-app.de/",
                        "docker run ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t https://meine-app.de",
                        "python3 -c \"import requests; requests.get('https://meine-app.de')\""):
            self.assertEqual(self.bash(command), "ask", command)

    def test_lokale_ziele_ohne_rueckfrage(self):
        for command in ("curl -s http://localhost:3000/api/users/2", "curl 127.0.0.1:5000",
                        "curl -o seite.html http://[::1]:3000/",
                        'curl -H "Origin: https://angreifer.example" http://localhost:3000/x',
                        "BASE=http://localhost:3000; curl $BASE/login",
                        "docker run --rm -t ghcr.io/zaproxy/zaproxy:stable zap-baseline.py "
                        "-t http://host.docker.internal:3000 -m 2"):
            self.assertIsNone(self.bash(command), command)

    # Unverändertes Artefakt
    def test_meldet_aenderungen_am_projekt_einmal(self):
        for rel in ("app.py", "neu.txt", ".env", "node_modules/x/index.js", ".pipeline/spec.md"):
            self.bash("ls")
            self.write(rel, "geändert\n")
            self.assertEqual(self.call("Stop").get("decision"), "block", rel)
            self.assertEqual(self.call("Stop"), {}, rel)

    def test_bericht_gilt_nicht_als_aenderung(self):
        self.bash("ls")
        self.write(REPORT, "x")
        self.assertEqual(self.call("Stop"), {})

    # Bericht
    def test_vollstaendige_berichte(self):
        self.assertEqual(self.problems(report(finding())), "")
        self.assertEqual(self.problems(report(finding(severity="Medium", priority="P3"),
                                              "SECURE – JA", "eingeschränkt")), "")
        self.assertEqual(self.problems(report(coverage="unzureichend")), "")

    def test_entscheidung_passt_zu_findings_und_aussagekraft(self):
        self.assertIn("nicht möglich", self.problems(report(finding(), "SECURE – JA")))
        self.assertIn("nicht möglich", self.problems(report("", "SECURE – JA", "unzureichend")))
        self.assertIn("braucht ein offenes", self.problems(report("")))
        self.assertIn("Entscheidung:", self.problems(report(finding(), "VIELLEICHT")))

    def test_findings_sind_vollstaendig_und_eindeutig(self):
        self.assertIn("Prüfkriterium", self.problems(
            report(finding().replace("- Prüfkriterium: Text\n", ""))))
        self.assertIn("Empfehlung", self.problems(
            report(finding().replace("Empfehlung: Text", "Empfehlung:"))))
        self.assertIn("Schweregrad", self.problems(report(finding(severity="Hoch"))))
        self.assertIn("mindestens P2", self.problems(report(finding(priority="P3"))))
        self.assertIn("doppelt", self.problems(report(finding() + finding())))
        self.assertIn("Abschnitt 7", self.problems(report(finding(), plan="nichts")))

    def test_abschnitte(self):
        self.assertIn("Abschnitte", self.problems(report(finding()).replace("## 6. ", "## 9. ")))
        self.assertIn("leer", self.problems(
            report(finding()).replace("Empfehlung\nText", "Empfehlung\n")
            .replace("## 8. Handlungsempfehlung\nText", "## 8. Handlungsempfehlung\n")))

    def test_fruehere_findings_bleiben_nachvollziehbar(self):
        self.problems(report(finding()))
        second = "security-berichte/2026-12-26-1.md"
        new = finding("SEC-002")
        self.assertIn("SEC-001", self.problems(report(new, plan="SEC-002"), second))
        table = "### Frühere Findings\n| SEC-001 | Titel | behoben | Test |\n"
        self.assertEqual(self.problems(report(new + table, plan="SEC-002"), second), "")

    def test_vorlage_im_agenten_passt_zum_pruefskript(self):
        text = AGENT.read_text(encoding="utf-8")
        template = re.search(r"^```markdown\n(.*?)^```$", text, re.M | re.S).group(1)
        filled = re.sub(r"^(- [^:\n]+:)$", r"\1 Text", template, flags=re.M)
        self.assertEqual(self.problems(filled), "Der Bericht ist noch nicht vollständig. "
                         "Korrigiere ihn wahrheitsgemäß:\n- SEC-001 fehlt in der Tabelle in "
                         "Abschnitt 7.")


if __name__ == "__main__":
    unittest.main()
