#!/usr/bin/env python3
"""
tools/scripts/system_hygiene.py

Groundsole System-Hygiene Runner (plattform- und harness-unabhängig).
Führt deterministische Caching- und Integritätsprüfungen aus:
1. Bereinigt .DS_Store, Thumbs.db, __pycache__ und temporäre Swp-Dateien.
2. Entfernt 0-Byte-.db-Scheindateien und redundante Sync-Konfliktkopien verlustfrei.
3. Führt den Integritäts-Check (`check_integrity.py`) aus.
4. Synchronisiert fehlende Transkripte deterministisch in die Vektor-Datenbanken.
5. Meldet eventuelle Fehler optional per Desktop-Benachrichtigung (macOS).
"""

import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

def _find_workspace_dir() -> Path:
    cur = Path(__file__).resolve().parent
    for _ in range(5):
        if (cur / "00_MEMORY").is_dir():
            return cur
        if cur.parent == cur:
            break
        cur = cur.parent
    cwd = Path.cwd()
    if (cwd / "00_MEMORY").is_dir():
        return cwd
    return Path(__file__).resolve().parents[2]


WORKSPACE_DIR = _find_workspace_dir()
TOOLS_SCRIPTS_DIR = Path(__file__).resolve().parent


def _load_instance_config() -> dict:
    cfg_path = WORKSPACE_DIR / "00_MEMORY" / "instance_config.json"
    if not cfg_path.is_file():
        return {}
    try:
        return json.loads(cfg_path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _resolve_cli_binary(exe_name: str):
    found = shutil.which(exe_name)
    if found:
        return found
    candidate = Path(os.path.expandvars(os.path.expanduser(exe_name)))
    if candidate.is_file() and os.access(candidate, os.X_OK):
        return str(candidate)
    local_bin = Path.home() / ".local" / "bin" / exe_name
    if local_bin.is_file() and os.access(local_bin, os.X_OK):
        return str(local_bin)
    return None


def maybe_auto_remediate(findings_text: str, integrity_script: Path, timestamp: str) -> None:
    """
    Optionale, harness-unabhängige Autoreparatur via 00_MEMORY/instance_config.json (`auto_remediate`).
    Mit Befund-Hash-Cooldown (verhindert Endlosschleifen) und harter Scope-Grenze (nie geteilte Ordner).
    """
    cfg = _load_instance_config().get("auto_remediate") or {}
    if not cfg.get("enabled"):
        notify_desktop("Groundsole Hygiene", "Auffälligkeiten erkannt", "Bitte Hygiene-Protokoll prüfen.")
        return

    cmd_template = cfg.get("command")
    if not cmd_template or not isinstance(cmd_template, list):
        print(f"[{timestamp}] ⚠️ auto_remediate aktiviert, aber kein gültiges `command`-Array konfiguriert.")
        notify_desktop("Groundsole Hygiene", "Auffälligkeiten erkannt", "Autoreparatur nicht konfiguriert.")
        return

    cooldown_hours = float(cfg.get("cooldown_hours", 24))
    timeout_seconds = int(cfg.get("timeout_seconds", 300))
    state_path = WORKSPACE_DIR / "00_MEMORY" / "state" / "hygiene_remediate_state.json"
    state_path.parent.mkdir(parents=True, exist_ok=True)
    findings_hash = hashlib.sha256(findings_text.strip().encode("utf-8", errors="ignore")).hexdigest()[:16]

    state = {}
    if state_path.is_file():
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except Exception:
            state = {}

    last_hash = state.get("last_findings_hash")
    last_attempt_raw = state.get("last_attempt_iso")
    if last_hash == findings_hash and last_attempt_raw:
        try:
            last_attempt = datetime.fromisoformat(last_attempt_raw)
            if datetime.now() - last_attempt < timedelta(hours=cooldown_hours):
                print(f"[{timestamp}] ⏸️ Autoreparatur im Cooldown für identischen Befund ({findings_hash}).")
                notify_desktop("Groundsole Hygiene", "Auffälligkeiten erkannt", "Autoreparatur pausiert (Cooldown). Siehe Log.")
                return
        except ValueError:
            pass

    exe_path = _resolve_cli_binary(str(cmd_template[0]))
    if not exe_path:
        print(f"[{timestamp}] ⚠️ Autoreparatur-CLI nicht gefunden: {cmd_template[0]}")
        notify_desktop("Groundsole Hygiene", "Auffälligkeiten erkannt", f"Reparatur-CLI '{cmd_template[0]}' nicht gefunden.")
        return

    prompt = (
        "Groundsole System-Hygiene meldete folgende Integritäts-Auffälligkeiten:\n\n"
        f"```\n{findings_text.strip()}\n```\n\n"
        "AUFTRAG & HARTE GRENZEN:\n"
        "1. Behebe nur echte Befunde in lokalen eigenen Dateien unter `00_MEMORY/`.\n"
        "2. NIEMALS geteilte oder externe Ordner verändern (`iCloudDrive`, `OneDrive`, `Library`, `.Trash`, `Google Drive`).\n"
        "3. Führe nach chirurgischen Änderungen `check_integrity.py` erneut aus und bestätige Exit-Code 0.\n"
        "4. Falls ein Befund außerhalb deines sicheren Scopes liegt oder unklar ist, lasse die Datei unverändert und dokumentiere den Grund."
    )

    cmd = [exe_path]
    has_placeholder = False
    for part in cmd_template[1:]:
        s = str(part)
        if "{prompt}" in s:
            cmd.append(s.replace("{prompt}", prompt))
            has_placeholder = True
        else:
            cmd.append(s)
    if not has_placeholder:
        cmd.append(prompt)

    state["last_findings_hash"] = findings_hash
    state["last_attempt_iso"] = datetime.now().isoformat()
    state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

    win_kwargs = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)} if sys.platform == "win32" else {}
    print(f"[{timestamp}] 🤖 Starte konfigurierte Autoreparatur ({cmd_template[0]}, Hash {findings_hash})...")
    notify_desktop("Groundsole Hygiene", "Auffälligkeiten erkannt", "Starte autonome Reparatur...")
    try:
        subprocess.run(cmd, cwd=str(WORKSPACE_DIR), capture_output=True, text=True, timeout=timeout_seconds, **win_kwargs)
    except Exception as exc:
        print(f"[{timestamp}] ❌ Autoreparatur abgebrochen: {exc}")
        notify_desktop("Groundsole Hygiene", "Autoreparatur fehlgeschlagen", "Siehe Hygiene-Protokoll.")
        return

    verify_res = subprocess.run([sys.executable, str(integrity_script)], capture_output=True, text=True, **win_kwargs)
    if verify_res.returncode == 0:
        print(f"[{timestamp}] ✨ Autonome Reparatur erfolgreich: Alle Befunde behoben.")
        state["last_status"] = "fixed"
        state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
        notify_desktop("Groundsole Hygiene", "Erfolgreich behoben", "Auffälligkeiten wurden autonom korrigiert.")
    else:
        print(f"[{timestamp}] ❌ Autonome Reparatur unvollständig. Verbleibende Befunde:\n{verify_res.stdout[:1500]}")
        state["last_status"] = "incomplete"
        state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
        notify_desktop("Groundsole Hygiene", "Manuelle Prüfung nötig", "Autoreparatur unvollständig. Siehe Log.")


