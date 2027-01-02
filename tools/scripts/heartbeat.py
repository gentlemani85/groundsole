#!/usr/bin/env python3
"""
scripts/heartbeat.py

Zentraler, OS-unabhängiger Heartbeat-Orchestrierer für Groundsole.
Bündelt Hintergrund-Jobs (Memory-Sync, Watchdog, Dreaming, Hygiene, Cloud-Sync)
sowie deterministische Überlebens- und Umgebungsprüfungen in einem einzigen Taktgeber.

Schreibt Störungen nach `00_MEMORY/alerts/` (für den SessionStart-Hook)
und sendet bei neuen Meldungen eine Desktop-Benachrichtigung.
"""

import argparse
import ast
import json
import os
import platform
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

try:
    import fcntl
except ImportError:
    fcntl = None  # Windows-Fallback ohne fcntl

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
MEMORY_DIR = os.path.join(REPO_ROOT, "00_MEMORY")
ALERTS_DIR = os.path.join(MEMORY_DIR, "alerts")
STATE_DIR = os.path.join(MEMORY_DIR, "state")
STATE_FILE = os.path.join(STATE_DIR, "heartbeat_state.json")
LOCK_FILE = os.path.join(tempfile.gettempdir(), "groundsole_heartbeat.lock")

MIN_FREE_DISK_GB = 20.0
MIN_FREE_DISK_PCT = 10.0
INBOX_STALE_DAYS = 7
ANTIGRAVITY_BACKUP_MAX_AGE_HOURS = 48
WORKSPACE_BACKUP_MAX_AGE_DAYS = 10
PROCESS_MAX_RUNTIME_SECONDS = 1800
PROCESS_MAX_RSS_MB = 1536.0
ORPHAN_KILL_RSS_MB = 2560.0
ORPHAN_KILL_RUNTIME_SECONDS = 3600
BATCH_SCRIPT_MARKERS = (
    "memory_indexer.py",
    "crystallize_memory.py",
    "dreaming.py",
    "export_session.py",
    "system_hygiene.py",
)
LONG_LIVED_EXCLUSIONS = (
    "heartbeat.py",
    "cockpit.py",
    "context_filter_mcp.py",
    "email_mcp_server.py",
)


def get_log_dir() -> str:
    if platform.system() == "Darwin":
        d = os.path.expanduser("~/Library/Logs/groundsole_heartbeat")
    else:
        d = os.path.expanduser("~/.local/share/groundsole/logs")
    os.makedirs(d, exist_ok=True)
    return d


def notify_desktop(title: str, message: str) -> None:
    """Sendet eine native Desktop-Mitteilung (macOS / Linux), ohne Fehler zu werfen."""
    system = platform.system()
    short_msg = message.replace('"', "'").replace("\n", " ")[:200]
    short_title = title.replace('"', "'")[:80]
    try:
        if system == "Darwin":
            script = f'display notification "{short_msg}" with title "{short_title}"'
            subprocess.run(["osascript", "-e", script], timeout=5, capture_output=True)
        elif system == "Linux":
            if shutil.which("notify-send"):
                subprocess.run(["notify-send", short_title, short_msg], timeout=5, capture_output=True)
    except Exception:
        pass


def load_state() -> Dict[str, Any]:
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"jobs": {}, "last_heartbeat": None}


def save_state(state: Dict[str, Any]) -> None:
    os.makedirs(STATE_DIR, exist_ok=True)
    tmp_path = STATE_FILE + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)
    os.replace(tmp_path, STATE_FILE)


def sync_auto_alert(filename: str, content: Optional[str], dry_run: bool = False) -> Tuple[bool, bool]:
    """
    Erstellt/aktualisiert `00_MEMORY/alerts/<filename>` wenn `content` gesetzt ist,
    oder löscht ihn, wenn `content` None ist.
    Rückgabe: (is_active, is_newly_created)
    """
    os.makedirs(ALERTS_DIR, exist_ok=True)
    path = os.path.join(ALERTS_DIR, filename)
    existed = os.path.exists(path)

    if content is None:
        if existed and not dry_run:
            try:
                os.remove(path)
            except Exception:
                pass
        return False, False

    if not dry_run:
        with open(path, "w", encoding="utf-8") as f:
            f.write(content.strip() + "\n")
    return True, (not existed)


