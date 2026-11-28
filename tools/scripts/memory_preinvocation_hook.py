#!/usr/bin/env python3
"""
scripts/memory_preinvocation_hook.py

PreInvocation-Hook für automatisches Langzeitgedächtnis (LangMem) & Kontext-Bremse.
1. Liest `lastUserInput` aus stdin, extrahiert relevante Suchbegriffe (ohne Stoppwörter)
   und injiziert bei `invocationNum == 1` bis zu 5 passende, noch nicht gezeigte
   Fakten aus `00_MEMORY/langmem_store.db` als `systemMessage`.
2. Sendet ab ~400 KB Transkript-Größe einmalig pro Chat eine Kontext-Bremse.
"""

import json
import os
import re
import sqlite3
import sys
import tempfile
from typing import List, Tuple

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
DB_PATH = os.path.join(REPO_ROOT, "00_MEMORY", "langmem_store.db")

STOPWORDS = {
    "aber", "alle", "allem", "allen", "aller", "alles", "als", "also", "am", "an",
    "andere", "anderem", "anderen", "anderer", "anderes", "auch", "auf", "aus",
    "bei", "beim", "bin", "bis", "bist", "bitte", "da", "dabei", "dadurch",
    "dafür", "dagegen", "daher", "damit", "danach", "dann", "darauf", "darin",
    "darum", "das", "dass", "davon", "dazu", "dein", "deine", "deinem", "deinen",
    "deiner", "dem", "den", "denen", "denn", "der", "deren", "des", "dessen",
    "dich", "die", "dies", "diese", "diesem", "diesen", "dieser", "dieses",
    "dir", "doch", "dort", "du", "durch", "eben", "eigentlich", "ein", "eine",
    "einem", "einen", "einer", "eines", "einige", "einfach", "er", "es", "etwas",
    "euch", "euer", "eure", "falls", "fast", "für", "ganz", "gar", "geben",
    "gegen", "geht", "gemacht", "genau", "gerade", "gern", "gibt", "gut", "hab",
    "habe", "haben", "habt", "hast", "hat", "hatte", "hatten", "hier", "hin",
    "hinter", "ich", "ihm", "ihn", "ihnen", "ihr", "ihre", "ihrem", "ihren",
    "ihrer", "im", "immer", "in", "indem", "ins", "ist", "ja", "je", "jede",
    "jedem", "jeden", "jeder", "jedes", "jetzt", "kann", "kannst", "kein",
    "keine", "keinem", "keinen", "keiner", "können", "könnte", "konnte", "mal",
    "man", "mehr", "mein", "meine", "meinem", "meinen", "meiner", "mich", "mir",
    "mit", "möchte", "muss", "müssen", "musste", "nach", "nachdem", "neben",
    "nein", "nicht", "nichts", "noch", "nun", "nur", "ob", "oder", "ohne",
    "schon", "sehr", "sein", "seine", "seinem", "seinen", "seiner", "seit",
    "selbst", "sich", "sie", "sind", "so", "sobald", "sogar", "solche", "soll",
    "sollen", "sollte", "sondern", "sonst", "sowie", "über", "um", "und", "uns",
    "unser", "unsere", "unserem", "unseren", "unter", "viel", "viele", "vielleicht",
    "vom", "von", "vor", "wann", "war", "waren", "warum", "was", "weg", "weil",
    "weiter", "welche", "welchem", "welchen", "welcher", "welches", "wem", "wen",
    "wenn", "wer", "werde", "werden", "wie", "wieder", "will", "wir", "wird",
    "wirklich", "wo", "wohl", "wollen", "wollte", "wurde", "wurden", "zu", "zum",
    "zur", "zwar", "zwischen",
    "the", "and", "for", "that", "this", "with", "from", "have", "what", "when",
    "where", "which", "how", "why", "can", "could", "should", "would", "not",
    "are", "was", "were", "you", "your", "our", "they", "their", "about",
}

MAX_KEYWORDS = 8
MAX_RESULTS = 5
MAX_CONTENT_CHARS = 280
CONTEXT_BRAKE_BYTES = 400 * 1024  # ~400 KB Transkript-Größe (~12-15+ Turns)


def extract_keywords(text: str) -> List[str]:
    """Extrahiert relevante Suchbegriffe und priorisiert Großschreibung/Eigennamen."""
    raw_tokens = re.findall(r"\w+", text, flags=re.UNICODE)
    seen = set()
    priority: List[str] = []
    normal: List[str] = []

    for tok in raw_tokens:
        low = tok.lower()
        if len(low) < 3 or low in STOPWORDS or low.isdigit() or low in seen:
            continue
        seen.add(low)
        if tok[0].isupper() or any(c.isdigit() for c in tok):
            priority.append(tok)
        else:
            normal.append(tok)

    return (priority + normal)[:MAX_KEYWORDS]


