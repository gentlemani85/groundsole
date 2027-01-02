# Groundsole Upgrade & Self-Repair Guide (`UPGRADE.md`)

Diese Datei ist die **verbindliche Steueranweisung für KI-Agenten**, wenn eine bestehende Groundsole-Instanz auf eine neuere Core-Version aktualisiert wird.  
Anders als `tools/init_instance.py` (reine Neuinstallation) darf ein Upgrade **niemals** gewachsene Nutzerdaten, persönliche Regeln oder instanzspezifische Anpassungen blind überschreiben.

---

## 1. Grundprinzip: Drei-Zonen-Schutz

Vor jeder Datei-Änderung teilt der Agent den Workspace strikt in drei Zonen ein:

| Zone | Beispiele | Verhalten beim Upgrade |
| :--- | :--- | :--- |
| **Zone 1: Unantastbar (Never Overwrite)** | `00_MEMORY/DYNAMIC_STATE.md`, `00_MEMORY/PROFILE.md`, `00_MEMORY/transcripts/`, `00_MEMORY/modules/`, `00_MEMORY/*.db`, `00_MEMORY/vectors/`, `00_MEMORY/instance_config.json`, persönliche/Extension-Skills | **Niemals überschreiben oder löschen.** |
| **Zone 2: Chirurgisch abgleichen (Merge)** | `AGENTS.md`, `00_MEMORY/STYLE_AND_GUARDRAILS.md`, `.agents/hooks.json` | Vorher-Sicherung anlegen; bestehende Instanz-Klauseln und lokale Pfade erhalten; nur neue Core-Regeln oder neue Hook-Einträge punktuell ergänzen. |
| **Zone 3: Deterministisch aktualisieren (Replace)** | Generische Core-Skripte in `scripts/` (sofern nicht lokal gepatcht) und Core-Skills in `.agents/skills/` | Vorher-Diff prüfen! Falls ein Skript früher lokal gepatcht wurde (z. B. feste Pfade), diese Pfade zuerst nach `00_MEMORY/instance_config.json` auslagern und erst dann das generische Skript übernehmen. |

---

## 2. Verbindlicher Ablauf eines Upgrades

1. **Bestandsaufnahme (Read-Only):**
   - Lokale `version.json` (oder `.gemini/config/`), `00_MEMORY/STYLE_AND_GUARDRAILS.md` und `00_MEMORY/DYNAMIC_STATE.md` lesen.
   - Prüfen, ob Governance-Regeln eine Rücksprache mit dem System-Architekten verlangen; bei geschützten Regeln zuerst Freigabe einholen oder einen konkreten Änderungsvorschlag vorlegen.
2. **Sicherung vor Eingriff:**
   - Vor jeder Änderung an Zone-2/3-Dateien Kopien in `~/.gemini/backups/pre_edit_snapshots/` (oder `.bak`) ablegen.
3. **Migrationen nach Versionssprung prüfen (siehe Abschnitt 3):**
   - Nur die für den jeweiligen Versionssprung relevanten Punkte anwenden.
4. **Plattform-, Harness- & Pfad-Anpassung (macOS / Linux / Windows):**
   - **Harness-unabhängige Hooks nativ verdrahten:** Die vier kanonischen Python-Hook-Skripte in `scripts/` (`alerts_session_hook.py`, `memory_preinvocation_hook.py`, `safety_pretool_hook.py`, `falsification_stop_hook.py`) sind OS- und Harness-unabhängig. Der ausführende Agent prüft selbstständig, welche Harness aktiv ist, und bindet die Skripte in deren nativen Hook-/Plugin-Mechanismus ein: **Antigravity** (`.agents/hooks.json`), **OpenCode** (natives JS/TS-Plugin unter `.opencode/plugins/`), **Claude Code** (`.claude/settings.json`), bzw. **Goose/Hermes/Codex** über deren jeweilige Hook-Schnittstelle.
   - In Hook-Konfigurationen niemals blind `python3` ohne Fallback stehen lassen: immer die plattformneutrale Fallback-Kette (`python3 <skript> || python <skript> || py -3 <skript>`) oder den realen Interpreter-Pfad eintragen (`~/.local/venv/bin/python3` unter macOS/Linux bzw. `%USERPROFILE%\.local\venv\Scripts\python.exe` unter Windows).
   - Prüfen, ob der Hintergrund-Heartbeat (`scripts/heartbeat.py`) im OS-Scheduler (`launchd` auf macOS, `systemd`/`cron` auf Linux, Task Scheduler auf Windows) alle 30 Minuten aktiv ist. **Wichtig unter Windows:** Im Task Scheduler zwingend `pythonw.exe` (z. B. `%USERPROFILE%\.local\venv\Scripts\pythonw.exe`) statt `python.exe` eintragen, damit beim Taktstart kein schwarzes `cmd.exe`-Fenster aufpoppt.
   - **Multi-Peer Relay einrichten (optional):** Den Nutzer fragen, ob und mit welchen Kontakten (`peers`) Nachrichten ausgetauscht werden sollen und welcher geteilte Sync-Ordner (iCloud, Google Drive, OneDrive, Syncthing) pro Kontakt genutzt wird; dies in `00_MEMORY/instance_config.json` unter `relay` hinterlegen.
