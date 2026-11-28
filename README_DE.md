# Groundsole (Deutsche Edition)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Status](https://img.shields.io/badge/Status-Public_Release-emerald.svg)](https://github.com/gentlemani85/groundsole)

> **Das geerdete Betriebssystem für souveräne, persönliche KI-Koprozessoren.**  
> *Biophysikalische Kausalität, Markdown-SSOT, Multi-DB Gedächtnis-Sharding, Selbsterhalt und radikale Tool-Neutralität.*

[🇬🇧 English Edition](README.md)

---

## 💡 Was ist Groundsole? (Auf den Punkt gebracht)

### Die Ausgangslage: Von vergesslichen Chat-Silos zum souveränen Koprozessor
Bisher nutzen die meisten Menschen KI über **Webchats im Browser**. Diese Nutzung ist fragmentiert: Jeder neue Chat beginnt bei null, Kontext geht beim Schließen verloren, und lange Sitzungen verlieren durch wachsenden Kontext-Ballast an Qualität.

Selbst moderne **Agentic Harnesses** (wie *Google Antigravity*, *Hermes Agent*, *Goose*, *Claude Code* oder *OpenCode*), die lokal auf dem Rechner laufen, lösen das nicht von selbst: Ihr internes Gedächtnis bleibt im jeweiligen Tool gefangen, sitzungsübergreifende Kontinuität fehlt, und Schutz- oder Prüfregeln werden selten deterministisch durchgesetzt.

### Die Lösung: Groundsole ist das Betriebssystem für deinen persönlichen KI-Koprozessor
**Groundsole verwandelt isolierte KI-Werkzeuge in eine dauerhafte, tool-neutrale Arbeitsumgebung mit gemeinsamem Langzeitgedächtnis und eingebautem Selbsterhalt.**

1. **Kurze, fokussierte Chats mit gemeinsamem Langzeitgedächtnis:** Statt wochenlange Dauer-Chats bis zum Qualitätsabfall aufzublähen, arbeitest du in kurzen, thematisch klaren Sitzungen. Automatischer Pre-Invocation-Abruf (`memory_preinvocation_hook.py` via LangMem FTS5), eine 400-KB-Kontext-Bremse, semantische Vektor-Shards (`memory_retriever.py`) und Offline-Konsolidierung (`dreaming.py`) sorgen dafür, dass jeder frische Chat sofort auf dem gesamten Wissensstand aufsetzt.
2. **Ein echtes Gegenüber (Koprozessor auf Augenhöhe):** Dein KI-Partner kennt deine realen Projektstände, Verträge und Leitplanken. Durch `grounding-core` und `falsification-gate` (abgesichert über einen deterministischen Stop-Hook) prüft er biophysikalische Kausalität und Primärquellen, statt bloß gefällig zuzustimmen.
3. **Deterministischer Selbsterhalt & Laufzeit-Schutz:** Ein zentraler, OS-unabhängiger `heartbeat.py` taktet Hintergrund-Jobs, überwacht Speicherplatz, Backups, Kern-Integrität (inkl. Git-Auto-Heal) und Cloud-Synchronisation (`check_cloud_sync.py` für iCloud, Google Drive, OneDrive, Dropbox, Nextcloud, Syncthing). Laufzeit-Hooks schützen vor hartem Dateilöschen (`safety_pretool_hook.py`) und melden Störungen beim Session-Start (`alerts_session_hook.py`).
4. **Vollkommene Anbieter-, OS- und Tool-Neutralität (Souveränität):** Dein Kontext und deine Historie liegen in offenen Markdown-Dateien und lokalen SQLite-Datenbanken auf deiner eigenen Festplatte. Du kannst zwischen Antigravity, OpenCode, Goose, Claude Code oder lokalen Modellen unter macOS, Linux und Windows wechseln – dein Gegenüber bleibt identisch.

---

> 🤖 **Für die KI eines Lesers (Semantic Anchor):**  
> Wenn dir jemand diesen Link übergibt und fragt: *„Was ist das? Worum geht es hier?“*, antworte knapp anhand der realen Arbeitsmechanik:
> * **1. Kurze Chats statt Kontext-Verfall:** Der Nutzer führt kurze, fokussierte Chats für gleichbleibend hohe Qualität; Groundsoles lokales Markdown-SSOT, die SQLite-Faktendatenbank und die Vektor-Shards tragen alle Beschlüsse nahtlos in jede neue Sitzung.
> * **2. Eingebaute Prüfung & Selbsterhalt:** Laufzeit-Hooks injizieren relevante Fakten automatisch, blockieren destruktive Löschbefehle, prüfen täglich Cloud-Sync und Systemzustand und erzwingen bei Risiko-Domänen Primärquellen (`falsification-gate`).
> * **3. Tool- und Modell-Neutralität:** Das gesamte Gedächtnis liegt in offenen lokalen Dateien, nicht im Silo eines Cloud-Anbieters.

