#!/usr/bin/env python3
"""
scripts/alerts_session_hook.py

SessionStart-Hook für das System-Postfach (00_MEMORY/alerts/).
Prüft beim Chat-Start rein deterministisch, ob offene System-Meldungen
vorliegen oder der Heartbeat (Totmann-Prüfung) ausgefallen ist.
Ist alles gesund und der Ordner leer, wird sofort `{}` ausgegeben (0 Tokens).
"""

import json
import os
import sys
from datetime import datetime
from typing import Optional

def find_workspace_root() -> str:
    cur = os.path.dirname(os.path.abspath(__file__))
    for _ in range(5):
        if os.path.isdir(os.path.join(cur, "00_MEMORY")):
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    if os.path.isdir(os.path.join(os.getcwd(), "00_MEMORY")):
        return os.getcwd()
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


REPO_ROOT = find_workspace_root()
ALERTS_DIR = os.path.join(REPO_ROOT, "00_MEMORY", "alerts")
STATE_FILE = os.path.join(REPO_ROOT, "00_MEMORY", "state", "heartbeat_state.json")
HEARTBEAT_MAX_AGE_HOURS = 4.0
MAX_CHARS_PER_ALERT = 1000
MAX_ALERTS = 10


def check_heartbeat_alive() -> Optional[str]:
    """Totmann-Prüfung: Meldet beim Chat-Start, falls der Hintergrund-Heartbeat steht."""
    if not os.path.exists(STATE_FILE):
        return (
            "### Heartbeat-Totmann-Warnung\n"
            "`00_MEMORY/state/heartbeat_state.json` fehlt – der Hintergrund-Heartbeat "
            "wurde auf diesem Gerät noch nicht ausgeführt oder nicht eingerichtet."
        )
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        last_iso = data.get("last_heartbeat")
        if not last_iso:
            return (
                "### Heartbeat-Totmann-Warnung\n"
                "In `heartbeat_state.json` ist noch kein `last_heartbeat`-Zeitstempel hinterlegt."
            )
        last_dt = datetime.fromisoformat(last_iso)
        age_h = (datetime.now() - last_dt).total_seconds() / 3600.0
        if age_h > HEARTBEAT_MAX_AGE_HOURS:
            return (
                f"### Heartbeat-Totmann-Warnung\n"
                f"Der Hintergrund-Heartbeat ist seit **{age_h:.1f} Stunden** nicht gelaufen "
                f"(letzter Takt: `{last_iso}`, Soll: <= {HEARTBEAT_MAX_AGE_HOURS:.0f} h). "
                "Auf diesem Gerät eventuell `launchd`/`systemd`/Task Scheduler prüfen."
            )
    except Exception as e:
        return f"### Heartbeat-Totmann-Warnung\n`heartbeat_state.json` nicht lesbar: {e}"
    return None


def main() -> None:
    try:
        _ = sys.stdin.read()

        blocks = []
        hb_warning = check_heartbeat_alive()
        if hb_warning:
            blocks.append(hb_warning)

        files = []
        if os.path.isdir(ALERTS_DIR):
            files = sorted(
                f
                for f in os.listdir(ALERTS_DIR)
                if f.endswith((".md", ".txt")) and not f.startswith(".")
            )

        if not files and not blocks:
            print("{}")
            return

        if files:
            blocks.insert(
                0,
                "[System-Alerts aus 00_MEMORY/alerts/ — bitte dem Nutzer direkt melden und nach Klärung die jeweilige Alert-Datei entfernen]",
            )
        elif blocks:
            blocks.insert(0, "[System-Status-Warnung beim Session-Start]")

        for fname in files[:MAX_ALERTS]:
            fpath = os.path.join(ALERTS_DIR, fname)
            try:
                with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                    content = f.read().strip()
                if len(content) > MAX_CHARS_PER_ALERT:
                    content = content[:MAX_CHARS_PER_ALERT] + "\n… [gekürzt]"
                blocks.append(f"### {fname}\n{content}")
            except Exception as e:
                blocks.append(f"### {fname}\n(Fehler beim Lesen: {e})")

        if len(files) > MAX_ALERTS:
            blocks.append(f"… und {len(files) - MAX_ALERTS} weitere Meldungen in 00_MEMORY/alerts/.")

        out = {
            "injectSteps": [
                {
                    "systemMessage": {
                        "systemMessage": "\n\n".join(blocks)
                    }
                }
            ]
        }
        print(json.dumps(out, ensure_ascii=False))
    except Exception:
        print("{}")


if __name__ == "__main__":
    main()