5. **Deterministische Verifikation vor Abschluss:**
   - `python -m py_compile scripts/*.py`
   - `python scripts/check_integrity.py`
   - `python scripts/check_cloud_sync.py`
   - `python scripts/heartbeat.py --dry-run`
   - `python scripts/verify_upgrade.py` *(Pflicht-Gate: bricht mit Exit-Code 1 ab, falls offene Setup-Entscheidungen wie `relay.setup_completed` oder Windows-Hook-Pfade noch fehlen)*
   - Erst wenn alle Prüfungen fehlerfrei durchlaufen, die lokale `version.json` auf die Zielversion anheben.

---

## 3. Migrations-Log (Changelog nach Versionen)

### Von `v0.2.x` auf `v0.3.x`
- **Veraltete Startdateien:** `00_MEMORY/index.md` und `00_MEMORY/LOAD_ORDER.md` entfallen zugunsten der *Minimal Core Triad* (`AGENTS.md`, `00_MEMORY/STYLE_AND_GUARDRAILS.md`, `00_MEMORY/DYNAMIC_STATE.md`). Bestehende Dateien nach Rücksprache nach `00_MEMORY/archive_legacy/` verschieben, nicht hart löschen.
- **Skript-Ablage (SSOT):** Frühere Pfade unter `.gemini/config/scripts/` werden nach `scripts/` konsolidiert.
- **Umbenennungen:**
  - Skill `space-sync` → `folder-crystallizer`
  - Session-Exporter `export_antigravity_session.py` / `export_hermes_session.py` → `export_session.py`
- **Erweiterungen (Extensions):** Anwendungs-Skills (Dokumenten-Export, Präsentationen, Mail, OCR, Scraper) gehören in `groundsole-extensions`, nicht in den Core.

### Von `v0.3.x` auf `v0.4.0`
- **Selbsterhalt-Orchestrierung:** `scripts/heartbeat.py` übernimmt die zentrale Taktung von Hintergrund-Jobs, Festplatten-, Backup-, Inbox- und Kern-Integritätsprüfungen (inkl. Git-Auto-Heal).
- **Cloud-Sync-Überwachung:** `scripts/check_cloud_sync.py` prüft täglich OS-unabhängig aktive Sync-Dienste (iCloud Drive, Google Drive, OneDrive, Dropbox, Nextcloud, Syncthing).
- **Runtime-Hooks (`.agents/hooks.json`):**
  - `alerts_session_hook.py` (`SessionStart`: System-Postfach `00_MEMORY/alerts/` + Heartbeat-Totmann-Prüfung)
  - `memory_preinvocation_hook.py` (`PreInvocation`: LangMem FTS5 Auto-Recall + 400-KB-Kontext-Bremse)
  - `safety_pretool_hook.py` (`PreToolUse`: Lösch-Schutz + Vorher-Snapshots vor Datei-Edits)

### Von `v0.4.0` auf `v0.4.1`
- **Falsification-Gate:** Neuer Core-Skill `.agents/skills/falsification-gate/SKILL.md` sowie deterministischer Stop-Hook `scripts/falsification_stop_hook.py` (in `.agents/hooks.json` unter `falsification-stop-gate`).
- **Token-Budget & Zero-PII:** Startup-Limit für `AGENTS.md` in `check_integrity.py` auf `3200` Bytes angepasst.

