#!/usr/bin/env python3
"""
scripts/audit_tool_logs.py
Forensischer Auditor für echte Skill- & Tool-Aufrufe über alle lokalen Harnesses:
- Antigravity (~/.gemini/antigravity/brain/*/transcript.jsonl)
- Goose (~/.local/share/goose/sessions/sessions.db)
- Hermes (~/.hermes/state.db)

Erfasst:
1. Echte Aufrufe/Lesungen von SKILL.md (via read_file, view_file, text_editor)
2. Echte Ausführungen der skill-spezifischen Skripte in run_command/shell/terminal
"""

import os
import sys
import glob
import json
import sqlite3
import re
from datetime import datetime
from collections import defaultdict

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_JSON = os.path.join(WORKSPACE_DIR, "00_MEMORY", "state", "skill_usage_report.json")
SKILLS_DIR = os.path.join(WORKSPACE_DIR, ".agents", "skills")

KNOWN_SKILLS = sorted([d for d in os.listdir(SKILLS_DIR) if os.path.isdir(os.path.join(SKILLS_DIR, d))]) if os.path.exists(SKILLS_DIR) else []

# Mapping von Skills zu ihren deterministischen Skripten
SKILL_SCRIPTS = {
    "book-ocr": ["ocr_book.swift", "ocr_book.py"],
    "youtube-transcript": ["youtube_transcript.py", "check_kai_youtube.py"],
    "stream-archive": ["crystallize_memory.py", "export_session.py", "export_hermes_session.py", "export_antigravity_session.py"],
    "memory-engine": ["memory.py", "crystallize_memory.py", "dreaming.py"],
    "memory-recall": ["memory.py search", "memory_retriever.py", "cognee_graph.py"],
    "system-hygiene": ["system_hygiene.py", "check_integrity.py", "cockpit.py"],
    "document-export": ["document_exporter.py", "export_doc.py"],
    "isn-slide-deck": ["sync_slides.py"],
    "presentation-deck": ["sync_slides.py"],
    "mail-manager": ["mail_helper.py"],
    "gmail-inbox-manager": ["mail_helper.py"],
    "folder-crystallizer": ["folder_crystallizer.py", "space_sync.py"],
    "office-inspector": ["office_inspector.py", "textutil"],
    "icloud-photo-gps-sorter": ["sort_icloud_photos.py", "photo_gps_sorter.py"]
}

stats = defaultdict(lambda: {
    "skill_md_reads": 0,
    "script_executions": 0,
    "total_activity": 0,
    "last_used": None,
    "harnesses": defaultdict(int),
    "sample_actions": []
})

skill_regex = re.compile(r"skills/([a-zA-Z0-9_\-]+)/SKILL\.md")

def record_activity(sname, harness, ts, act_type, detail):
    stats[sname]["total_activity"] += 1
    if act_type == "skill_md":
        stats[sname]["skill_md_reads"] += 1
    elif act_type == "script":
        stats[sname]["script_executions"] += 1
    stats[sname]["harnesses"][harness] += 1
    if ts and (not stats[sname]["last_used"] or ts > stats[sname]["last_used"]):
        stats[sname]["last_used"] = ts
    if len(stats[sname]["sample_actions"]) < 3:
        stats[sname]["sample_actions"].append(f"[{ts or 'unbekannt'}] ({harness}) {detail}")

print("🔍 Starte tiefen forensischen Audit...")

# -------------------------------------------------------------
# 1. ANTIGRAVITY AUDIT
# -------------------------------------------------------------
antigravity_brain = os.path.expanduser("~/.gemini/antigravity/brain")
antigravity_transcripts = glob.glob(os.path.join(antigravity_brain, "*", ".system_generated", "logs", "transcript.jsonl"))
print(f"[1/3] Antigravity: Prüfe {len(antigravity_transcripts)} Sessions...")

