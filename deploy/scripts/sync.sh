#!/usr/bin/env bash
# ==============================================================================
# STITCH.ENGINE · sync.sh — Deploy → /opt/stitch.engine/
# ==============================================================================
#
# Workflow:
#   1. Pre-flight: git clean, branch=main (oder override), Repo-Root-Sanity
#   2. Dry-Run mit --delete: Lösch-Liste zuerst, dann Transfer-Count
#   3. Confirmation-Gate: ohne --confirmed passiert NICHTS
#   4. Pre-Sync-Backup: /opt/stitch.engine/ → /opt/_archive/stitch.engine-…
#   5. Echter rsync (selective + --delete): nur server.py, server_upload.py,
#      *.html (Workbench/Viewer/TestForm) und stitch_engine/. Tests/Samples/
#      Docs bleiben lokal.
#   6. systemctl restart stitch-engine + is-active-Check
#   7. Smoke-Tests: GET /, /workbench.html, /health
#   8. Bericht — KEIN Auto-Rollback (Restore-Pfad im Bericht).
#
# Usage:
#   bash deploy/scripts/sync.sh                              Dry-Run (Default)
#   bash deploy/scripts/sync.sh --confirmed                  Echter Sync (main)
#   bash deploy/scripts/sync.sh --branch=v6-column-satin --confirmed
#                                                            Deploy aus V6-Branch
#
# Env-Overrides:
#   SRV=root@<ip>          SSH-Target  (Default: root@88.99.174.186)
#   KEY=~/.ssh/...         SSH-Key     (Default: ~/.ssh/shiksha_key)
#   DOMAIN=https://...     Smoke-Basis (Default: https://stitch.tun.zone)
#
# Restore-Pfad bei Smoke-Fail (Bericht zeigt es nochmal):
#   ssh root@<ip> "rsync -a --delete /opt/_archive/stitch.engine-…/  /opt/stitch.engine/ \
#                  && systemctl restart stitch-engine"
# ==============================================================================

set -euo pipefail

# --- config ------------------------------------------------------------------
SRV="${SRV:-root@88.99.174.186}"
KEY="${KEY:-$HOME/.ssh/shiksha_key}"
DOMAIN="${DOMAIN:-https://stitch.tun.zone}"
DST="/opt/stitch.engine/"
BACKUP_BASE="/opt/_archive"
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

# Repo-Root-Sanity
if [ ! -f "server.py" ] || [ ! -f "stitch_engine/__init__.py" ]; then
  echo "  ✗ server.py oder stitch_engine/__init__.py nicht im CWD."
  echo "    Aus Repo-Root aufrufen: cd ~/code/stitch-engine && bash deploy/scripts/sync.sh"
  exit 1
fi

# git clean
if ! git diff-index --quiet HEAD -- 2>/dev/null; then
  echo "  ✗ git working tree nicht clean. Erst commit oder stash."
  git status --short
  exit 1
fi

# branch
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
# Selective: nur Production-relevante Files. Tests/Samples/Docs bleiben lokal.
INCLUDES=(
  --include='/server.py'
  --include='/server_upload.py'
  --include='/workbench.html'
  --include='/viewer.html'
  --include='/stitch_test_form.html'
  --include='/stitch_engine/***'
)
EXCLUDES=(
  --exclude='/*'                # alles andere am Repo-Root blockieren
  --exclude='__pycache__/'
  --exclude='*.pyc'
  --exclude='*.bak'
  --exclude='*.bak.*'
  --exclude='*.log'
  --exclude='.DS_Store'
)

# --- dry-run -----------------------------------------------------------------
echo ""
echo "→ Dry-Run gegen $SRV:$DST"

DRY_OUT=$(rsync -av --dry-run --delete --delete-excluded \
  "${INCLUDES[@]}" "${EXCLUDES[@]}" \
  -e "$SSH_CMD" \
  ./ "$SRV:$DST" 2>&1) || {
    echo "✗ Dry-Run fehlgeschlagen — SSH/rsync-Fehler."
    echo "$DRY_OUT"
    exit 1
  }

