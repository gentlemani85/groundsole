#!/usr/bin/env python3
"""
Groundsole Context-Filter MCP Server (Prinzip 16 / Prinzip 14)
Standardisiertes JSON-RPC 2.0 Interface über stdio.
Fängt schwere Tool-Ausgaben (Terminal-Logs, Tests, Webabrufe) ab, puffert sie lokal
in einer temporären SQLite-FTS5-Datenbank (groundsole_ctx_cache.db) und gibt
dem Modell nur relevante Signale und Treffer zurück.

Inspiriert durch das Architektur-Muster von mksglu/context-mode,
eigenständig, OS-unabhängig und autark implementiert für Groundsole.
"""

import sys
import os
import json
import sqlite3
import subprocess
import uuid
import re
import urllib.request
import urllib.error
import time
import tempfile
import ipaddress
import socket
from urllib.parse import urlparse

PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "context-filter"
SERVER_VERSION = "1.2.0"

CACHE_DB_PATH = os.path.join(tempfile.gettempdir(), "groundsole_ctx_cache.db")
DEFAULT_MAX_LINES = 25

_SECRET_PATTERNS = [
    re.compile(r"\bsk-(?:proj-|ant-|live-|test-)?[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._-]{20,}\b"),
]

def redact_secrets(text):
    """Maskiert gängige API-Keys und Tokens deterministisch vor dem Caching."""
    if not text:
        return text
    masked = text
    for pat in _SECRET_PATTERNS:
        masked = pat.sub("[REDACTED_SECRET]", masked)
    return masked

def is_safe_public_url(url):
    """Blockt private/lokale IP-Ziele (SSRF-Schutz) und erzwingt HTTP/HTTPS."""
    try:
        parsed = urlparse(url)
    except Exception:
        return False, "Ungültige URL"
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False, "Nur http:// und https:// URLs mit gültigem Hostnamen sind erlaubt"
    host = parsed.hostname.strip().lower()
    if host in ("localhost", "ip6-localhost", "ip6-loopback") or host.endswith(".local"):
        return False, f"Lokaler Host '{host}' ist aus Sicherheitsgründen blockiert"
    try:
        infos = socket.getaddrinfo(host, None)
    except Exception as e:
        return False, f"Host '{host}' konnte nicht aufgelöst werden: {e}"
    for info in infos:
        ip_str = info[4][0].split("%")[0]
        try:
            ip_obj = ipaddress.ip_address(ip_str)
            if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_multicast or ip_obj.is_reserved or ip_obj.is_unspecified:
                return False, f"Private oder reservierte Ziel-IP ({ip_str}) blockiert"
        except ValueError:
            return False, f"Ungültige Ziel-IP ({ip_str})"
    return True, ""

def get_db():
    """Initialisiert oder öffnet die lokale SQLite FTS5 Cache-Datenbank inklusive Migration & 24h-TTL-Cleanup."""
    conn = sqlite3.connect(CACHE_DB_PATH)
    conn.execute("PRAGMA journal_mode = WAL;")
    with conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS executions (
                cache_id TEXT PRIMARY KEY,
                command TEXT,
                cwd TEXT,
                exit_code INTEGER,
                total_lines INTEGER,
                created_at REAL,
                raw_bytes INTEGER DEFAULT 0,
                returned_bytes INTEGER DEFAULT 0
            )
        """)
        cols = {row[1] for row in conn.execute("PRAGMA table_info(executions)").fetchall()}
        if "raw_bytes" not in cols:
            conn.execute("ALTER TABLE executions ADD COLUMN raw_bytes INTEGER DEFAULT 0")
        if "returned_bytes" not in cols:
            conn.execute("ALTER TABLE executions ADD COLUMN returned_bytes INTEGER DEFAULT 0")
        conn.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS execution_lines USING fts5(
                cache_id UNINDEXED,
                line_no UNINDEXED,
                content
            )
        """)
        # Deterministischer 24h-Cache-Cleanup (Headroom-Hygiene)
        cutoff = time.time() - 86400
        cur = conn.cursor()
        cur.execute("SELECT cache_id FROM executions WHERE created_at < ?", (cutoff,))
        old_ids = [r[0] for r in cur.fetchall()]
        if old_ids:
            cur.execute("DELETE FROM executions WHERE created_at < ?", (cutoff,))
            placeholders = ",".join("?" for _ in old_ids)
            cur.execute(f"DELETE FROM execution_lines WHERE cache_id IN ({placeholders})", old_ids)
    return conn