for t_file in antigravity_transcripts:
    try:
        with open(t_file, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                if not line.strip(): continue
                try: step = json.loads(line)
                except Exception: continue
                
                tool_calls = step.get("tool_calls", [])
                ts = (step.get("created_at") or "")[:10]
                
                for tc in tool_calls:
                    tname = tc.get("name", "")
                    args = tc.get("args") or tc.get("arguments") or {}
                    
                    # 1. Check SKILL.md read
                    if tname in ("read_file", "view_file"):
                        path_arg = str(args.get("Path", args.get("AbsolutePath", args.get("path", ""))))
                        match = skill_regex.search(path_arg)
                        if match:
                            sname = match.group(1)
                            if sname in KNOWN_SKILLS:
                                record_activity(sname, "antigravity", ts, "skill_md", f"Gelesen: {os.path.basename(path_arg)}")
                                
                    # 2. Check script runs in run_command
                    if tname == "run_command":
                        cmd = str(args.get("CommandLine", args.get("command", "")))
                        for sname, script_list in SKILL_SCRIPTS.items():
                            for scr in script_list:
                                if scr in cmd:
                                    record_activity(sname, "antigravity", ts, "script", f"Befehl: {cmd[:60]}...")
                                    break
    except Exception:
        pass

# -------------------------------------------------------------
# 2. GOOSE AUDIT
# -------------------------------------------------------------
goose_db = os.path.expanduser("~/.local/share/goose/sessions/sessions.db")
print(f"[2/3] Goose: Prüfe {goose_db}...")
if os.path.exists(goose_db):
    try:
        conn = sqlite3.connect(f"file:{goose_db}?mode=ro", uri=True, timeout=5)
        c = conn.cursor()
        c.execute("SELECT id, session_id, role, created_timestamp, content_json FROM messages;")
        rows = c.fetchall()
        for mid, sess_id, role, created_ts, content_json in rows:
            if not content_json: continue
            ts = ""
            if created_ts:
                try:
                    ts = datetime.fromtimestamp(created_ts).strftime("%Y-%m-%d")
                except Exception:
                    ts = str(created_ts)[:10]
            try:
                parsed = json.loads(content_json)
                items = parsed if isinstance(parsed, list) else [parsed]
                for item in items:
                    if not isinstance(item, dict): continue
                    if item.get("type") == "toolRequest":
                        tc = item.get("toolCall", {})
                        val = tc.get("value", {})
                        tname = val.get("name", "")
                        args = val.get("arguments", {})
                        cmd = str(args.get("command", args.get("path", "")))
                        
                        match = skill_regex.search(cmd)
                        if match:
                            sname = match.group(1)
                            if sname in KNOWN_SKILLS:
                                record_activity(sname, "goose", ts, "skill_md", f"Goose Tool: {cmd[:60]}")
                        
                        for sname, script_list in SKILL_SCRIPTS.items():
                            for scr in script_list:
                                if scr in cmd:
                                    record_activity(sname, "goose", ts, "script", f"Goose Shell: {cmd[:60]}")
                                    break
            except Exception:
                pass
        conn.close()
    except Exception as e:
        print(f"      ⚠️ Fehler beim Goose-Scan: {e}")

# -------------------------------------------------------------
# 3. HERMES AUDIT
# -------------------------------------------------------------
hermes_db = os.path.expanduser("~/.hermes/state.db")
print(f"[3/3] Hermes: Prüfe {hermes_db}...")
if os.path.exists(hermes_db):
    try:
        conn = sqlite3.connect(f"file:{hermes_db}?mode=ro", uri=True, timeout=5)
        c = conn.cursor()
        c.execute("SELECT id, session_id, role, timestamp, tool_name, tool_calls, content FROM messages;")
        rows = c.fetchall()
        for mid, sess_id, role, ts_raw, tool_name, tool_calls, content in rows:
            ts = str(ts_raw)[:10] if ts_raw else ""
            tc_str = str(tool_calls or "") + " " + str(content or "")
            match = skill_regex.search(tc_str)
            if match:
                sname = match.group(1)
                if sname in KNOWN_SKILLS:
                    record_activity(sname, "hermes", ts, "skill_md", f"Hermes Skill: {sname}")
            for sname, script_list in SKILL_SCRIPTS.items():
                for scr in script_list:
                    if scr in tc_str:
                        record_activity(sname, "hermes", ts, "script", f"Hermes Tool: {scr}")
                        break
        conn.close()
    except Exception as e:
        print(f"      ⚠️ Fehler beim Hermes-Scan: {e}")

# -------------------------------------------------------------
# ERGEBNISSE
# -------------------------------------------------------------
report = {}
for s in KNOWN_SKILLS:
    report[s] = dict(stats[s])

os.makedirs(os.path.dirname(OUTPUT_JSON), exist_ok=True)
with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2, ensure_ascii=False)

print("\n" + "="*80)
print(f"{'SKILL':24} | {'AKTIVITÄT':10} | {'SKILL.MD':8} | {'SKRIPTE':8} | {'LETZTE':10} | {'HARNESS'}")
print("="*80)

sorted_report = sorted(report.items(), key=lambda x: x[1]["total_activity"], reverse=True)
for sname, data in sorted_report:
    h_str = ", ".join([f"{k}:{v}" for k, v in data["harnesses"].items()]) or "-"
    last_u = data["last_used"] or "NIE"
    print(f"{sname:24} | {data['total_activity']:10} | {data['skill_md_reads']:8} | {data['script_executions']:8} | {last_u:10} | {h_str}")

print("="*80)
print(f"✅ Bericht gespeichert in: {OUTPUT_JSON}\n")