### Von `v0.4.1` auf `v0.4.2`
- **Instanz-Konfiguration (`00_MEMORY/instance_config.json`):** Externe Vektor-Verzeichnisse (`extra_vector_dirs`) werden aus `memory_retriever.py` ausgelagert, damit das Skript bei Updates generisch bleibt.
- **Robuste Workspace-Erkennung:** `heartbeat.py`, `check_cloud_sync.py` und die Hook-Skripte nutzen `find_workspace_root()` (suchen aufwärts nach `00_MEMORY/`), sodass sie auch aus Unterordnern zuverlässig laufen.
- **Windows-Parität:** `safety_pretool_hook.py` blockiert zusätzlich PowerShell-/CMD-Löschbefehle (`Remove-Item`, `del`, `erase`, `rd`, `rmdir /s`).

### Von `v0.4.2` / `v0.4.3` auf `v0.4.4`
- **Nicht-Git-Instanzen:** `heartbeat.py` überspringt `git_daily_snapshot` automatisch, wenn kein `.git`-Verzeichnis vorliegt.
- **Vollständige `instance_config.json`-Kopplung:** Auch `memory_indexer.py` und `system_hygiene.py` lesen `vectors_dir` / `extra_vector_dirs` direkt aus `00_MEMORY/instance_config.json`.

### Von `v0.4.4` auf `v0.4.5`
- **Unsichtbare Hintergrundausführung unter Windows:** Alle Hintergrund-Skripte (`heartbeat.py`, `check_cloud_sync.py`, `system_hygiene.py`, `context_filter_mcp.py`, `export_session.py`) setzen unter Windows `CREATE_NO_WINDOW` für Subprozesse; `heartbeat.py` bevorzugt `pythonw.exe` und führt `git_daily_snapshot` OS-unabhängig ohne `sh` aus. Bei bestehenden Windows-Instanzen im Task Scheduler sicherstellen, dass `heartbeat.py` über `pythonw.exe` gestartet wird.
- **UX-Hygiene im Selbsterhalt:** Benutzerfreundlichkeit und lautlose Hintergrundausführung als festes Prinzip in `01_CORE_PRINCIPLES_AND_SSOT.md`, `templates/STYLE_AND_GUARDRAILS.md` und `skills/system-hygiene/SKILL.md` verankert.
- **Schutz der Grundarchitektur (`ask`-Gate):** `safety_pretool_hook.py` verlangt bei Änderungen an Kern-Dateien (`AGENTS.md`, `00_MEMORY/STYLE_AND_GUARDRAILS.md`, `.agents/hooks.json`, `00_MEMORY/instance_config.json`, `scripts/*.py`) eine explizite Nutzer-Freigabe (`ask`); `skills/guardrails-sop/SKILL.md` trägt nun einen verbindlichen `CRITICAL`-Trigger.
- **Multi-Peer Relay-Bridge (`scripts/relay_bridge.py` & `skills/relay-bridge/`):** Asynchroner, pro Kontakt konfigurierbarer Briefkasten über geteilte Sync-Ordner (iCloud, Google Drive, OneDrive) mit 30-Minuten-Rate-Limit und lokalem Antigravity-Wakeup (`CreateConversation` via `antigravity_ls.json` oder Fallback in `00_MEMORY/alerts/`).

### Von `v0.4.5` auf `v0.4.6`
- **Deterministisches Upgrade-Gate (`scripts/verify_upgrade.py`):** Pflichtprüfung vor dem `version.json`-Bump; erzwingt u. a. die aktive Nutzer-Klärung von `relay.setup_completed` in `00_MEMORY/instance_config.json` und prüft unter Windows die `.agents/hooks.json`-Pfade.
- **Wöchentlicher Groundsole-Update-Check:** `heartbeat.py` prüft bei Instanzen (überspringt automatisch, wenn `00_FRAMEWORK/` oder `skip_update_check: true` vorliegt) wöchentlich auf neue GitHub-Releases und meldet sie über `00_MEMORY/alerts/auto_groundsole_update.md`.
- **Windows-UTF-8- & Hook-Härtung:** `check_cloud_sync.py` dekodiert `tasklist`-Ausgaben fehlertolerant (`encoding="utf-8", errors="replace"`), `safety_pretool_hook.py` erzwingt UTF-8-Streams unter Windows, und `memory_preinvocation_hook.py` sichert `antigravity_ls.json` zusätzlich bei jedem Prompt.

