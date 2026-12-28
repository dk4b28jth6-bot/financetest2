#!/usr/bin/env python3
"""Prüfskript des Security Auditors.

Eingebunden nur im Kopf von .claude/agents/security-auditor.md und unabhängig
von pipeline_guard.py. Es hält den Agenten vom Artefakt fern, lässt Tarek Ziele
außerhalb dieses Rechners bestätigen und kontrolliert den Aufbau des Berichts.
"""
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).resolve()
REPORTS = "security-berichte"
REPORT_NAME = re.compile(rf"{REPORTS}/\d{{4}}-\d{{2}}-\d{{2}}-\d+\.md")
WORKSPACE = "security-audit-"
TEMP_ROOTS = {Path(p).resolve() for p in (tempfile.gettempdir(), "/tmp")}

GIT_ALLOWED = {"diff", "log", "show", "status", "blame", "ls-files", "ls-tree", "rev-parse",
               "rev-list", "merge-base", "grep", "cat-file", "for-each-ref", "clone", "archive"}
WRAPPERS = {"sudo", "env", "time", "command", "exec", "nohup", "xargs"}
FILE_CHANGERS = {"rm", "mv", "cp", "touch", "mkdir", "ln", "chmod", "chown", "tee", "truncate",
                 "dd", "patch"}
INSTALLERS = {"npm", "pnpm", "yarn", "bun", "pip", "pip3", "poetry", "uv", "bundle", "composer",
              "brew", "apt", "apt-get"}
INSTALL_WORDS = {"install", "i", "ci", "add", "remove", "uninstall", "update", "upgrade",
                 "sync", "fix"}
NETWORK_TOOLS = {"curl", "wget", "http", "https", "nc", "ncat", "telnet", "ssh", "nmap", "nikto",
                 "sqlmap", "nuclei", "ffuf", "gobuster", "feroxbuster", "wfuzz", "dalfox",
                 "hydra", "sslyze", "testssl.sh", "zap-baseline.py", "zap-full-scan.py",
                 "zap-api-scan.py", "psql", "mysql", "mongosh", "redis-cli"}
LOCAL = r"(?:localhost|[\w-]+\.localhost|127(?:\.\d{1,3}){3}|0\.0\.0\.0|\[?::1\]?|host\.docker\.internal)"
LOCAL_HOST = re.compile(rf"{LOCAL}", re.I)
LOCAL_MENTION = re.compile(rf"(?<![\w.-]){LOCAL}(?![\w.-])", re.I)
URL_HOST = re.compile(r"[a-z][a-z0-9+]*://(?:[^\s/@'\"]*@)?(\[[^\]]*\]|[^\s/:'\"\\?#)]*)", re.I)
BARE_HOST = re.compile(r"(?:[\w-]+@)?((?:[a-z0-9-]+\.)+[a-z]{2,}|\d{1,3}(?:\.\d{1,3}){3})(?:[:/].*)?",
                       re.I)
FILE_ENDING = re.compile(r"\.(html?|json|txt|xml|ya?ml|log|csv|js|ts|py|sh|md|pem|crt|key|sql)$", re.I)

SECTIONS = ("1. Executive Summary", "2. Sicherheitsentscheidung",
            "3. Artefakt und Prüfungsumfang", "4. Durchgeführte Tests und Ergebnisse",
            "5. Security Findings", "6. Nicht durchführbare oder eingeschränkte Tests",
            "7. Verbesserungsvorschläge", "8. Handlungsempfehlung")
FIELDS = ("Status", "Schweregrad", "Priorität", "Komponente", "Beschreibung", "Belege",
          "Angriffsszenario", "Auswirkungen", "Empfehlung", "Prüfkriterium")
VALUES = {
    "Status": r"(neu|offen|wieder aufgetreten)\b.*",
    "Schweregrad": r"Critical|High|Medium|Low|Informational",
    "Priorität": r"P[1-4]\b.*",
}
YES, NO = "SECURE – JA", "NOT SECURE – NEIN"
COVERAGE = ("vollständig", "eingeschränkt", "unzureichend")


# --- Zustand des Artefakts ---------------------------------------------------

def git(*args):
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def digest(path):
    if path.is_symlink():
        return "link:" + os.readlink(path)
    if path.is_dir():
        return "ordner"
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def snapshot():
    """Prüfsummen des Projekts. Ignorierte Ordner zählen nur als vorhanden oder nicht."""
    names = git("ls-files", "-z", "-c", "-o", "--exclude-standard")
    names += git("ls-files", "-z", "-o", "-i", "--exclude-standard", "--directory")
    result = {n: digest(ROOT / n) for n in names.split("\0") if n and not n.startswith(f"{REPORTS}/")}
    result.update({f".pipeline/{p.name}": digest(p) for p in (ROOT / ".pipeline").glob("*")})
    result[".git (Branches und Commits)"] = git("rev-parse", "HEAD") + git("for-each-ref")
    return {n: h for n, h in result.items() if h}