DELETIONS=$(echo "$DRY_OUT" | grep '^deleting ' || true)
TRANSFERS=$(echo "$DRY_OUT" | grep -vE '^(deleting |sending |building |sent |total |speedup|receiving |\.\.\./$|$)' | wc -l | tr -d ' ')

echo ""
if [ -n "$DELETIONS" ]; then
  COUNT=$(echo "$DELETIONS" | wc -l | tr -d ' ')
  echo "⚠️  $COUNT File(s) WÜRDEN auf $SRV:$DST GELÖSCHT:"
  echo "$DELETIONS" | sed 's/^/    /'
  echo ""
  echo "    (Pre-Sync-Backup unter $BACKUP_BASE/stitch.engine-pre-cleanup-<TS>/"
  echo "     ermöglicht Restore. Details im Bericht.)"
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

# --- Pre-Sync-Backup ---------------------------------------------------------
TS=$(date +%Y%m%d-%H%M%S)
BACKUP_DIR="$BACKUP_BASE/stitch.engine-pre-cleanup-$TS"
echo ""
echo "→ Pre-Sync-Backup: $BACKUP_DIR"
$SSH_CMD "$SRV" "mkdir -p '$BACKUP_BASE' && cp -a '$DST' '$BACKUP_DIR' && du -sh '$BACKUP_DIR'"
echo "  ✓ Backup erstellt."

# --- real rsync --------------------------------------------------------------
echo ""
echo "→ Applying rsync (echter Sync mit --delete --delete-excluded)..."
rsync -a --delete --delete-excluded \
  "${INCLUDES[@]}" "${EXCLUDES[@]}" \
  -e "$SSH_CMD" \
  ./ "$SRV:$DST"
echo "  ✓ rsync done."

# --- systemd restart ---------------------------------------------------------
echo ""
echo "→ systemctl restart stitch-engine"
$SSH_CMD "$SRV" "systemctl restart stitch-engine"
sleep 2
if ! $SSH_CMD "$SRV" "systemctl is-active --quiet stitch-engine"; then
  echo "✗ Service ist nicht active nach Restart."
  $SSH_CMD "$SRV" "journalctl -u stitch-engine -n 20 --no-pager"
  echo ""
  echo "  Restore: $SSH_CMD $SRV \"rsync -a --delete '$BACKUP_DIR/' '$DST' && systemctl restart stitch-engine\""
  exit 2
fi
echo "  ✓ Service active."

# --- smoke -------------------------------------------------------------------
echo ""
echo "→ Smoke-Tests gegen $DOMAIN"
URLS=(
  "$DOMAIN/health"
  "$DOMAIN/"
  "$DOMAIN/workbench.html"
)
FAIL=0
FAIL_URLS=()
for url in "${URLS[@]}"; do
  CODE=$(curl -s -o /dev/null -w "%{http_code}" --max-time 10 "$url" || echo "000")
  if [ "$CODE" = "200" ]; then
    printf "  ✓ %3s  %s\n" "$CODE" "$url"
  else
    printf "  ✗ %3s  %s\n" "$CODE" "$url"
    FAIL=$((FAIL+1))
    FAIL_URLS+=("$url ($CODE)")
  fi
done

# --- report ------------------------------------------------------------------
echo ""
echo "════════════════════════════════════════════════════════════════"
if [ $FAIL -eq 0 ]; then
  echo "✓ Deploy $COMMIT erfolgreich. Alle ${#URLS[@]} Smoke-Tests grün."
  echo "  Backup behalten unter $BACKUP_DIR (manuell aufräumen wenn nicht mehr gebraucht)."
  exit 0
else
  echo "⚠ Deploy $COMMIT angewandt, aber $FAIL von ${#URLS[@]} Smoke-Tests failen:"
  for u in "${FAIL_URLS[@]}"; do
    echo "    $u"
  done
  echo ""
  echo "  KEIN Auto-Rollback. Restore-Pfad:"
  echo "    $SSH_CMD $SRV \"rsync -a --delete '$BACKUP_DIR/' '$DST' && systemctl restart stitch-engine\""
  exit 2
fi