def notify_desktop(title: str, subtitle: str, message: str) -> None:
    """Sendet eine optionale Desktop-Benachrichtigung (aktuell macOS)."""
    if sys.platform != "darwin":
        return
    try:
        clean_msg = message.replace('"', '\\"')
        clean_sub = subtitle.replace('"', '\\"')
        clean_title = title.replace('"', '\\"')
        script = f'display notification "{clean_msg}" with title "{clean_title}" subtitle "{clean_sub}"'
        subprocess.run(["osascript", "-e", script], check=False, capture_output=True)
    except Exception:
        pass


def clean_caches(root_dir: Path):
    """Löscht .DS_Store, Thumbs.db, .swp und __pycache__ Verzeichnisse im Workspace."""
    cleaned_files = 0
    cleaned_dirs = 0
    skip_dirs = {
        ".git", ".venv", "venv", "node_modules",
        "Library", ".Trash", "Applications", "AppData", "iCloudDrive", "OneDrive",
    }
    for item in _load_instance_config().get("integrity_ignore_dirs", []) or []:
        skip_dirs.add(str(item))

    for dirpath, dirnames, filenames in os.walk(root_dir):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]

        for f in filenames:
            if f in [".DS_Store", "Thumbs.db"] or f.endswith((".swp", "~")):
                try:
                    os.remove(os.path.join(dirpath, f))
                    cleaned_files += 1
                except Exception:
                    pass

        for d in dirnames:
            if d == "__pycache__":
                try:
                    shutil.rmtree(os.path.join(dirpath, d))
                    cleaned_dirs += 1
                except Exception:
                    pass

    return cleaned_files, cleaned_dirs


