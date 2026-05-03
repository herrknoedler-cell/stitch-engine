#!/bin/bash
# ─────────────────────────────────────────────────────────────
# stitch_start.sh – Standard-Startup für STITCH.ENGINE Server
# Aufruf: bash ~/Documents/Claude/Projects/STITCH.ENGINE/stitch_start.sh
# ─────────────────────────────────────────────────────────────

STITCH_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

echo "=== STITCH.ENGINE Startup ==="
echo ""

# 1. In richtiges Verzeichnis wechseln
cd "$STITCH_DIR" || { echo "FEHLER: Verzeichnis nicht gefunden: $STITCH_DIR"; exit 1; }
echo "[1] Verzeichnis: $(pwd)"

# 2. Alten Server killen (falls noch läuft)
OLD_PID=$(lsof -ti:2343 2>/dev/null)
if [ -n "$OLD_PID" ]; then
    kill -9 $OLD_PID 2>/dev/null
    echo "[2] Alter Server (PID $OLD_PID) beendet"
else
    echo "[2] Kein alter Server auf Port 2343"
fi

# 3. Python-Cache leeren
find "$STITCH_DIR" -name "*.pyc" -delete 2>/dev/null
find "$STITCH_DIR" -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null
echo "[3] Python-Cache geleert"

# 4. Server starten
echo "[4] Starte Server..."
echo ""
python3 server.py
