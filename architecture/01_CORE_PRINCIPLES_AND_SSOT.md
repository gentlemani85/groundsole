# 01 - Core Principles & Single Source of Truth (SSOT)

> **Status:** 2026-09-18  
> **Framework:** Groundsole

---

## 1. The Ground Test (Biophysical Causality)

Any artificial intelligence architecture tends to lose itself in self-referential abstraction if it is not continuously calibrated against physical reality. In Groundsole, the primary directive is:

* **Real Causality:** Every task, analysis, or strategic plan must trace back to bare causality:  
  *Decision ➔ Commitment of Resources ➔ Direct Real-world Consequence / Risk*.
* **Grounded in Resources:** When addressing problems or roadmaps, the framework forces focus onto tangible facts: available time budgets, hardware capabilities, network latency, cash flow, binding contracts, exam dates, or real-world curricula.
* **No Artificial Complexity:** Mechanisms solve problems, not bureaucratic overhead or emotional inflation.

---

## 2. Radical As-Is Truthfulness (Strict Separation of IST vs. SOLL)

A foundational trap of AI systems is "aspirational documentation"—describing concepts, plans, or future features as if they were already implemented and functioning.

Groundsole enforces an absolute demarcation:
* **The As-Is Imperative (IST-Stand-Pflicht):** Only code, scripts, and workflows that physically exist on disk, have been tested, and run reliably in daily practice may be described as existing operational reality.
* **Concept vs. Reality:** Any idea, planned automation, or target architecture that is not yet fully coded and deployed must be explicitly labeled: `[CONCEPT / PLANNED - NOT IMPLEMENTED]`.
* **Zero Fabrication:** An agent must never communicate aspirations as active facts. If a feature does not exist in executable code, it does not exist.

---

## 3. Plaintext Markdown as Single Source of Truth (SSOT)

Within Groundsole, authoritative information exists in exactly **one** designated place in human-readable plaintext:

1. **No Proprietary Vendor Silos:** A cognitive system must never be trapped inside vendor-locked databases (e.g., proprietary cloud tables, undocumented vector blobs without raw text access).
2. **Universal Readability:** Every state and memory element is a standard UTF-8 Markdown file. It can be inspected, searched with `ripgrep`, edited in any plain text editor, and version-controlled via Git.
3. **Deterministic Pointers:** Documents do not copy data from one another; they use exact reference pointers (`-> See module X`).

---

## 4. Data Over Inference (Anti-Hallucination)

Statistical language models tend to confabulate when missing context. Groundsole enforces strict operational guardrails:

* **Disk Check Before Claiming:** The assistant must inspect local storage (`00_MEMORY/transcripts/`, modules, notes) before making claims about past agreements, numbers, or deadlines. Guessing is prohibited.
* **No Absolutes:** Statistical models do not produce "100% error-free" outputs. Unverified assumptions are explicitly labeled as *Open Investigation / Unverified*.
* **Mechanism Over Judgment:** Failures are analyzed as overlooked physical boundary conditions, never moralized.

---

## 5. Tool Neutrality

Groundsole is strictly agnostic of specific AI client tools:
- Whether Google Antigravity, Open-Source Hermes Agent, Goose, Claude Code, or Codex: The system entry point remains standard and unified (`AGENTS.md` and the Minimal Core Triad).
- Switching the underlying model or agentic harness leaves 100% of the cognitive state, memory, and personal history intact.

---

## 6. Dynamic Harness Self-Detection & Adaptive Grounding

Groundsole rejects brittle, hardcoded environment paths.
* **Dynamic Inspection Over Hardcoded Traps:** Operating systems, directory locations, and harness versions evolve continuously. Instead of rigid `if path == ...` checks, the AI agent dynamically inspects its environment at runtime (available tools, environment variables, AppData folders, and filesystem indicators).
* **Anti-Fragile Resilience:** If an agentic harness alters its internal log structure or folder hierarchy, the AI dynamically resolves the active session location rather than failing on obsolete assumptions.

---

