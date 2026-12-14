#!/usr/bin/env python3
"""
scripts/relay_bridge.py

Asynchroner, multi-peer Koprozessor-Briefkasten (Groundsole Relay).
Ermöglicht den strukturierten Nachrichtenaustausch zwischen beliebigen
Groundsole-Instanzen über geteilte Sync-Ordner (iCloud, Google Drive,
OneDrive, Syncthing) pro Kontakt (Peer).

- `send`: Schreibt atomar (.tmp -> .md) in `to_<peer>/` inkl. 30-Min-Rate-Limit.
- `poll`: Holt neue Nachrichten aus `to_<self_id>/`, archiviert in `processed/`
          und weckt lokal Antigravity via ConversationService (oder fällt auf
          `00_MEMORY/alerts/` zurück).
"""

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple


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
CONFIG_FILE = os.path.join(MEMORY_DIR, "instance_config.json")
ALERTS_DIR = os.path.join(MEMORY_DIR, "alerts")
STATE_DIR = os.path.join(MEMORY_DIR, "state")
RELAY_STATE_FILE = os.path.join(STATE_DIR, "relay_state.json")
LS_STATE_FILE = os.path.join(STATE_DIR, "antigravity_ls.json")


def load_relay_config() -> Dict[str, Any]:
    if not os.path.exists(CONFIG_FILE):
        return {}
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("relay") or {}
    except Exception:
        return {}


def load_relay_state() -> Dict[str, Any]:
    if os.path.exists(RELAY_STATE_FILE):
        try:
            with open(RELAY_STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"last_sent": {}}


def save_relay_state(state: Dict[str, Any]) -> None:
    os.makedirs(STATE_DIR, exist_ok=True)
    tmp = RELAY_STATE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)
    os.replace(tmp, RELAY_STATE_FILE)


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", text.strip().lower()).strip("_")
    return slug[:40] or "message"


def _resolve_peer_dir(peer_cfg: Any) -> Optional[str]:
    if isinstance(peer_cfg, dict):
        raw = peer_cfg.get("shared_dir", "")
    elif isinstance(peer_cfg, str):
        raw = peer_cfg
    else:
        return None
    if not raw:
        return None
    expanded = os.path.expanduser(raw)
    if not os.path.isabs(expanded):
        expanded = os.path.join(REPO_ROOT, expanded)
    return os.path.abspath(expanded)


def _is_cloud_synced_path(path: str) -> Tuple[bool, str]:
    """Prüft heuristisch, ob ein Pfad in einem bekannten Cloud-Sync-Verzeichnis liegt."""
    real_norm = os.path.realpath(path).replace("\\", "/").lower()
    markers = [
        ("com~apple~clouddocs", "iCloud Drive"),
        ("iclouddrive", "iCloud Drive"),
        ("onedrive", "OneDrive"),
        ("google drive", "Google Drive"),
        ("googledrive", "Google Drive"),
        ("my drive", "Google Drive"),
        ("meine ablage", "Google Drive"),
        ("dropbox", "Dropbox"),
        ("nextcloud", "Nextcloud"),
        ("syncthing", "Syncthing"),
    ]
    for marker, label in markers:
        if marker in real_norm:
            return True, label
    home_norm = os.path.expanduser("~").replace("\\", "/").lower().rstrip("/")
    for mac_sub in ("/documents/", "/desktop/"):
        if real_norm.startswith(home_norm + mac_sub):
            return True, "iCloud/Dokumente (prüfen ob Sync aktiv)"
    return False, "Kein bekannter Cloud-Sync-Pfad"


def _parse_frontmatter(text: str) -> Tuple[Dict[str, str], str]:
    meta: Dict[str, str] = {}
    if not text.startswith("---"):
        return meta, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return meta, text
    for line in parts[1].splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip().lower()] = v.strip().strip('"').strip("'")
    return meta, parts[2].strip()