def check_disk_space() -> Optional[str]:
    usage = shutil.disk_usage(REPO_ROOT)
    free_gb = usage.free / (1024 ** 3)
    free_pct = (usage.free / usage.total) * 100.0 if usage.total else 100.0
    if free_gb < MIN_FREE_DISK_GB or free_pct < MIN_FREE_DISK_PCT:
        return (
            f"**Wenig freier Festplattenspeicher**\n"
            f"- Frei: {free_gb:.1f} GB ({free_pct:.1f} %)\n"
            f"- Schwellenwert: mindestens {MIN_FREE_DISK_GB:.0f} GB und {MIN_FREE_DISK_PCT:.0f} %\n"
            f"- Risiko: Synchronisationen und lokale Datenbanken können bei voller Platte beschädigt werden."
        )
    return None


def _newest_mtime_in_dir(path: str) -> Optional[float]:
    if not os.path.isdir(path):
        return None
    newest: Optional[float] = None
    for entry in os.scandir(path):
        if entry.name.startswith("."):
            continue
        try:
            st = entry.stat()
            if newest is None or st.st_mtime > newest:
                newest = st.st_mtime
        except Exception:
            continue
    return newest


def check_backup_and_location() -> Optional[str]:
    backups_root = os.path.expanduser("~/.gemini/backups")
    if not os.path.isdir(backups_root):
        return None

    issues: List[str] = []
    now = time.time()

    ag_dir = os.path.join(backups_root, "antigravity")
    if os.path.isdir(ag_dir):
        ag_mtime = _newest_mtime_in_dir(ag_dir)
        if ag_mtime is not None and ((now - ag_mtime) / 3600.0) > ANTIGRAVITY_BACKUP_MAX_AGE_HOURS:
            age_h = (now - ag_mtime) / 3600.0
            issues.append(f"Letztes Antigravity-Backup ist {age_h:.0f} Stunden alt (Soll: <= {ANTIGRAVITY_BACKUP_MAX_AGE_HOURS} h).")

    ws_dir = os.path.join(backups_root, os.path.basename(REPO_ROOT).lower())
    if os.path.isdir(ws_dir):
        ws_mtime = _newest_mtime_in_dir(ws_dir)
        if ws_mtime is not None and ((now - ws_mtime) / 86400.0) > WORKSPACE_BACKUP_MAX_AGE_DAYS:
            age_d = (now - ws_mtime) / 86400.0
            issues.append(f"Letztes Workspace-Backup ist {age_d:.1f} Tage alt (Soll: <= {WORKSPACE_BACKUP_MAX_AGE_DAYS} Tage).")

    if issues:
        return "**Backup- & Standort-Warnung**\n" + "\n".join(f"- {i}" for i in issues)
    return None


def check_inbox_stale() -> Optional[str]:
    inbox_dir = os.path.join(REPO_ROOT, "Inbox")
    if not os.path.isdir(inbox_dir):
        return None

    now = time.time()
    stale: List[Tuple[str, float]] = []
    for entry in os.scandir(inbox_dir):
        if entry.name.startswith("."):
            continue
        try:
            age_days = (now - entry.stat().st_mtime) / 86400.0
            if age_days >= INBOX_STALE_DAYS:
                stale.append((entry.name, age_days))
        except Exception:
            continue

    if not stale:
        return None

    stale.sort(key=lambda x: x[1], reverse=True)
    lines = [f"- `{name}` ({days:.0f} Tage alt)" for name, days in stale[:15]]
    if len(stale) > 15:
        lines.append(f"- … und {len(stale) - 15} weitere Dateien")
    return (
        f"**`Inbox/`-Stau ({len(stale)} Einträge älter als {INBOX_STALE_DAYS} Tage)**\n"
        + "\n".join(lines)
    )


def _win_no_window_kwargs() -> Dict[str, Any]:
    """Verhindert auf Windows das Aufpoppen sichtbarer cmd.exe-Konsolenfenster."""
    if platform.system() == "Windows":
        return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)}
    return {}


def _preferred_python_executable() -> str:
    """Bevorzugt unter Windows pythonw.exe (ohne Konsolenfenster), falls vorhanden."""
    py = sys.executable
    if platform.system() == "Windows" and py.lower().endswith("python.exe"):
        pyw = py[:-10] + "pythonw.exe"
        if os.path.exists(pyw):
            return pyw
    return py


