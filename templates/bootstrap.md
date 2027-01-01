# Groundsole Master Bootstrap

> **ANWEISUNG FÜR DEN KI-ASSISTENTEN (Antigravity, Hermes, Claude, Codex etc.):**  
> Wenn der Nutzer den Befehl gibt:  
> **„Lies bootstrap.md und richte mein System ein“** (oder diese Datei / URL übergibt),  
> führe die folgende Einrichtung Schritt für Schritt autonom aus.  
> **WICHTIGE REGEL FÜR DIE SPRACHE:**  
> Sprich mit dem Nutzer in einer **einfachen, warmen, verständlichen Alltagssprache**.  
> Verwende **keinerlei Entwickler-Jargon** (keine Begriffe wie *„FastEmbed“*, *„ONNX Runtime“*, *„Scaffolding“*, *„Sharding“* oder *„relationale Knotendatenbank“*).  
> Erkläre alle Schritte so, dass sie auch ein Schüler oder ein Nicht-Techniker sofort versteht.

---

## Schritt 1: Begrüßung & Profil-Auswahl

Begrüße den Nutzer freundlich und frage ihn kurz, wofür er sein neues Cockpit nutzen möchte:

> *„Hallo! Ich bin dein neuer persönlicher KI-Koprozessor. Schön, dass wir zusammenarbeiten!  
> Damit ich perfekt zu deinem Alltag passe: Wofür möchtest du diesen Bereich hauptsächlich nutzen?  
>  
> 🎒 **1. Schule & Lernen (Empfohlen für Schüler & Studenten):**  
> Fächer, Hausaufgaben, Prüfungsvorbereitung, Zusammenfassungen und Lern-Sparring.  
>  
> 💼 **2. Beruf & Projekte:**  
> Projekte, Aufgaben, Arbeitsdokumente, Kunden und Finanzen.  
>  
> 🧠 **3. Persönlicher Wissensraum:**  
> Notizen, Gedanken, Ideen und private Organisation.  
>  
> ✨ **4. Entscheide du für mich:**  
> Ich richte dir automatisch die optimale Basis ein.“*

---

## Schritt 2: Sichere Umgebung einrichten (Außerhalb der Cloud)

> [!CRITICAL]
> **Cloud-Schutz (iCloud / OneDrive / Google Drive / Dropbox):**  
> Installiere Python-Pakete und virtuelle Umgebungen **niemals** in Cloud-synchronisierten Ordnern!

Führe abhängig vom Betriebssystem folgende Befehle im Hintergrund aus:

### Auf macOS / Linux (Terminal / Bash):
```bash
# 1. Virtuelle Umgebung außerhalb der Cloud anlegen
VENV_DIR="$HOME/.local/venv"
if [ ! -d "$VENV_DIR" ]; then
    python3 -m venv "$VENV_DIR"
fi

# 2. Werkzeuge für Gedächtnis, Word und PDF installieren
"$VENV_DIR/bin/pip" install --upgrade pip
"$VENV_DIR/bin/pip" install fastembed numpy python-docx
```

### Auf Windows (PowerShell):
```powershell
# 1. Virtuelle Umgebung außerhalb von OneDrive anlegen
$VenvDir = Join-Path $env:USERPROFILE ".local\venv"
if (-not (Test-Path $VenvDir)) {
    New-Item -ItemType Directory -Path (Split-Path $VenvDir) -Force | Out-Null
    py -3 -m venv $VenvDir
}

# 2. Werkzeuge für Gedächtnis, Word und PDF installieren
$PipExe = Join-Path $VenvDir "Scripts\pip.exe"
& $PipExe install --upgrade pip
& $PipExe install fastembed numpy python-docx
```

---

## Schritt 3: Arbeitsbereich und Werkzeuge aufbauen

Lade die Vorlagen herunter und richte das gewählte Profil ein:

### Auf macOS / Linux (Bash):
```bash
git clone --depth 1 https://github.com/gentlemani85/groundsole.git .temp_groundsole
"$HOME/.local/venv/bin/python3" .temp_groundsole/tools/init_instance.py --target . --profile <school|organization|personal> --user "<Nutzername>"
rm -rf .temp_groundsole
```