### Von `v0.4.6` auf `v0.4.7`
- **Prozess- & RAM-Wächter (`scripts/heartbeat.py`):** Überwacht alle laufenden Workspace-Python-Prozesse (macOS, Linux, Windows) auf Laufzeit (> 30 min) und RAM-Verbrauch (> 1,5 GB), schreibt Alerts nach `00_MEMORY/alerts/auto_process_watchdog.md` inkl. Desktop-Benachrichtigung und beendet verwaiste/überlaufende Batch-Prozesse (`memory_indexer.py`, `crystallize_memory.py`, `dreaming.py`, `export_session.py`, `system_hygiene.py`) ab 2,5 GB RAM bzw. 60 min + 1,5 GB RAM per `SIGTERM`.
- **Indexer-Serialisierung & 8-GB-RAM-Schutz (`scripts/memory_indexer.py`):** Workspace-Prozess-Lock (`indexer_lock()`) verhindert paralleles Laden mehrerer ONNX-Modelle; harter Absatz-/Chunk-Längen-Deckel (`1500` Zeichen Chunk / `2000` Zeichen Embed) sowie RAM-adaptive `batch_size` (`16` bei <= 9 GB RAM, sonst `32`) in allen Embedding-Pfaden (`index_file()` und `scan_active_harness()`).

### Von `v0.4.7` auf `v0.4.8`
- **Live-Sync von `antigravity_ls.json` & Desktop-Fallback (`scripts/relay_bridge.py`, `scripts/memory.py`, `scripts/memory_retriever.py`):** Da Antigravity `ANTIGRAVITY_LS_ADDRESS` und `ANTIGRAVITY_CSRF_TOKEN` nur an Agenten-Shell-Befehle (`run_command`) und nicht an Hooks übergibt, aktualisiert `save_antigravity_ls_state()` die Datei `00_MEMORY/state/antigravity_ls.json` ab sofort automatisch bei jedem Aufruf der zentralen CLI-Skripte. Schlägt `CreateConversation` dennoch fehl (z. B. direkt nach einem App-Neustart), löst `relay_bridge.py` zusätzlich eine native Desktop-Benachrichtigung aus.

### Von `v0.4.8` auf `v0.4.9`
- **Zeilenende-normalisierter Indexer & Chunk-Cache (`scripts/memory_indexer.py`):** `get_file_hash()` normalisiert `\r\n`/`\r` auf `\n`, damit OS-Wechsel (Windows ↔ macOS) keine unnötigen Re-Embeddings auslösen. Zudem prüft `index_file()` vor dem Embedding bestehende `content_hash`-Werte in `chunks` und bettet nur tatsächlich neue oder geänderte Abschnitte ein.
- **Stabile Projekt-Bindung beim Relay-Wakeup (`scripts/relay_bridge.py`):** `save_antigravity_ls_state()` ignoriert `outside-of-project` und bewahrt eine bestehende gültige `project_id`; `try_wake_antigravity()` unterstützt zudem `relay.antigravity_project_id` in `00_MEMORY/instance_config.json`, damit per Relay geweckte Chats zuverlässig im konfigurierten Projekt statt außerhalb geöffnet werden.

### Von `v0.4.9` auf `v0.5.0`
- **Context-Filter MCP v1.2.0 (`tools/scripts/context_filter_mcp.py`, `architecture/08_CONTEXT_FILTERING_AND_DREAMING_CONSOLIDATION.md`):** Vollständiger Abgleich mit Headroom-JSON-Kompression, 24h-TTL-Bereinigung und automatischer Schema-Migration. Neu hinzugekommen sind `ctx_batch` (Bündelung mehrerer Shell-Befehle), `ctx_stats` (deterministische Byte-/Token-Ersparnis-Statistik), `ctx_purge` (gezielte Puffer-Bereinigung), ein SSRF-Schutz in `ctx_read_url` (Blockade privater/lokaler Ziel-IPs) sowie eine deterministische Secret-Maskierung vor dem Schreiben in SQLite.