def snapshot_file(data):
    key = hashlib.sha256(f"{ROOT}{data.get('session_id')}{data.get('agent_id')}".encode())
    return Path(tempfile.gettempdir()) / f"security-auditor-{key.hexdigest()[:16]}.json"


def check_unchanged(data):
    path = snapshot_file(data)
    if not path.exists():
        return None
    before, after = json.loads(path.read_text(encoding="utf-8")), snapshot()
    changed = sorted(n for n in before.keys() | after.keys() if before.get(n) != after.get(n))
    path.unlink()
    if not changed or data.get("stop_hook_active"):
        return None
    names = ", ".join(changed[:8]) + (" ..." if len(changed) > 8 else "")
    return {"decision": "block", "reason":
            f"Seit Beginn deiner Prüfung hat sich im Projekt etwas geändert: {names}. Nenne das "
            "Tarek und vermerke es in deinem Bericht. Sag dazu, ob es von dir stammt. Setze "
            "nichts selbst zurück, es kann auch die Arbeit von jemand anderem sein."}


# --- Werkzeugaufrufe ---------------------------------------------------------

def deny(reason):
    return {"permissionDecision": "deny", "permissionDecisionReason": reason}


def in_workspace(path):
    return any(path.is_relative_to(root)
               and path.relative_to(root).parts[:1]
               and path.relative_to(root).parts[0].startswith(WORKSPACE)
               for root in TEMP_ROOTS)


def target(data):
    raw = data["tool_input"].get("file_path") or data["tool_input"].get("notebook_path") or ""
    return (Path(data.get("cwd") or ROOT) / raw).resolve()


def report_path(path):
    """Pfad relativ zum Projekt, wenn es ein Bericht ist."""
    if path.is_relative_to(ROOT):
        rel = path.relative_to(ROOT).as_posix()
        return rel if REPORT_NAME.fullmatch(rel) else None
    return None


def check_write(data):
    path = target(data)
    if report_path(path):
        return {"permissionDecision": "allow"}
    if in_workspace(path) and not path.is_relative_to(ROOT):
        return None
    return deny(f"Der Security Auditor schreibt nur {REPORTS}/JJJJ-MM-TT-<nr>.md und Testdateien "
                f"in seinem Arbeitsordner {WORKSPACE}... im temporären Verzeichnis.")


def commands(command):
    """Die einzelnen Befehle einer Zeile, ohne Zuweisungen und Vorsätze wie sudo."""
    for part in re.split(r"[;&|\n()`]+", command):
        try:
            words = shlex.split(part)
        except ValueError:
            words = part.split()
        while words and (words[0] in WRAPPERS or re.match(r"\w+=", words[0])):
            words = words[1:]
        if words:
            yield os.path.basename(words[0]), words[1:]


def foreign_hosts(command, calls):
    """Ziele außerhalb dieses Rechners. `.example` und `.invalid` gibt es im Netz nicht."""
    hosts = set(URL_HOST.findall(command))
    uses_network = False
    for name, args in calls:
        scanner = [a for a in args if os.path.basename(a) in NETWORK_TOOLS]
        if name in NETWORK_TOOLS or (name in ("docker", "npx", "uvx", "python", "python3")
                                     and scanner):
            uses_network = True
            if name in NETWORK_TOOLS:
                hosts |= {m.group(1) for a in args if not FILE_ENDING.search(a)
                          and (m := BARE_HOST.fullmatch(a))}
    found = {h for h in hosts if not LOCAL_HOST.fullmatch(h)
             and not h.lower().endswith((".example", ".invalid"))}
    if uses_network and not found and not LOCAL_MENTION.search(command):
        found = {"nicht erkennbar"}
    return found


def check_bash(data):
    command = data["tool_input"].get("command", "")
    calls = list(commands(command))
    inside = WORKSPACE in command or in_workspace(Path(data.get("cwd") or ROOT).resolve())
    if re.search(r"_guard\b|security-auditor-[0-9a-f]", command):
        return deny("Die Prüfskripte und ihr Zustand sind für den Agenten gesperrt.")
    for name, args in calls:
        if name == "git":
            while args and args[0].startswith("-") and args[0] != "--version":
                args = args[2:] if args[0] in ("-C", "-c") else args[1:]
            if args and args[0] != "--version" and args[0] not in GIT_ALLOWED:
                return deny("Erlaubt sind nur lesende Git-Befehle und git clone in den "
                            "Arbeitsordner.")
        changes = (name in FILE_CHANGERS
                   or name in INSTALLERS and INSTALL_WORDS & set(args)
                   or name in ("sed", "perl") and any(re.match(r"-\w*i|--in-place", a) for a in args))
        if changes and not inside:
            return deny("Am Projekt und am Rechner wird nichts geändert oder installiert. Arbeite "
                        "im Klon und nenne seinen Pfad im Befehl.")
    hosts = foreign_hosts(command, calls)
    if hosts:
        return {"permissionDecision": "ask", "permissionDecisionReason":
                f"Ziel außerhalb dieses Rechners: {', '.join(sorted(hosts))}. Nur zustimmen, wenn "
                "es keine Produktion ist und du es testen darfst."}
    return None


