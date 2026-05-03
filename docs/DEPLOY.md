# STITCH.ENGINE · Deploy

Aus Repo-Root: `bash deploy/scripts/sync.sh --confirmed`. Mehr braucht's
für einen Standard-Deploy nicht.

---

## Stack-Überblick

| Komponente | Wert |
|---|---|
| Server | Hetzner CX21, Ubuntu 24.04 (`88.99.174.186`) |
| Backend | Python 3 stdlib `http.server` auf Port 2343 |
| systemd-Service | `stitch-engine.service` (User: `www-data`) |
| App-Verzeichnis | `/opt/stitch.engine/` |
| Owner / Perms | `www-data:www-data`, 755 (Verzeichnisse) / 644 (Files) |
| Reverse-Proxy | nginx `/etc/nginx/sites-available/stitch.tun.zone` |
| Domain | `https://stitch.tun.zone/` |

Server-Zugang:

```bash
ssh -i ~/.ssh/shiksha_key root@88.99.174.186
```

---

## Deploy-Workflow: `sync.sh`

```bash
bash deploy/scripts/sync.sh                    # Dry-Run (Default — sicher)
bash deploy/scripts/sync.sh --confirmed        # Echter Sync (von main)
bash deploy/scripts/sync.sh --branch=v6-column-satin --confirmed
                                               # V6-Build aus dem Feature-Branch
```

### Was `--confirmed` der Reihe nach tut

1. **Pre-flight** — `git status` clean, branch matcht `main` (oder
   override), `server.py` und `stitch_engine/__init__.py` im CWD.
2. **Dry-Run mit `--delete --delete-excluded`** — zeigt Lösch-Liste
   und Transfer-Count.
3. **Confirmation-Gate** — ohne `--confirmed` exit 0.
4. **Pre-Sync-Backup** — die zu-löschenden Files werden surgical
   nach `/opt/_archive/stitch.engine-pre-cleanup-<TS>/` verschoben
   (ssh-heredoc + base64-encoded list).
5. **rsync** — `server.py`, `server_upload.py`, `*.html`, `stitch_engine/`
   nach `/opt/stitch.engine/`. Tests/Samples/Docs/Deploy bleiben lokal.
6. **chown + chmod** — `www-data:www-data`, 755/644 für alles unter
   `/opt/stitch.engine/`. Notwendig, weil rsync sonst Mac-UID + 600-
   Perms überträgt — siehe `tech-debt.md` für die Postmortem.
7. **systemctl restart stitch-engine** + `is-active`-Check.
8. **Smoke-Tests**:
   - `GET /health` → 200 + JSON `"status":"ok"`
   - `GET /` → 200 (workbench.html)
   - `GET /workbench.html` → 200
9. **Bericht** — grün/rot. **Kein Auto-Rollback** (Restore-Befehl im
   Fehler-Output).

### Branch-Override für V6

```bash
bash deploy/scripts/sync.sh --branch=v6-column-satin --confirmed
```

Triggert eine prominente ⚠️-Warning, weil das nicht der Default-Pfad
ist. V6.1-Builds nutzen das, bis V6 in main mergt.

### Excludes (was nicht synced wird)

Repo hat tests/, samples/, docs/, deploy/, .git/, plus Root-Meta
(README/CLAUDE/LICENSE/.gitignore/.editorconfig). Davon wird **nichts**
auf den Server kopiert. Server-Filter setzt `--include`/`--exclude='/*'`
streng durch.

Plus rekursiv excluded: `__pycache__/`, `*.pyc`, `*.bak`, `*.bak.*`,
`*.log`, `.DS_Store`. Mit `--delete-excluded` werden diese Items auf
dem Server bei jedem Sync entfernt — Python regeneriert `__pycache__/`
beim Service-Restart.

---

## Restore-Strategie

`sync.sh` macht **kein Auto-Rollback**. Bei Fehler kommt ein expliziter
Restore-Befehl im Output. Wichtig zu wissen: das Pre-Sync-Backup enthält
**nur die im Sync gelöschten Files**, nicht den vollständigen Vor-Sync-
State des Verzeichnisses.

### Standard-Restore (Backup-Files zurücklegen)

```bash
ssh -i ~/.ssh/shiksha_key root@88.99.174.186 \
  "rsync -a /opt/_archive/stitch.engine-pre-cleanup-<TS>/ /opt/stitch.engine/ \
   && chown -R www-data:www-data /opt/stitch.engine \
   && find /opt/stitch.engine -type d -exec chmod 755 {} + \
   && find /opt/stitch.engine -type f -exec chmod 644 {} + \
   && systemctl restart stitch-engine"
```