def send_response(response_dict):
    """Schreibt eine JSON-RPC Antwort auf stdout."""
    raw = json.dumps(response_dict, ensure_ascii=False)
    sys.stdout.write(raw + "\n")
    sys.stdout.flush()

def handle_initialize(msg_id, params):
    return {
        "jsonrpc": "2.0",
        "id": msg_id,
        "result": {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {
                "tools": {}
            },
            "serverInfo": {
                "name": SERVER_NAME,
                "version": SERVER_VERSION
            }
        }
    }

def handle_tools_list(msg_id):
    tools = [
        {
            "name": "ctx_execute",
            "description": (
                "Führt einen Shell-Befehl aus und schützt das Kontextfenster vor Token-Überlauf. "
                "Ausgaben unter dem Zeilenlimit werden direkt zurückgegeben. Große Ausgaben werden "
                "in einer lokalen SQLite-FTS5-Tabelle gepuffert und auf Signalzeilen (Errors, Fails, Exit-Code) "
                "oder optionale Suchbegriffe (query) verdichtet."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "Der auszuführende Shell-Befehl."
                    },
                    "cwd": {
                        "type": "string",
                        "description": "Optionales Arbeitsverzeichnis für die Ausführung."
                    },
                    "query": {
                        "type": "string",
                        "description": "Optionaler Suchbegriff, nach dem die Ausgabe gefiltert werden soll."
                    },
                    "max_lines": {
                        "type": "integer",
                        "description": "Maximal ungefiltert erlaubte Zeilen (Standard: 25)."
                    }
                },
                "required": ["command"]
            }
        },
        {
            "name": "ctx_inspect_lines",
            "description": (
                "Ruft exakte Zeilenbereiche eines zuvor gepufferten Befehlsergebnisses ab. "
                "Verwendet die cache_id aus ctx_execute."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "cache_id": {
                        "type": "string",
                        "description": "Die Cache-ID des Befehlslaufs."
                    },
                    "start_line": {
                        "type": "integer",
                        "description": "Erste abzurufende Zeilennummer (1-basiert)."
                    },
                    "end_line": {
                        "type": "integer",
                        "description": "Letzte abzurufende Zeilennummer (1-basiert, inklusive)."
                    }
                },
                "required": ["cache_id", "start_line", "end_line"]
            }
        },
        {
            "name": "ctx_search_output",
            "description": (
                "Durchsucht einen zuvor gepufferten Befehlsausstoß mittels SQLite FTS5 Volltextsuche "
                "und liefert relevante Treffer inklusive Kontextzeilen davor und danach zurück."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "cache_id": {
                        "type": "string",
                        "description": "Die Cache-ID des Laufs."
                    },
                    "query": {
                        "type": "string",
                        "description": "Der Suchbegriff oder die Suchphrase."
                    },
                    "window": {
                        "type": "integer",
                        "description": "Anzahl der Kontextzeilen vor und nach jedem Treffer (Standard: 2)."
                    }
                },
                "required": ["cache_id", "query"]
            }
        },
        {
            "name": "ctx_read_url",
            "description": (
                "Liest eine URL ein, filtert HTML-Tags/Boilerplate deterministisch heraus und liefert "
                "bei großen Seiten nur Abschnitte zurück, die zu einem Suchbegriff passen."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "Die abzurufende HTTP/HTTPS-URL."
                    },
                    "query": {
                        "type": "string",
                        "description": "Optionaler Filterbegriff für den relevanten Textabschnitt."
                    },
                    "max_lines": {
                        "type": "integer",
                        "description": "Maximale Zeilenanzahl vor Filterung (Standard: 30)."
                    }
                },
                "required": ["url"]
            }
        },
        {
            "name": "ctx_batch",
            "description": (
                "Führt mehrere Shell-Befehle nacheinander in einem Aufruf aus, puffert große "
                "Ausgaben in SQLite FTS5 und liefert eine gebündelte Kurzzusammenfassung."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "commands": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Liste der auszuführenden Shell-Befehle."
                    },
                    "cwd": {
                        "type": "string",
                        "description": "Optionales Arbeitsverzeichnis."
                    },
                    "max_lines": {
                        "type": "integer",
                        "description": "Maximal ungefiltert erlaubte Zeilen pro Befehl (Standard: 25)."
                    }
                },
                "required": ["commands"]
            }
        },
        {
            "name": "ctx_stats",
            "description": (
                "Zeigt die deterministische Byte- und Token-Ersparnis aller aktuell im "
                "lokalen Cache gepufferten Aufrufe."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {}
            }
        },
        {
            "name": "ctx_purge",
            "description": (
                "Bereinigt den lokalen SQLite-Puffer gezielt für eine cache_id oder komplett."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "cache_id": {
                        "type": "string",
                        "description": "Optionale Cache-ID; ohne Angabe wird der gesamte Puffer geleert."
                    }
                }
            }
        }
    ]
    return {
        "jsonrpc": "2.0",
        "id": msg_id,
        "result": {"tools": tools}
    }