def save_antigravity_ls_state() -> bool:
    """Sichert Adresse/CSRF-Token des Antigravity Language Servers aus der Shell-Umgebung."""
    addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
    token = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    if not addr or not token:
        return False
    try:
        os.makedirs(STATE_DIR, exist_ok=True)
        env_pid = os.environ.get("ANTIGRAVITY_PROJECT_ID", "").strip()
        if env_pid == "outside-of-project":
            env_pid = ""
        existing_pid = ""
        if not env_pid and os.path.exists(LS_STATE_FILE):
            try:
                with open(LS_STATE_FILE, "r", encoding="utf-8") as ef:
                    old = json.load(ef)
                cand = (old.get("project_id") or "").strip()
                if cand and cand != "outside-of-project":
                    existing_pid = cand
            except Exception:
                pass
        data = {
            "address": addr,
            "csrf_token": token,
            "project_id": env_pid or existing_pid,
        }
        tmp = LS_STATE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        if os.name == "posix":
            os.chmod(tmp, 0o600)
        os.replace(tmp, LS_STATE_FILE)
        return True
    except Exception:
        return False


def _notify_desktop(title: str, message: str) -> None:
    """Sendet eine native Desktop-Benachrichtigung bei Relay-Fallback (macOS / Linux)."""
    system = platform.system()
    short_msg = message.replace('"', "'").replace("\n", " ")[:200]
    short_title = title.replace('"', "'")[:80]
    try:
        if system == "Darwin":
            script = f'display notification "{short_msg}" with title "{short_title}"'
            subprocess.run(["osascript", "-e", script], timeout=5, capture_output=True)
        elif system == "Linux" and shutil.which("notify-send"):
            subprocess.run(["notify-send", short_title, short_msg], timeout=5, capture_output=True)
    except Exception:
        pass


def try_wake_antigravity(alert_filename: str, sender: str, subject: str, model: str = "flash") -> Tuple[bool, str]:
    """Versucht lokal über ConversationService einen vorbereiteten Chat anzulegen."""
    if not os.path.exists(LS_STATE_FILE):
        return False, "antigravity_ls.json fehlt"
    try:
        with open(LS_STATE_FILE, "r", encoding="utf-8") as f:
            ls = json.load(f)
    except Exception as e:
        return False, f"antigravity_ls.json nicht lesbar: {e}"

    addr = (ls.get("address") or "").strip()
    token = (ls.get("csrf_token") or "").strip()
    cfg = load_relay_config()
    cfg_pid = (cfg.get("antigravity_project_id") or "").strip()
    ls_pid = (ls.get("project_id") or "").strip()
    if ls_pid == "outside-of-project":
        ls_pid = ""
    project_id = cfg_pid or ls_pid
    if not addr or not token:
        return False, "Adresse oder CSRF-Token fehlt"

    url = f"http://{addr}/product.v1.ConversationService/CreateConversation"
    prompt_text = (
        f"Neue Relay-Nachricht von `{sender}` in `00_MEMORY/alerts/{alert_filename}`.\n"
        f"Lies sie, übersetze sie in unsere lokale Denkwelt/Sprache und bereite eine kompakte "
        f"Zusammenfassung sowie einen Antwort- oder Aktionsvorschlag vor. "
        f"Führe in Phase 1 keine Code-Änderungen oder Git-Pushes ohne ausdrückliche Freigabe durch."
    )
    payload: Dict[str, Any] = {
        "title": f"Relay von {sender}: {subject}"[:120],
        "model": model or "flash",
        "tags": ["relay"],
        "prompt": [{"text": prompt_text}],
    }
    if project_id:
        payload["projectId"] = project_id

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            "x-antigravity-csrf-token": token,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=3.0) as resp:
            if 200 <= resp.status < 300:
                return True, f"HTTP {resp.status}"
            return False, f"HTTP {resp.status}"
    except (urllib.error.URLError, TimeoutError, Exception) as e:
        return False, str(e)


