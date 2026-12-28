#!/usr/bin/env python3
"""Prüfskript der Vier-Agenten-Pipeline.

Claude Code ruft es vor Werkzeugaufrufen, nach dem Schreiben der Spezifikation
und am Ende jedes Agenten auf. Es entscheidet nichts inhaltlich, sondern sichert
nur Reihenfolge, Schreibrechte und Startaufträge ab.
"""
import datetime
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).resolve()
PIPE = ROOT / ".pipeline"
STATE = PIPE / ".state.json"
LOG = PIPE / "verlauf.log"
RUNS = PIPE / "laeufe.log"
DENIALS = PIPE / "sperren.log"
ARCHIVE = PIPE / "archiv"
SHOTS = PIPE / "screenshots"
PLAN = "projektplan.md"
DRAFT = re.compile(r"\.pipeline/entwurf-[a-z0-9]+\.html")
REPORTS = "manager-berichte"

OUTPUT = {
    "planner": "spec.md",
    "coder": "changes.md",
    "tester": "test-results.md",
    "reviewer": "review.md",
}
WORKERS = ("coder", "tester", "reviewer")
AGENTS = (*OUTPUT, "manager")
LOCKED = (".pipeline/", ".claude/", ".git/", f"{REPORTS}/")
STATUS = {
    "coder": ("Status", ("FERTIG", "ANGEHALTEN")),
    "tester": ("Ergebnis", ("BESTANDEN", "FEHLGESCHLAGEN", "ANGEHALTEN")),
    "reviewer": ("Urteil", ("SHIP", "NEEDS WORK", "BLOCK")),
}
PROMPTS = {
    "coder": "Neuer Auftrag. Lies .pipeline/spec.md und, falls vorhanden, "
             ".pipeline/test-results.md und .pipeline/review.md. "
             "Schreibe .pipeline/changes.md.",
    "tester": "Neuer Auftrag, {round}. Lies .pipeline/spec.md und .pipeline/changes.md. "
              "Schreibe .pipeline/test-results.md.",
    "reviewer": "Neuer Auftrag, {round}. Lies .pipeline/spec.md, .pipeline/changes.md und "
                ".pipeline/test-results.md und prüfe `git diff {base}`. "
                "Schreibe .pipeline/review.md.",
}
FINAL_WORDS = ("FERTIG", "ANGEHALTEN")
MAX_STOP_ATTEMPTS = 3
DEFAULT_ROUNDS = 2

TEST_PATH = re.compile(
    r"(^|/)(tests?|__tests__|e2e|__snapshots__)/"
    r"|\.(test|spec)\.[A-Za-z]+$"
    r"|(^|/)(test_[^/]*|[^/]*_test|conftest)\.[A-Za-z]+$"
)
GIT_READ = {"diff", "log", "show", "status", "blame", "ls-files", "rev-parse",
            "merge-base", "grep"}
# --output schreibt Dateien, die übrigen starten fremde Programme. Git nimmt auch
# abgekürzte Optionen an, daher nur die Anfänge.
GIT_UNSAFE = re.compile(r"^(--out|--op|--ext|--te|-O)")


class Deny(Exception):
    pass


# --- Hilfsfunktionen -------------------------------------------------------

def git(*args):
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def load_state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(state):
    PIPE.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(state, indent=1, ensure_ascii=False), encoding="utf-8")


def read(name):
    try:
        return (PIPE / name).read_text(encoding="utf-8")
    except OSError:
        return ""


def remove(*names):
    for name in names:
        (PIPE / name).unlink(missing_ok=True)


def digest(path):
    if path.is_symlink():
        return "link:" + os.readlink(path)
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def field(text, name):
    m = re.search(rf"^[^\w\n]*{name}[^\w\n]*:[^\w\n]*(.+?)[\s*`]*$", text, re.M)
    return m.group(1) if m else None


def status_of(agent):
    name, allowed = STATUS[agent]
    value = field(read(OUTPUT[agent]), name)
    return value if value in allowed else None


