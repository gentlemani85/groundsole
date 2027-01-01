#!/usr/bin/env python3
"""
scripts/safety_pretool_hook.py

PreToolUse-Hook zum Schutz vor versehentlichem Löschen oder
Überschreiben von Dateien:
1. `run_command`: Blockiert hartes Löschen (`rm`, `unlink`, `rmdir`, `shutil.rmtree`,
   `os.remove`) außerhalb des Temp-Verzeichnisses und verweist auf den Papierkorb.
2. `edit_file` / `write_file`: Legt vor jeder Änderung an bestehenden Dateien
   automatisch eine Sicherheitskopie in `~/.gemini/backups/pre_edit_snapshots/` an.
"""

import json
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime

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
REPO_NAME = os.path.basename(REPO_ROOT)
SNAPSHOT_DIR = os.path.expanduser("~/.gemini/backups/pre_edit_snapshots")
HARD_DELETE_RE = re.compile(
    r"(?:^|[;&|\s(])(?:rm|unlink|rmdir|del|erase|rd|ri|Remove-Item)\s|shutil\.rmtree|os\.(?:remove|unlink)\(",
    re.IGNORECASE,
)
PROTECTED_EXACT_RELPATHS = {
    "AGENTS.md",
    "00_MEMORY/STYLE_AND_GUARDRAILS.md",
    ".agents/hooks.json",
    ".claude/settings.json",
    "00_MEMORY/instance_config.json",
}
SHELL_TOOL_NAMES = {"run_command", "bash", "Bash", "shell", "execute_command", "terminal"}
EDIT_TOOL_NAMES = {
    "edit_file",
    "write_file",
    "Edit",
    "Write",
    "MultiEdit",
    "edit",
    "write",
    "replace_file_content",
    "write_to_file",
}


def is_protected_core_file(path: str) -> bool:
    """Prüft, ob eine Datei zur geschützten Groundsole-Grundarchitektur gehört."""
    if not path:
        return False
    norm = os.path.abspath(path).replace("\\", "/")
    root_norm = os.path.abspath(REPO_ROOT).replace("\\", "/").rstrip("/")
    if norm.startswith(root_norm + "/"):
        rel = norm[len(root_norm) + 1 :]
    else:
        rel = norm.lstrip("/")
    if rel in PROTECTED_EXACT_RELPATHS:
        return True
    if rel.startswith("scripts/") and rel.endswith(".py"):
        return True
    if rel.startswith(".opencode/plugins/"):
        return True
    return False


def is_tmp_only_rm(cmd: str) -> bool:
    """Erlaubt gezieltes Aufräumen reiner Temp-Testdateien."""
    tokens = cmd.strip().split()
    tmp_dir = tempfile.gettempdir()
    has_tmp = any("/tmp/" in t or tmp_dir in t for t in tokens)
    return has_tmp and REPO_NAME not in cmd and "~" not in cmd and ".." not in cmd


def snapshot_file(path: str) -> None:
    if not path or not os.path.isfile(path):
        return
    if path.startswith("/tmp/") or path.startswith(tempfile.gettempdir()):
        return
    os.makedirs(SNAPSHOT_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    base = os.path.basename(path)
    dst = os.path.join(SNAPSHOT_DIR, f"{base}.{ts}.bak")
    shutil.copy2(path, dst)


def main() -> None:
    try:
        if sys.platform == "win32":
            try:
                sys.stdin.reconfigure(encoding="utf-8", errors="replace")
                sys.stdout.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
        raw = sys.stdin.read()
        if not raw.strip():
            print(json.dumps({"decision": "allow"}))
            return

        payload = json.loads(raw)
        tool = payload.get("toolCall") or {}
        name = tool.get("name") or payload.get("tool_name") or payload.get("tool") or ""
        args = (
            tool.get("args")
            or tool.get("arguments")
            or payload.get("tool_input")
            or payload.get("args")
            or payload.get("arguments")
            or {}
        )
        if not isinstance(args, dict):
            args = {}

        if name in SHELL_TOOL_NAMES:
            cmd = args.get("CommandLine") or args.get("command") or args.get("cmd") or ""
            if HARD_DELETE_RE.search(cmd) and not is_tmp_only_rm(cmd):
                print(
                    json.dumps(
                        {
                            "decision": "deny",
                            "reason": (
                                "Hartes Löschen (rm/unlink/rmtree) ist zum Schutz vor Datenverlust blockiert. "
                                "Verschiebe Dateien stattdessen in den Papierkorb oder kläre es mit dem Nutzer."
                            ),
                        },
                        ensure_ascii=False,
                    )
                )
                return
            print(json.dumps({"decision": "allow"}))
            return

        if name in EDIT_TOOL_NAMES:
            path = (
                args.get("Path")
                or args.get("file_path")
                or args.get("filePath")
                or args.get("path")
                or args.get("TargetFile")
                or ""
            )
            if path and os.path.isfile(path):
                snapshot_file(path)
                if is_protected_core_file(path):
                    print(
                        json.dumps(
                            {
                                "decision": "ask",
                                "reason": (
                                    f"Geschützte Grundarchitektur-Datei ({os.path.basename(path)}) soll geändert werden "
                                    "(Vorher-Kopie wurde gesichert). Projektfakten gehören nach 00_MEMORY/DYNAMIC_STATE.md, "
                                    "Workflows nach .agents/skills/."
                                ),
                            },
                            ensure_ascii=False,
                        )
                    )
                    return
                if name == "write_file" and args.get("Overwrite") is True:
                    ext = os.path.splitext(path)[1].lower()
                    if ext not in (".py", ".json"):
                        print(
                            json.dumps(
                                {
                                    "decision": "ask",
                                    "reason": f"Bestehende Datei ({os.path.basename(path)}) soll komplett überschrieben werden (Vorher-Kopie wurde gesichert).",
                                },
                                ensure_ascii=False,
                            )
                        )
                        return

        print(json.dumps({"decision": "allow"}))
    except Exception:
        print(json.dumps({"decision": "allow"}))


if __name__ == "__main__":
    main()