def _seen_cache_path(conversation_id: str) -> str:
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", conversation_id)
    return os.path.join(tempfile.gettempdir(), f"groundsole_hook_seen_{safe_id}.json")


def load_seen_keys(conversation_id: str) -> set:
    if not conversation_id:
        return set()
    try:
        with open(_seen_cache_path(conversation_id), "r", encoding="utf-8") as f:
            return set(json.load(f))
    except Exception:
        return set()


def save_seen_keys(conversation_id: str, keys: set) -> None:
    if not conversation_id:
        return
    try:
        with open(_seen_cache_path(conversation_id), "w", encoding="utf-8") as f:
            json.dump(sorted(keys), f)
    except Exception:
        pass


def query_langmem(keywords: List[str], seen_keys: set) -> List[Tuple[str, str, str, str]]:
    """Sucht per FTS5-OR + BM25-Ranking nach passenden aktiven Fakten."""
    if not keywords or not os.path.exists(DB_PATH):
        return []

    fts_query = " OR ".join(f'"{kw}"*' for kw in keywords)
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, timeout=1.0)
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT m.timestamp, m.namespace, m.key, m.content
            FROM memories_fts
            JOIN memories m ON m.id = memories_fts.rowid
            WHERE memories_fts MATCH ?
              AND m.content NOT LIKE '[STATUS: DEPRECATED%'
              AND m.content NOT LIKE '[STATUS: EXPIRED%'
            ORDER BY bm25(memories_fts), m.id DESC
            LIMIT 20
            """,
            (fts_query,),
        )
        rows = cursor.fetchall()
    finally:
        conn.close()

    results = []
    for ts, ns, key, content in rows:
        fact_id = f"{ns}:{key}"
        if fact_id in seen_keys:
            continue
        results.append((ts, ns, key, content))
        if len(results) >= MAX_RESULTS:
            break
    return results


def save_antigravity_ls_state() -> None:
    """Sichert lokal Adresse/CSRF-Token des laufenden Antigravity Language Servers."""
    addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
    token = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    if not addr or not token:
        return
    try:
        state_dir = os.path.join(REPO_ROOT, "00_MEMORY", "state")
        os.makedirs(state_dir, exist_ok=True)
        ls_file = os.path.join(state_dir, "antigravity_ls.json")
        data = {
            "address": addr,
            "csrf_token": token,
            "project_id": os.environ.get("ANTIGRAVITY_PROJECT_ID", "").strip(),
        }
        tmp = ls_file + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        if os.name == "posix":
            os.chmod(tmp, 0o600)
        os.replace(tmp, ls_file)
    except Exception:
        pass


def main() -> None:
    try:
        save_antigravity_ls_state()
        raw = sys.stdin.read()
        if not raw.strip():
            print("{}")
            return
        payload = json.loads(raw)

        if payload.get("invocationNum", 1) != 1:
            print("{}")
            return

        conv_id = payload.get("conversationId", "")
        seen_keys = load_seen_keys(conv_id)

        user_input = (payload.get("lastUserInput") or "").strip()
        keywords = extract_keywords(user_input) if len(user_input) >= 4 else []
        matches = query_langmem(keywords, seen_keys) if keywords else []

        blocks: List[str] = []

        if matches:
            lines = ["[LangMem Auto-Recall (PreInvocation Hook)]"]
            for ts, ns, key, content in matches:
                date_str = (ts or "")[:10]
                short_content = content.strip().replace("\n", " ")
                if len(short_content) > MAX_CONTENT_CHARS:
                    short_content = short_content[:MAX_CONTENT_CHARS] + "…"
                lines.append(f"- [{date_str}] [{ns} -> {key}]: {short_content}")
                seen_keys.add(f"{ns}:{key}")
            blocks.append("\n".join(lines))

        transcript_path = payload.get("transcriptPath") or ""
        if (
            "__context_brake__" not in seen_keys
            and transcript_path
            and os.path.isfile(transcript_path)
        ):
            size_bytes = os.path.getsize(transcript_path)
            if size_bytes >= CONTEXT_BRAKE_BYTES:
                size_kb = size_bytes / 1024.0
                blocks.append(
                    f"[Kontext-Bremse] Dieses Chat-Transkript ist auf {size_kb:.0f} KB angewachsen. "
                    "Für gleichbleibende Qualität und niedrige Token-Kosten empfiehlt sich ein Schnitt "
                    "(z. B. `stream-archive`) und ein frischer Chat."
                )
                seen_keys.add("__context_brake__")

        if not blocks:
            print("{}")
            return

        save_seen_keys(conv_id, seen_keys)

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