def spec():
    text = read("spec.md")
    if not text:
        raise Deny(".pipeline/spec.md fehlt. Der Planner muss sie zuerst schreiben.")
    branch = field(text, "Branch")
    if not branch or not re.fullmatch(r"pipeline/[A-Za-z0-9._-]+", branch):
        raise Deny("spec.md braucht eine Zeile `Branch: pipeline/<kurzname>`.")
    level = field(text, "Schwierigkeit")
    if level not in ("normal", "schwierig"):
        raise Deny("spec.md braucht eine Zeile `Schwierigkeit: normal` oder `schwierig`.")
    rounds = field(text, "Korrekturrunden") or str(DEFAULT_ROUNDS)
    if not rounds.isdigit():
        raise Deny("`Korrekturrunden:` in spec.md muss eine Zahl sein.")
    basis = field(text, "Basis")
    if basis and (basis == branch
                  or not re.fullmatch(r"main|master|pipeline/[A-Za-z0-9._-]+", basis)):
        raise Deny("`Basis:` in spec.md muss der Hauptbranch oder ein früherer "
                   "`pipeline/<kurzname>` sein.")
    return {"branch": branch, "basis": basis, "hard": level == "schwierig", "rounds": int(rounds),
            "hash": hashlib.sha256(text.encode()).hexdigest()}


def files():
    out = git("ls-files", "-z", "-c", "-o", "--exclude-standard")
    return sorted({p for p in (out or "").split("\0") if p})


def may_write(agent, rel):
    """Darf dieser Agent diese Datei (relativ zum Projekt) schreiben?"""
    if agent == "manager":
        return bool(re.fullmatch(rf"{REPORTS}/[^/]+\.md", rel))
    if rel == f".pipeline/{OUTPUT[agent]}":
        return True
    if agent == "planner":
        return rel == f".pipeline/{PLAN}" or bool(DRAFT.fullmatch(rel))
    if agent == "tester":
        if rel.startswith(".pipeline/screenshots/"):
            return True
        return not rel.startswith(LOCKED) and bool(TEST_PATH.search(rel))
    if agent == "coder":
        return not rel.startswith(LOCKED)
    return False


def protected(agent):
    """Prüfsummen aller Dateien, die dieser Agent nicht ändern darf."""
    result = {p: digest(ROOT / p) for p in files() if not may_write(agent, p)}
    drafts = [p.name for p in PIPE.glob("entwurf-*.html")]
    for name in (*OUTPUT.values(), PLAN, *drafts):
        rel = f".pipeline/{name}"
        if not may_write(agent, rel):
            result[rel] = digest(ROOT / rel)
    return {p: h for p, h in result.items() if h}


def changed(before, after):
    return sorted(p for p in before.keys() | after.keys() if before.get(p) != after.get(p))


def shorten(paths):
    return ", ".join(paths[:8]) + (" ..." if len(paths) > 8 else "")


def dirty():
    out = git("status", "--porcelain")
    if out is None:
        raise Deny("Der Projektordner ist kein Git-Repository.")
    return out


def previous_sprint(basis):
    """Commit des früheren Branches, auf dem dieser Durchlauf aufbaut."""
    if basis and basis.startswith("pipeline/"):
        return git("rev-parse", "--verify", "--quiet", f"refs/heads/{basis}")
    return None


