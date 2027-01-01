#!/usr/bin/env python3
"""
tools/scripts/health_watchdog.py

Zentraler Gesundheits-Wächter für alle Groundsole-Hintergrunddienste (macOS LaunchAgents).
Erkennt automatisch alle LaunchAgents, deren WorkingDirectory oder ProgramArguments
auf dieses Repository verweisen (oder deren Label 'groundsole' enthält), und prüft:
1. Nicht-Null Exit-Codes in `launchctl list`
2. Neue Abstürze (`Traceback`) oder API-/Zahlungsfehler (`401`, `402`, `403`, `404`, `RESOURCE_EXHAUSTED`)
   sowie gehäufte Fehler (>= 5) in den jeweiligen `.err`-Logdateien.

Bei neuen Fehlern wird:
- Eine native macOS-Desktop-Benachrichtigung (Mitteilungszentrale) ausgelöst.
- Ein Eintrag in `~/Library/Logs/groundsole_alerts.log` geschrieben.
"""

import argparse
import json
import plistlib
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

REPO_ROOT = str(Path(__file__).resolve().parents[2])
LAUNCH_AGENTS_DIR = Path.home() / "Library" / "LaunchAgents"
STATE_PATH = Path.home() / ".cache" / "groundsole_health_watchdog.json"
ALERTS_LOG_PATH = (
    Path.home() / "Library" / "Logs" / "groundsole_alerts.log"
    if sys.platform == "darwin"
    else Path.home() / ".local" / "share" / "groundsole" / "logs" / "groundsole_alerts.log"
)

CRITICAL_PATTERNS = [
    (re.compile(r"Traceback \(most recent call last\):"), "Python-Absturz (Traceback)"),
    (re.compile(r"HTTP(?: Error)? 402|Payment Required|prepayment credits are depleted", re.I), "API-Zahlungsfehler (HTTP 402)"),
    (re.compile(r"HTTP(?: Error)? 401|HTTP(?: Error)? 403|Unauthorized|Forbidden", re.I), "API-Auth-Fehler (401/403)"),
    (re.compile(r"HTTP(?: Error)? 404|NOT_FOUND", re.I), "API-Modell/Endpunkt nicht gefunden (404)"),
    (re.compile(r"RESOURCE_EXHAUSTED", re.I), "API-Kontingent erschöpft (RESOURCE_EXHAUSTED)"),
]
SOFT_ERROR_RE = re.compile(r"fehlgeschlagen|Fehler|timed out|Errno", re.I)
SOFT_ERROR_THRESHOLD = 5


def send_macos_notification(title: str, subtitle: str, message: str) -> None:
    """Zeigt eine native macOS-Benachrichtigung in der Mitteilungszentrale an."""
    def _esc(text: str) -> str:
        return text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")[:220]

    script = (
        f'display notification "{_esc(message)}" '
        f'with title "{_esc(title)}" '
        f'subtitle "{_esc(subtitle)}" '
        f'sound name "Basso"'
    )
    try:
        subprocess.run(["osascript", "-e", script], check=False, capture_output=True, timeout=5)
    except Exception:
        pass


def append_alert_log(job_label: str, summary: str, detail: str) -> None:
    """Schreibt einen Zeitstempel-Eintrag ins zentrale Alert-Log."""
    ALERTS_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(ALERTS_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(f"[{ts}] {job_label} | {summary}\n")
        if detail:
            f.write(f"  -> {detail.strip()[:400]}\n")


def get_launchctl_statuses() -> Dict[str, int]:
    """Liest die aktuellen LastExitStatus-Werte aller geladenen LaunchAgents."""
    statuses: Dict[str, int] = {}
    try:
        res = subprocess.run(["launchctl", "list"], capture_output=True, text=True, check=False, timeout=5)
        for line in res.stdout.splitlines():
            parts = line.split("\t")
            if len(parts) == 3:
                _, exit_str, label = parts
                try:
                    statuses[label] = int(exit_str)
                except ValueError:
                    pass
    except Exception:
        pass
    return statuses


def discover_jobs() -> List[Dict[str, Optional[str]]]:
    """Findet alle Groundsole-/Workspace-LaunchAgents anhand WorkingDirectory, ProgramArguments oder Label."""
    jobs: List[Dict[str, Optional[str]]] = []
    if not LAUNCH_AGENTS_DIR.exists():
        return jobs
    for plist_file in sorted(LAUNCH_AGENTS_DIR.glob("*.plist")):
        try:
            with open(plist_file, "rb") as f:
                data = plistlib.load(f)
            label = data.get("Label") or plist_file.stem
            args_str = " ".join(data.get("ProgramArguments", []))
            work_dir = data.get("WorkingDirectory", "")
            if "health_watchdog.py" in args_str:
                continue
            if not ("groundsole" in label.lower() or REPO_ROOT in args_str or work_dir == REPO_ROOT):
                continue
            jobs.append({
                "label": label,
                "err_path": data.get("StandardErrorPath"),
                "out_path": data.get("StandardOutPath"),
            })
        except Exception:
            continue
    return jobs


def load_state() -> Dict:
    """Lädt den Watchdog-Zustand (Offsets & aktive Alerts) aus ~/.cache."""
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"offsets": {}, "active_alerts": {}}