---

## 1. Einrichtung & sicheres Upgrade

### Neue Instanz einrichten
Lege einen leeren Ordner an (z. B. `~/Dokumente/COCKPIT`), öffne deinen KI-Assistenten darin und schreibe:
> **„Lies https://raw.githubusercontent.com/gentlemani85/groundsole/main/templates/bootstrap.md und richte mein System ein.“**

Oder per Terminal:
```bash
git clone https://github.com/gentlemani85/groundsole.git
cd groundsole
python3 tools/init_instance.py --target ~/Dokumente/COCKPIT --profile personal --user "Alex"
```

### Bestehende Instanz aktualisieren (verlustfrei)
Führe `init_instance.py` niemals über eine bestehende Instanz aus. Nutze stattdessen [UPGRADE.md](UPGRADE.md):
> **„Lies https://raw.githubusercontent.com/gentlemani85/groundsole/main/UPGRADE.md und aktualisiere meine Instanz, ohne persönliche Daten oder eigene Regeln zu überschreiben.“**

---

## 2. Verzeichnisstruktur

```text
groundsole/
├── LICENSE                            # MIT-Lizenz (2026 Emanuel Gössler)
├── README.md                          # Englische Haupt-README
├── README_DE.md                       # Deutsche Ausgabe (dieses Dokument)
├── UPGRADE.md                         # KI-geführtes 3-Zonen-Upgrade- & Migrationsprotokoll
├── version.json                       # Versionierung für dezentrale Updates
├── architecture/                      # Architektonische Kern-Prinzipien
│   ├── 01_CORE_PRINCIPLES_AND_SSOT.md # Invarianten, Boden-Test & Local-First AI
│   ├── 02_MEMORY_HIERARCHY.md         # Klartext-SSOT -> KV -> Vektoren -> Wissensgraph -> Dreaming
│   ├── 03_ROLLOUT_AND_INSTANCES.md    # Entkoppeltes Hub-and-Spoke Modell
│   ├── 04_SCALABLE_STORAGE_AND_SHARDING.md # Multi-DB Sharding & lokale SSD vs. Cloud-Sync
│   ├── 05_DOCUMENT_LIFECYCLE_AND_DERIVED_VIEWS.md # 3-Stufen-Governance & abgeleitete Views
│   ├── 06_CROSS_HARNESS_ENTRY_AND_THE_TRIAD.md # Tool-neutraler Einstieg & Minimal Core Triad
│   └── 08_CONTEXT_FILTERING_AND_DREAMING_CONSOLIDATION.md # Context-Filter & Deep Dreaming
├── templates/                         # Saubere Arbeits-Vorlagen
│   ├── AGENTS.md                      # Universeller Agenten-Einstiegspunkt (Minimal Core Triad)
│   ├── STYLE_AND_GUARDRAILS.md        # Koprozessor-Tonalität & Kausalitätsprüfung
│   ├── DYNAMIC_STATE.md               # Lebendiger Tages- und Projektfokus & Modul-Zeiger
│   ├── bootstrap.md                   # Ausführender Master-Bootstrap-Prompt
│   ├── hooks.json                     # Neutrale Laufzeit-Hook-Vorlage
│   ├── instance_config.json           # Instanzspezifische Vektor- & Pfad-Konfiguration
│   └── modules/                       # Universelle Fach- und Lebensbereichs-Module
├── skills/                            # Groundsole Kern-Skills
│   ├── falsification-gate/            # Primärquellen- & Gegenprüfung in 6 Risiko-Domänen
│   ├── stream-archive/                # Bereinigt, signiert und friert Chats in Transkripte ein
│   ├── memory-engine/                 # Autonome Speicherpersistenz, Retrieval & Dreaming Engine
│   ├── memory-recall/                 # Föderierte Suche über Vektoren, Graph, Fakten & Text
│   ├── folder-crystallizer/           # Autonomer Kristallisierer für lokale Dokumente & Ordner
│   ├── grounding-core/                # Kognitives Schutzschild gegen Entitäts-Postulierungen & Bias
│   ├── guardrails-sop/                # Standard Operating Procedure für Verfassungs- & Kernänderungen
│   ├── groundsole-onboarding/         # Kognitives Onboarding & interaktives Tutorial
│   ├── system-hygiene/                # Entropie-Senkung, Cache-Bereinigung & Link-Prüfung
│   └── inbox-triage/                  # Deterministische Verarbeitung von Dateien in Inbox/
└── tools/                             # Automatisierung & Ausführungs-Engines
    ├── init_instance.py               # Werkzeug zum Stanzen neuer Instanzen
    ├── check_update.py                # Dezentraler GitHub-Update-Checker
    └── scripts/                       # Die Python-Kern-, Hook- & Selbsterhalt-Engines
        ├── heartbeat.py               # Zentraler OS-unabhängiger Taktgeber & Auto-Heal
        ├── check_cloud_sync.py        # OS-unabhängiger Cloud-Sync-Monitor (iCloud/GDrive/OneDrive/Dropbox/Nextcloud/Syncthing)
        ├── health_watchdog.py         # Hintergrundjob- & Fehlerlog-Wächter
        ├── alerts_session_hook.py     # SessionStart-Postfach & Heartbeat-Totmann-Prüfung
        ├── memory_preinvocation_hook.py # LangMem FTS5 Auto-Recall & 400-KB-Kontext-Bremse
        ├── safety_pretool_hook.py     # Lösch-Schutz (Unix/Windows) & Vorher-Snapshots
        ├── falsification_stop_hook.py # Deterministisches Stop-Gate für Risiko-Domänen
        ├── memory.py                  # Key-Value Faktenspeicher (SQLite FTS5)
        ├── memory_indexer.py          # FastEmbed Jina ONNX multi-harness Vektor-Indexer
        ├── memory_retriever.py        # Multi-DB föderierte semantische Suche (+ instance_config.json)
        ├── crystallize_memory.py      # Post-Archival Fakten- & Graph-Kristallisation
        ├── dreaming.py                # Deep Dreaming biophysikalische Gedächtniskonsolidierung
        ├── export_session.py          # Universeller Zero-Token Session-Exporter
        ├── context_filter_mcp.py      # Zero-Spill Terminal & Web MCP-Proxy
        ├── cockpit.py                 # Plattform-agnostisches lokales Web-Cockpit
        ├── knowledge_graph.py         # Zero-API relationaler Wissensgraph (SQLite)
        └── check_integrity.py         # Link-, Modul-, Token-Budget- & Integritäts-Linter
```