def base_commit(basis):
    """Abzweigpunkt vom früheren Sprint oder vom Hauptbranch, der jüngste gemeinsame Stand."""
    if previous_sprint(basis):
        return git("merge-base", "HEAD", f"refs/heads/{basis}")
    head = git("symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    best = None
    for ref in filter(None, (head, "origin/main", "origin/master", "main", "master")):
        base = git("merge-base", "HEAD", ref)
        if base:
            distance = int(git("rev-list", "--count", f"{base}..HEAD") or 0)
            if best is None or distance < best[0]:
                best = (distance, base)
    if not best:
        raise Deny("Es gibt keinen Hauptbranch (main oder master) zum Vergleichen.")
    return best[1]


def log(branch, event, rounds):
    PIPE.mkdir(exist_ok=True)
    entry = f"{branch} | {event} | Korrekturrunden: {rounds}"
    lines = LOG.read_text(encoding="utf-8").splitlines() if LOG.exists() else []
    if lines and lines[-1].split(" | ", 1)[1] == entry:
        return
    lines.append(f"{datetime.date.today()} | {entry}")
    LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")


def append(path, *parts):
    PIPE.mkdir(exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    with path.open("a", encoding="utf-8") as f:
        f.write(" | ".join([stamp, *(" ".join(str(p).split()) for p in parts)]) + "\n")


def archive(state, name):
    """Kopie für den Manager. Die Pipeline selbst liest nie aus dem Archiv."""
    source = PIPE / name
    if not source.is_file():
        return "-"
    folder = ARCHIVE / state["branch"].removeprefix("pipeline/")
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"runde-{state.get('round', 0)}-{name}"
    shutil.copyfile(source, target)
    return target.relative_to(ROOT).as_posix()


# --- Start eines Agenten ---------------------------------------------------

def check_violation(state):
    v = state.get("violation")
    if not v:
        return
    still = changed(v["expected"], protected(v["agent"]))
    if still:
        raise Deny(f"Pipeline angehalten: Der Agent {v['agent']} hat Dateien geändert, die er "
                   f"nicht ändern darf: {shorten(still)}. Tarek muss entscheiden (siehe README, "
                   "Abschnitt Sperren).")
    del state["violation"]


def start_coder(state, sp):
    new_run = state.get("branch") != sp["branch"] or "round" not in state
    if new_run:
        if git("rev-parse", "--verify", "--quiet", f"refs/heads/{sp['branch']}"):
            raise Deny(f"Den Branch {sp['branch']} gibt es schon. Ein neuer Auftrag braucht "
                       "einen neuen Branchnamen in spec.md.")
        if (sp["basis"] or "").startswith("pipeline/") and not previous_sprint(sp["basis"]):
            raise Deny(f"Den Branch {sp['basis']} aus der Zeile `Basis:` gibt es nicht.")
        if dirty():
            raise Deny("Es gibt nicht committete Änderungen. Tarek muss entscheiden, was "
                       "damit passiert, bevor ein neuer Durchlauf beginnt.")
        remove("changes.md", "test-results.md", "review.md")
        state.clear()
        state.update(branch=sp["branch"], round=0)
    else:
        verdict = status_of("reviewer")
        if verdict in ("SHIP", "BLOCK") and state.get("spec_hash") == sp["hash"]:
            raise Deny(f"Das Urteil lautet {verdict}. Der Planner muss erst mit Tarek sprechen "
                       "und danach die Spezifikation anpassen.")
        if state["round"] >= sp["rounds"]:
            log(sp["branch"], "Limit erreicht", state["round"])
            raise Deny(f"Alle {sp['rounds']} Korrekturrunden sind verbraucht. Der Planner muss "
                       "Tarek fragen. Nur mit Tareks Zustimmung darf `Korrekturrunden:` in "
                       "spec.md erhöht werden.")
        state["round"] += 1
        remove("changes.md")
    state["spec_hash"] = sp["hash"]


def require_coder_done(state, sp):
    if state.get("spec_hash") != sp["hash"]:
        raise Deny("spec.md ist neu oder geändert. Zuerst muss der Coder starten.")
    if status_of("coder") != "FERTIG":
        raise Deny("changes.md fehlt oder meldet nicht `Status: FERTIG`.")
    if git("branch", "--show-current") != sp["branch"]:
        raise Deny(f"Der aktive Branch ist nicht {sp['branch']}.")
    if dirty():
        raise Deny("Es gibt nicht committete Änderungen, der Diff wäre unvollständig.")


def start_agent(tool_input):
    agent = tool_input["subagent_type"]
    state, sp = load_state(), spec()
    check_violation(state)
    base = ""
    if agent == "coder":
        start_coder(state, sp)
    else:
        require_coder_done(state, sp)
    if agent == "tester":
        remove("test-results.md", "review.md")
        if SHOTS.is_dir():
            for shot in SHOTS.iterdir():
                if shot.is_file():
                    shot.unlink()
    if agent == "reviewer":
        if status_of("tester") != "BESTANDEN":
            raise Deny("test-results.md fehlt oder meldet nicht `Ergebnis: BESTANDEN`.")
        if state.get("tested") != git("rev-parse", "HEAD"):
            raise Deny("Der Code hat sich seit dem Test geändert. Zuerst muss der Tester starten.")
        remove("review.md")
        base = base_commit(sp["basis"])
    state["before"] = protected(agent)
    state["attempts"] = 0
    state["started"] = time.time()
    state["basis"] = sp["basis"]
    if agent == "coder":
        archive(state, "spec.md")
        archive(state, PLAN)
    save_state(state)

    new_input = dict(tool_input, prompt=PROMPTS[agent].format(base=base, round=(
        f"Korrekturrunde {state['round']}" if state["round"] else "erster Durchlauf")))
    for key in ("model", "isolation"):
        new_input.pop(key, None)
    if agent == "coder" and sp["hard"]:
        new_input["model"] = "opus"
    return {"permissionDecision": "allow", "updatedInput": new_input}


# --- Ende eines Agenten ----------------------------------------------------

def stop_agent(data):
    agent = data.get("agent_type")
    if agent not in WORKERS:
        return None
    state = load_state()
    if "before" not in state:
        return None
    problems = []
    status = status_of(agent)
    if not status:
        name, allowed = STATUS[agent]
        problems.append(f".pipeline/{OUTPUT[agent]} braucht eine Zeile `{name}: "
                        f"{' | '.join(allowed)}` mit genau einem dieser Werte.")
    illegal = changed(state["before"], protected(agent))
    if illegal:
        problems.append("Du hast Dateien geändert, die du nicht ändern darfst. Stelle ihren "
                        f"vorherigen Inhalt wieder her: {shorten(illegal)}.")
    if status and status != "ANGEHALTEN" and agent != "reviewer":
        branch = state.get("branch")
        if git("branch", "--show-current") != branch:
            problems.append(f"Der aktive Branch muss {branch} sein.")
        previous = previous_sprint(state.get("basis"))
        if previous and git("merge-base", "--is-ancestor", previous, "HEAD") is None:
            problems.append(f"Der Branch muss auf {state['basis']} aufbauen.")
        if dirty():
            problems.append("Committe deine Änderungen. `git status` muss leer sein.")
    final = re.sub(r"\W+", "", data.get("last_assistant_message") or "")
    if final not in FINAL_WORDS:
        problems.append("Antworte zum Schluss nur mit dem Wort FERTIG oder ANGEHALTEN. "
                        "Alle Inhalte gehören in deine Übergabedatei.")

    state["attempts"] = state.get("attempts", 0) + 1
    if problems and state["attempts"] < MAX_STOP_ATTEMPTS:
        save_state(state)
        return {"decision": "block", "reason": "\n".join(problems)}

    if illegal:
        state["violation"] = {"agent": agent, "expected": state["before"]}
    if agent == "coder" and status == "FERTIG":
        remove("test-results.md", "review.md")
    if agent == "tester":
        state["tested"] = git("rev-parse", "HEAD")
    if agent == "reviewer" and status:
        log(state.get("branch"), status, state.get("round", 0))
    minutes = round((time.time() - state.get("started", time.time())) / 60)
    append(RUNS, state.get("branch"), f"Runde {state.get('round', 0)}", agent,
           status or "ohne Ergebnis", f"{minutes} Min.",
           f"Rückgaben durch Prüfskript: {state['attempts'] - 1}",
           "Regelverstoß" if illegal else "kein Regelverstoß",
           archive(state, OUTPUT[agent]))
    state.pop("before", None)
    save_state(state)
    return None


# --- Werkzeugaufrufe -------------------------------------------------------

def check_write(agent, data):
    raw = data["tool_input"].get("file_path") or data["tool_input"].get("notebook_path") or ""
    path = Path(raw)
    if not path.is_absolute():
        path = Path(data.get("cwd") or ROOT) / path
    try:
        rel = path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        raise Deny("Agenten dürfen nur innerhalb des Projekts schreiben.")
    if agent in WORKERS and not data.get("agent_id") and rel.startswith(".pipeline/"):
        raise Deny("Im direkten Gespräch werden keine Übergabedateien geändert.")
    if not may_write(agent, rel):
        raise Deny(f"Der Agent {agent} darf {rel} nicht schreiben.")
    if rel.startswith((".pipeline/", f"{REPORTS}/")):
        return {"permissionDecision": "allow"}
    return None


def has_shell_syntax(command):
    """Findet Sonderzeichen, die die Shell auswertet. In Anführungszeichen sind sie Text."""
    quote = None
    for c in command:
        if c == "\n" or (quote != "'" and c in "`$\\"):
            return True
        if quote:
            quote = None if c == quote else quote
        elif c in "'\"":
            quote = c
        elif c in ";&|<>(){}":
            return True
    return quote is not None


def check_read_only_bash(command):
    if has_shell_syntax(command):
        raise Deny("Erlaubt sind nur einzelne lesende Git-Befehle.")
    try:
        words = shlex.split(command)
    except ValueError:
        raise Deny("Der Befehl ist nicht lesbar.")
    if len(words) < 2 or words[0] != "git" or words[1] not in GIT_READ \
            or any(GIT_UNSAFE.match(w) for w in words[2:]):
        raise Deny("Erlaubt ist nur lesen: git " + ", ".join(sorted(GIT_READ)) + ".")
    return {"permissionDecision": "allow"}


def check_worker_bash(command):
    if "pipeline_guard" in command or ".state.json" in command:
        raise Deny("Das Prüfskript und sein Zustand sind für Agenten gesperrt.")
    for part in re.split(r"[;&|\n()]+", command):
        try:
            words = shlex.split(part)
        except ValueError:
            words = part.split()
        if "git" not in words:
            continue
        rest = words[words.index("git") + 1:]
        while rest and rest[0].startswith("-"):
            rest = rest[2:] if rest[0] in ("-C", "-c") else rest[1:]
        if rest and rest[0] in ("push", "merge"):
            raise Deny("Hochladen und Mergen entscheidet Tarek.")
    return None


def pre_tool(data):
    tool, agent = data["tool_name"], data.get("agent_type")
    target = data["tool_input"].get("subagent_type")
    if tool == "Agent":
        if agent in (*WORKERS, "manager"):
            raise Deny("Nur der Planner startet Agenten.")
        if target in WORKERS:
            return start_agent(data["tool_input"])
        if agent == "planner":
            raise Deny("Der Planner startet nur coder, tester und reviewer.")
        return None
    if agent not in AGENTS:
        return None
    if tool == "SendMessage":
        raise Deny("Agenten schicken einander keine Nachrichten. Übergaben laufen über .pipeline/.")
    if tool in ("Write", "Edit", "NotebookEdit"):
        return check_write(agent, data)
    if tool == "Bash":
        command = data["tool_input"].get("command", "")
        if agent == "planner":
            raise Deny("Der Planner führt keine Befehle aus.")
        if agent in ("reviewer", "manager"):
            return check_read_only_bash(command)
        return check_worker_bash(command)
    return None


def post_write(data):
    """Neuer Auftrag: alte Übergabedateien sofort entfernen."""
    path = Path(data["tool_input"].get("file_path", ""))
    if data.get("agent_type") == "planner" and path.name != "spec.md":
        # Der Planner darf Plan und Entwürfe auch pflegen, während ein Agent arbeitet.
        state = load_state()
        if "before" in state:
            state["before"][f".pipeline/{path.name}"] = digest(PIPE / path.name)
            save_state(state)
        return None
    if data.get("agent_type") != "planner" or path.name != "spec.md":
        return None
    try:
        sp = spec()
    except Deny as e:
        return {"decision": "block", "reason": str(e)}
    if load_state().get("branch") != sp["branch"]:
        remove("changes.md", "test-results.md", "review.md", ".state.json")
    return None


def release():
    """Von Tarek im Terminal aufgerufen: unerlaubte Änderung bewusst übernehmen."""
    state = load_state()
    if state.pop("violation", None):
        save_state(state)
        print("Sperre aufgehoben. Die Änderungen bleiben bestehen.")
    else:
        print("Es liegt keine Sperre vor.")


def main():
    if sys.argv[1:] == ["freigeben"]:
        release()
        return
    data = json.load(sys.stdin)
    event = data["hook_event_name"]
    if event == "PreToolUse":
        try:
            result = pre_tool(data)
        except Deny as e:
            append(DENIALS, load_state().get("branch", "-"), data.get("agent_type") or "-",
                   data["tool_name"], e)
            result = {"permissionDecision": "deny", "permissionDecisionReason": str(e)}
        if result:
            result = {"hookSpecificOutput": {"hookEventName": event, **result}}
    elif event == "PostToolUse":
        result = post_write(data)
    elif event == "SubagentStop":
        try:
            result = stop_agent(data)
        except Deny as e:
            result = {"systemMessage": str(e)}
    else:
        result = None
    if result:
        print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