def save_state(state: Dict) -> None:
    """Speichert den Watchdog-Zustand."""
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def analyze_new_err_bytes(err_path: Path, prev_offset: Optional[int]) -> Tuple[int, Optional[str], Optional[str]]:
    """Liest neue Bytes aus einer .err-Datei; initialisiert beim ersten Lauf am Dateiende."""
    if not err_path.exists():
        return 0, None, None
    size = err_path.stat().st_size
    if prev_offset is None:
        return size, None, None
    if size < prev_offset:
        prev_offset = 0
    if size == prev_offset:
        return size, None, None

    with open(err_path, "rb") as f:
        f.seek(prev_offset)
        chunk = f.read(size - prev_offset).decode("utf-8", errors="replace")

    for pattern, desc in CRITICAL_PATTERNS:
        m = pattern.search(chunk)
        if m:
            lines = [ln for ln in chunk.splitlines() if ln.strip()]
            excerpt = " | ".join(lines[-3:]) if lines else m.group(0)
            return size, desc, excerpt

    soft_hits = [ln for ln in chunk.splitlines() if SOFT_ERROR_RE.search(ln)]
    if len(soft_hits) >= SOFT_ERROR_THRESHOLD:
        return size, f"{len(soft_hits)} gehäufte Fehler im Log", soft_hits[-1]

    return size, None, None


def run_check(quiet: bool = False) -> int:
    """Führt den Watchdog-Check über alle erkannten Hintergrunddienste aus."""
    state = load_state()
    offsets: Dict[str, int] = state.setdefault("offsets", {})
    active_alerts: Dict[str, str] = state.setdefault("active_alerts", {})

    statuses = get_launchctl_statuses()
    jobs = discover_jobs()
    findings: List[Tuple[str, str, str]] = []

    for job in jobs:
        label = job["label"]
        err_path_str = job["err_path"]
        exit_code = statuses.get(label)

        job_issue: Optional[str] = None
        job_detail: str = ""

        if exit_code is not None and exit_code != 0:
            job_issue = f"Exit-Code {exit_code}"
            if err_path_str and Path(err_path_str).exists():
                tail = Path(err_path_str).read_text(encoding="utf-8", errors="replace").splitlines()[-3:]
                job_detail = " | ".join(tail)

        if err_path_str:
            err_path = Path(err_path_str)
            new_offset, log_issue, log_detail = analyze_new_err_bytes(err_path, offsets.get(err_path_str))
            offsets[err_path_str] = new_offset
            if log_issue and not job_issue:
                job_issue = log_issue
                job_detail = log_detail or ""

        if job_issue:
            sig = f"{label}:{job_issue}"
            if active_alerts.get(label) != sig:
                active_alerts[label] = sig
                findings.append((label, job_issue, job_detail))
        else:
            active_alerts.pop(label, None)

    save_state(state)

    for label, issue, detail in findings:
        short_name = label.split(".")[-1] if "." in label else label
        append_alert_log(label, issue, detail)
        send_macos_notification(
            title="Groundsole Hintergrund-Fehler",
            subtitle=short_name,
            message=f"{issue} – Details in groundsole_alerts.log",
        )
        if not quiet:
            print(f"🚨 ALERT: {label} -> {issue}")

    if not quiet and not findings:
        print(f"✅ Alle {len(jobs)} Hintergrunddienste ohne neue Fehler.")
    return 1 if findings else 0


def main() -> None:
    if sys.platform != "darwin":
        print("ℹ️ health_watchdog.py unterstützt aktuell nur macOS LaunchAgents.")
        return

    parser = argparse.ArgumentParser(description="Groundsole Background Health Watchdog")
    parser.add_argument("--quiet", action="store_true", help="Nur bei neuen Fehlern ausgeben")
    parser.add_argument("--status", action="store_true", help="Zeigt aktuellen Status aller Jobs")
    parser.add_argument("--test-notify", action="store_true", help="Sendet eine Test-Benachrichtigung an macOS")
    args = parser.parse_args()

    if args.test_notify:
        send_macos_notification(
            title="Groundsole Hintergrund-Wächter",
            subtitle="Test-Benachrichtigung",
            message="Fehlerbenachrichtigungen für Hintergrundjobs sind aktiv.",
        )
        print("✅ Test-Benachrichtigung gesendet.")
        return

    if args.status:
        statuses = get_launchctl_statuses()
        for job in discover_jobs():
            lbl = job["label"]
            code = statuses.get(lbl, "nicht geladen")
            print(f"- {lbl}: Exit-Code={code}")
        return

    run_check(quiet=args.quiet)


if __name__ == "__main__":
    main()