### Von `v0.5.0` auf `v0.5.1`
- **System-Selbstmodell & Stammdaten-Profil (`templates/AGENTS.md`, `templates/PROFILE.md`, `tools/init_instance.py`):** Neuer kompakter Abschnitt `1b. System Self-Model & Knowledge Boundaries` in `AGENTS.md` gegen falsche Vollständigkeitsannahmen aus punktuellen Hook-Splittern; neues optionales Langsam-Fakten-Profil `00_MEMORY/PROFILE.md` (Zone 1: niemals überschreiben).
- **Hook-Spezifität & dynamische Gedächtnis-Landkarte (`tools/scripts/memory_preinvocation_hook.py`):** Vollständige Prompt-Auswertung (`MAX_KEYWORDS = 16`, Spezifitäts-Ranking, exaktes Matching für kurze Akronyme, bereinigte DE/EN-Stoppwörter) plus einmalige, dynamisch erzeugte Gedächtnis-Landkarte beim ersten Turn (`__memory_map__`).
- **Reiner Lese-Drift-Check & Provider-Fix (`tools/scripts/dreaming.py`):** Neue rein lesende Prüfung `check_profile_drift()` meldet potenzielle Profil-Abweichungen über `00_MEMORY/alerts/auto_profile_drift.md`, ohne jemals selbst in `PROFILE.md` zu schreiben; zusätzlich Bereinigung eines veralteten Provider-Aufrufs in `audit_semantic_clusters_and_conflicts()`.
- **Trigger-Schärfung (`skills/memory-recall/SKILL.md`):** Greift nun verbindlich auch bei freien Monologen/Erzählungen zu Biografie, Qualifikationen, Gesundheit, Haushalt oder laufenden Projekten und prüft zuerst `PROFILE.md` sowie dezentrale `.agents/OVERVIEW.md`-Hubs.
- **Integritäts-Budget (`tools/scripts/check_integrity.py`):** Startup-Budget für `AGENTS.md` auf `45` Zeilen / `4000` Bytes angepasst.

### Von `v0.5.1` auf `v0.5.2`
- **Zentrale Gemini-Modell-Konfiguration (`tools/scripts/dreaming.py`, `tools/scripts/crystallize_memory.py`, `tools/scripts/cockpit.py`):** Hartcodierte Modellnamen (`gemini-4-hydrogen`) entfernt. Alle Skripte lesen `GEMINI_MODEL` zentral aus der Umgebung bzw. den `.env`-Kandidaten (Fallback: `gemini-helium`), sodass künftige Modellwechsel an genau einer Stelle erfolgen.

### Von `v0.5.2` auf `v0.5.3`
- **Schärfung der Anti-Mirroring-Regel (`templates/STYLE_AND_GUARDRAILS.md`):** Klare Bereichsgrenze ergänzt — aktive Prüfung auf blinde Flecken, ungeprüfte Prämissen, Zielkonflikte und Konsequenzen zweiter Ordnung gilt verbindlich bei Planungs-, Strategie-, Fach- und Entscheidungsfragen; bei freien Beobachtungen oder persönlichen Schilderungen bleibt die gemeinte Bedeutung stehen (kein Fehler-Konstruktionszwang).
- **Plattformübergreifende Hooks & Windows-UTF-8 (`templates/hooks.json`, `tools/scripts/*_hook.py`, `tools/scripts/verify_upgrade.py`):** Hook-Befehle nutzen die OS-neutrale Fallback-Kette `python3 ... || python ... || py -3 ...` (funktioniert unter `sh -c` auf macOS/Linux und `cmd /c` auf Windows); `memory_preinvocation_hook.py`, `alerts_session_hook.py` und `falsification_stop_hook.py` erzwingen unter Windows UTF-8 auf `stdin`/`stdout`, damit Umlaute und Auslassungszeichen keine stillen Abstürze auslösen; `verify_upgrade.py` akzeptiert die Fallback-Kette.

