#!/usr/bin/env bash
# ==============================================================================
# STITCH.ENGINE · sync.sh — Deploy → /opt/stitch.engine/
# ==============================================================================
#
# Workflow:
#   1. Pre-flight   git clean, branch=main (oder --branch=<name>),
#                   server.py + stitch_engine/__init__.py existieren
#   2. Dry-Run      mit --delete --delete-excluded; zeigt Lösch-Liste
#                   + Transfer-Count
#   3. Confirmation Gate: ohne --confirmed passiert NICHTS
#   4. Pre-Sync-Backup: zu-löschende Files server-seitig nach
#                       /opt/_archive/stitch.engine-pre-cleanup-<TS>/
#                       umsiedeln (surgical move via ssh-heredoc)
#   5. Echter rsync (selective + --delete --delete-excluded)
#   6. systemctl restart stitch-engine + is-active-Check
#   7. Smoke-Tests: GET /health (200 + JSON mit "status":"ok"),
#                   GET /, GET /workbench.html (jeweils 200)
#   8. Bericht. KEIN Auto-Rollback (Restore-Befehl im Bericht).
#
# Usage:
#   bash deploy/scripts/sync.sh                              Dry-Run (Default)
#   bash deploy/scripts/sync.sh --confirmed                  Echter Sync (main)
#   bash deploy/scripts/sync.sh --branch=v6-column-satin --confirmed
#                                                            Deploy aus V6-Branch
#
# Env-Overrides:
#   SHIKSHA_SSH_KEY   Pfad zum SSH-Key (Default: ~/.ssh/shiksha_key)
#   DOMAIN            Smoke-Test-Basis (Default: https://stitch.tun.zone)
# ==============================================================================

set -euo pipefail

# --- config (mit User-Spec-Konstanten) ---------------------------------------
KEY="${SHIKSHA_SSH_KEY:-$HOME/.ssh/shiksha_key}"
SRV="root@88.99.174.186"
REMOTE_PATH="/opt/stitch.engine"
SERVICE="stitch-engine"
ARCHIVE_BASE="/opt/_archive"
DOMAIN="${DOMAIN:-https://stitch.tun.zone}"
SSH_CMD="ssh -i $KEY -o StrictHostKeyChecking=no"

# --- args --------------------------------------------------------------------
CONFIRMED=0
BRANCH_OVERRIDE=""
for arg in "$@"; do
  case "$arg" in
    --confirmed) CONFIRMED=1 ;;
    --branch=*)  BRANCH_OVERRIDE="${arg#--branch=}" ;;
    -h|--help)
      sed -n '2,/^# ==.*=$/p' "$0" | sed 's/^# \?//'
      exit 0
      ;;
    *) echo "✗ Unknown arg: $arg" >&2; exit 1 ;;
  esac
done

# --- pre-flight --------------------------------------------------------------
echo "→ Pre-flight checks"

if [ ! -f "server.py" ] || [ ! -f "stitch_engine/__init__.py" ]; then
  echo "  ✗ server.py oder stitch_engine/__init__.py fehlt im CWD."
  echo "    Aus Repo-Root aufrufen: cd ~/code/stitch-engine && bash deploy/scripts/sync.sh"
  exit 1
fi

if ! git diff-index --quiet HEAD -- 2>/dev/null; then
  echo "  ✗ git working tree nicht clean. Erst commit oder stash."
  git status --short
  exit 1
fi

BRANCH=$(git rev-parse --abbrev-ref HEAD)
EXPECTED_BRANCH="${BRANCH_OVERRIDE:-main}"

if [ "$BRANCH" != "$EXPECTED_BRANCH" ]; then
  echo "  ✗ Branch ist '$BRANCH', erwartet '$EXPECTED_BRANCH'."
  echo "    Bewusst von einem anderen Branch deployen?"
  echo "    → bash $0 --branch=$BRANCH${CONFIRMED:+ --confirmed}"
  exit 1
fi

if [ -n "$BRANCH_OVERRIDE" ] && [ "$BRANCH_OVERRIDE" != "main" ]; then
  echo ""
  echo "  ⚠️  ⚠️  ⚠️  ACHTUNG: Deploy von Branch '$BRANCH' — NICHT main  ⚠️  ⚠️  ⚠️"
  echo "  Diesen Modus nur für bewusste V6-Builds o.ä. nutzen."
  echo ""
fi

echo "  ✓ git clean, branch=$BRANCH"
COMMIT=$(git rev-parse --short HEAD)
echo "  ✓ Deploy-Commit: $COMMIT"