**ACHTUNG:** Dieser Befehl nutzt `rsync -a` ohne `--delete` — die
Backup-Files werden ZUSÄTZLICH neben den neuen rsynced Files
abgelegt. Damit bekommst Du den State vor dem letzten Sync zurück
(Vestigials wieder da), ohne den neu deployed Code zu verlieren. Falls
Du wirklich die kompletten alten Pfade willst (inkl. neuem Code löschen):

```bash
# AGGRESSIVE Variante — überschreibt aktuellen State, nur Backup-Inhalt überlebt:
ssh -i ~/.ssh/shiksha_key root@88.99.174.186 \
  "rsync -a --delete /opt/_archive/stitch.engine-pre-cleanup-<TS>/ /opt/stitch.engine/ \
   && systemctl restart stitch-engine"
```

Verwende die aggressive Variante nur, wenn der neue Code definitiv
unbrauchbar ist und Du auf den vorherigen Code-Stand zurück willst.

### Notfall: Service crashlooped wegen Permission-Issue

Wenn `systemctl status stitch-engine` Permission-Denied auf `server.py`
zeigt (z.B. nach manuellem Eingriff): `chown` + `chmod` nachholen.

```bash
ssh -i ~/.ssh/shiksha_key root@88.99.174.186 \
  "chown -R www-data:www-data /opt/stitch.engine \
   && find /opt/stitch.engine -type d -exec chmod 755 {} + \
   && find /opt/stitch.engine -type f -exec chmod 644 {} + \
   && systemctl restart stitch-engine"
```

---

## Backup-Verzeichnisse auf dem Server

`sync.sh --confirmed` legt bei jedem Lauf ein Backup-Verzeichnis an. Diese
werden **nicht automatisch aufgeräumt** (Behält-Policy).

```
/opt/_archive/
├── stitch.engine-pre-cleanup-<TS1>/       erste Vestigial-Sicherung
├── stitch.engine-pre-cleanup-<TS2>/       zweite, etc.
└── …
```

Manuelles Aufräumen (z.B. wenn ein Verzeichnis älter als 30 Tage und
nichts unklar):

```bash
ssh -i ~/.ssh/shiksha_key root@88.99.174.186 \
  "rm -rf /opt/_archive/stitch.engine-pre-cleanup-<TS>"
```

---

## Smoke-Tests (was `sync.sh` testet, plus manuelle Variante)

```bash
curl -s https://stitch.tun.zone/health
# → {"status":"ok","engine":"STITCH.ENGINE V0.1"}

curl -s -o /dev/null -w '%{http_code}\n' https://stitch.tun.zone/
# → 200

curl -s -o /dev/null -w '%{http_code}\n' https://stitch.tun.zone/workbench.html
# → 200
```

POST-Endpoints (`/api/convert`, `/api/recompute`, `/api/export`) werden
**nicht** im Smoke-Pfad getestet. POST-Smoke kommt mit V6.1, wenn echte
Pipeline-Tests reproducibly machbar sind.

---

## ENV-Variablen

Aktuell **keine ENV-Konfig** für STITCH.ENGINE — alle Werte (Port, DB-
Pfad, etc.) sind im Code. Falls eine V6+ Variante das ändert, kommt das
Drop-In nach `/etc/systemd/system/stitch-engine.service.d/`.

Für `sync.sh` selbst:

| ENV | Default | Zweck |
|---|---|---|
| `SHIKSHA_SSH_KEY` | `~/.ssh/shiksha_key` | SSH-Key-Pfad |
| `DOMAIN` | `https://stitch.tun.zone` | Smoke-Test-Basis |

---

## Architektur-Regel: Owner/Perms-Konsistenz

Cross-User-Deploys (Mac → Linux mit anderem Service-Account) brauchen
einen expliziten Owner/Perms-Step. Wir machen das Server-side via `ssh
+ chown + chmod` nach dem rsync (Schritt 6 oben). **Nicht** über rsync-
Flags `--chown` / `--chmod` — die kennt das auf macOS verfügbare
rsync 2.6.x nicht. Die Postmortem ist in `tech-debt.md` Bug #7.

---

## Häufige Operationen

```bash
# Service-Status / Logs
systemctl status stitch-engine
journalctl -u stitch-engine -n 50 --no-pager

# Health-Check
curl https://stitch.tun.zone/health

# Letzte rsync-Backup-Verzeichnisse
ssh -i ~/.ssh/shiksha_key root@88.99.174.186 \
  "ls -lat /opt/_archive/ | head"
```