### Von `v0.5.3` auf `v0.5.4`
- **macOS iCloud-Sync-Fix (`tools/scripts/check_cloud_sync.py`):** Klammerfehler in der `foreground`-Zeilenauswahl behoben und Erkennung für Apples datenschutzgekürzten iCloud-Container (`c{1}m.a{3}e.C{7}s` neben `CloudDocs` unter macOS 26+/27+) ergänzt, damit Drittanbieter-Container (z. B. WhatsApp) keine Fehlalarme auslösen.
- **OS-Portabilität & Zero-PII-Bereinigung (`tools/scripts/export_session.py`, `crystallize_memory.py`, `cockpit.py`, `health_watchdog.py`, `skills/guardrails-sop/SKILL.md`):** Alle verbliebenen macOS-spezifischen `.local/venv/bin/python3`- und `~/Library/Logs`-Pfade auf dynamische macOS/Linux/Windows-Auflösung umgestellt; persönliche Pfad-/Namensreste aus Core-Skripten entfernt (`crystallize_memory.py` nutzt `vectors_dir` aus `instance_config.json`).
- **Harness-unabhängige Hooks (`tools/scripts/safety_pretool_hook.py`, `memory_preinvocation_hook.py`, `falsification_stop_hook.py`, `verify_upgrade.py`, `architecture/06_CROSS_HARNESS_ENTRY_AND_THE_TRIAD.md`, `templates/bootstrap.md`, `UPGRADE.md`):** Alle vier Hook-Skripte verarbeiten neben Antigravity-Payloads nun auch Standard-Hook-Payloads und Tool-Namen anderer Harnesses (OpenCode, Claude Code, Goose, Hermes, Codex) und schützen auch `.claude/settings.json` sowie `.opencode/plugins/`. `bootstrap.md`, `UPGRADE.md` und Architektur-Doku verpflichten den Agenten, die vier kanonischen Python-Hooks jeweils nativ in der aktiven Harness einzurichten.

### Von `v0.5.4` auf `v0.6.0`
- **Loop-, Lese-, Fakten- & Präfix-Cache-Disziplin (`templates/AGENTS.md`):** Neue Punkte `2.5` (*Output Budget, Read Discipline & Loop Brakes*) und `2.6` (*Evidence & Prefix-Cache Discipline*) direkt im kanonischen Start-Template verankert (vorab begrenzte Ausgaben, ~150-Zeilen-Limit nach Suche, kein Replay-Ballast, kein `sleep`/Polling, Tool-Moratorium bei reinen Synthesen, Beleg-Treue statt Rückschluss aus Suchtreffern sowie Schutz des KV-Prefix-Caches durch statischen Prompt-Anfang). `OpenCode` explizit in der unterstützten Harness-Aufzählung ergänzt. Bestands-Instanzen übernehmen die Punkte chirurgisch in ihre lokale `AGENTS.md` (Zone 2).

### Von `v0.6.0` auf `v0.6.1`
- **Integritäts-Ausschlüsse & saubere Modul-Erkennung (`tools/scripts/check_integrity.py`):** Liest `integrity_ignore_dirs` und `integrity_ignore_modules` aus `00_MEMORY/instance_config.json`, schließt OS-Systemordner (`Library`, `.Trash`, `Applications`, `AppData`) standardmäßig bereits beim Verzeichnisdurchlauf aus (`dirnames[:]`) und ignoriert in `modules/` Dateien mit ausdrücklichem Nicht-Modul-Frontmatter (`type:` außerhalb von `module`/`domain`/etc.).
- **Kopf+Schwanz-Logging (`tools/scripts/heartbeat.py`):** Kürzt lange Job-Ausgaben auf Anfang + Ende (`[:2000]` + `[-2000:]` für `stdout`, `[:1000]` + `[-1000:]` für `stderr`), damit die erste Fehlerzeile bei Integritätsmeldungen nicht mehr abgeschnitten wird.
- **Optionale, harness-unabhängige Autoreparatur (`tools/scripts/system_hygiene.py`):** Über `auto_remediate` in `00_MEMORY/instance_config.json` konfigurierbar (Standard: aus), mit Befund-Hash-Cooldown (`cooldown_hours`), harter Scope-Grenze auf lokale `00_MEMORY/`-Dateien (nie geteilte Cloud-/Systemordner) und anschließender Nachprüfung durch `check_integrity.py`.
