#!/usr/bin/env python3
"""
scripts/check_cloud_sync.py

OS-unabhängige Prüfung aktiver Cloud-Synchronisationsdienste
(iCloud Drive, Google Drive, OneDrive, Dropbox, Nextcloud, Syncthing).

Erkennt automatisch:
1. Auf welchem Betriebssystem (macOS, Linux, Windows) das System läuft.
2. Welche Sync-Dienste auf diesem System konfiguriert/installiert sind
   und ob der aktuelle Workspace in einem synchronisierten Pfad liegt.
3. Ob die erkannten Sync-Dienste aktiv laufen (Prozess/Daemon) und
   – soweit abfragbar (z. B. iCloud `brctl status`) – aktuell synchronisieren.

Exit-Codes:
  0 = Alle konfigurierten Sync-Dienste laufen fehlerfrei (oder keiner konfiguriert)
  1 = Mindestens ein konfigurierter Sync-Dienst läuft nicht oder meldet Störung
"""

import argparse
import glob
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional

def find_workspace_root() -> Path:
    cur = Path(__file__).resolve().parent
    for _ in range(5):
        if (cur / "00_MEMORY").is_dir():
            return cur
        if cur.parent == cur:
            break
        cur = cur.parent
    if (Path.cwd() / "00_MEMORY").is_dir():
        return Path.cwd().resolve()
    return Path(__file__).resolve().parent.parent


REPO_ROOT = find_workspace_root()
MAX_SYNC_STALE_HOURS = 48


@dataclass
class ProviderStatus:
    name: str
    configured: bool
    running: bool
    healthy: bool
    covers_workspace: bool
    detail: str


def _is_subpath(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except Exception:
        return False


def _pgrep(pattern: str, exact: bool = False) -> bool:
    if not shutil.which("pgrep"):
        return False
    flag = "-x" if exact else "-if"
    try:
        res = subprocess.run(
            ["pgrep", flag, pattern],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return res.returncode == 0 and bool(res.stdout.strip())
    except Exception:
        return False


def _windows_process_running(exe_name: str) -> bool:
    try:
        kwargs = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)} if platform.system() == "Windows" else {}
        res = subprocess.run(
            ["tasklist", "/NH", "/FI", f"IMAGENAME eq {exe_name}"],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
            check=False,
            **kwargs,
        )
        return exe_name.lower() in (res.stdout or "").lower()
    except Exception:
        return False


