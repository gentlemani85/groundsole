---
name: falsification-gate
description: "CRITICAL: MUST be triggered bei jeder kausalen Wirkungsbehauptung, Empfehlung oder Richtungsentscheidung in den Risiko-Domänen Gesundheit, Finanzen, Recht, Architektur, Technik oder Strategie – auch wenn der Nutzer eine Prämisse als gegeben voraussetzt. Erzwingt asymmetrische Gegensuche nach aktuellen Primärquellen (2023–2026) und isolierte Gegenprüfung vor der Antwort."
version: 1.0.0
author: Groundsole Core
tags: [grounding, falsification, epistemology, verification, research]
---

# Falsification Gate: Deterministische Gegenprüfung vor Empfehlungen

Verhindert das unreflektierte Reproduzieren veralteter Trainingsdaten-Dogmen (Pseudo-Konsens-Falle) und bricht die Bestätigungs-Schleife (Sycophancy) bereits in Turn 1.

---

## 🎯 1. Auslösebedingungen (Turn-1-Triage)

Dieser Skill greift **vor** der ersten inhaltlichen Empfehlung, sobald eine Eingabe eine reale Konsequenz zweiter Ordnung in einer der sechs Risiko-Domänen berührt:
1. **Gesundheit & Körper** (Ernährung, Training, Physiologie, Medizin)
2. **Finanzen** (Anlagen, Steuern, Kalkulation, Risiko)
3. **Recht** (Gesetze, Verordnungen, Haftung, Datenschutz)
4. **Architektur & Technik** (Systemdesign, Hardware, Benchmarks, API-Specs)
5. **Strategie** (Geschäftsmodell, Positionierung, Make-or-Buy, Organisation)

**Besonders kritischer Trigger:** Wenn die Frage des Nutzers bereits eine unbewiesene Prämisse oder ein gängiges Dogma als selbstverständlich voraussetzt (*„Wie setze ich X am besten um?“*), muss zuerst X selbst falsifiziert werden.

**Ausgenommen (kein Gate nötig):** Reine Routine-Aufgaben ohne externe Sachbehauptung (Textformatierung, Übersetzung, Code-Syntax, Zusammenfassung bereits vollständig vorliegender Dokumente).

---

## ⚙️ 2. Das 4-Schritt-Falsifikations-Protokoll

### Schritt 1: Claim-Isolierung
Extrahiere die implizite oder explizite Ursache-Wirkungs-Behauptung nackt und ohne rhetorisches Framing:  
*„Maßnahme/Zustand X führt bei System/Mensch Y zu Effekt Z.“*

### Schritt 2: Asymmetrische Doppel-Suche (Adversarial Search)
Bestätigende Suchanfragen sind verboten. Führe vor jeder Antwort **zwingend zwei entgegengesetzte Suchabfragen** durch:
1. **Aktueller Primärstand:**  
   `"<Mechanismus/Behauptung>" meta-analysis OR RCT OR specification 2023..2026`
2. **Explizite Falsifikation:**  
   `"<Mechanismus/Behauptung>" myth OR debunked OR "no difference" OR contradicted OR limitation`

### Schritt 3: Strenge Quellen-Hierarchie
* **Verworfen:** Ratgeber-Blogs, SEO-Artikel, Foren, generische Vergleichsportale („Tool A vs. Tool B“) und populäre Zusammenfassungen ohne Primärbeleg.
* **Zulässig:** Primärstudien (DOI / PubMed), Gesetzestexte / Normen, offizielle Hersteller-Doku / GitHub-Releases (2026) oder eigene Messprotokolle / SSOT-Fakten (LangMem) – **zwingend mit Publikationsjahr**.

### Schritt 4: Kontext-isolierte Gegenprüfung (Information Asymmetry)
Bei komplexen oder strategischen Weichenstellungen prüft nicht dasselbe Kontextfenster seine eigene These:
* Starte einen separaten Prüf-Subagenten (z. B. `research`) mit **leerem Kontext** (ohne den bisherigen Chatverlauf und ohne das Nutzer-Framing).
* Übergib ihm ausschließlich die isolierte Behauptung aus Schritt 1 und die gefundenen Rohquellen mit dem Auftrag: *„Prüfe, ob die Primärquellen diese Behauptung stützen, einschränken oder widerlegen.“*

---

## 🛡️ 3. Domänen-Trennung (Datenschutz & Organisation)

| Domäne | Datenquelle | Pflichtverhalten |
| :--- | :--- | :--- |
| **Geschlossene Domäne** (Bescheide, Satzungen, Verträge, interne Regeln) | Lokales SSOT / Vektor- & Fakten-DB | **Keine Websuche.** Nur internen Bestand abfragen. Fehlt ein Treffer ➔ harter Stopp (*„Nicht in den hinterlegten Unterlagen belegt“*). Freies Ergänzen aus Trainingsdaten ist verboten. |
| **Offene Domäne** (Forschung, Rechtsupdates, Technik, Markt) | Entkoppelte, clientseitige Websuche | **Nur anonymisierte Fachbegriffe** in die Suche geben (z. B. *„DSGVO Art. 28 Auftragsverarbeitung Leitlinie“*). Niemals Akteninhalte, Namen oder Falldaten übermitteln. |

---

## 📊 4. Ausgabeformat (Verdikt-Struktur)

Jede Antwort im Gate-Modus folgt dieser kompakten Struktur:
1. **Geprüfte Prämisse:** Nackte Behauptung aus Schritt 1.
2. **Quellen-Befund (mit Jahr):** Was stützt den Mechanismus, was widerlegt oder relativiert ihn?
3. **Abwägung / Konsequenz:** Direkte kausale Ableitung für die reale Entscheidung (inkl. Boden-Test: Kosten, Latenz, Aufwand, Risiko).