def _try_git_restore(relpath: str) -> bool:
    """Stellt eine beschädigte oder fehlende Kern-Datei aus dem letzten Git-Commit wieder her."""
    try:
        proc = subprocess.run(
            ["git", "checkout", "HEAD", "--", relpath],
            cwd=REPO_ROOT,
            timeout=10,
            capture_output=True,
            text=True,
            **_win_no_window_kwargs(),
        )
        return proc.returncode == 0
    except Exception:
        return False


def _validate_json(path: str) -> Optional[str]:
    if not os.path.exists(path):
        return "fehlt"
    try:
        with open(path, "r", encoding="utf-8") as f:
            json.load(f)
        return None
    except Exception as e:
        return f"ungültiges JSON: {e}"


def _validate_python(path: str) -> Optional[str]:
    if not os.path.exists(path):
        return "fehlt"
    try:
        with open(path, "r", encoding="utf-8") as f:
            ast.parse(f.read(), filename=path)
        return None
    except SyntaxError as e:
        return f"Syntaxfehler (Zeile {e.lineno}): {e.msg}"


def check_core_integrity() -> Optional[str]:
    os.makedirs(ALERTS_DIR, exist_ok=True)
    os.makedirs(STATE_DIR, exist_ok=True)

    issues: List[str] = []
    healed: List[str] = []

    db_path = os.path.join(MEMORY_DIR, "langmem_store.db")
    if os.path.exists(db_path):
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=2.0)
            conn.execute("SELECT COUNT(*) FROM memories").fetchone()
            conn.close()
        except Exception as e:
            issues.append(f"`langmem_store.db` nicht lesbar: {e}")

    hooks_rel = os.path.join(".agents", "hooks.json")
    hooks_path = os.path.join(REPO_ROOT, hooks_rel)
    if os.path.exists(hooks_path):
        err = _validate_json(hooks_path)
        if err:
            if _try_git_restore(hooks_rel) and _validate_json(hooks_path) is None:
                healed.append(f"`{hooks_rel}` (war: {err} -> aus Git wiederhergestellt)")
            else:
                issues.append(f"`.agents/hooks.json` {err}")

    critical_scripts = [
        "scripts/memory_preinvocation_hook.py",
        "scripts/alerts_session_hook.py",
        "scripts/safety_pretool_hook.py",
        "scripts/falsification_stop_hook.py",
        "scripts/check_cloud_sync.py",
        "scripts/heartbeat.py",
    ]
    for rel in critical_scripts:
        full = os.path.join(REPO_ROOT, rel)
        if not os.path.exists(full):
            continue
        err = _validate_python(full)
        if err:
            if _try_git_restore(rel) and _validate_python(full) is None:
                healed.append(f"`{rel}` (war: {err} -> aus Git wiederhergestellt)")
            else:
                issues.append(f"`{rel}` {err}")

    if healed:
        sync_auto_alert(
            "auto_core_healed.md",
            "**Selbst-Wiederherstellung (Auto-Heal) ausgeführt**\n" + "\n".join(f"- {h}" for h in healed),
            dry_run=False,
        )

    if issues:
        return "**Kern-Integrität verletzt**\n" + "\n".join(f"- {i}" for i in issues)
    return None


def _parse_etime_seconds(etime: str) -> Optional[float]:
    """Parst ps-etime (`MM:SS`, `HH:MM:SS`, `DD-HH:MM:SS`) in Sekunden."""
    try:
        days = 0
        rest = etime.strip()
        if "-" in rest:
            d_part, rest = rest.split("-", 1)
            days = int(d_part)
        parts = [int(p) for p in rest.split(":")]
        if len(parts) == 2:
            return days * 86400 + parts[0] * 60 + parts[1]
        if len(parts) == 3:
            return days * 86400 + parts[0] * 3600 + parts[1] * 60 + parts[2]
    except Exception:
        pass
    return None