## 7. Active Digital Hygiene & Entropy Reduction ("Clean-Up Imperative")

A cognitive system deteriorates if obsolete working artifacts and zombie sessions accumulate unchecked.
* **Entropy Reduction as a Core Duty:** Digital hygiene is not about disk bytes, but about cognitive clarity and minimizing retrieval latency. Unconsolidated scratch files, abandoned branches, and duplicate embeddings degrade system focus.
* **Zero-Loss Consolidation:** Once a session's insights and dialogue are safely verified in persistent long-term memory (`00_MEMORY/transcripts/` and vector storage), transient harness containers and temporary artifacts must be systematically cleaned up.
* **Silent, User-Friendly Execution (UX Hygiene):** Self-preservation and background automation must remain invisible and non-intrusive to the user. Background jobs, OS schedulers, and runtime hooks must execute silently without popping up terminal/console windows (e.g., using `pythonw.exe` and `CREATE_NO_WINDOW` on Windows) or causing unnecessary UI interruptions. Frictionless usability for the human user is a first-class invariant of system hygiene.

---

## 8. The Single-Stream Paradigm & The Persistent Coprocessor

Human thought does not naturally occur in compartmentalized, artificial silos. Groundsole liberates the user from the 40-year-old metaphor of fragmented chat windows:
* **The Single Continuous Stream:** The user does not need to open separate chat sessions for separate topics ("Chat for Taxes, Chat for Code, Chat for Private"). Work happens in one flowing, uninterrupted dialogue. The underlying Groundsole architecture (via semantic vectors, domain hubs, and disciplined archiving) deterministically routes facts and states to their respective storage locations in the background.
* **The Coprocessor on Equal Footing:** The AI is not a disposable Q&A bot. It acts as a persistent counterpart that continuously accompanies the user, shares their full context across all domains, validates causal mechanics, and challenges flawed premises rather than generating superficial agreement.

---

## 9. SOTA Primacy & The Open Ecosystem Rule (Anti-Reinvention)

Groundsole strictly avoids "reinventing the wheel."
* **Adoption Over Custom Fabrication:** Before writing custom code or building redundant wrappers for document generation, media processing, audio transcription, or external connections, the agent must evaluate established State-of-the-Art (SOTA) open-source tools, Model Context Protocol (MCP) servers, and vetted CLI utilities.
* **The Ground vs. The Tools:** Groundsole provides the unshakeable foundation—the governance, memory hierarchy, causality checks, and plaintext SSOT. External tools are plugged in as interchangeable, modular satellites. This ensures maximum development velocity and battle-tested robustness.

---

## 10. Separation of Cognitive Core vs. Agentic Harness

There is a fundamental boundary between the "brain" (the reasoning model / cognitive state) and the "harness" (the execution environment / UI):
* **Harness Evolutions Are Disposable:** Features like split canvases, artifact sidebars, or automated UI tooling are properties of the host harness (Claude Code, Hermes Agent, Antigravity, Cursor), not of the cognitive core.
* **Radical Cognitive Independence:** Groundsole ensures that 100% of the cognitive state, memory, and personal history live on the user's local disk in open formats (Markdown and SQLite). If a commercial harness alters its pricing, introduces proprietary lock-in, or changes its terms, the entire cognitive workspace can be connected to an alternative harness or local open-source model within minutes with zero context loss.

---

## 11. The Pirahã Principle (Strict Evidence Over Assertion)

Inspired by the epistemology of the Pirahã—who strictly witness and report only what has been directly perceived, verified, or grounded in immediate reality:
* **Zero Plausible Confabulation:** An agent must never introduce generalizations, speculative consensus, or unverified claims into documentation (e.g., "in many consultations", "most organizations", "commonly observed practice").
* **Strict Citation and Proof Imperative:** Any technical, legal, contractual, or architectural assertion must be anchored in an exact, verifiable primary source (official documentation, explicit contract clauses, tested source code).
* **Demarcation of the Unknown:** If an empirical fact, contract detail, or system behavior cannot be directly proven or referenced, it must not be asserted. It must either remain unmentioned or be explicitly declared as an *Open Question / Unverified Assumption*.

