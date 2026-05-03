# STITCH.ENGINE — Projektkontext

## Was ist STITCH.ENGINE

Embroidery-Pipeline für SVG → Stick-Maschinen-Code. Acht Stufen, jede ein
eigenes Modul. V5 stabil seit April 2026, V6 zweigt für Column-Satin-
Erweiterung ab.

## Stack

- **Server**: Hetzner Nürnberg (gleicher Host wie SHIKSHA, `88.99.174.186`)
- **Backend**: Python 3 stdlib `http.server.BaseHTTPRequestHandler` —
  **kein FastAPI, kein Flask, kein venv**. Bewusste Minimal-Entscheidung
  (siehe `docs/ARCHITECTURE.md`).
- **App-Verzeichnis**: `/opt/stitch.engine/`
- **Service**: `stitch-engine.service` (User: `www-data`, Port `2343`)
- **Proxy**: nginx `/etc/nginx/sites-available/stitch.tun.zone`
- **Domain**: `https://stitch.tun.zone/`

## Pipeline (8 Stufen)

```
parse → classify → route → assign → sequence → generate → build → validate
```

Jede Stufe ist ein Modul in `stitch_engine/`. Module schreiben strukturierte
Felder ans Object. **Bei Field-Mismatches: erst die ganze Pipeline testen,
nicht eine Stufe** — V5 hatte vier Bugs, die durch lokale Stufen-Tests
durchgegangen sind (siehe `docs/tech-debt.md` für die Postmortems).

## Versions-Sequenz

- **V5** — stable, Tag `v5.0`, läuft auf Production
- **V6** (Column-Satin) — in development, Branch `v6-column-satin`
- **V7** — TBA

## Wichtige Routes

- `GET /` und `GET /workbench.html` — Workbench-UI
- `GET /health` — Liveness-Check (für sync.sh-Smoke)
- `POST /api/convert` — SVG → Stitch-JSON
- `POST /api/recompute` — bestehendes Object neu durchpipen
- `POST /api/export` — Stitch-JSON → Maschinen-Format

## Architektur-Regeln

1. **Bestehende Pipeline-Stufen-Reihenfolge nicht ändern.** Stufen sind
   topologisch sortiert; jede liest nur auf der vorherigen.
2. **Modul schreibt nur ins Object**, nicht nebenbei in andere Module.
3. **Field-Naming-Audit vor jedem Refactor.** `obj.stitch_type` vs
   `obj.type` war ein V5-Bug, hätte sich durch Audit vorher fangen
   lassen.
4. **Embroidery-Output nie ins Repo.** `*.dst`, `*.dsb`, `*.exp`, `*.pes`,
   `output/`, `renders/`, `previews/` sind in `.gitignore` abgedeckt.
5. **nginx-Änderungen mit Backup** (`.bak.YYYYMMDD-HHMMSS`).
6. **Service-Reload**: `systemctl restart stitch-engine`.

## Häufige Operationen

```bash
# Deploy
bash deploy/scripts/sync.sh                  # Dry-Run (sicher)
bash deploy/scripts/sync.sh --confirmed      # Echter Sync

# Service-Status / Logs
systemctl status stitch-engine
journalctl -u stitch-engine -n 50 --no-pager

# Health-Check
curl https://stitch.tun.zone/health
```

## Tech-Debt im Auge behalten

[`docs/tech-debt.md`](docs/tech-debt.md) ist die lebende Liste plus
Audit-Trail. Stand:

- ✅ **V5 Pipeline-Integration-Bugs** — alle vier gefixt (April 2026),
  als Postmortem-Lessons archiviert. Pattern: Field-Naming-Mismatches
  zwischen Stufen.
- ✅ **Deploy-Pipeline-Bugs** — vier in Phase 3 gefixt (Mai 2026):
  Multi-Line-Args via SSH brauchen base64; macOS-rsync 2.6.x kennt
  `--chown`/`--chmod` nicht; post-sync Ownership-Step server-seitig
  ist robuster; Smoke-Regex muss formatiertes JSON vertragen.
- 🟡 **System-Python ohne venv** — bewusste Minimal-Entscheidung,
  dokumentiert. Verschiebung auf venv ist eigener Sprint.
- 🟡 **Kein `/static/`-Block in nginx** — Future-Concern für V6+,
  sobald Frontend-Assets dazukommen.

## Nutzer

Thomas Knödler (`herrknoedler@gmail.com`). Solo-Founder. Deutsche Sprache
im Dialog. STITCH-Stimme: präzise, technisch-pragmatisch, keine Marketing-
Sprache. Klare Trennung von "Was tut es" und "Wie ist es gebaut".
