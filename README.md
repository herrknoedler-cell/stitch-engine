# STITCH.ENGINE

> SVG rein, Stick-Maschinen-Code raus.

STITCH.ENGINE ist eine acht-stufige Pipeline für Stickdaten-Generierung aus
SVG-Vorlagen: **Parse → Classify → Route → Assign → Sequence → Generate →
Build → Validate**. Jede Stufe ist ein eigenes Modul, jede Stufe schreibt
strukturierte Felder ans Object — keine Black-Box, jede Zwischenstufe
inspizierbar, jeder Bug bisect-bar.

V5 läuft stabil seit April 2026 unter [`https://stitch.tun.zone/`](https://stitch.tun.zone/).
Die acht Stufen sind durchgetestet, vier Pipeline-Integrations-Bugs sind
als Lessons in [`docs/tech-debt.md`](docs/tech-debt.md) archiviert. V6
zweigt parallel ab für die Column-Satin-Erweiterung.

Der Stack ist bewusst minimal: Python 3 stdlib `http.server` (kein FastAPI,
kein Flask), ein `systemd`-Service, kein venv. Diese Entscheidung steht in
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — wer das ändern will,
kennt jetzt die Begründung.

## Status

| Version              | Status         | Branch / Tag         |
|----------------------|----------------|----------------------|
| V5                   | **stable**     | `main`, Tag `v5.0`   |
| V6 (Column-Satin)    | in development | `v6-column-satin`    |
| V7                   | TBA            | —                    |

## Schnellstart

```bash
git clone <repo> stitch-engine && cd stitch-engine
# Lokal: python3 server/server.py
# Deploy: bash deploy/scripts/sync.sh           # Dry-Run
#         bash deploy/scripts/sync.sh --confirmed
```

Mehr: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) ·
[`docs/DEPLOY.md`](docs/DEPLOY.md) ·
[`docs/V6_BRIEFING.md`](docs/V6_BRIEFING.md) ·
[`docs/tech-debt.md`](docs/tech-debt.md)

## Lizenz

MIT — siehe [`LICENSE.md`](LICENSE.md).
