"""Tests für pipeline_guard.py: python3 .claude/hooks/test_pipeline_guard.py"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GUARD = Path(__file__).with_name("pipeline_guard.py")


class PipelineTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "user.name", "Test")
        self.write(".gitignore", ".pipeline/\n")
        self.write("src/app.py", "x = 1\n")
        self.write(".claude/settings.json", "{}\n")
        self.commit()

    # Hilfen
    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), *args], check=True,
                              capture_output=True, text=True).stdout.strip()

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "Stand")

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def exists(self, name):
        return (self.root / ".pipeline" / name).exists()

    def call(self, event, **data):
        r = subprocess.run(
            [sys.executable, str(GUARD)], capture_output=True, text=True, cwd=self.root,
            env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.root)},
            input=json.dumps({"hook_event_name": event, "cwd": str(self.root), **data}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout else {}

    def tool(self, agent, name, sub=True, **tool_input):
        data = {"agent_type": agent, "tool_name": name, "tool_input": tool_input}
        if sub and agent != "planner":
            data["agent_id"] = "a1"
        return self.call("PreToolUse", **data).get("hookSpecificOutput", {})

    def assertDenied(self, out, text=""):
        self.assertEqual(out.get("permissionDecision"), "deny", out)
        self.assertIn(text, out["permissionDecisionReason"])

    def assertNotDenied(self, out):
        self.assertNotEqual(out.get("permissionDecision"), "deny", out)

    def start(self, agent, **extra):
        return self.tool("planner", "Agent", subagent_type=agent, description="x",
                         prompt="Geheime Zusatzinfo", **extra)

    def stop(self, agent, message="FERTIG"):
        return self.call("SubagentStop", agent_type=agent, agent_id="a1",
                         last_assistant_message=message)

    def spec(self, branch="pipeline/login", level="normal", rounds=2, extra=""):
        self.write(".pipeline/spec.md", f"# Titel\n\nBranch: {branch}\nSchwierigkeit: {level}\n"
                                        f"Korrekturrunden: {rounds}\n{extra}")
        return self.call("PostToolUse", agent_type="planner", tool_name="Write",
                         tool_input={"file_path": str(self.root / ".pipeline/spec.md")})

    def plan(self, text):
        self.write(".pipeline/projektplan.md", text)
        return self.call("PostToolUse", agent_type="planner", tool_name="Write",
                         tool_input={"file_path": str(self.root / ".pipeline/projektplan.md")})

    def run_coder(self, content="x = 2\n", branch="pipeline/login", basis="main"):
        out = self.start("coder")
        self.assertNotDenied(out)
        if self.git("branch", "--show-current") != branch:
            self.git("switch", "-qc", branch, basis)
        self.write("src/app.py", content)
        self.commit()
        self.write(".pipeline/changes.md", "Status: FERTIG\n")
        self.assertEqual(self.stop("coder"), {})
        return out

    def run_tester(self, result="BESTANDEN"):
        self.assertNotDenied(self.start("tester"))
        self.write("tests/test_app.py", f"# {result} {os.urandom(4).hex()}\n")
        self.commit()
        self.write(".pipeline/test-results.md", f"Ergebnis: {result}\n")
        self.assertEqual(self.stop("tester"), {})

    def run_reviewer(self, verdict="SHIP"):
        out = self.start("reviewer")
        self.assertNotDenied(out)
        self.write(".pipeline/review.md", f"**Urteil:** {verdict}\n")
        self.assertEqual(self.stop("reviewer"), {})
        return out

    # Ablauf
    def test_kompletter_durchlauf(self):
        base = self.git("rev-parse", "HEAD")
        self.spec()
        out = self.run_coder()
        self.assertNotIn("Geheime Zusatzinfo", out["updatedInput"]["prompt"])
        self.assertEqual(out["updatedInput"]["description"], "x")
        self.assertNotIn("model", out["updatedInput"])
        self.run_tester()
        self.assertIn(f"git diff {base}", self.run_reviewer()["updatedInput"]["prompt"])
        self.assertIn("pipeline/login | SHIP | Korrekturrunden: 0",
                      (self.root / ".pipeline/verlauf.log").read_text())

    def test_reihenfolge(self):
        self.assertDenied(self.start("coder"), "spec.md fehlt")
        self.spec()
        self.assertDenied(self.start("tester"), "Coder starten")
        self.assertDenied(self.start("reviewer"), "Coder starten")
        self.run_coder()
        self.assertDenied(self.start("reviewer"), "BESTANDEN")

    def test_rote_tests_halten_an(self):
        self.spec()
        self.run_coder()
        self.run_tester("FEHLGESCHLAGEN")
        self.assertDenied(self.start("reviewer"), "BESTANDEN")

    def test_schwierig_nutzt_opus(self):
        self.spec(level="schwierig")
        self.assertEqual(self.start("coder")["updatedInput"]["model"], "opus")

    def test_planner_kann_modell_und_isolation_nicht_setzen(self):
        self.spec()
        new = self.start("coder", model="haiku", isolation="worktree")["updatedInput"]
        self.assertNotIn("model", new)
        self.assertNotIn("isolation", new)

    def test_neuer_auftrag_ersetzt_alte_dateien(self):
        self.spec()
        self.run_coder()
        self.run_tester()
        self.run_reviewer()
        self.spec(branch="pipeline/export")
        for name in ("changes.md", "test-results.md", "review.md"):
            self.assertFalse(self.exists(name), name)
        self.assertDenied(self.start("tester"), "Coder starten")
        self.run_coder("x = 3\n", "pipeline/export")

    def test_neuer_auftrag_mit_altem_branch(self):
        self.git("branch", "pipeline/login")
        self.spec()
        self.assertDenied(self.start("coder"), "gibt es schon")

    def test_neuer_auftrag_mit_offenen_aenderungen(self):
        self.spec()
        self.write("src/app.py", "offen\n")
        self.assertDenied(self.start("coder"), "nicht committete")

    def test_unvollstaendige_spec(self):
        out = self.spec(level="egal")
        self.assertEqual(out["decision"], "block")
        self.assertDenied(self.start("coder"), "Schwierigkeit")

    # Sprints
    def test_sprint_baut_auf_vorigem_auf(self):
        self.plan("Freigabe: alle Sprints\n")
        self.spec(branch="pipeline/shop-sprint-1")
        self.run_coder(branch="pipeline/shop-sprint-1")
        self.run_tester()
        self.run_reviewer()
        first = self.git("rev-parse", "HEAD")
        self.spec(branch="pipeline/shop-sprint-2", extra="Basis: pipeline/shop-sprint-1\n")
        self.assertTrue(self.exists("projektplan.md"), "Der Plan gilt für alle Sprints")
        self.run_coder("x = 3\n", "pipeline/shop-sprint-2", "pipeline/shop-sprint-1")
        self.run_tester()
        # Der Reviewer prüft nur den neuen Sprint, nicht den vorigen noch einmal.
        self.assertIn(f"git diff {first}", self.run_reviewer()["updatedInput"]["prompt"])

    def test_sprint_ohne_code_des_vorigen(self):
        self.spec(branch="pipeline/s1")
        self.run_coder(branch="pipeline/s1")
        self.spec(branch="pipeline/s2", extra="Basis: pipeline/s1\n")
        self.assertNotDenied(self.start("coder"))
        self.git("switch", "-qc", "pipeline/s2", "main")
        self.write(".pipeline/changes.md", "Status: FERTIG\n")
        self.assertIn("auf pipeline/s1 aufbauen", self.stop("coder")["reason"])

    def test_ungueltige_basis(self):
        self.spec(extra="Basis: pipeline/fehlt\n")
        self.assertDenied(self.start("coder"), "gibt es nicht")
        self.assertEqual(self.spec(extra="Basis: pipeline/login\n")["decision"], "block")

    def test_planner_pflegt_plan_waehrend_coder_arbeitet(self):
        self.plan("Status: geplant\n")
        self.spec()
        self.start("coder")
        self.git("switch", "-qc", "pipeline/login")
        self.write(".pipeline/changes.md", "Status: FERTIG\n")
        self.plan("Status: läuft\n")
        self.assertEqual(self.stop("coder"), {})

    def test_agent_aendert_projektplan(self):
        self.plan("Status: geplant\n")
        self.spec()
        self.start("coder")
        self.git("switch", "-qc", "pipeline/login")
        self.write(".pipeline/changes.md", "Status: FERTIG\n")
        self.write(".pipeline/projektplan.md", "verfälscht\n")
        self.assertIn("projektplan.md", self.stop("coder")["reason"])

    def test_entwurf_gehoert_dem_planner(self):
        draft = ".pipeline/entwurf-a.html"
        for agent in ("planner", "coder", "tester", "reviewer"):
            out = self.tool(agent, "Write", file_path=draft)
            self.assertEqual(out.get("permissionDecision") != "deny", agent == "planner")
        self.assertDenied(self.tool("planner", "Write", file_path=".pipeline/../entwurf-a.html"))
        self.write(draft, "<p>gewählt</p>")
        self.spec()
        self.start("coder")
        self.git("switch", "-qc", "pipeline/login")
        self.write(".pipeline/changes.md", "Status: FERTIG\n")
        self.write(draft, "<p>verändert</p>")
        self.assertIn("entwurf-a.html", self.stop("coder")["reason"])

    def test_runde_steht_im_auftrag(self):
        self.spec()
        self.run_coder()
        self.assertIn("erster Durchlauf", self.start("tester")["updatedInput"]["prompt"])
        self.write(".pipeline/test-results.md", "Ergebnis: FEHLGESCHLAGEN\n")
        self.stop("tester")
        self.run_coder("x = 7\n")
        self.assertIn("Korrekturrunde 1", self.start("tester")["updatedInput"]["prompt"])

    # Daten für den Manager
    def test_archiv_und_protokolle(self):
        self.spec()
        self.run_coder()
        self.run_tester("FEHLGESCHLAGEN")
        self.run_coder("x = 4\n")
        self.run_tester()
        self.run_reviewer()
        self.assertDenied(self.tool("tester", "Write", file_path="src/app.py"))
        self.spec(branch="pipeline/export")
        archive = self.root / ".pipeline/archiv/login"
        self.assertIn("FEHLGESCHLAGEN", (archive / "runde-0-test-results.md").read_text())
        self.assertIn("BESTANDEN", (archive / "runde-1-test-results.md").read_text())
        self.assertTrue((archive / "runde-1-review.md").exists())
        self.assertTrue((archive / "runde-0-spec.md").exists())
        runs = (self.root / ".pipeline/laeufe.log").read_text().splitlines()
        self.assertEqual(len(runs), 5)
        self.assertIn("Runde 0 | tester | FEHLGESCHLAGEN", runs[1])
        self.assertIn("darf src/app.py nicht schreiben",
                      (self.root / ".pipeline/sperren.log").read_text())

    def test_manager_steht_ausserhalb(self):
        self.assertNotDenied(self.tool("manager", "Write", sub=False,
                                       file_path="manager-berichte/2026-12-25-1.md"))
        for path in ("src/app.py", ".pipeline/review.md", ".claude/agents/coder.md",
                     "manager-berichte/../src/app.md"):
            self.assertDenied(self.tool("manager", "Write", sub=False, file_path=path))
        self.assertNotDenied(self.tool(
            "manager", "Bash", sub=False,
            command="git ls-files -o .pipeline/archiv manager-berichte"))
        self.assertDenied(self.tool("manager", "Bash", sub=False, command="npm test"))
        self.assertDenied(self.tool("manager", "Agent", sub=False, subagent_type="coder"))
        self.assertDenied(self.tool("planner", "Agent", subagent_type="manager", prompt="x"))
        for agent in ("planner", "coder", "tester", "reviewer"):
            self.assertDenied(self.tool(agent, "Write", file_path="manager-berichte/x.md"))

    # Korrekturrunden
    def test_grenze_fuer_korrekturrunden(self):
        self.spec()
        self.run_coder()
        for i in range(2):
            self.run_tester("FEHLGESCHLAGEN")
            self.start("coder")
            self.assertTrue(self.exists("test-results.md"), "Coder braucht das Testergebnis")
            self.write("src/app.py", f"x = {i + 10}\n")
            self.commit()
            self.write(".pipeline/changes.md", "Status: FERTIG\n")
            self.assertEqual(self.stop("coder"), {})
            self.assertFalse(self.exists("test-results.md"))
        self.run_tester("FEHLGESCHLAGEN")
        self.assertDenied(self.start("coder"), "Korrekturrunden")
        self.assertDenied(self.start("coder"), "Korrekturrunden")
        self.assertEqual((self.root / ".pipeline/verlauf.log").read_text().count("Limit"), 1)
        self.spec(rounds=3)
        self.assertTrue(self.exists("test-results.md"))
        self.assertNotDenied(self.start("coder"))

    def test_needs_work_und_block(self):
        self.spec()
        self.run_coder()
        self.run_tester()
        self.run_reviewer("NEEDS WORK")
        self.run_coder("x = 5\n")
        self.run_tester()
        self.run_reviewer("BLOCK")
        self.assertDenied(self.start("coder"), "BLOCK")
        self.spec(extra="Neue Entscheidung\n")
        self.assertNotDenied(self.start("coder"))

    def test_geaenderte_spec_braucht_coder(self):
        self.spec()
        self.run_coder()
        self.spec(extra="mehr\n")
        self.assertDenied(self.start("tester"), "Coder starten")

    def test_code_nach_test_geaendert(self):
        self.spec()
        self.run_coder()
        self.run_tester()
        self.write("src/app.py", "x = 99\n")
        self.commit()
        self.assertDenied(self.start("reviewer"), "seit dem Test")

    # Abschluss eines Agenten
    def test_rueckgabe_nur_ein_wort(self):
        self.spec()
        self.start("coder")
        self.git("switch", "-qc", "pipeline/login")
        self.write(".pipeline/changes.md", "Status: FERTIG\n")
        self.assertIn("nur mit dem Wort", self.stop("coder", "Ich habe viel getan.")["reason"])
        self.assertEqual(self.stop("coder", "FERTIG."), {})

    def test_ohne_datei_kein_abschluss(self):
        self.spec()
        self.start("coder")
        self.assertIn("changes.md", self.stop("coder")["reason"])

    def test_nicht_committet(self):
        self.spec()
        self.start("coder")
        self.git("switch", "-qc", "pipeline/login")
        self.write("src/neu.py", "")
        self.write(".pipeline/changes.md", "Status: FERTIG\n")
        self.assertIn("Committe", self.stop("coder")["reason"])

    def test_tester_aendert_code_ueber_kommandozeile(self):
        self.spec()
        self.run_coder()
        self.start("tester")
        self.write("src/app.py", "x = 'geschummelt'\n")
        self.commit()
        self.write(".pipeline/test-results.md", "Ergebnis: BESTANDEN\n")
        for _ in range(2):
            self.assertIn("src/app.py", self.stop("tester")["reason"])
        self.assertEqual(self.stop("tester"), {})
        self.assertDenied(self.start("reviewer"), "Pipeline angehalten")
        self.assertDenied(self.start("coder"), "Pipeline angehalten")
        subprocess.run([sys.executable, str(GUARD), "freigeben"], check=True,
                       capture_output=True, env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.root)})
        self.assertNotDenied(self.start("reviewer"))

    def test_agent_aendert_datei_des_vorgaengers(self):
        self.spec()
        self.run_coder()
        self.start("tester")
        self.write(".pipeline/changes.md", "Status: FERTIG\nverfälscht\n")
        self.write(".pipeline/test-results.md", "Ergebnis: BESTANDEN\n")
        self.assertIn("changes.md", self.stop("tester")["reason"])

    # Schreibrechte
    def test_schreibrechte(self):
        paths = [".pipeline/spec.md", ".pipeline/changes.md", ".pipeline/test-results.md",
                 ".pipeline/review.md", "src/app.py", "tests/test_a.py", "src/a.test.ts",
                 ".claude/settings.json", ".pipeline/.state.json", ".pipeline/projektplan.md"]
        allowed = {
            "planner": {".pipeline/spec.md", ".pipeline/projektplan.md"},
            "coder": {".pipeline/changes.md", "src/app.py", "tests/test_a.py", "src/a.test.ts"},
            "tester": {".pipeline/test-results.md", "tests/test_a.py", "src/a.test.ts"},
            "reviewer": {".pipeline/review.md"},
        }
        for agent, ok in allowed.items():
            for path in paths:
                for tool in ("Write", "Edit"):
                    with self.subTest(agent=agent, path=path, tool=tool):
                        out = self.tool(agent, tool, file_path=str(self.root / path))
                        self.assertEqual(out.get("permissionDecision") != "deny", path in ok, out)

    def test_schreiben_ausserhalb(self):
        self.assertDenied(self.tool("coder", "Write", file_path="/etc/hosts"))
        self.assertDenied(self.tool("tester", "Write", file_path="tests/../src/app.py"))

    def test_direktes_gespraech_mit_reviewer(self):
        self.assertDenied(self.tool("reviewer", "Write", sub=False,
                                    file_path=".pipeline/review.md"), "direkten Gespräch")

    def test_reviewer_befehle(self):
        for ok in ("git diff main", "git log --oneline -5", "git show HEAD:src/app.py",
                   "git diff abc -- 'src/a b.py'",
                   r"git grep -E 'a|b\(\$x;'", 'git grep "a|b"'):
            self.assertEqual(self.tool("reviewer", "Bash", command=ok)["permissionDecision"],
                             "allow", ok)
        for bad in ("rm -rf src", "git commit -m x", "git diff > a", "git diff; rm a",
                    "git diff --output=a", "git diff --outp=a", "git diff `rm a`", "git -C / diff",
                    "git diff $(rm a)", "git diff\nrm a", "git grep -Oless x",
                    """git grep "a'" ; rm a "'" """, 'git grep "$(rm a)"', 'git grep "`rm a`"',
                    "git grep 'a' | sh", "git grep 'a", r"git grep \'a; rm b\'", "sed -i s/a/b/ f"):
            self.assertDenied(self.tool("reviewer", "Bash", command=bad))

    def test_push_und_merge(self):
        for agent in ("coder", "tester"):
            for bad in ("git push", "npm test && git push origin x", "git -C . merge main"):
                self.assertDenied(self.tool(agent, "Bash", command=bad), "Tarek")
            for ok in ("npm test", "git commit -m 'fix push'", "git merge-base HEAD main"):
                self.assertNotDenied(self.tool(agent, "Bash", command=ok))

    def test_pruefskript_ist_gesperrt(self):
        self.assertDenied(self.tool(
            "coder", "Bash", command="python3 .claude/hooks/pipeline_guard.py freigeben"))

    def test_keine_nachrichten_und_keine_weiteren_agenten(self):
        self.assertDenied(self.tool("tester", "SendMessage", to="coder", message="hi"))
        self.assertDenied(self.tool("coder", "Agent", subagent_type="tester", prompt="x"))
        self.assertDenied(self.tool("planner", "Agent", subagent_type="Explore", prompt="x"))
        self.assertDenied(self.tool("planner", "Bash", command="ls"))

    def test_andere_sitzungen_bleiben_unberuehrt(self):
        self.assertEqual(self.tool(None, "Bash", sub=False, command="git push"), {})
        self.assertEqual(self.tool(None, "Write", sub=False, file_path="src/app.py"), {})
        self.assertEqual(self.tool(None, "Agent", sub=False, subagent_type="Explore",
                                   prompt="x"), {})


if __name__ == "__main__":
    unittest.main()