def compress_json_structure(data, max_items=2, max_str_len=140):
    """
    Kondensiert JSON-Daten deterministisch nach dem Headroom-Pattern:
    - Arrays mit vielen Einträgen werden auf die ersten N Einträge gekürzt + Zusammenfassung des Rests.
    - Übergroße Textfelder werden getrimmt.
    - Gibt eine kompakte, semantisch intakte Vorschau zurück.
    """
    if isinstance(data, list):
        if len(data) <= max_items:
            return [compress_json_structure(item, max_items, max_str_len) for item in data]
        preview = [compress_json_structure(item, max_items, max_str_len) for item in data[:max_items]]
        remaining_count = len(data) - max_items
        sample_keys = []
        if data and isinstance(data[0], dict):
            sample_keys = list(data[0].keys())
        summary_str = f"... [{remaining_count} weitere Elemente mit Schlüsseln: {sample_keys}]" if sample_keys else f"... [{remaining_count} weitere Elemente]"
        preview.append(summary_str)
        return preview
    elif isinstance(data, dict):
        condensed = {}
        for k, v in data.items():
            if isinstance(v, str) and len(v) > max_str_len:
                condensed[k] = v[:max_str_len] + f"... [{len(v) - max_str_len} Zeichen gepuffert]"
            else:
                condensed[k] = compress_json_structure(v, max_items, max_str_len)
        return condensed
    elif isinstance(data, str) and len(data) > max_str_len:
        return data[:max_str_len] + f"... [{len(data) - max_str_len} Zeichen gepuffert]"
    return data