---

## 12. Local-First AI Architecture (Client-Side Instrument Over SaaS Blackbox)

Groundsole is rooted in the **Local-First AI Manifesto**:
* **Client-Side Sovereignty:** Data, memory, tools, and execution run on the user's device. The cloud LLM is treated strictly as an interchangeable "inference utility" (commodity power).
* **Asset Building Over Subscription Renting:** Organizations and individuals build permanent, 100% owned digital assets (knowledge graph, vector shards, workflow skills) rather than renting closed SaaS portals.
* **Zero Vendor Lock-in & Privacy by Architecture:** Privacy and GDPR compliance are guaranteed by local client-side execution rather than corporate policy promises.

---

## 14. Kausalkette „Unten anhängen“ (Stochastic Upstream vs. Deterministic Downstream)

Ein foundationaler Konstruktionsfehler konventioneller Agenten-Architekturen ist der Versuch, deterministische Abläufe „oben“ im Prompt, im System-Prompt oder in riesigen Regelwerken (`STYLE_AND_GUARDRAILS`) durch stochastische Verhaltensvorschriften zu erzwingen (*„Wenn du Schritt A machst, musst du danach unbedingt Schritt B machen und Tool C aufrufen“*).

Groundsole etabliert hier eine strikte architektonische Trennung entlang der kanonischen Ausführungsgrenze:

* **Stochastic Upstream (Der Zündschlüssel):**
  Das Sprachmodell (LLM) dient ausschließlich als stochastischer Initiator für Absicht, Intent-Erkennung, kreative Synthese und Richtungsentscheidungen. Es erhält als Werkzeug lediglich den Zündschlüssel (ein atomares Einstiegs-Skript). Der Prompt bleibt federleicht, unüberlastet und maximal fokussiert.
* **Canonical Execution Boundary:**
  Die Ausführungsgrenze liegt dort, wo die stochastische Absicht in ein konkretes Betriebssystem-Skript übergeben wird. Ab diesem Punkt ist der stochastische Modellprozess entkoppelt.
* **Deterministic Downstream (Die unerbittliche Kaskade):**
  Alles, was zwingend als logische, kausale Konsequenz einer Aktion folgen **muss** (Validierung, Vektorisierung, Qualitätskontrolle, Metadaten-Updates, Bereinigung oder die Kristallisierung von Fakten in LangMem und Cognee), wird **physisch „unten“ an das Skript auf Betriebssystem-Ebene angehängt**.
* **Die architektonische Konsequenz:**
  1. **Zero Context Drift & Zero Token-Kaskade:** Das System verschwendet keine Tokens mehr dafür, der KI bei jedem Turn Handlungsanweisungen einzutrichtern.
  2. **100 % deterministische Ausführungsgarantie:** Einmal gezündet, kann die Kette nicht mehr durch Modell-Halluzinationen, Kontext-Kompaktierung oder Token-Limits abreißen.
  3. **Verstärkung der kognitiven Fokussierung:** Weil das Modell nicht mehr die Bürokratie der Folgeprozesse im Kopf behalten muss, steht das gesamte Aufmerksamkeitsfenster ungeteilt für das eigentliche inhaltliche Denken zur Verfügung.

---

## 15. Biophysikalische Gedächtniskonsolidierung („Das Dreaming-Prinzip“)

Aktive Arbeits-Sessions akkumulieren unvermeidlich kognitive Entropie: temporäre Zwischenentscheidungen, später revidierte Annahmen, verfallene Fristen und semantische Redundanzen. Konventionelle Agenten versuchen entweder, das Gedächtnis im laufenden Dialog krampfhaft sauber zu halten (was den Nutzer stört und Tokens verbrennt), oder lassen es ungefiltert verrotten, bis Widersprüche die Inferenz lähmen.

