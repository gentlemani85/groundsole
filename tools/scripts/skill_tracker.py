#!/usr/bin/env python3
"""
scripts/skill_tracker.py
Deterministischer Zähl-Mechanismus für Skill-Aufrufe in Groundsole.

Wird beim Archivieren (stream-archive / crystallize_memory.py) automatisch aufgerufen.
Speichert alle Zähler persistent und manipulationssicher in 00_MEMORY/state/skills_usage.db.
"""

import os
import sys
import re
import glob
import sqlite3
import argparse
from datetime import datetime
from typing import List, Dict, Set

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(REPO_ROOT, "00_MEMORY", "state", "skills_usage.db")
SKILLS_DIR = os.path.join(REPO_ROOT, ".agents", "skills")

# Mapping von Skills zu ihren unverwechselbaren Ausführungs-Signaturen
SKILL_SIGNATURES = {
    "book-ocr": [r"ocr_book\.swift", r"ocr_book\.py", r"book-ocr", r"Apple Vision Framework"],
    "youtube-transcript": [r"youtube_transcript\.py", r"check_kai_youtube\.py", r"youtube-transcript"],
    "stream-archive": [r"crystallize_memory\.py", r"export_session\.py", r"stream-archive", r"Chat archivieren"],
    "memory-engine": [r"scripts/memory\.py", r"langmem_store\.db", r"memory-engine", r"dreaming\.py"],
    "memory-recall": [r"memory\.py search", r"memory_retriever\.py", r"cognee_graph\.py", r"memory-recall"],
    "system-hygiene": [r"system_hygiene\.py", r"check_integrity\.py", r"cockpit\.py", r"system-hygiene"],
    "document-export": [r"document_exporter\.py", r"export_doc\.py", r"document-export", r"reference\.docx"],
    "isn-slide-deck": [r"isn-slide-deck", r"ISN Corporate Design", r"ISN_KI_Workshop\.html"],
    "editorial-slide-deck": [r"editorial-slide-deck", r"16:9 HTML-Präsentation"],
    "presentation-deck": [r"presentation-deck", r"sync_slides\.py"],
    "mail-voice": [r"mail-voice", r"Verbindlicher E-Mail-Stil von Emanuel"],
    "mail-manager": [r"mail_helper\.py", r"mail-manager"],
    "gmail-inbox-manager": [r"gmail-inbox-manager"],
    "office-inspector": [r"office-inspector", r"office_inspector\.py"],
    "grounding-core": [r"grounding-core", r"epistemische Demarkation", r"via negativa"],
    "guardrails-sop": [r"guardrails-sop", r"STYLE_AND_GUARDRAILS\.md.*geändert"],
    "folder-crystallizer": [r"folder-crystallizer", r"space-sync", r"space_sync\.py"],
    "inbox-triage": [r"inbox-triage", r"Inbox/"],
    "meta-zoom": [r"meta-zoom", r"Feldherrenhügel-Blick"],
    "neurawork-knoll": [r"neurawork-knoll", r"neurawork_vectors\.db"],
    "icloud-photo-gps-sorter": [r"icloud-photo-gps-sorter", r"photo_gps_sorter\.py"],
    "import-web-chat": [r"import-web-chat"],
    "groundsole-onboarding": [r"groundsole-onboarding"],
    "framework-upstream-sync": [r"framework-upstream-sync"],
    "corporate-pdf": [r"corporate-pdf", r"martina-goessler\.at"],
    "teach": [r"Matt Pocock's pedagogy", r"learning-records", r"MISSION\.md"],
    "tutorial": [r"Tutorial & Onboarding: Dein persönlicher Koprozessor"],
}

def init_db(db_path: str = DB_PATH):
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS skill_usage (
            skill_name TEXT PRIMARY KEY,
            total_count INTEGER DEFAULT 0,
            last_used TEXT,
            last_transcript TEXT,
            created_at TEXT
        );
    """)
    conn.commit()
    conn.close()

def detect_skills_in_text(text: str) -> Set[str]:
    """Erkennt deterministisch, welche Skills in einem Text vorkommen/genutzt wurden."""
    detected = set()
    for sname, sigs in SKILL_SIGNATURES.items():
        for sig in sigs:
            if re.search(sig, text, re.IGNORECASE):
                detected.add(sname)
                break
    return detected

def record_transcript(transcript_path: str) -> List[str]:
    """Analysiert ein Transkript und aktualisiert den Zähler deterministisch."""
    init_db()
    if not os.path.exists(transcript_path):
        return []

    fname = os.path.basename(transcript_path)
    date_str = fname[:10] if len(fname) >= 10 and fname[:4].isdigit() else datetime.now().strftime("%Y-%m-%d")

    with open(transcript_path, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()

    detected_skills = detect_skills_in_text(content)
    if not detected_skills:
        return []

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    now_iso = datetime.now().isoformat()

    for sname in detected_skills:
        c.execute("""
            INSERT INTO skill_usage (skill_name, total_count, last_used, last_transcript, created_at)
            VALUES (?, 1, ?, ?, ?)
            ON CONFLICT(skill_name) DO UPDATE SET
                total_count = total_count + 1,
                last_used = CASE WHEN excluded.last_used > last_used THEN excluded.last_used ELSE last_used END,
                last_transcript = excluded.last_transcript;
        """, (sname, date_str, fname, now_iso))

    conn.commit()
    conn.close()
    return sorted(list(detected_skills))

def scan_all_transcripts() -> int:
    """Initialer Bootstrap-Lauf über alle historischen Transkripte."""
    init_db()
    transcripts_dir = os.path.join(REPO_ROOT, "00_MEMORY", "transcripts")
    files = sorted(glob.glob(os.path.join(transcripts_dir, "*.md")))
    print(f"🔄 Bootstrap-Scan über {len(files)} Transkripte...")

    # Tabelle zurücksetzen für sauberen Neuaufbau
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM skill_usage;")
    conn.commit()
    conn.close()

    total_recorded = 0
    for f in files:
        skills = record_transcript(f)
        if skills:
            total_recorded += 1

    print(f"✅ Historischer Scan abgeschlossen. Transkripte mit Skill-Aktivität: {total_recorded}/{len(files)}")
    return total_recorded

def print_summary():
    """Gibt eine kompakte tabellarische Übersicht aus."""
    init_db()
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT skill_name, total_count, last_used, last_transcript FROM skill_usage ORDER BY total_count DESC;")
    rows = c.fetchall()
    conn.close()

    print("\n" + "="*85)
    print(f"{'SKILL':24} | {'AUFRUFE':8} | {'LETZTE NUTZUNG':14} | {'LETZTES TRANSKRIPT'}")
    print("="*85)
    for r in rows:
        last_t = (r[3] or "")[:35]
        print(f"{r[0]:24} | {r[1]:8} | {r[2] or 'NIE':14} | {last_t}")
    print("="*85 + "\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Skill Usage Tracker für Groundsole")
    parser.add_argument("--record", type=str, help="Transkript-Pfad zur Auswertung")
    parser.add_argument("--scan-all", action="store_true", help="Bootstrap-Scan über alle archivierten Transkripte")
    parser.add_argument("--summary", action="store_true", help="Gibt die aktuelle Statistik aus")
    args = parser.parse_args()

    if args.scan_all:
        scan_all_transcripts()
        print_summary()
    elif args.record:
        detected = record_transcript(args.record)
        print(f"📊 Transkript ausgewertet: {len(detected)} Skills erfasst ({', '.join(detected)})")
    elif args.summary:
        print_summary()
    else:
        print_summary()