def _format_and_cache_lines(lines, command, cwd, exit_code, query, max_lines, source_label="Befehl", raw_text=None):
    """
    Kern-Dispatcher für Content-Cache-Retrieval (CCR):
    Puffert Rohausgaben vollständig in SQLite FTS5 und liefert entweder:
    a) komprimiertes JSON (Headroom-Pattern, 80-95% Token-Ersparnis), oder
    b) Signal- & Header/Footer-kondensierte Textauszüge.
    """
    total_lines = len(lines)
    if not raw_text:
        raw_text = "\n".join(lines)
    raw_text = redact_secrets(raw_text)
    lines = raw_text.splitlines()
    total_lines = len(lines)
    raw_bytes = len(raw_text.encode("utf-8"))

    # 1. HEADROOM JSON-KOMPRESSIONSPRÜFUNG
    trimmed_text = raw_text.strip()
    is_json = False
    compressed_str = ""
    saving_pct = 0
    if (trimmed_text.startswith("{") and trimmed_text.endswith("}")) or (trimmed_text.startswith("[") and trimmed_text.endswith("]")):
        try:
            parsed_json = json.loads(trimmed_text)
            is_json = True
            # Für strukturierte Zeileninspektion formatieren
            lines = json.dumps(parsed_json, indent=2, ensure_ascii=False).splitlines()
            total_lines = len(lines)
            compressed = compress_json_structure(parsed_json)
            compressed_str = json.dumps(compressed, indent=2, ensure_ascii=False)
            raw_bytes = len(raw_text.encode("utf-8"))
            comp_bytes = len(compressed_str.encode("utf-8"))
            saving_pct = max(0, int((1 - (comp_bytes / max(raw_bytes, 1))) * 100))
        except Exception:
            is_json = False

    # Wenn der Output kurz genug ist und keine spezielle Query gefordert wurde, direkt durchreichen
    if total_lines <= max_lines and not query and len(raw_text) < 1500 and not is_json:
        return {
            "exit_code": exit_code,
            "total_lines": total_lines,
            "filtered": False,
            "output": raw_text if raw_text else "(Keine Ausgabe)"
        }

    # Bei großem Output: Immer in SQLite FTS5 Datenbank sichern
    cache_id = str(uuid.uuid4())[:8]
    conn = get_db()
    with conn:
        conn.execute(
            "INSERT INTO executions (cache_id, command, cwd, exit_code, total_lines, created_at, raw_bytes, returned_bytes) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (cache_id, command, cwd, exit_code, total_lines, time.time(), raw_bytes, 0)
        )
        conn.executemany(
            "INSERT INTO execution_lines (cache_id, line_no, content) VALUES (?, ?, ?)",
            [(cache_id, idx + 1, line) for idx, line in enumerate(lines)]
        )

    if is_json:
        json_output = (
            f"⚡ [Context-Filter CCR: JSON-Kompression aktiviert | {total_lines} Zeilen strukturiert | {saving_pct}% Token-Ersparnis | Cache-ID: {cache_id}]\n"
            f"Kondensierte Struktur:\n{compressed_str}\n\n"
            f"💡 Vollständiges JSON gepuffert. Nutze ctx_inspect_lines(cache_id='{cache_id}', start_line=X, end_line=Y) oder "
            f"ctx_search_output(cache_id='{cache_id}', query='...') für Detailprüfungen."
        )
        ret_bytes = len(json_output.encode("utf-8"))
        with conn:
            conn.execute("UPDATE executions SET returned_bytes = ? WHERE cache_id = ?", (ret_bytes, cache_id))
        return {
            "exit_code": exit_code,
            "total_lines": total_lines,
            "filtered": True,
            "cache_id": cache_id,
            "output": json_output
        }

    # 2. SIGNAL- & FTS5-FILTERUNG
    matched_lines = []
    signal_pattern = re.compile(r"(error|fatal|fail|exception|warning|traceback|syntaxerror|panic|denied|rejection)", re.IGNORECASE)

    if query:
        cur = conn.cursor()
        safe_query = query.replace('"', '""')
        try:
            cur.execute(
                "SELECT line_no, content FROM execution_lines WHERE cache_id = ? AND content MATCH ? ORDER BY line_no LIMIT 50",
                (cache_id, f'"{safe_query}"')
            )
            matched_lines = cur.fetchall()
        except sqlite3.OperationalError:
            cur.execute(
                "SELECT line_no, content FROM execution_lines WHERE cache_id = ? AND content LIKE ? ORDER BY line_no LIMIT 50",
                (cache_id, f"%{query}%")
            )
            matched_lines = cur.fetchall()
    else:
        for idx, line in enumerate(lines):
            if signal_pattern.search(line):
                matched_lines.append((idx + 1, line))
                if len(matched_lines) >= 30:
                    break

    # Kopf- und Fußzeilen zur Orientierung (erste 3, letzte 3)
    header = [(i + 1, lines[i]) for i in range(min(3, total_lines))]
    footer = [(total_lines - min(3, total_lines) + i + 1, lines[total_lines - min(3, total_lines) + i]) for i in range(min(3, total_lines))]

    result_parts = [
        f"⚡ [Context-Filter aktiviert: {source_label} umfasste {total_lines} Zeilen | Exit-Code: {exit_code} | Cache-ID: {cache_id}]",
        f"Kopf (Zeilen 1-{len(header)}):"
    ]
    for l_no, text in header:
        result_parts.append(f"  {l_no}: {text}")

    if matched_lines:
        label = f"Treffer für '{query}'" if query else "Automatisch erkannte Signale (Errors/Warnings/Fails)"
        result_parts.append(f"\n🎯 {label} ({len(matched_lines)} Zeilen):")
        for l_no, text in matched_lines:
            result_parts.append(f"  {l_no}: {text}")
    else:
        if query:
            result_parts.append(f"\n(Keine Treffer für '{query}' in {total_lines} Zeilen)")
        else:
            result_parts.append("\n(Keine Fehler oder Signal-Meldungen im Text entdeckt)")

    result_parts.append(f"\nAbschluss (letzte Zeilen):")
    for l_no, text in footer:
        result_parts.append(f"  {l_no}: {text}")

    result_parts.append(
        f"\n💡 Tipp: Für exakten Zeilennachgriff nutze ctx_inspect_lines(cache_id='{cache_id}', start_line=X, end_line=Y)."
    )

    final_output = "\n".join(result_parts)
    ret_bytes = len(final_output.encode("utf-8"))
    with conn:
        conn.execute("UPDATE executions SET returned_bytes = ? WHERE cache_id = ?", (ret_bytes, cache_id))

    return {
        "exit_code": exit_code,
        "total_lines": total_lines,
        "filtered": True,
        "cache_id": cache_id,
        "output": final_output
    }