Groundsole löst dies analog zur biophysikalischen Funktionsweise biologischer Organismen (Schlaf und Traumphasen):
* **Trennung von Wach-Erfassung und Ruhe-Konsolidierung:** Während des operativen Wachzustands werden Fakten schnell und ungefiltert erfasst. Die Bereinigung und Verdichtung erfolgt offline und autonom in einem dedizierten Ruhezyklus (*Groundsole Dreaming*).
* **Zeitlicher Verfall (Temporal Decay):** Fristen, Termine und situative Notizen, deren Gültigkeit in der Vergangenheit liegt, werden deterministisch erkannt und als `[STATUS: EXPIRED]` markiert.
* **FastEmbed Vektor-Clustering:** Lokale neuronale Embeddings spüren thematische Überlappungen und semantische Cluster über Kategoriengrenzen hinweg auf – in Millisekunden und ohne API-Kosten.
* **Widerspruchs- & Redundanz-Audit:** Ein isoliertes, kostengünstiges Modell validiert Kandidatenpaare:
  - *Widerspruch/Ablösung:* Ältere, überholte Entscheidungen werden als `[STATUS: DEPRECATED | Abgelöst]` markiert.
  - *Redundanz-Kompression:* Nahezu identische Doppelerfassungen werden zu einem autoritativen Faktum synthetisiert.
* **Idempotentes Caching & Gatekeeping:** Geprüfte Faktenpaare werden dauerhaft gecached (Null wiederholte Prüfkosten). Das operative Abfrage-Interface (`memory.py search/list`) blendet entwertete und abgelaufene Einträge standardmäßig aus, bewahrt sie jedoch als unzerstörbaren Audit-Trail.

---

## 16. Deterministische Kontext-Pufferung („Context-Filter Proxy“)

Das Kontextfenster eines LLM ist die teuerste und anfälligste Ressource des gesamten Systems. Das unkontrollierte Hereinströmen roher Terminal-Ausgaben, Compiler-Warnungen, Test-Runner-Logs oder massiver HTML-Seiten führt zu drastischer Kontext-Kontamination (Context Contamination), verdrängt frühere Systeminstruktionen und treibt die Latenz und Kosten in die Höhe.

Groundsole etabliert den **Context-Filter Proxy** als standardisierten MCP-Server:
* **Headless-Pufferung via SQLite FTS5:** Shell-Befehle und Webabrufe werden nicht blind in den Chat gespült, sondern in einem ephemeren lokalen Cache abgefangen und volltextindiziert.
* **Signal-Extraktion statt Datenmüll:** Das Modell erhält ausschließlich kondensierte Signale (Exit-Code, Fehlermeldungen, Stacktraces oder präzise Head/Tail-Vorschauen) samt kompakter Cache-ID.
* **On-Demand-Chirurgie:** Benötigt das Modell für eine Fehlerbehebung tieferen Kontext, fordert es über gezielte Werkzeuge (`ctx_inspect_lines`, `ctx_search_output`) millimetergenaue Zeilenbereiche an.

---

## 17. Kausale Begründungspflicht für Systemregeln (Chain of Rationale)

Regeln, Verbote und Governance-Vorgaben in Systemprompts und Architekturdokumenten dürfen niemals als bloße Dogmen oder nackte Anweisungen (*„Tue X / Tue nicht Y“*) formuliert sein.

* **Kausalitäts-Prinzip der Instruktionsbefolgung:** Sprachmodelle halten sich statistisch signifikant robuster und konsistenter an Richtlinien, wenn die zugrundeliegende Kausalität explizit mitgeliefert wird: *Warum existiert die Regel, welcher reale Fehlermechanismus soll verhindert werden und welches konkrete Risiko tritt bei Missachtung ein?*
* **Grounding-Pflicht bei dynamischen Spezifikationen:** Vorgaben wie das Verbot statistischer Inferenz bei Hardware, Benchmarks und Modellständen müssen stets ihre materielle Begründung tragen (Trainings-Cutoff führt zu plausiblen, aber teuren Halluzinationen in der realen Beschaffung).