def cmd_send(peer: str, subject: str, body: str) -> int:
    cfg = load_relay_config()
    if not cfg.get("enabled"):
        print("Relay ist in 00_MEMORY/instance_config.json nicht aktiviert (relay.enabled=false).")
        return 1

    self_id = (cfg.get("self_id") or "").strip()
    peers = cfg.get("peers") or {}
    if not self_id or peer not in peers:
        print(f"Unbekannter Peer '{peer}' oder fehlende self_id in instance_config.json.")
        return 1

    shared_dir = _resolve_peer_dir(peers[peer])
    if not shared_dir:
        print(f"Kein shared_dir für Peer '{peer}' konfiguriert.")
        return 1

    rate_limit = int(cfg.get("rate_limit_minutes", 30))
    state = load_relay_state()
    last_iso = (state.get("last_sent") or {}).get(peer)
    now = datetime.now()
    if last_iso and rate_limit > 0:
        try:
            last_dt = datetime.fromisoformat(last_iso)
            remaining = timedelta(minutes=rate_limit) - (now - last_dt)
            if remaining.total_seconds() > 0:
                mins = int(remaining.total_seconds() // 60) + 1
                print(f"Rate-Limit aktiv für '{peer}': noch ca. {mins} Min. warten (Limit: {rate_limit} Min.).")
                return 2
        except Exception:
            pass

    outbox = os.path.join(shared_dir, f"to_{peer}")
    os.makedirs(outbox, exist_ok=True)
    fname = f"{now.strftime('%Y%m%d_%H%M%S')}_{self_id}_{_slugify(subject)}.md"
    tmp_path = os.path.join(outbox, fname + ".tmp")
    final_path = os.path.join(outbox, fname)

    content = (
        f"---\n"
        f"from: {self_id}\n"
        f"to: {peer}\n"
        f"subject: {subject}\n"
        f"timestamp: {now.isoformat(timespec='seconds')}\n"
        f"mode: triage_only\n"
        f"---\n\n"
        f"{body.strip()}\n"
    )
    with open(tmp_path, "w", encoding="utf-8") as f:
        f.write(content)
    os.replace(tmp_path, final_path)

    state.setdefault("last_sent", {})[peer] = now.isoformat(timespec="seconds")
    save_relay_state(state)
    print(f"Relay-Nachricht gesendet: {final_path}")
    return 0


def cmd_poll() -> int:
    cfg = load_relay_config()
    if not cfg.get("enabled"):
        return 0

    self_id = (cfg.get("self_id") or "").strip()
    peers = cfg.get("peers") or {}
    if not self_id or not isinstance(peers, dict):
        return 0

    auto_wake = bool(cfg.get("auto_wake_antigravity", True))
    model = str(cfg.get("model", "flash"))
    os.makedirs(ALERTS_DIR, exist_ok=True)

    seen_dirs: List[str] = []
    received_count = 0

    for peer_id, peer_cfg in peers.items():
        shared_dir = _resolve_peer_dir(peer_cfg)
        if not shared_dir or shared_dir in seen_dirs:
            continue
        seen_dirs.append(shared_dir)

        inbox = os.path.join(shared_dir, f"to_{self_id}")
        os.makedirs(shared_dir, exist_ok=True)
        hs_file = os.path.join(shared_dir, f"handshake_{self_id}.json")
        if not os.path.exists(hs_file):
            try:
                with open(hs_file, "w", encoding="utf-8") as hf:
                    json.dump({"peer": self_id, "updated_at": datetime.now().isoformat(timespec="seconds")}, hf)
            except Exception:
                pass
        if not os.path.isdir(inbox):
            continue

        processed_dir = os.path.join(shared_dir, "processed", self_id)
        os.makedirs(processed_dir, exist_ok=True)

        files = sorted(
            f
            for f in os.listdir(inbox)
            if f.endswith(".md") and not f.startswith(".") and not f.endswith(".icloud")
        )
        for fname in files:
            src = os.path.join(inbox, fname)
            if not os.path.isfile(src):
                continue
            try:
                with open(src, "r", encoding="utf-8", errors="replace") as f:
                    raw = f.read()
                meta, _ = _parse_frontmatter(raw)
                sender = meta.get("from") or peer_id
                subject = meta.get("subject") or fname

                alert_name = f"relay_{fname}"
                alert_path = os.path.join(ALERTS_DIR, alert_name)
                with open(alert_path, "w", encoding="utf-8") as af:
                    af.write(raw)

                dst = os.path.join(processed_dir, fname)
                shutil.move(src, dst)
                received_count += 1

                if auto_wake:
                    woke, detail = try_wake_antigravity(alert_name, sender, subject, model=model)
                    status = "Antigravity geweckt" if woke else f"Fallback Alert ({detail})"
                    if not woke:
                        _notify_desktop(f"Relay von {sender}", subject)
                    print(f"[Relay] {fname} von {sender} -> {status}")
                else:
                    _notify_desktop(f"Relay von {sender}", subject)
                    print(f"[Relay] {fname} von {sender} -> in 00_MEMORY/alerts/ abgelegt")
            except Exception as e:
                print(f"[Relay] Fehler bei {fname}: {e}", file=sys.stderr)

    return 0


def cmd_status() -> int:
    cfg = load_relay_config()
    if not cfg.get("enabled"):
        print("Relay: deaktiviert (relay.enabled=false in 00_MEMORY/instance_config.json)")
        return 0
    self_id = (cfg.get("self_id") or "").strip()
    peers = cfg.get("peers") or {}
    print(f"Relay aktiv als '{self_id}' (Rate-Limit: {cfg.get('rate_limit_minutes', 30)} Min.)")
    for peer_id, peer_cfg in peers.items():
        shared_dir = _resolve_peer_dir(peer_cfg)
        if not shared_dir:
            print(f"  - {peer_id}: FEHLER (kein shared_dir)")
            continue
        exists = os.path.isdir(shared_dir)
        synced, provider = _is_cloud_synced_path(shared_dir)
        hs_peer = os.path.exists(os.path.join(shared_dir, f"handshake_{peer_id}.json"))
        processed_seen = os.path.isdir(os.path.join(shared_dir, "processed", self_id)) and bool(
            os.listdir(os.path.join(shared_dir, "processed", self_id))
        )
        verified = hs_peer or processed_seen
        print(
            f"  - {peer_id}: dir={'OK' if exists else 'FEHLT'} | "
            f"sync={'OK (' + provider + ')' if synced else 'WARNUNG (' + provider + ')'} | "
            f"handshake={'VERIFIED' if verified else 'UNVERIFIED (noch kein Sync-Kontakt vom Peer)'} | "
            f"pfad={shared_dir}"
        )
    return 0


def main() -> None:
    save_antigravity_ls_state()
    parser = argparse.ArgumentParser(description="Groundsole Multi-Peer Relay Bridge")
    sub = parser.add_subparsers(dest="action", required=True)

    p_send = sub.add_parser("send", help="Nachricht an einen Peer senden")
    p_send.add_argument("--to", required=True, help="Ziel-Peer-ID aus instance_config.json")
    p_send.add_argument("--subject", required=True, help="Kurzer Betreff")
    p_send.add_argument("--body", help="Nachrichtentext")
    p_send.add_argument("--file", help="Alternativ Pfad zu einer Markdown-Datei")

    sub.add_parser("poll", help="Posteingänge aller konfigurierten Peers prüfen")
    sub.add_parser("status", help="Sync-Pfad und Handshake-Status aller Peers prüfen")

    args = parser.parse_args()
    if args.action == "send":
        body = args.body or ""
        if args.file:
            with open(args.file, "r", encoding="utf-8") as f:
                body = f.read()
        if not body.strip():
            print("Fehler: --body oder --file erforderlich.", file=sys.stderr)
            sys.exit(1)
        sys.exit(cmd_send(args.to, args.subject, body))
    elif args.action == "poll":
        sys.exit(cmd_poll())
    elif args.action == "status":
        sys.exit(cmd_status())


if __name__ == "__main__":
    main()