def execute_command_filtered(command, cwd=None, query=None, max_lines=DEFAULT_MAX_LINES):
    """Führt einen Befehl aus und filtert die Ausgabe deterministisch via CCR."""
    if not cwd:
        cwd = os.getcwd()
    max_lines = int(max_lines or DEFAULT_MAX_LINES)

    try:
        win_kwargs = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)} if sys.platform == "win32" else {}
        proc = subprocess.run(
            command,
            shell=True,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            timeout=120,
            **win_kwargs
        )
        output = proc.stdout or ""
        exit_code = proc.returncode
    except Exception as e:
        return {
            "exit_code": -1,
            "error": f"Ausführungsfehler: {str(e)}",
            "output": ""
        }

    lines = output.splitlines()
    return _format_and_cache_lines(
        lines=lines,
        command=command,
        cwd=cwd,
        exit_code=exit_code,
        query=query,
        max_lines=max_lines,
        source_label="Befehlsausgabe",
        raw_text=output
    )

def inspect_lines(cache_id, start_line, end_line):
    """Liefert exakte Zeilen aus dem SQLite Cache."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "SELECT line_no, content FROM execution_lines WHERE cache_id = ? AND line_no >= ? AND line_no <= ? ORDER BY line_no",
        (cache_id, int(start_line), int(end_line))
    )
    rows = cur.fetchall()
    if not rows:
        return f"(Keine Zeilen im Bereich {start_line}-{end_line} für Cache-ID {cache_id} gefunden)"

    lines = [f"{r[0]}: {r[1]}" for r in rows]
    return f"📄 [Auszug Zeilen {start_line}-{end_line} für Cache-ID {cache_id}]:\n" + "\n".join(lines)

def search_output(cache_id, query, window=2):
    """Führt eine FTS5-Suche auf einem spezifischen Cache-Lauf aus inklusive Kontextfenster."""
    conn = get_db()
    cur = conn.cursor()
    safe_query = query.replace('"', '""')
    try:
        cur.execute(
            "SELECT line_no FROM execution_lines WHERE cache_id = ? AND content MATCH ? ORDER BY line_no LIMIT 20",
            (cache_id, f'"{safe_query}"')
        )
        matching_line_nos = [r[0] for r in cur.fetchall()]
    except sqlite3.OperationalError:
        cur.execute(
            "SELECT line_no FROM execution_lines WHERE cache_id = ? AND content LIKE ? ORDER BY line_no LIMIT 20",
            (cache_id, f"%{query}%")
        )
        matching_line_nos = [r[0] for r in cur.fetchall()]

    if not matching_line_nos:
        return f"(Keine Treffer für '{query}' in Cache-ID {cache_id})"

    # Zeilenbereiche mit Fenster berechnen
    all_needed_lines = set()
    for l_no in matching_line_nos:
        for offset in range(-int(window), int(window) + 1):
            target = l_no + offset
            if target > 0:
                all_needed_lines.add(target)

    sorted_lines = sorted(all_needed_lines)
    if not sorted_lines:
        return "(Keine Zeilen ermittelt)"

    placeholders = ",".join("?" for _ in sorted_lines)
    cur.execute(
        f"SELECT line_no, content FROM execution_lines WHERE cache_id = ? AND line_no IN ({placeholders}) ORDER BY line_no",
        [cache_id] + sorted_lines
    )
    rows = dict(cur.fetchall())

    output_blocks = []
    current_block = []
    last_no = None

    for l_no in sorted_lines:
        if l_no not in rows:
            continue
        if last_no is not None and l_no > last_no + 1:
            output_blocks.append("\n".join(current_block))
            output_blocks.append("---")
            current_block = []
        is_hit = l_no in matching_line_nos
        marker = "👉" if is_hit else "  "
        current_block.append(f"{marker} {l_no}: {rows[l_no]}")
        last_no = l_no

    if current_block:
        output_blocks.append("\n".join(current_block))

    return f"🔍 [FTS5-Treffer für '{query}' in Cache-ID {cache_id}]:\n" + "\n".join(output_blocks)

def read_url_filtered(url, query=None, max_lines=30):
    """Liest eine Webseite (mit SSRF-Schutz), entfernt HTML-Tags und filtert nach Relevanz."""
    safe, reason = is_safe_public_url(url)
    if not safe:
        return f"Blockiert durch Sicherheitsprüfung: {reason}"
    max_lines = int(max_lines or 30)
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Groundsole/0.1"}
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            html = resp.read().decode("utf-8", errors="replace")
    except Exception as e:
        return f"Fehler beim Laden der URL: {str(e)}"

    # Sehr schlanker deterministischer HTML-Tag-Stripper
    # Entferne Script- und Style-Blöcke
    clean_html = re.sub(r"<(script|style).*?>.*?</\1>", "", html, flags=re.DOTALL | re.IGNORECASE)
    # Entferne Tags
    text = re.sub(r"<[^>]+>", " ", clean_html)
    # Mehrfache Leerzeichen und Leerzeilen normalisieren
    raw_lines = [line.strip() for line in text.splitlines() if line.strip()]

    total_lines = len(raw_lines)
    res = _format_and_cache_lines(
        lines=raw_lines,
        command=f"GET {url}",
        cwd="web",
        exit_code=200,
        query=query,
        max_lines=max_lines,
        source_label=f"Webseite ({url})",
        raw_text="\n".join(raw_lines)
    )
    return res.get("output", "")

def execute_batch_filtered(commands, cwd=None, max_lines=DEFAULT_MAX_LINES):
    """Führt mehrere Shell-Befehle nacheinander aus und bündelt die gefilterten Ergebnisse."""
    if not isinstance(commands, list) or not commands:
        return "Fehler: 'commands' muss eine nicht-leere Liste sein."
    parts = []
    for idx, cmd in enumerate(commands, 1):
        res = execute_command_filtered(str(cmd), cwd=cwd, max_lines=max_lines)
        out = res.get("output") or res.get("error", "")
        parts.append(f"=== [{idx}/{len(commands)}] {cmd} (Exit: {res.get('exit_code')}) ===\n{out}")
    return "\n\n".join(parts)

def get_stats():
    """Berechnet die deterministische Einsparungsstatistik aus dem SQLite-Cache."""
    conn = get_db()
    row = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(total_lines), 0), COALESCE(SUM(raw_bytes), 0), COALESCE(SUM(returned_bytes), 0) FROM executions"
    ).fetchone()
    count, total_lines, raw_bytes, ret_bytes = row
    saved_bytes = max(0, raw_bytes - ret_bytes)
    pct = round((saved_bytes / raw_bytes) * 100, 1) if raw_bytes > 0 else 0.0
    approx_tokens_saved = saved_bytes // 4
    return (
        f"📊 [Context-Filter Statistik (24h-Puffer)]\n"
        f"- Gepufferte Aufrufe: {count} ({total_lines} Rohzeilen)\n"
        f"- Rohdaten gesamt: {raw_bytes / 1024:.1f} KB\n"
        f"- Ins Kontextfenster geliefert: {ret_bytes / 1024:.1f} KB\n"
        f"- Eingespart: {saved_bytes / 1024:.1f} KB ({pct}% | ca. {approx_tokens_saved:,} Tokens)"
    )

def purge_cache(cache_id=None):
    """Löscht eine einzelne cache_id oder den gesamten Puffer."""
    conn = get_db()
    with conn:
        if cache_id:
            cur = conn.execute("DELETE FROM executions WHERE cache_id = ?", (cache_id,))
            conn.execute("DELETE FROM execution_lines WHERE cache_id = ?", (cache_id,))
            return f"Cache-ID '{cache_id}' entfernt ({cur.rowcount} Eintrag)."
        cur = conn.execute("DELETE FROM executions")
        conn.execute("DELETE FROM execution_lines")
        return f"Gesamter Context-Filter-Puffer geleert ({cur.rowcount} Einträge entfernt)."

def handle_tool_call(msg_id, tool_name, arguments):
    """Behandelt eingehende Werkzeugaufrufe."""
    try:
        if tool_name == "ctx_execute":
            cmd = arguments.get("command", "")
            cwd = arguments.get("cwd")
            query = arguments.get("query")
            max_l = arguments.get("max_lines", DEFAULT_MAX_LINES)
            res = execute_command_filtered(cmd, cwd=cwd, query=query, max_lines=max_l)
            text_out = res.get("output", "")
        elif tool_name == "ctx_inspect_lines":
            cid = arguments.get("cache_id", "")
            s_l = arguments.get("start_line", 1)
            e_l = arguments.get("end_line", 20)
            text_out = inspect_lines(cid, s_l, e_l)
        elif tool_name == "ctx_search_output":
            cid = arguments.get("cache_id", "")
            q = arguments.get("query", "")
            win = arguments.get("window", 2)
            text_out = search_output(cid, q, window=win)
        elif tool_name == "ctx_read_url":
            u = arguments.get("url", "")
            q = arguments.get("query")
            max_l = arguments.get("max_lines", 30)
            text_out = read_url_filtered(u, query=q, max_lines=max_l)
        elif tool_name == "ctx_batch":
            cmds = arguments.get("commands", [])
            cwd = arguments.get("cwd")
            max_l = arguments.get("max_lines", DEFAULT_MAX_LINES)
            text_out = execute_batch_filtered(cmds, cwd=cwd, max_lines=max_l)
        elif tool_name == "ctx_stats":
            text_out = get_stats()
        elif tool_name == "ctx_purge":
            text_out = purge_cache(arguments.get("cache_id"))
        else:
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32601, "message": f"Unbekanntes Tool: {tool_name}"}
            }

        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "content": [
                    {
                        "type": "text",
                        "text": text_out
                    }
                ]
            }
        }
    except Exception as e:
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {"code": -32000, "message": f"Interner Fehler: {str(e)}"}
        }

def main():
    """Liest JSON-RPC Anfragen über stdin ein und antwortet auf stdout."""
    # Stdio unbuffered/UTF-8
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")

    while True:
        try:
            line = sys.stdin.readline()
            if not line:
                break
            line = line.strip()
            if not line:
                continue

            msg = json.loads(line)
            msg_id = msg.get("id")
            method = msg.get("method")
            params = msg.get("params", {})

            if method == "initialize":
                resp = handle_initialize(msg_id, params)
                send_response(resp)
            elif method == "notifications/initialized":
                # Keine Antwort erforderlich bei Notifications
                pass
            elif method == "tools/list":
                resp = handle_tools_list(msg_id)
                send_response(resp)
            elif method == "tools/call":
                tool_name = params.get("name")
                args = params.get("arguments", {})
                resp = handle_tool_call(msg_id, tool_name, args)
                send_response(resp)
            elif method == "ping":
                send_response({"jsonrpc": "2.0", "id": msg_id, "result": {}})
            else:
                if msg_id is not None:
                    send_response({
                        "jsonrpc": "2.0",
                        "id": msg_id,
                        "error": {"code": -32601, "message": f"Method not found: {method}"}
                    })
        except Exception as e:
            sys.stderr.write(f"[Context-Filter MCP Error] {e}\n")
            sys.stderr.flush()

if __name__ == "__main__":
    main()
