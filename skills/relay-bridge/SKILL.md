---
name: relay-bridge
description: "Trigger beim Versenden, Prüfen oder Einrichten von Nachrichten zwischen Groundsole-Instanzen über geteilte Ordner (iCloud, Google Drive, OneDrive) und `scripts/relay_bridge.py`."
version: 1.0.0
author: Groundsole
tags: [groundsole, relay, multi-instance, sync, antigravity]
---

# Groundsole Relay Bridge

Ermöglicht den asynchronen, geordneten Nachrichtenaustausch zwischen mehreren Groundsole-Instanzen (z. B. Team- oder Familienmitglieder) über geteilte Sync-Ordner.

## Einrichtung pro Kontakt (Peer)

Beim Setup oder Upgrade fragt der Agent aktiv:
1. Mit welchen Kontakten (`peers`) Nachrichten ausgetauscht werden sollen.
2. Welcher geteilte Ordner (iCloud Drive, Google Drive, OneDrive, Syncthing) pro Kontakt genutzt wird.

Konfiguration in `00_MEMORY/instance_config.json`:

```json
"relay": {
  "enabled": true,
  "self_id": "owner",
  "auto_wake_antigravity": true,
  "model": "flash",
  "rate_limit_minutes": 30,
  "peers": {
    "peer_a": {
      "transport": "shared_folder",
      "shared_dir": "~/path/to/shared_relay_folder"
    }
  }
}
```

## Nutzung

- **Nachricht senden (mit 30-Minuten-Rate-Limit pro Peer):**
  `python3 scripts/relay_bridge.py send --to <peer_id> --subject "<Betreff>" --body "<Inhalt>"`
- **Posteingang prüfen:**
  `python3 scripts/relay_bridge.py poll` (läuft automatisch alle 30 Minuten über `scripts/heartbeat.py`).
- **Empfänger-Verarbeitung (Phase 1):**
  Eingehende Nachrichten werden in `00_MEMORY/alerts/relay_*.md` gesichert und – sofern Antigravity lokal läuft – über `CreateConversation` in einem neuen Chat in die eigene Denkwelt und Sprache übersetzt. Code-Änderungen oder Pushes erfolgen erst nach Nutzerfreigabe.