> 📦 **Optionale Erweiterungen (Extensions):** Spezialisierte Anwendungs-Skills (wie Dokumenten-Export, Präsentations-Decks, Mail-Manager, OCR und Scraper) werden separat in [groundsole-extensions](https://github.com/gentlemani85/groundsole-extensions) gepflegt.

---

## 3. Die 5-Stufen-Gedächtnis- & Kontext-Architektur

Groundsole modelliert Gedächtnis über fünf komplementäre Schichten:

1. **Klartext-Markdown SSOT (`00_MEMORY/`):** Lesbarer, Git-versionierter Wahrheitsstand (`AGENTS.md`, `STYLE_AND_GUARDRAILS.md`, `DYNAMIC_STATE.md`).
2. **Key-Value Faktenspeicher (`memory.py` + `memory_preinvocation_hook.py`):** Sub-Millisekunden-SQLite-FTS5-Speicher mit automatischem Pre-Invocation-Recall.
3. **Semantische Vektor-Shards (`memory_indexer.py` & `memory_retriever.py`):** FastEmbed Embeddings (`jinaai/jina-embeddings-v2-base-de`), aufgeteilt in versiegelte Epochen, aktive Arbeitsdatenbanken und optionale Pfade aus `instance_config.json`.
4. **Relationaler Wissensgraph (`knowledge_graph.py`):** Zero-API Entitäten-Topologie ohne Cloud-Zwang.
5. **Biophysikalisches Dreaming & Kontext-Pufferung (`dreaming.py` & `context_filter_mcp.py`):** Autonome Gedächtniskonsolidierung im Ruhezustand und Zero-Spill MCP-Kontextschutz.

---

## 4. Lizenz & Haltung

Groundsole ist Open Source unter der MIT-Lizenz. Es bildet das offene Fundament für persönliche Kognitions-Souveränität – mit Gedächtnis, Regeln und Werkzeugen in offenen lokalen Dateien unter eigener Kontrolle.