def _list_workspace_python_processes() -> List[Dict[str, Any]]:
    """Listet laufende Python-Prozesse mit Bezug zu diesem Workspace (macOS/Linux/Windows)."""
    procs: List[Dict[str, Any]] = []
    system = platform.system()
    self_pid = os.getpid()
    try:
        if system in ("Darwin", "Linux"):
            res = subprocess.run(
                ["ps", "-eo", "pid,etime,rss,command"],
                capture_output=True, text=True, timeout=5, check=False,
            )
            for line in res.stdout.splitlines()[1:]:
                parts = line.strip().split(None, 3)
                if len(parts) < 4:
                    continue
                try:
                    pid = int(parts[0])
                    rss_kb = int(parts[2])
                except ValueError:
                    continue
                if pid == self_pid:
                    continue
                cmd = parts[3]
                exe = cmd.split()[0].lower() if cmd.split() else ""
                if "python" not in exe:
                    continue
                if REPO_ROOT not in cmd and not any(m in cmd for m in BATCH_SCRIPT_MARKERS):
                    continue
                runtime_s = _parse_etime_seconds(parts[1]) or 0.0
                procs.append({
                    "pid": pid,
                    "runtime_s": runtime_s,
                    "rss_mb": rss_kb / 1024.0,
                    "cmd": cmd,
                })
        elif system == "Windows":
            ps_cmd = (
                "Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' } | "
                "Select-Object ProcessId,CreationDate,WorkingSetSize,CommandLine | ConvertTo-Json -Compress"
            )
            res = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_cmd],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=10, check=False, **_win_no_window_kwargs(),
            )
            raw = res.stdout.strip()
            if raw:
                data = json.loads(raw)
                items = data if isinstance(data, list) else [data]
                now_ts = time.time()
                for item in items:
                    pid = int(item.get("ProcessId") or 0)
                    cmd = str(item.get("CommandLine") or "")
                    if not pid or pid == self_pid:
                        continue
                    if REPO_ROOT.lower() not in cmd.lower() and not any(m in cmd for m in BATCH_SCRIPT_MARKERS):
                        continue
                    rss_mb = float(item.get("WorkingSetSize") or 0) / (1024.0 ** 2)
                    runtime_s = 0.0
                    cdate = str(item.get("CreationDate") or "")
                    if cdate.startswith("/Date(") and cdate.endswith(")/"):
                        try:
                            ms = int(cdate[6:-2].split("+")[0].split("-")[0])
                            runtime_s = max(0.0, now_ts - (ms / 1000.0))
                        except Exception:
                            pass
                    procs.append({
                        "pid": pid,
                        "runtime_s": runtime_s,
                        "rss_mb": rss_mb,
                        "cmd": cmd,
                    })
    except Exception:
        pass
    return procs


def _terminate_process(pid: int) -> bool:
    """Beendet einen verwaisten/überlaufenden Batch-Prozess sauber."""
    try:
        if platform.system() == "Windows":
            res = subprocess.run(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                capture_output=True, timeout=5, check=False, **_win_no_window_kwargs(),
            )
            return res.returncode == 0
        os.kill(pid, signal.SIGTERM)
        return True
    except Exception:
        return False


def check_runaway_processes(dry_run: bool = False) -> Optional[str]:
    """Überwacht laufende Workspace-Python-Prozesse auf Laufzeit- und RAM-Ausreißer."""
    findings: List[str] = []
    for proc in _list_workspace_python_processes():
        pid = proc["pid"]
        runtime_s = proc["runtime_s"]
        rss_mb = proc["rss_mb"]
        cmd = proc["cmd"]
        is_long_lived = any(excl in cmd for excl in LONG_LIVED_EXCLUSIONS)
        is_batch = any(m in cmd for m in BATCH_SCRIPT_MARKERS)

        over_ram = rss_mb > PROCESS_MAX_RSS_MB
        over_time = (not is_long_lived) and (runtime_s > PROCESS_MAX_RUNTIME_SECONDS)
        if not (over_ram or over_time):
            continue

        killed = False
        should_kill = is_batch and (
            rss_mb >= ORPHAN_KILL_RSS_MB
            or (runtime_s >= ORPHAN_KILL_RUNTIME_SECONDS and rss_mb >= PROCESS_MAX_RSS_MB)
        )
        if should_kill and not dry_run:
            killed = _terminate_process(pid)

        short_cmd = cmd if len(cmd) <= 120 else cmd[:117] + "..."
        action = "🛑 Schutz-Abbruch ausgeführt (SIGTERM)" if killed else "⚠️ Überwachungswarnung"
        findings.append(
            f"- **PID {pid}** ({action}): {rss_mb:.0f} MB RAM, "
            f"{runtime_s / 60.0:.1f} min Laufzeit – `{short_cmd}`"
        )

    if findings:
        return (
            "**Prozess- & RAM-Wächter ausgelöst**\n"
            f"Schwellenwerte: > {PROCESS_MAX_RUNTIME_SECONDS // 60} min Laufzeit oder > {PROCESS_MAX_RSS_MB:.0f} MB RAM.\n"
            + "\n".join(findings)
        )
    return None