def _systemd_user_active(unit: str) -> bool:
    if not shutil.which("systemctl"):
        return False
    try:
        res = subprocess.run(
            ["systemctl", "--user", "is-active", unit],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return res.returncode == 0 and res.stdout.strip() == "active"
    except Exception:
        return False


def _pid_file_alive(pid_path: Path) -> Optional[bool]:
    if not pid_path.exists():
        return None
    try:
        pid = int(pid_path.read_text(encoding="utf-8").strip())
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except Exception:
        return None


def check_icloud(system: str) -> Optional[ProviderStatus]:
    home = Path.home()
    if system == "Darwin":
        cloud_docs = home / "Library" / "Mobile Documents" / "com~apple~CloudDocs"
        if not cloud_docs.exists():
            return None

        covers = _is_subpath(REPO_ROOT, home / "Library" / "Mobile Documents")
        for folder in ("Documents", "Desktop"):
            cloud_sub = cloud_docs / folder
            local_sub = home / folder
            if cloud_sub.exists() and _is_subpath(REPO_ROOT, local_sub):
                covers = True

        bird_ok = _pgrep("bird", exact=True)
        cloudd_ok = _pgrep("cloudd", exact=True)
        running = bird_ok and cloudd_ok

        detail_parts: List[str] = []
        healthy = running
        if not running:
            detail_parts.append(f"Daemon fehlt (bird={bird_ok}, cloudd={cloudd_ok})")

        if shutil.which("brctl"):
            try:
                res = subprocess.run(
                    ["brctl", "status"],
                    capture_output=True,
                    text=True,
                    timeout=10,
                    check=False,
                )
                if res.returncode != 0:
                    healthy = False
                    detail_parts.append(f"brctl status Fehler (rc={res.returncode})")
                else:
                    lines = res.stdout.splitlines()
                    fg_line = next(
                        (
                            ln
                            for ln in lines
                            if "foreground" in ln and ("CloudDocs" in ln or "c{1}m.a{3}e.C{7}s" in ln)
                        ),
                        "",
                    ) or next(
                        (ln for ln in lines if "foreground" in ln),
                        "",
                    )
                    if "logged-out" in fg_line.lower() or "disabled" in fg_line.lower():
                        healthy = False
                        detail_parts.append("iCloud abgemeldet/deaktiviert")

                    m = re.search(r"last-sync:(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})", fg_line)
                    if m:
                        last_sync = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S")
                        age = datetime.now() - last_sync
                        detail_parts.append(f"letzter Sync {m.group(1)}")
                        if age > timedelta(hours=MAX_SYNC_STALE_HOURS):
                            healthy = False
                            detail_parts.append(f"Sync veraltet ({age.days}d)")
                    elif running:
                        detail_parts.append("Daemon aktiv")
            except Exception as exc:
                detail_parts.append(f"brctl-Abfrage fehlgeschlagen: {exc}")

        return ProviderStatus(
            name="iCloud Drive",
            configured=True,
            running=running,
            healthy=healthy,
            covers_workspace=covers,
            detail=", ".join(detail_parts) or "aktiv",
        )

    if system == "Windows":
        local_app = Path(os.environ.get("LOCALAPPDATA", ""))
        pkg_matches = list((local_app / "Packages").glob("AppleInc.iCloud_*")) if (local_app / "Packages").exists() else []
        icloud_drive_dir = home / "iCloudDrive"
        if not pkg_matches and not icloud_drive_dir.exists():
            return None
        running = _windows_process_running("iCloudDrive.exe") or _windows_process_running("iCloudServices.exe")
        covers = icloud_drive_dir.exists() and _is_subpath(REPO_ROOT, icloud_drive_dir)
        return ProviderStatus(
            name="iCloud Drive",
            configured=True,
            running=running,
            healthy=running,
            covers_workspace=covers,
            detail="Prozess aktiv" if running else "iCloudDrive.exe läuft nicht",
        )

    return None


def check_google_drive(system: str) -> Optional[ProviderStatus]:
    home = Path.home()
    if system == "Darwin":
        mounts = [Path(p) for p in glob.glob(str(home / "Library" / "CloudStorage" / "GoogleDrive-*"))]
        drivefs = home / "Library" / "Application Support" / "Google" / "DriveFS"
        configured = bool(mounts) or (drivefs.exists() and any(p.is_dir() and p.name.isdigit() for p in drivefs.iterdir()))
        if not configured:
            return None
        running = _pgrep("Google Drive")
        covers = any(_is_subpath(REPO_ROOT, m) for m in mounts)
        return ProviderStatus(
            name="Google Drive",
            configured=True,
            running=running,
            healthy=running,
            covers_workspace=covers,
            detail="Prozess aktiv" if running else "Google Drive läuft nicht",
        )

    if system == "Windows":
        drivefs = Path(os.environ.get("LOCALAPPDATA", "")) / "Google" / "DriveFS"
        if not drivefs.exists():
            return None
        running = _windows_process_running("GoogleDriveFS.exe")
        covers = "googledrive" in str(REPO_ROOT).lower()
        return ProviderStatus(
            name="Google Drive",
            configured=True,
            running=running,
            healthy=running,
            covers_workspace=covers,
            detail="GoogleDriveFS.exe aktiv" if running else "GoogleDriveFS.exe läuft nicht",
        )

    if system == "Linux":
        insync_cfg = home / ".config" / "Insync"
        gdfuse_cfg = home / ".gdfuse"
        if insync_cfg.exists():
            running = _pgrep("insync", exact=True)
            return ProviderStatus(
                name="Google Drive (Insync)",
                configured=True,
                running=running,
                healthy=running,
                covers_workspace="drive" in str(REPO_ROOT).lower(),
                detail="Insync aktiv" if running else "Insync läuft nicht",
            )
        if gdfuse_cfg.exists():
            running = _pgrep("google-drive-ocamlfuse", exact=True)
            return ProviderStatus(
                name="Google Drive (ocamlfuse)",
                configured=True,
                running=running,
                healthy=running,
                covers_workspace=False,
                detail="Mount aktiv" if running else "google-drive-ocamlfuse läuft nicht",
            )

    return None


def check_onedrive(system: str) -> Optional[ProviderStatus]:
    home = Path.home()
    if system == "Darwin":
        mounts = [Path(p) for p in glob.glob(str(home / "Library" / "CloudStorage" / "OneDrive-*"))]
        mounts += [Path(p) for p in glob.glob(str(home / "OneDrive*")) if Path(p).is_dir()]
        if not mounts:
            return None
        running = _pgrep("OneDrive")
        covers = any(_is_subpath(REPO_ROOT, m) for m in mounts)
        return ProviderStatus(
            name="OneDrive",
            configured=True,
            running=running,
            healthy=running,
            covers_workspace=covers,
            detail="Prozess aktiv" if running else "OneDrive läuft nicht",
        )

    if system == "Windows":
        exe = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "OneDrive" / "OneDrive.exe"
        mounts = [Path(p) for p in glob.glob(str(home / "OneDrive*")) if Path(p).is_dir()]
        env_od = os.environ.get("OneDrive")
        if env_od and Path(env_od).is_dir():
            mounts.append(Path(env_od))
        if not exe.exists() or not mounts:
            return None
        running = _windows_process_running("OneDrive.exe")
        covers = any(_is_subpath(REPO_ROOT, m) for m in mounts)
        return ProviderStatus(
            name="OneDrive",
            configured=True,
            running=running,
            healthy=running,
            covers_workspace=covers,
            detail="OneDrive.exe aktiv" if running else "OneDrive.exe läuft nicht",
        )

    if system == "Linux":
        cfg = home / ".config" / "onedrive"
        if not cfg.exists():
            return None
        running = _pgrep("onedrive", exact=True) or _systemd_user_active("onedrive")
        od_dir = home / "OneDrive"
        covers = od_dir.exists() and _is_subpath(REPO_ROOT, od_dir)
        return ProviderStatus(
            name="OneDrive",
            configured=True,
            running=running,
            healthy=running,
            covers_workspace=covers,
            detail="Daemon/Service aktiv" if running else "onedrive läuft nicht",
        )

    return None


def check_dropbox(system: str) -> Optional[ProviderStatus]:
    home = Path.home()
    if system in ("Darwin", "Linux"):
        info = home / ".dropbox" / "info.json"
        cloud_mount = home / "Library" / "CloudStorage" / "Dropbox"
        if not info.exists() and not cloud_mount.exists():
            return None
        pid_alive = _pid_file_alive(home / ".dropbox" / "dropbox.pid")
        running = pid_alive if pid_alive is not None else _pgrep("Dropbox" if system == "Darwin" else "dropbox")
        mounts = [p for p in (cloud_mount, home / "Dropbox") if p.exists()]
        covers = any(_is_subpath(REPO_ROOT, m) for m in mounts)
        return ProviderStatus(
            name="Dropbox",
            configured=True,
            running=running,
            healthy=running,
            covers_workspace=covers,
            detail="Daemon aktiv" if running else "Dropbox läuft nicht",
        )

    if system == "Windows":
        app = Path(os.environ.get("APPDATA", "")) / "Dropbox" / "info.json"
        local_app = Path(os.environ.get("LOCALAPPDATA", "")) / "Dropbox" / "info.json"
        if not app.exists() and not local_app.exists():
            return None
        running = _windows_process_running("Dropbox.exe")
        db_dir = home / "Dropbox"
        covers = db_dir.exists() and _is_subpath(REPO_ROOT, db_dir)
        return ProviderStatus(
            name="Dropbox",
            configured=True,
            running=running,
            healthy=running,
            covers_workspace=covers,
            detail="Dropbox.exe aktiv" if running else "Dropbox.exe läuft nicht",
        )

    return None


def check_nextcloud(system: str) -> Optional[ProviderStatus]:
    home = Path.home()
    if system == "Linux":
        cfg = home / ".config" / "Nextcloud" / "nextcloud.cfg"
    elif system == "Darwin":
        cfg = home / "Library" / "Preferences" / "Nextcloud" / "nextcloud.cfg"
    elif system == "Windows":
        cfg = Path(os.environ.get("APPDATA", "")) / "Nextcloud" / "nextcloud.cfg"
    else:
        return None

    if not cfg.exists():
        return None

    running = (
        _windows_process_running("nextcloud.exe")
        if system == "Windows"
        else _pgrep("nextcloud")
    )
    nc_dir = home / "Nextcloud"
    covers = nc_dir.exists() and _is_subpath(REPO_ROOT, nc_dir)
    return ProviderStatus(
        name="Nextcloud",
        configured=True,
        running=running,
        healthy=running,
        covers_workspace=covers,
        detail="Client aktiv" if running else "Nextcloud läuft nicht",
    )


def check_syncthing(system: str) -> Optional[ProviderStatus]:
    home = Path.home()
    if system == "Linux":
        cfg = home / ".config" / "syncthing" / "config.xml"
    elif system == "Darwin":
        cfg = home / "Library" / "Application Support" / "Syncthing" / "config.xml"
    elif system == "Windows":
        cfg = Path(os.environ.get("LOCALAPPDATA", "")) / "Syncthing" / "config.xml"
    else:
        return None

    if not cfg.exists():
        return None

    if system == "Windows":
        running = _windows_process_running("syncthing.exe")
    else:
        running = _pgrep("syncthing", exact=True) or _systemd_user_active("syncthing")

    return ProviderStatus(
        name="Syncthing",
        configured=True,
        running=running,
        healthy=running,
        covers_workspace=False,
        detail="Daemon aktiv" if running else "Syncthing läuft nicht",
    )


def collect_statuses() -> List[ProviderStatus]:
    system = platform.system()
    checkers = [
        check_icloud,
        check_google_drive,
        check_onedrive,
        check_dropbox,
        check_nextcloud,
        check_syncthing,
    ]
    results: List[ProviderStatus] = []
    for fn in checkers:
        res = fn(system)
        if res is not None:
            results.append(res)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Prüft aktive Cloud-Synchronisationsdienste")
    parser.add_argument("--status", action="store_true", help="Ausführlichen Status ausgeben")
    parser.add_argument("--json", action="store_true", help="JSON-Ausgabe")
    args = parser.parse_args()

    system = platform.system()
    statuses = collect_statuses()
    unhealthy = [s for s in statuses if not s.healthy]

    if args.json:
        payload = {
            "os": system,
            "workspace": str(REPO_ROOT),
            "providers": [asdict(s) for s in statuses],
            "ok": len(unhealthy) == 0,
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0 if args.status or not unhealthy else 1

    if not statuses:
        print(f"ℹ️  OS={system}: Kein lokaler Cloud-Sync-Client (iCloud/GDrive/OneDrive/Dropbox/Nextcloud/Syncthing) konfiguriert.")
        return 0

    for s in statuses:
        icon = "✅" if s.healthy else "🚨"
        ws_tag = " [Workspace abgedeckt]" if s.covers_workspace else ""
        print(f"{icon} {s.name}: {s.detail}{ws_tag}")

    if unhealthy:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