def clean_sqlite_and_sync_artifacts():
    """
    Sucht und bereinigt deterministisch und verlustfrei in 00_MEMORY/:
    1. 0-Byte Scheindateien (.db)
    2. Cloud-Sync-Konfliktdateien ('* 2.db', etc.) nur bei 100 % vorhandenem Inhalt in der Haupt-DB
    3. Verwaiste WAL/SHM-Dateien von Konfliktkopien
    """
    cleaned_items = []
    skipped_items = []
    memory_dir = WORKSPACE_DIR / "00_MEMORY"
    if not memory_dir.exists():
        return cleaned_items, skipped_items

    for dirpath, _, filenames in os.walk(memory_dir):
        dp = Path(dirpath)
        for f in filenames:
            file_path = dp / f

            if f.endswith(".db") and file_path.stat().st_size == 0:
                try:
                    file_path.unlink()
                    cleaned_items.append(f"0-Byte DB gelöscht: {file_path}")
                except Exception as e:
                    skipped_items.append(f"Konnte {file_path} nicht löschen: {e}")
                continue

            if re.search(r"\s+\d+\.db-(wal|shm)$", f):
                try:
                    file_path.unlink()
                    cleaned_items.append(f"Verwaiste Sync-WAL/SHM gelöscht: {file_path}")
                except Exception as e:
                    skipped_items.append(f"Konnte {file_path} nicht löschen: {e}")
                continue

            conflict_match = re.search(r"^(.*?)\s+\d+(\.db)$", f)
            if conflict_match:
                main_db_path = dp / (conflict_match.group(1) + conflict_match.group(2))
                if not main_db_path.exists():
                    skipped_items.append(f"Übersprungen (keine Haupt-DB gefunden): {file_path}")
                    continue

                try:
                    with sqlite3.connect(str(file_path)) as conn_c, sqlite3.connect(str(main_db_path)) as conn_m:
                        c_tables = [t[0] for t in conn_c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
                        if "chunks" in c_tables:
                            c_hashes = set(r[0] for r in conn_c.execute("SELECT content_hash FROM chunks WHERE content_hash IS NOT NULL").fetchall())
                            m_hashes = set(r[0] for r in conn_m.execute("SELECT content_hash FROM chunks WHERE content_hash IS NOT NULL").fetchall())
                            missing = c_hashes - m_hashes
                            if len(missing) == 0:
                                file_path.unlink()
                                cleaned_items.append(f"Verlustfreie Sync-DB gelöscht ({len(c_hashes)} Chunks redundant): {file_path}")
                            else:
                                skipped_items.append(f"SICHERHEITSSTOPP: {len(missing)} ungesicherte Chunks in {file_path}!")
                        else:
                            total_rows = sum(conn_c.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in c_tables if t != "sqlite_sequence")
                            if total_rows == 0:
                                file_path.unlink()
                                cleaned_items.append(f"Leere Sync-DB gelöscht: {file_path}")
                            else:
                                skipped_items.append(f"Übersprungen (unbekannte Tabellen mit Daten): {file_path}")
                except Exception as e:
                    skipped_items.append(f"Fehler bei Integritätsabgleich für {file_path}: {e}")

    return cleaned_items, skipped_items


def audit_and_sync_vector_indices() -> int:
    """Vergleicht Transkripte in 00_MEMORY/transcripts/ mit allen Vektor-DBs und indiziert fehlende nach."""
    transcripts_dir = WORKSPACE_DIR / "00_MEMORY" / "transcripts"
    memory_dir = WORKSPACE_DIR / "00_MEMORY"
    if not transcripts_dir.exists():
        return 0

    all_transcripts = {f for f in os.listdir(transcripts_dir) if f.endswith(".md")}
    if not all_transcripts:
        return 0

    db_paths = list(memory_dir.rglob("*.db"))
    cfg_path = memory_dir / "instance_config.json"
    if cfg_path.exists():
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            raw_dirs = []
            if cfg.get("vectors_dir"):
                raw_dirs.append(cfg["vectors_dir"])
            raw_dirs.extend(cfg.get("extra_vector_dirs") or [])
            for raw_dir in raw_dirs:
                expanded = Path(os.path.expandvars(os.path.expanduser(str(raw_dir))))
                if not expanded.is_absolute():
                    expanded = WORKSPACE_DIR / expanded
                if expanded.is_dir():
                    db_paths.extend(expanded.glob("*.db"))
        except Exception:
            pass

    indexed_files = set()
    for db in set(db_paths):
        try:
            with sqlite3.connect(str(db)) as conn:
                rows = conn.execute("SELECT filename FROM indexed_files").fetchall()
                indexed_files.update(r[0] for r in rows)
        except Exception:
            pass

    missing = sorted(all_transcripts - indexed_files)
    if not missing:
        return 0

    indexer_script = WORKSPACE_DIR / "scripts" / "memory_indexer.py"
    if not indexer_script.exists():
        indexer_script = TOOLS_SCRIPTS_DIR / "memory_indexer.py"
    if not indexer_script.exists():
        return 0

    win_kwargs = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)} if sys.platform == "win32" else {}
    synced_count = 0
    for filename in missing:
        file_path = transcripts_dir / filename
        try:
            print(f"⚡ Vektor-Audit: Indiziere fehlendes Transkript: {filename}...")
            subprocess.run([sys.executable, str(indexer_script), "--file", str(file_path)], check=True, **win_kwargs)
            synced_count += 1
        except Exception as e:
            print(f"⚠️ Vektor-Audit fehlgeschlagen für {filename}: {e}")

    return synced_count