def run_environment_checks(dry_run: bool = False) -> List[str]:
    checks = [
        ("auto_disk_space.md", check_disk_space),
        ("auto_backup_status.md", check_backup_and_location),
        ("auto_inbox_stale.md", check_inbox_stale),
        ("auto_core_integrity.md", check_core_integrity),
        ("auto_process_watchdog.md", lambda: check_runaway_processes(dry_run=dry_run)),
    ]
    new_alerts: List[str] = []
    for alert_file, fn in checks:
        content = fn()
        active, newly_created = sync_auto_alert(alert_file, content, dry_run=dry_run)
        if active and newly_created:
            new_alerts.append(alert_file)
    return new_alerts


def build_jobs() -> List[Dict[str, Any]]:
    py = _preferred_python_executable()
    jobs = [
        {
            "id": "memory_buffer_sync",
            "cmd": [py, os.path.join(REPO_ROOT, "scripts", "memory_indexer.py"), "--scan-harness"],
            "schedule": "interval",
            "interval_seconds": 1800,
            "timeout": 300,
            "optional": True,
        },
        {
            "id": "health_watchdog",
            "cmd": [py, os.path.join(REPO_ROOT, "scripts", "health_watchdog.py"), "--quiet"],
            "schedule": "interval",
            "interval_seconds": 7200,
            "timeout": 120,
            "optional": True,
        },
        {
            "id": "relay_poll",
            "cmd": [py, os.path.join(REPO_ROOT, "scripts", "relay_bridge.py"), "poll"],
            "schedule": "interval",
            "interval_seconds": 1800,
            "timeout": 30,
            "optional": True,
        },
        {
            "id": "groundsole_dreaming",
            "cmd": [py, os.path.join(REPO_ROOT, "scripts", "dreaming.py"), "--apply"],
            "env": {"FASTEMBED_CACHE_PATH": os.path.expanduser("~/.cache/fastembed")},
            "schedule": "daily",
            "hour": 3,
            "minute": 0,
            "timeout": 600,
            "optional": True,
        },
        {
            "id": "system_hygiene",
            "cmd": [py, os.path.join(REPO_ROOT, "scripts", "system_hygiene.py")],
            "schedule": "daily",
            "hour": 9,
            "minute": 0,
            "timeout": 180,
            "optional": True,
        },
        {
            "id": "cloud_sync_check",
            "cmd": [py, os.path.join(REPO_ROOT, "scripts", "check_cloud_sync.py")],
            "schedule": "daily",
            "hour": 9,
            "minute": 15,
            "timeout": 60,
        },
        {
            "id": "groundsole_update_check",
            "cmd": [py, os.path.abspath(__file__), "--check-groundsole-update"],
            "schedule": "weekly",
            "weekday": 0,
            "hour": 10,
            "minute": 0,
            "timeout": 20,
            "optional": True,
        },
    ]
    if os.path.isdir(os.path.join(REPO_ROOT, ".git")):
        jobs.append(
            {
                "id": "git_daily_snapshot",
                "cmd": [py, os.path.abspath(__file__), "--git-snapshot"],
                "schedule": "daily",
                "hour": 23,
                "minute": 0,
                "timeout": 60,
            }
        )
    return jobs


def is_job_due(job: Dict[str, Any], job_state: Dict[str, Any], now: datetime) -> bool:
    last_iso = job_state.get("last_success") or job_state.get("last_attempt")
    if not last_iso:
        return True

    try:
        last_dt = datetime.fromisoformat(last_iso)
    except Exception:
        return True

    sched = job["schedule"]
    if sched == "interval":
        return (now - last_dt).total_seconds() >= job["interval_seconds"]

    if sched == "daily":
        if now.date() > last_dt.date() and (now.hour, now.minute) >= (job["hour"], job["minute"]):
            return True
        if (now - last_dt) >= timedelta(hours=36):
            return True
        return False

    if sched == "weekly":
        now_yw = now.isocalendar()[:2]
        last_yw = last_dt.isocalendar()[:2]
        if now_yw != last_yw and (now.weekday(), now.hour, now.minute) >= (job["weekday"], job["hour"], job["minute"]):
            return True
        if (now - last_dt) >= timedelta(days=8):
            return True
        return False

    if sched == "monthly":
        now_ym = (now.year, now.month)
        last_ym = (last_dt.year, last_dt.month)
        if now_ym != last_ym and (now.day, now.hour, now.minute) >= (job["day"], job["hour"], job["minute"]):
            return True
        return False

    return False