# --- rsync filters -----------------------------------------------------------
# Selective: Production-Set. Tests/Samples/Docs bleiben lokal.
INCLUDES=(
  --include='/server.py'
  --include='/server_upload.py'
  --include='/workbench.html'
  --include='/viewer.html'
  --include='/stitch_test_form.html'
  --include='/stitch_engine/***'
)
EXCLUDES=(
  --exclude='/*'
  --exclude='__pycache__/'
  --exclude='*.pyc'
  --exclude='*.bak'
  --exclude='*.bak.*'
  --exclude='*.log'
  --exclude='.DS_Store'
)

# --- dry-run -----------------------------------------------------------------
echo ""
echo "→ Dry-Run gegen $SRV:$REMOTE_PATH/"

DRY_OUT=$(rsync -av --dry-run --delete --delete-excluded \
  "${INCLUDES[@]}" "${EXCLUDES[@]}" \
  -e "$SSH_CMD" \
  ./ "$SRV:$REMOTE_PATH/" 2>&1) || {
    echo "✗ Dry-Run fehlgeschlagen — SSH/rsync-Fehler."
    echo "$DRY_OUT"
    exit 1
  }

DELETIONS=$(echo "$DRY_OUT" | grep '^deleting ' | sed 's|^deleting ||' || true)
TRANSFERS=$(echo "$DRY_OUT" | grep -vE '^(deleting |sending |building |sent |total |speedup|receiving |\.\.\./$|$)' | wc -l | tr -d ' ')

echo ""
if [ -n "$DELETIONS" ]; then
  COUNT=$(echo "$DELETIONS" | wc -l | tr -d ' ')
  echo "⚠️  $COUNT Item(s) WÜRDEN auf $SRV:$REMOTE_PATH/ GELÖSCHT:"
  echo "$DELETIONS" | sed 's/^/    /'
  echo ""
  echo "    → Pre-Sync-Backup vor dem Echt-Sync verschiebt diese Items"
  echo "      surgical nach $ARCHIVE_BASE/stitch.engine-pre-cleanup-<TS>/."
  echo ""
else
  echo "✓ Keine Löschungen geplant."
fi

echo "→ ~$TRANSFERS Files würden übertragen/aktualisiert."

# --- confirmation gate -------------------------------------------------------
if [ $CONFIRMED -eq 0 ]; then
  echo ""
  echo "ℹ Dry-Run-Modus. Für echten Sync: bash $0 --confirmed"
  exit 0
fi

# --- Pre-Sync-Backup (surgical move, ssh-heredoc) ----------------------------
TS=$(date +%Y%m%d-%H%M%S)
BACKUP_DIR="$ARCHIVE_BASE/stitch.engine-pre-cleanup-$TS"

echo ""
echo "→ Pre-Sync-Backup: $BACKUP_DIR"

if [ -z "$DELETIONS" ]; then
  echo "  (nichts zu sichern — leere Lösch-Liste)"
else
  # Multi-line Args sind nicht ssh-safe (Remote-Shell zerlegt an Newlines).
  # Daher base64-encoded übergeben, single-line String, decode auf Remote.
  DELETIONS_B64=$(printf '%s' "$DELETIONS" | base64)

  # Quoted heredoc (<<'REMOTE') — keine lokale Expansion, kein Backslash-Hell.
  $SSH_CMD "$SRV" bash -s "$BACKUP_DIR" "$REMOTE_PATH" "$DELETIONS_B64" <<'REMOTE'
set -e
BACKUP_DIR="$1"
REMOTE_PATH="$2"
DELETIONS=$(echo "$3" | base64 -d)

mkdir -p "$BACKUP_DIR"

moved=0
skipped=0
while IFS= read -r path; do
  [ -z "$path" ] && continue
  # Trailing-Slash bei Dirs entfernen für saubere Pfad-Konkatenation
  path="${path%/}"
  src="$REMOTE_PATH/$path"
  dest="$BACKUP_DIR/$path"
  if [ -e "$src" ]; then
    mkdir -p "$(dirname "$dest")"
    mv "$src" "$dest"
    moved=$((moved + 1))
  else
    skipped=$((skipped + 1))
  fi
done <<<"$DELETIONS"

echo "  ✓ moved=$moved skipped=$skipped → $BACKUP_DIR"
du -sh "$BACKUP_DIR" 2>/dev/null || true
REMOTE
fi

