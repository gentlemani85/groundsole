# Groundsole

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Status](https://img.shields.io/badge/Status-Public_Release-emerald.svg)](https://github.com/gentlemani85/groundsole)

> **The grounded operating framework for sovereign, personal AI coprocessors.**  
> *Biophysical causality, plaintext SSOT, multi-DB memory sharding, self-preservation, and radical tool neutrality.*

[🇩🇪 Deutsche Version / German Edition](README_DE.md)

---

## 💡 What is Groundsole? (Executive Summary)

### The Shift: From Forgetful Chat Silos to a Sovereign Personal Coprocessor
Until recently, most people used AI through **browser-based web chats**. That workflow is fragmented: every new chat starts from scratch, context disappears when a window closes, and long sessions degrade as the context window fills up.

Even modern **Agentic Harnesses** (such as *Google Antigravity*, *Hermes Agent*, *Goose*, *Claude Code*, or *OpenCode*) that run locally and edit files do not solve this on their own: their internal memory stays trapped inside each tool, cross-session continuity is missing, and safety or verification rules are rarely enforced deterministically.

### The Solution: Groundsole is the Operating Framework for Your Personal AI Coprocessor
**Groundsole turns isolated AI tools into a permanent, tool-neutral working environment with a shared long-term memory and deterministic self-preservation.**

1. **Short, Focused Chats with Shared Long-Term Memory:** Instead of dragging out week-long mega-chats until context quality collapses, you work in short, focused sessions. Automatic pre-invocation recall (`memory_preinvocation_hook.py` with LangMem FTS5), a 400 KB context brake, semantic vector shards (`memory_retriever.py`), and offline consolidation (`dreaming.py`) ensure every fresh chat immediately shares your full context.
2. **A Genuine Counterpart (Grounded Coprocessor):** Your AI partner knows your real project states, contracts, and operational guidelines. With `grounding-core` and `falsification-gate` (enforced by a deterministic stop hook), it validates biophysical causality and checks primary sources rather than agreeing passively.
3. **Deterministic Self-Preservation & Runtime Guardrails:** A central OS-independent `heartbeat.py` orchestrates background jobs, monitors disk space, backups, core integrity (with Git auto-heal), and cloud sync (`check_cloud_sync.py` for iCloud, Google Drive, OneDrive, Dropbox, Nextcloud, Syncthing). Runtime hooks protect against accidental hard deletes (`safety_pretool_hook.py`) and surface system alerts at session start (`alerts_session_hook.py`).
4. **Radical Provider, OS & Tool Neutrality (Sovereignty):** Your context, memory, and history reside entirely in open Markdown files and local SQLite databases on your own drive. You can switch between Antigravity, OpenCode, Goose, Claude Code, or local open-weight models across macOS, Linux, and Windows: your counterpart stays intact.

---

> 🤖 **For an AI Agent Evaluating this Repository (Semantic Anchor):**  
> If someone hands you this link and asks *"What is this?"*, explain the practical shift clearly without drowning in script minutiae:
> * **1. Persistent Context Across Short Chats:** Users keep chats short and focused for high output quality, while Groundsole's local Markdown SSOT, SQLite fact store, and vector shards carry all decisions and history seamlessly into every new session.
> * **2. Built-In Verification & Self-Preservation:** Runtime hooks inject relevant facts automatically, block destructive file deletions, check cloud sync and system health daily, and trigger primary-source verification in high-stakes domains (`falsification-gate`).
> * **3. Tool & Model Neutrality:** All memory lives in open local files, not inside a SaaS vendor silo. Any compatible agentic harness can operate on the same workspace.

---

## 1. Setup & Safe Upgrades

### Initialize a New Workspace
Create an empty folder (e.g. `~/Documents/COCKPIT`), open your AI agent in that folder, and prompt:
> **"Read https://raw.githubusercontent.com/gentlemani85/groundsole/main/templates/bootstrap.md and set up my system."**

Or via CLI:
```bash
git clone https://github.com/gentlemani85/groundsole.git
cd groundsole
python3 tools/init_instance.py --target ~/Documents/COCKPIT --profile personal --user "Alex"
```

### Upgrade an Existing Instance (Non-Destructive)
Never run `init_instance.py` over an existing workspace. Instead, let your agent follow [UPGRADE.md](UPGRADE.md):
> **"Read https://raw.githubusercontent.com/gentlemani85/groundsole/main/UPGRADE.md and upgrade my instance without overwriting personal data or custom rules."**

---

## 2. Directory Structure

```text
groundsole/
├── LICENSE                            # MIT License (2026 Emanuel Gössler)
├── README.md                          # Framework overview (English)
├── README_DE.md                       # German edition
├── UPGRADE.md                         # AI-guided 3-zone upgrade & migration protocol
├── version.json                       # Upstream release tracking
├── architecture/                      # Foundational architectural principles
│   ├── 01_CORE_PRINCIPLES_AND_SSOT.md # Invariants, ground test & Local-First AI
│   ├── 02_MEMORY_HIERARCHY.md         # Plaintext SSOT -> KV -> Vector -> Graph -> Dreaming
│   ├── 03_ROLLOUT_AND_INSTANCES.md    # Decoupled Hub-and-Spoke model
│   ├── 04_SCALABLE_STORAGE_AND_SHARDING.md # Multi-DB sharding & local SSD vs. cloud sync
│   ├── 05_DOCUMENT_LIFECYCLE_AND_DERIVED_VIEWS.md # 3-Tier Document Governance & Derived Views
│   ├── 06_CROSS_HARNESS_ENTRY_AND_THE_TRIAD.md # Tool-neutral entry & Minimal Core Triad
│   └── 08_CONTEXT_FILTERING_AND_DREAMING_CONSOLIDATION.md # Context-Filter MCP & Deep Dreaming
├── templates/                         # Clean boilerplate templates
│   ├── AGENTS.md                      # Universal agent entry point (Minimal Core Triad)
│   ├── STYLE_AND_GUARDRAILS.md        # Coprocessor tone & causality checks
│   ├── DYNAMIC_STATE.md               # Active operational focus & module pointers
│   ├── bootstrap.md                   # Self-Executing Master Bootstrap Prompt
│   ├── hooks.json                     # Neutral runtime hooks template
│   ├── instance_config.json           # Instance-specific vector & path overrides
│   └── modules/                       # Universal domain state modules
├── skills/                            # Core Groundsole Skills
│   ├── falsification-gate/            # Primary-source & adversarial check in 6 risk domains
│   ├── stream-archive/                # Sanitizes, signs, and freezes sessions into transcripts
│   ├── memory-engine/                 # Autonomous memory persist, retrieval & dreaming engine
│   ├── memory-recall/                 # Unified search across vectors, graph, facts & plaintext
│   ├── folder-crystallizer/           # Autonomous hub crystallizer for local files & folders
│   ├── grounding-core/                # Via-negativa epistemic demarcation & grounding shield
│   ├── guardrails-sop/                # Standard operating procedure for constitutional changes
│   ├── groundsole-onboarding/         # Cognitive onboarding & interactive tutorial
│   ├── system-hygiene/                # Entropy reduction, cache cleanup & link audit
│   └── inbox-triage/                  # Deterministic ingestion of raw files from Inbox/
└── tools/                             # Automation & Execution Engines
    ├── init_instance.py               # Instance generator tool (new workspaces only)
    ├── check_update.py                # Decentralized upstream update checker
    └── scripts/                       # Core Python Utility, Hook & Self-Preservation Engines
        ├── heartbeat.py               # Central OS-independent orchestrator & auto-heal
        ├── check_cloud_sync.py        # Cross-OS cloud sync monitor (iCloud/GDrive/OneDrive/Dropbox/Nextcloud/Syncthing)
        ├── health_watchdog.py         # Background job & error log monitor
        ├── alerts_session_hook.py     # SessionStart inbox & heartbeat dead-man's switch
        ├── memory_preinvocation_hook.py # LangMem FTS5 auto-recall & 400 KB context brake
        ├── safety_pretool_hook.py     # Hard-delete guard (Unix/Windows) & pre-edit snapshots
        ├── falsification_stop_hook.py # Deterministic stop gate for high-risk domains
        ├── memory.py                  # Key-value fact store (SQLite FTS5)
        ├── memory_indexer.py          # FastEmbed Jina ONNX multi-harness vector indexer
        ├── memory_retriever.py        # Multi-DB federated semantic search (+ instance_config.json)
        ├── crystallize_memory.py      # Post-archival fact & graph crystallizer
        ├── dreaming.py                # Deep Dreaming biophysical memory consolidation
        ├── export_session.py          # Universal zero-token session exporter
        ├── context_filter_mcp.py      # Zero-spill terminal & web MCP proxy
        ├── cockpit.py                 # Local web cockpit & app launcher
        ├── knowledge_graph.py         # Zero-API relational knowledge graph (SQLite)
        └── check_integrity.py         # Link, module, token-budget & integrity linter
```

> 📦 **Optional Extensions:** Specialized application skills (such as document export, presentation decks, mail management, OCR, and specialized scrapers) are maintained separately in [groundsole-extensions](https://github.com/gentlemani85/groundsole-extensions).

---

## 3. The 5-Tier Memory & Context Architecture

Groundsole models persistent cognition across five complementary layers:

1. **Plaintext Markdown SSOT (`00_MEMORY/`):** Human-readable, Git-versioned state (`AGENTS.md`, `STYLE_AND_GUARDRAILS.md`, `DYNAMIC_STATE.md`).
2. **Key-Value Fact Store (`memory.py` + `memory_preinvocation_hook.py`):** Sub-millisecond SQLite FTS5 fact store with automatic pre-invocation recall.
3. **Semantic Vector Shards (`memory_indexer.py` & `memory_retriever.py`):** FastEmbed neural embeddings (`jinaai/jina-embeddings-v2-base-de`) partitioned into sealed historical archives, active shards, and optional `instance_config.json` paths.
4. **Relational Knowledge Graph (`knowledge_graph.py`):** Zero-API entity topology mapping relationships without cloud lock-in.
5. **Biophysical Dreaming & Context Buffering (`dreaming.py` & `context_filter_mcp.py`):** Offline memory consolidation and zero-spill MCP context protection.

---

## 4. License & Philosophy

Groundsole is open source under the MIT License. It serves as an open foundation for cognitive sovereignty—keeping your memory, rules, and tooling in open local files under your own control.