# --- Bericht -----------------------------------------------------------------

def field(text, name):
    m = re.search(rf"^[ \t]*(?:[-*][ \t]+)?\**{name}(?:\**:|:\**)[ \t]*(.*)$", text, re.M)
    if not m:
        return None
    # Der Inhalt darf auf der nächsten Zeile stehen, etwa als Codeblock.
    rest = text[m.end():].lstrip("\n").split("\n", 1)[0]
    follows = bool(rest) and not rest.startswith(("#", "- "))
    return m.group(1).strip(" \t*`") or ("..." if follows else "")


def finding_ids(text):
    return set(re.findall(r"\bSEC-\d{3,}\b", text))


def check_report(text, earlier):
    """Mängel im Aufbau. `earlier` sind die Texte der früheren Berichte."""
    plain = re.sub(r"^```.*?^```[^\n]*$", "CODE", text, flags=re.M | re.S)
    problems = []
    headings = re.findall(r"^## (.+?)\s*$", plain, re.M)
    if tuple(headings) != SECTIONS:
        problems.append("Die Abschnitte müssen genau so heißen und in dieser Reihenfolge "
                        "stehen: " + "; ".join(SECTIONS) + ".")
        return problems
    parts = re.split(r"^## .+$", plain, flags=re.M)[1:]
    for title, part in zip(SECTIONS, parts):
        if not part.strip():
            problems.append(f"Der Abschnitt „{title}“ ist leer.")

    found = re.split(r"^### (SEC-\d{3,}): .+$", parts[4], flags=re.M)[1:]
    open_ids, severe = [], []
    for number, body in zip(found[::2], found[1::2]):
        body = re.split(r"^### ", body, flags=re.M)[0]
        open_ids.append(number)
        for name in FIELDS:
            value = field(body, name)
            if not value:
                problems.append(f"{number}: Das Feld „{name}“ fehlt oder ist leer.")
            elif name in VALUES and not re.fullmatch(VALUES[name], value):
                problems.append(f"{number}: Ungültiger Wert für „{name}“: {value}.")
        severity, priority = field(body, "Schweregrad"), field(body, "Priorität") or ""
        if severity in ("Critical", "High"):
            severe.append(number)
        if severity == "Critical" and priority[:2] != "P1" \
                or severity == "High" and priority[:2] not in ("P1", "P2"):
            problems.append(f"{number}: Critical braucht P1, High mindestens P2.")
        if number not in finding_ids(parts[6]):
            problems.append(f"{number} fehlt in der Tabelle in Abschnitt 7.")
    for number in sorted({n for n in open_ids if open_ids.count(n) > 1}):
        problems.append(f"Die ID {number} ist doppelt vergeben.")

    missing = set().union(*map(finding_ids, earlier)) - finding_ids(parts[4])
    if missing:
        problems.append("Findings aus früheren Berichten fehlen in Abschnitt 5: "
                        f"{', '.join(sorted(missing))}. Führe sie als offen oder in der Tabelle "
                        "„Frühere Findings“ auf.")

    decision, coverage = field(parts[1], "Entscheidung"), field(parts[1], "Aussagekraft")
    if decision not in (YES, NO):
        problems.append(f"Abschnitt 2 braucht die Zeile `Entscheidung: {YES}` oder "
                        f"`Entscheidung: {NO}`.")
    if coverage not in COVERAGE:
        problems.append("Abschnitt 2 braucht die Zeile `Aussagekraft:` mit "
                        f"{', '.join(COVERAGE)}.")
    elif decision == YES and (severe or coverage == "unzureichend"):
        problems.append(f"{YES} ist nicht möglich: "
                        + (f"offen mit Critical oder High: {', '.join(severe)}." if severe
                           else "Die Aussagekraft ist unzureichend."))
    elif decision == NO and not severe and coverage != "unzureichend":
        problems.append(f"{NO} braucht ein offenes Finding mit Critical oder High oder die "
                        "Aussagekraft unzureichend.")
    return problems


def post_write(data):
    path = target(data)
    if not report_path(path):
        return None
    earlier = [p.read_text(encoding="utf-8") for p in path.parent.glob("*.md") if p != path]
    problems = check_report(path.read_text(encoding="utf-8"), earlier)
    if problems:
        return {"decision": "block", "reason":
                "Der Bericht ist noch nicht vollständig. Korrigiere ihn wahrheitsgemäß:\n- "
                + "\n- ".join(problems)}
    return None


def main():
    data = json.load(sys.stdin)
    event = data["hook_event_name"]
    result = None
    if event == "PreToolUse":
        state = snapshot_file(data)
        if not state.exists():
            state.write_text(json.dumps(snapshot()), encoding="utf-8")
        result = check_bash(data) if data["tool_name"] == "Bash" else check_write(data)
        if result:
            result = {"hookSpecificOutput": {"hookEventName": event, **result}}
    elif event == "PostToolUse":
        result = post_write(data)
    elif event in ("Stop", "SubagentStop"):
        result = check_unchanged(data)
    if result:
        print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