# --- real rsync --------------------------------------------------------------
echo ""
echo "→ Applying rsync (echter Sync mit --delete --delete-excluded)..."
rsync -a --delete --delete-excluded \
  "${INCLUDES[@]}" "${EXCLUDES[@]}" \
  -e "$SSH_CMD" \
  ./ "$SRV:$REMOTE_PATH/"
echo "  ✓ rsync done."

# --- post-rsync: chown + chmod (server-side) ---------------------------------
# rsync -a überträgt Owner/Perms vom Mac (UID 501, oft 600) — Service läuft als
# www-data, würde "Permission denied" beim Lesen werfen. Daher explizit normaliseren.
# Nicht via rsync-Flags --chown/--chmod, weil macOS-rsync 2.6.x die nicht kennt.
echo ""
echo "→ Normalize Owner + Perms (www-data:www-data, 755/644)"
$SSH_CMD "$SRV" "chown -R www-data:www-data '$REMOTE_PATH' && \
                 find '$REMOTE_PATH' -type d -exec chmod 755 {} + && \
                 find '$REMOTE_PATH' -type f -exec chmod 644 {} +"
echo "  ✓ done."

# --- systemd restart ---------------------------------------------------------
echo ""
echo "→ systemctl restart $SERVICE"
$SSH_CMD "$SRV" "systemctl restart $SERVICE"
sleep 2
if ! $SSH_CMD "$SRV" "systemctl is-active --quiet $SERVICE"; then
  echo "✗ Service ist nicht active nach Restart."
  $SSH_CMD "$SRV" "journalctl -u $SERVICE -n 20 --no-pager"
  echo ""
  echo "  Restore: $SSH_CMD $SRV \"rsync -a --delete '$BACKUP_DIR/' '$REMOTE_PATH/' && systemctl restart $SERVICE\""
  exit 2
fi
echo "  ✓ Service active."

# --- smoke -------------------------------------------------------------------
echo ""
echo "→ Smoke-Tests gegen $DOMAIN"

FAIL=0
FAIL_DETAIL=()

# (1) /health: 200 + JSON-body mit "status":"ok"
HEALTH_BODY=$(curl -s --max-time 10 -w '\n__CODE__:%{http_code}' "$DOMAIN/health" || echo $'\n__CODE__:000')
HEALTH_CODE=$(echo "$HEALTH_BODY" | grep '^__CODE__:' | sed 's/^__CODE__://')
HEALTH_JSON=$(echo "$HEALTH_BODY" | grep -v '^__CODE__:')
if [ "$HEALTH_CODE" = "200" ] && echo "$HEALTH_JSON" | grep -qE '"status"[[:space:]]*:[[:space:]]*"ok"'; then
  echo "  ✓ 200 + JSON ok    $DOMAIN/health"
else
  echo "  ✗ code=$HEALTH_CODE body=$HEALTH_JSON  $DOMAIN/health"
  FAIL=$((FAIL + 1))
  FAIL_DETAIL+=("$DOMAIN/health (code=$HEALTH_CODE)")
fi

# (2) und (3) — reine 200-Checks
for path in "/" "/workbench.html"; do
  CODE=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "$DOMAIN$path" || echo "000")
  if [ "$CODE" = "200" ]; then
    printf "  ✓ %3s              %s\n" "$CODE" "$DOMAIN$path"
  else
    printf "  ✗ %3s              %s\n" "$CODE" "$DOMAIN$path"
    FAIL=$((FAIL + 1))
    FAIL_DETAIL+=("$DOMAIN$path (code=$CODE)")
  fi
done

# --- report ------------------------------------------------------------------
echo ""
echo "════════════════════════════════════════════════════════════════"
if [ $FAIL -eq 0 ]; then
  echo "✓ Deploy $COMMIT erfolgreich. Alle Smoke-Tests grün."
  if [ -n "$DELETIONS" ]; then
    echo "  Backup behält unter $BACKUP_DIR (manuell aufräumen wenn nicht mehr nötig)."
  fi
  exit 0
else
  echo "⚠ Deploy $COMMIT angewandt, aber $FAIL Smoke-Test(s) failen:"
  for u in "${FAIL_DETAIL[@]}"; do
    echo "    $u"
  done
  echo ""
  echo "  KEIN Auto-Rollback. Restore-Pfad:"
  echo "    $SSH_CMD $SRV \"rsync -a --delete '$BACKUP_DIR/' '$REMOTE_PATH/' && systemctl restart $SERVICE\""
  exit 2
fi