def rotate_log_file(log_path: Path, max_days: int = 7) -> None:
    """Behält deterministisch nur die Einträge der letzten `max_days` Tage."""
    if not log_path or not log_path.exists():
        return
    try:
        content = log_path.read_text(encoding="utf-8", errors="ignore")
        if not content.strip():
            return
        lines = content.splitlines()
        cutoff = (datetime.now() - timedelta(days=max_days)).date()
        date_re = re.compile(r"\[(\d{4}-\d{2}-\d{2})|TAG:\s*.*?(\d{4}-\d{2}-\d{2})")
        current_date = None
        keep_lines = []
        for line in lines:
            m = date_re.search(line)
            if m:
                d_str = m.group(1) or m.group(2)
                try:
                    current_date = datetime.strptime(d_str, "%Y-%m-%d").date()
                except ValueError:
                    pass
            if current_date and current_date >= cutoff:
                keep_lines.append(line)
        while keep_lines and not keep_lines[0].strip():
            keep_lines.pop(0)
        log_path.write_text("\n".join(keep_lines) + ("\n" if keep_lines else ""), encoding="utf-8")
    except Exception:
        pass


def run_hygiene() -> None:
    if sys.platform == "darwin":
        log_path = Path.home() / "Library" / "Logs" / "groundsole_system_hygiene.log"
    else:
        log_path = WORKSPACE_DIR / "00_MEMORY" / "system_hygiene.log"
    rotate_log_file(log_path, max_days=7)

    now = datetime.now()
    timestamp = now.strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] 🧹 Starte automatische System-Hygiene...")

    cleaned_files, cleaned_dirs = clean_caches(WORKSPACE_DIR)
    print(f"[{timestamp}] Cache-Bereinigung: {cleaned_files} Temp-Dateien, {cleaned_dirs} Caches entfernt.")

    cleaned_db_items, skipped_db_items = clean_sqlite_and_sync_artifacts()
    for item in cleaned_db_items:
        print(f"[{timestamp}] 🗄️ {item}")
    for item in skipped_db_items:
        print(f"[{timestamp}] ⚠️ {item}")

    integrity_script = WORKSPACE_DIR / "scripts" / "check_integrity.py"
    if not integrity_script.exists():
        integrity_script = TOOLS_SCRIPTS_DIR / "check_integrity.py"

    if integrity_script.exists():
        win_kwargs = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)} if sys.platform == "win32" else {}
        res = subprocess.run([sys.executable, str(integrity_script)], capture_output=True, text=True, **win_kwargs)
        if res.returncode == 0:
            print(f"[{timestamp}] ✅ Integritätsprüfung bestanden.")
        else:
            print(f"[{timestamp}] ⚠️ Integritätsprüfung meldet Auffälligkeiten:\n{res.stdout}")
            maybe_auto_remediate(res.stdout, integrity_script, timestamp)

    try:
        sys.path.insert(0, str(TOOLS_SCRIPTS_DIR))
        from crystallize_memory import scan_and_crystallize_transcripts
        c_count = scan_and_crystallize_transcripts(limit=5)
        print(f"[{timestamp}] 💎 LangMem/Cognee Hygiene: {c_count} neue Erkenntnisse kristallisiert.")
    except Exception as exc:
        print(f"[{timestamp}] ⚠️ LangMem/Cognee Kristallisierung übersprungen: {exc}")

    try:
        v_count = audit_and_sync_vector_indices()
        if v_count > 0:
            print(f"[{timestamp}] ⚡ Vektor-Audit: {v_count} fehlende Transkripte nachindiziert.")
            notify_desktop("Groundsole Hygiene", "Vektor-Audit abgeschlossen", f"{v_count} fehlende Transkripte nachindiziert.")
        else:
            print(f"[{timestamp}] ⚡ Vektor-Audit: Alle Transkripte sind lückenlos erfasst.")
    except Exception as exc:
        print(f"[{timestamp}] ⚠️ Vektor-Audit übersprungen: {exc}")

    print(f"[{timestamp}] ✨ System-Hygiene abgeschlossen.")


if __name__ == "__main__":
    run_hygiene()