def run_job(job: Dict[str, Any], log_dir: str) -> Tuple[bool, str]:
    if job["cmd"][0] not in ("sh", "bash"):
        script_path = job["cmd"][1]
        if not os.path.exists(script_path):
            if job.get("optional"):
                return True, "optional script not present, skipped"
            return False, f"Skript nicht gefunden: {script_path}"

    env = os.environ.copy()
    if "env" in job:
        env.update(job["env"])

    log_path = os.path.join(log_dir, f"{job['id']}.log")
    try:
        proc = subprocess.run(
            job["cmd"],
            cwd=REPO_ROOT,
            env=env,
            timeout=job["timeout"],
            capture_output=True,
            text=True,
            **_win_no_window_kwargs(),
        )
        with open(log_path, "a", encoding="utf-8") as lf:
            lf.write(f"\n=== {datetime.now().isoformat()} (rc={proc.returncode}) ===\n")
            if proc.stdout:
                out_text = proc.stdout
                if len(out_text) > 4000:
                    lf.write(out_text[:2000] + "\n...[Output gekürzt]...\n" + out_text[-2000:])
                else:
                    lf.write(out_text)
            if proc.stderr:
                err_text = proc.stderr
                if len(err_text) > 2000:
                    lf.write("\n[STDERR]\n" + err_text[:1000] + "\n...[STDERR gekürzt]...\n" + err_text[-1000:])
                else:
                    lf.write("\n[STDERR]\n" + err_text)

        if proc.returncode != 0:
            err_tail = (proc.stderr or proc.stdout or "").strip()[-400:]
            return False, f"Exit-Code {proc.returncode}: {err_tail}"
        return True, "ok"
    except subprocess.TimeoutExpired:
        return False, f"Timeout nach {job['timeout']}s überschritten"
    except Exception as e:
        return False, f"Ausführungsfehler: {e}"


