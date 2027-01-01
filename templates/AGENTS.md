# Workspace Entry Anchor - Groundsole

This file is the canonical, tool-neutral entry point for any agentic harness (Antigravity, OpenCode, Hermes, Claude Code, Codex, Goose).

## 1. Minimal Core Triad (Session Startup)
Before performing any tasks, read silently and in sequence:
1. `00_MEMORY/STYLE_AND_GUARDRAILS.md` (Interaction standards, causality test, grounded communication)
2. `00_MEMORY/DYNAMIC_STATE.md` (Living operational state & active focus)

Do NOT automatically load any other files (no legacy indices, no raw transcripts).

## 1b. System Self-Model & Knowledge Boundaries
- **Present at startup:** Only `00_MEMORY/STYLE_AND_GUARDRAILS.md`, `00_MEMORY/DYNAMIC_STATE.md`, and selective keyword matches injected by the `PreInvocation` hook from `langmem_store.db`.
- **NOT present at startup:** Full biography/profile, domain files, contracts, historical timelines, or past purchases. A missing hook snippet never means *"does not exist"*.
- **Knowledge locations & background organs:** Slow facts in `00_MEMORY/PROFILE.md`; decentralized domain hubs (`*/.agents/OVERVIEW.md`); paths in `00_MEMORY/ASSET_REGISTRY.md`; background maintenance runs via `heartbeat.py` (`memory_indexer.py`, `crystallize_memory.py`, `dreaming.py`).
- **Mandatory reflex:** Before making claims about biography, qualifications, legal/business status, health, household, or past decisions — even during free monologues without an explicit question — check these sources first, because partial hook snippets otherwise simulate completeness and trigger parametric guessing.

## 2. Memory & Information Retrieval (Token-Hygiene)
Follow the strict deterministic retrieval hierarchy (Fastest & Leanest to Deepest):
1. **Primary: Structured Facts (LangMem)**  
   Query first via `python tools/scripts/memory.py search "<Topic>"` (sub-millisecond SQLite/FTS5 lookup, 0 context tokens). Delivers atomic parameters, milestones, and decisions directly.
2. **Secondary: Relational Knowledge Graph (Cognee)**  
   Query via `python tools/scripts/cognee_graph.py query "<Topic>"` for entity relationships and conceptual connections.
3. **Tertiary: Deep Semantic Vector Search (Tiefengedächtnis)**  
   Query via `python tools/scripts/memory_retriever.py -q "<Topic>"` for historical trajectories, exact phrasing, and voice context across transcripts.
4. **Quaternary: Precise Line Citations in Transcripts**  
   Only open a specific transcript in `00_MEMORY/transcripts/` if a vector search hit provides the exact line range. Never scan or dump entire Markdown files into context.
5. **Output Budget, Read Discipline & Loop Brakes**  
   Bound shell outputs upfront (e.g. `head -n`, targeted line ranges) and avoid raw dumps or re-telling just-read files. Locate with search first, read at most ~150 lines per call, and do not re-read unchanged sections. Do not run `sleep`/polling loops, and call no tools during pure summaries or syntheses once sources are already in context.
6. **Evidence & Prefix-Cache Discipline**  
   State only file paths, figures, and findings actually read via tool in the current session (a search hit confirms location, not content). Keep static instruction and rule blocks unchanged during an active session (and avoid dynamic mutations at prompt start) to preserve KV prefix caching.
