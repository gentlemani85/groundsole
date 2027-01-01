#!/usr/bin/env python3
"""
scripts/verify_upgrade.py

Deterministisches Post-Upgrade-Gate für Groundsole (UPGRADE.md).
Verhindert, dass eine KI ein Update als abgeschlossen markiert, solange
interaktive Konfigurationsentscheidungen (z. B. Multi-Peer Relay) oder
plattformabhängige Hook-Pfade noch offen sind.

Exit-Codes:
  0 = Alle Pflichtprüfungen und Nutzer-Entscheidungen vollständig.
  1 = Offene Konfiguration oder Plattform-Fehler (Upgrade darf noch nicht abgeschlossen werden).
"""

import json
import os
import platform
import sys
from typing import List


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
CONFIG_FILE = os.path.join(REPO_ROOT, "00_MEMORY", "instance_config.json")
HOOKS_FILE = os.path.join(REPO_ROOT, ".agents", "hooks.json")


def main() -> int:
    errors: List[str] = []

    if not os.path.exists(CONFIG_FILE):
        errors.append(
            "[ACTION REQUIRED] 00_MEMORY/instance_config.json fehlt. "
            "Bitte anlegen und Relay-Entscheidung (setup_completed: true) mit dem Nutzer klären."
        )
    else:
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            relay = cfg.get("relay")
            if not isinstance(relay, dict) or not relay.get("setup_completed"):
                errors.append(
                    "[ACTION REQUIRED] Multi-Peer Relay noch nicht mit dem Nutzer geklärt "
                    "(relay.setup_completed fehlt oder ist false in 00_MEMORY/instance_config.json). "
                    "Bitte den Nutzer fragen, mit welchen Kontakten über welchen geteilten Ordner "
                    "(iCloud, Google Drive, OneDrive) kommuniziert werden soll — oder bei Ablehnung "
                    "relay.enabled=false und relay.setup_completed=true setzen."
                )
            elif relay.get("enabled") and not (relay.get("peers") or {}):
                errors.append(
                    "[ACTION REQUIRED] relay.enabled ist true, aber relay.peers ist leer."
                )
        except Exception as e:
            errors.append(f"00_MEMORY/instance_config.json nicht lesbar: {e}")

    if platform.system() == "Windows":
        hook_candidates = [
            (".agents/hooks.json", HOOKS_FILE),
            (".claude/settings.json", os.path.join(REPO_ROOT, ".claude", "settings.json")),
        ]
        for label, hpath in hook_candidates:
            if not os.path.exists(hpath):
                continue
            try:
                with open(hpath, "r", encoding="utf-8") as f:
                    raw_hooks = f.read()
                if "python3 " in raw_hooks and "|| python " not in raw_hooks:
                    errors.append(
                        f"[WINDOWS] {label} enthält noch 'python3 ' ohne Windows-Fallback – "
                        "bitte durch 'python3 <skript> || python <skript> || py -3 <skript>' oder den realen "
                        "Interpreter-Pfad ersetzen."
                    )
            except Exception as e:
                errors.append(f"{label} nicht lesbar: {e}")

    if errors:
        print("❌ Upgrade-Gate nicht bestanden:")
        for err in errors:
            print(f" - {err}")
        return 1

    print("✅ Upgrade-Gate bestanden (instance_config.json & Plattform-Checks OK).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
