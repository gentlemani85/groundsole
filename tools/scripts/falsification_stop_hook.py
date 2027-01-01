#!/usr/bin/env python3
"""Stop-Hook: Deterministisches Falsifikations-Gate für Risiko-Domänen.

Prüft beim regulären Turn-Ende (NO_TOOL_CALL), ob der Nutzer-Input eine der
6 Risiko-Domänen (Gesundheit, Finanzen, Recht, Architektur, Technik, Strategie)
mit kausaler/empfehlender Fragestellung berührt, und erzwingt genau einmalig
eine externe Primärquellen-Suche oder SSOT-Prüfung, falls in diesem Turn noch
keine stattfand.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RISK_PATTERNS = re.compile(
    r"\b("
    r"protein|muskel|hypertrophie|ernährung|kalorien|fasten|schlaf|training|"
    r"gesundheit|medizin|studie|studien|supplement|kreatin|blutbild|symptom|"
    r"steuer|steuern|rendite|aktie|etf|bitcoin|krypto|kredit|zins|"
    r"dsgvo|stgb|haftung|abmahnung|verordnung|paragraph|"
    r"benchmark|make-or-buy|"
    r"soll ich|sollen wir|was ist besser|was ist einfacher|empfiehlt|empfehlung|mythos|"
    r"welches (tool|modell|system|programm)|vergleich zwischen"
    r")\b",
    re.IGNORECASE,
)

# Reine Meta-/Text-/Korrektur-Aufträge nicht blockieren
META_SKIP_PATTERNS = re.compile(
    r"^(ok|okay|danke|super|passt|ja|nein|bitte umsetzen|weiter|mach das)\b|"
    r"\b(korrigier|formulier|umformulier|zusammenfass|entwurf|tippfehler)\b",
    re.IGNORECASE,
)


def _has_verification_in_current_turn(transcript_path: str) -> bool:
    """Prüft im Transkript ab dem letzten USER_INPUT ausschließlich echte Tool-Aufrufe."""
    if not transcript_path:
        return False
    p = Path(transcript_path)
    if not p.exists():
        return False
    try:
        lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return False

    tail = lines[-120:]
    user_indices = [
        idx
        for idx, raw in enumerate(tail)
        if '"USER_INPUT"' in raw
    ]
    start_idx = user_indices[-2] if len(user_indices) >= 2 else (user_indices[0] if user_indices else 0)

    for raw in tail[start_idx:]:
        try:
            step = json.loads(raw)
        except json.JSONDecodeError:
            continue
        for tc in step.get("tool_calls") or []:
            name = tc.get("name", "")
            args_str = json.dumps(tc.get("args") or tc.get("arguments") or {})
            if name in ("invoke_subagent", "Task", "Agent", "task"):
                return True
            if name in ("read_file", "Read", "read", "view_file") and "falsification-gate" in args_str:
                return True
            if name in ("run_command", "Bash", "bash", "shell", "execute_command") and any(
                m in args_str for m in ("memory.py", "memory_retriever.py", "cognee_graph.py")
            ):
                return True
    return False


def main() -> None:
    if sys.platform == "win32":
        try:
            sys.stdin.reconfigure(encoding="utf-8", errors="replace")
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        print("{}")
        return

    user_input = (
        payload.get("lastUserInput")
        or payload.get("prompt")
        or payload.get("user_prompt")
        or payload.get("input")
        or ""
    ).strip()

    term_reason = payload.get("terminationReason")
    if term_reason is not None and term_reason != "NO_TOOL_CALL":
        print("{}")
        return
    if payload.get("continuationActive") or payload.get("stop_hook_active"):
        print("{}")
        return
    if not user_input or len(user_input) < 15 or len(user_input) > 400:
        print("{}")
        return
    if META_SKIP_PATTERNS.search(user_input):
        print("{}")
        return
    if not RISK_PATTERNS.search(user_input):
        print("{}")
        return

    if _has_verification_in_current_turn(payload.get("transcriptPath") or payload.get("transcript_path") or ""):
        print("{}")
        return

    response = {
        "decision": "continue",
        "reason": (
            "STOP-GATE: Die Anfrage berührt eine Risiko-Domäne oder System-/Tool-Auswahl, "
            "aber in diesem Turn wurden weder `.agents/skills/falsification-gate/SKILL.md` "
            "geladen noch interne Fakten (`scripts/memory.py search`) oder ein isolierter "
            "Prüf-Subagent genutzt. Lade `falsification-gate/SKILL.md`, prüfe eigene "
            "SSOT-Fakten und führe eine asymmetrische Gegensuche mit Primärquellen "
            "(keine SEO-Vergleichsblogs) durch, bevor du antwortest."
        ),
    }
    print(json.dumps(response, ensure_ascii=False))


if __name__ == "__main__":
    main()