def _run_git_snapshot() -> int:
    """Führt den täglichen Git-Auto-Snapshot OS-unabhängig ohne Shell-Aufruf aus."""
    if not os.path.isdir(os.path.join(REPO_ROOT, ".git")):
        return 0
    kw = _win_no_window_kwargs()
    subprocess.run(["git", "add", "-u"], cwd=REPO_ROOT, capture_output=True, text=True, check=False, **kw)
    candidates = [
        os.path.join(".agents", "hooks.json"),
        os.path.join("00_MEMORY", "DYNAMIC_STATE.md"),
        os.path.join("00_MEMORY", "STYLE_AND_GUARDRAILS.md"),
    ]
    scripts_dir = os.path.join(REPO_ROOT, "scripts")
    if os.path.isdir(scripts_dir):
        for name in os.listdir(scripts_dir):
            if name.endswith(".py"):
                candidates.append(os.path.join("scripts", name))
    existing = [p for p in candidates if os.path.exists(os.path.join(REPO_ROOT, p))]
    if existing:
        subprocess.run(["git", "add", "--", *existing], cwd=REPO_ROOT, capture_output=True, text=True, check=False, **kw)

    diff_proc = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=REPO_ROOT, capture_output=True, check=False, **kw)
    if diff_proc.returncode != 0:
        stamp = datetime.now().strftime("%Y-%m-%d_%H:%M")
        commit_proc = subprocess.run(
            ["git", "commit", "-m", f"auto-snapshot: {stamp}"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
            **kw,
        )
        return commit_proc.returncode
    return 0


def _parse_semver(v: str) -> Tuple[int, ...]:
    try:
        return tuple(int(p) for p in v.strip().lstrip("v").split("."))
    except Exception:
        return (0,)


def _check_groundsole_update() -> int:
    """Prüft wöchentlich bei Instanzen (nicht im Upstream-Labor), ob ein Groundsole-Update vorliegt."""
    if os.path.isdir(os.path.join(REPO_ROOT, "00_FRAMEWORK")):
        return 0
    cfg_path = os.path.join(MEMORY_DIR, "instance_config.json")
    if os.path.exists(cfg_path):
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                if json.load(f).get("skip_update_check"):
                    return 0
        except Exception:
            pass

    local_ver_file = os.path.join(REPO_ROOT, "version.json")
    if not os.path.exists(local_ver_file):
        return 0
    try:
        with open(local_ver_file, "r", encoding="utf-8") as f:
            local_data = json.load(f)
        local_ver = str(local_data.get("installed_version") or local_data.get("version") or "0.0.0")
    except Exception:
        return 0

    import urllib.request
    url = "https://raw.githubusercontent.com/gentlemani85/groundsole/main/version.json"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Groundsole-Heartbeat"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            remote_data = json.loads(resp.read().decode("utf-8"))
        remote_ver = str(remote_data.get("version") or "0.0.0")
    except Exception:
        return 0

    if _parse_semver(remote_ver) > _parse_semver(local_ver):
        sync_auto_alert(
            "auto_groundsole_update.md",
            (
                f"**Neues Groundsole-Update verfügbar: `v{remote_ver}` (aktuell: `v{local_ver}`)**\n"
                f"- Repository: {remote_data.get('repository', 'https://github.com/gentlemani85/groundsole')}\n"
                f"- Hinweis: Nach `UPGRADE.md` aktualisieren und anschließend `scripts/verify_upgrade.py` ausführen."
            ),
            dry_run=False,
        )
    else:
        sync_auto_alert("auto_groundsole_update.md", None, dry_run=False)
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Zentraler Groundsole Heartbeat")
    parser.add_argument("--dry-run", action="store_true", help="Nur anzeigen, was fällig wäre")
    parser.add_argument("--check-only", action="store_true", help="Nur Umgebungs- und Überlebensprüfungen ausführen")
    parser.add_argument("--git-snapshot", action="store_true", help="Nur täglichen Git-Auto-Snapshot ausführen")
    parser.add_argument("--check-groundsole-update", action="store_true", help="Wöchentliche Prüfung auf neue Groundsole-Version")
    args = parser.parse_args()

    if args.git_snapshot:
        sys.exit(_run_git_snapshot())
    if args.check_groundsole_update:
        sys.exit(_check_groundsole_update())

    lock_fp = open(LOCK_FILE, "w")
    if fcntl is not None:
        try:
            fcntl.flock(lock_fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if args.dry_run:
                print("Heartbeat läuft bereits (Lock aktiv).")
            lock_fp.close()
            return

    try:
        now = datetime.now()
        state = load_state()
        log_dir = get_log_dir()

        new_alerts = run_environment_checks(dry_run=args.dry_run)
        if args.dry_run:
            print(f"[DRY-RUN] Umgebungs-Checks abgeschlossen. Neue Alerts: {new_alerts}")

        if not args.check_only:
            jobs = build_jobs()
            for job in jobs:
                jid = job["id"]
                jstate = state["jobs"].setdefault(jid, {})
                due = is_job_due(job, jstate, now)

                if args.dry_run:
                    print(f"[DRY-RUN] Job {jid:22s} | fällig={due} | last_success={jstate.get('last_success')}")
                    continue

                if not due:
                    continue

                jstate["last_attempt"] = now.isoformat()
                ok, msg = run_job(job, log_dir)
                alert_name = f"auto_job_{jid}.md"

                if ok:
                    jstate["last_success"] = datetime.now().isoformat()
                    jstate["last_status"] = "ok"
                    sync_auto_alert(alert_name, None, dry_run=False)
                else:
                    jstate["last_status"] = f"error: {msg}"
                    alert_text = (
                        f"**Hintergrund-Job `{jid}` fehlgeschlagen**\n"
                        f"- Zeitpunkt: {datetime.now().isoformat(timespec='seconds')}\n"
                        f"- Fehler: {msg}\n"
                        f"- Log: `{os.path.join(log_dir, jid + '.log')}`"
                    )
                    _, newly_created = sync_auto_alert(alert_name, alert_text, dry_run=False)
                    if newly_created:
                        new_alerts.append(alert_name)

        if not args.dry_run:
            state["last_heartbeat"] = now.isoformat()
            save_state(state)

            if new_alerts:
                notify_desktop(
                    "Groundsole System-Hinweis",
                    f"{len(new_alerts)} neue Meldung(en) in 00_MEMORY/alerts/ ({', '.join(new_alerts)})",
                )
    finally:
        if fcntl is not None:
            try:
                fcntl.flock(lock_fp.fileno(), fcntl.LOCK_UN)
            except Exception:
                pass
        try:
            lock_fp.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