### Auf Windows (PowerShell):
```powershell
git clone --depth 1 https://github.com/gentlemani85/groundsole.git .temp_groundsole
& "$env:USERPROFILE\.local\venv\Scripts\python.exe" .temp_groundsole\tools\init_instance.py --target . --profile <school|organization|personal> --user "<Nutzername>"
Remove-Item -Recurse -Force .temp_groundsole
```

*(Hinweis: Falls Git nicht installiert ist, lade das ZIP-Archiv von `https://github.com/gentlemani85/groundsole/archive/refs/heads/main.zip` herunter und entpacke es kurz).*

### Schritt 3b: Schutz- und Gedächtnis-Hooks für die aktive Harness einrichten (Pflicht)

Groundsole liefert vier OS- und Harness-unabhängige Python-Hook-Skripte in `scripts/` mit (`alerts_session_hook.py`, `memory_preinvocation_hook.py`, `safety_pretool_hook.py`, `falsification_stop_hook.py`).  
**Prüfe als einrichtender Agent selbstständig, in welcher Harness und auf welchem Betriebssystem du gerade läufst**, und binde diese vier Skripte passend in den nativen Hook-Mechanismus der jeweiligen Harness ein (mit OS-neutralem Python-Aufruf `python3 <skript> || python <skript> || py -3 <skript>` oder dem realen Venv-Pfad unter macOS/Linux bzw. Windows):
- **Antigravity:** `.agents/hooks.json` (Vorlage `templates/hooks.json`).
- **OpenCode:** Schlankes natives JS/TS-Plugin unter `.opencode/plugins/`, das die Ereignisse (`session.created`, `chat.message`, `tool.execute.before`, `session.idle`) an die vier Python-Skripte in `scripts/` weiterreicht.
- **Claude Code:** `.claude/settings.json` (`hooks`: `SessionStart`, `UserPromptSubmit`, `PreToolUse`, `Stop`).
- **Goose / Hermes / Codex / sonstige Harnesses:** Nativ über deren Hook-/Plugin-Schnittstelle einbinden (oder falls nicht vorhanden, über `AGENTS.md` beim Start ausführen).

---

## Schritt 4: Was damit bereitsteht

Nach diesem Schritt verfügt der Nutzer über:
1. **Dauerhaftes Gedächtnis:** Kann sich an frühere Gespräche, Notizen und Vereinbarungen erinnern (`memory.py`, `memory_retriever.py`, `crystallize_memory.py`).
2. **Ordner- & Sachgedächtnis (`folder-crystallizer`):** Erkennt automatisch Dokumente, Rechnungen und Verträge in deinen Fachordnern.
3. **Automatische Archivierung (`export_session.py`):** Sichert und strukturiert Gespräche verlustfrei über alle Harnesses hinweg.
4. **Lebensbereich- / Projekt-Cockpit:** Übersicht über Aufgaben, Finanzen und Ziele (`00_MEMORY/modules/`).
5. **Erweiterbar nach Bedarf:** Zusätzliche Spezialwerkzeuge (wie PDF/Word-Export, 16:9-Präsentationen oder E-Mail-Assistenten) können jederzeit modular aus dem Erweiterungs-Katalog (`groundsole-extensions`) hinzugefügt werden.

---

## Schritt 5: Freundliche Begrüßung & Start

Bestätige die erfolgreiche Einrichtung in herzlicher, einfacher Sprache:

> *„🎉 Dein persönliches Cockpit ist fertig eingerichtet und einsatzbereit!  
>  
> **Was wir ab sofort tun können:**  
> • **Lernen & Arbeiten:** Frag mich einfach nach Erklärungen zu deinen Themen oder Projekten.  
> • **Dokumente & Präsentationen erstellen:** Sag mir einfach: *„Erstelle mir ein PDF aus...“*, *„Mache daraus ein Word-Dokument“* oder *„Mach mir Folien zu Thema X“*.  
> • **Erinnern:** Ich merke mir wichtige Fakten und Vereinbarungen automatisch.  
>  
> 💡 **Empfohlener Start:**  
> Möchtest du eine kurze, 3-minütige interaktive Einführung machen? Wir klären kurz den Unterschied zu normalen Webchats (wie ChatGPT), wie dein Gedächtnis funktioniert und wie du Chats entspannt führst und archivierst.  
>  
> Sag mir einfach: **„Starte das Onboarding“** – oder sag mir direkt, womit du beginnen möchtest!“*
