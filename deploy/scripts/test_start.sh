#!/usr/bin/env bash
# STITCH.TEST – Upload-Server starten
# Port 2344 · http://localhost:2344

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/../.."

# data/-Ordner anlegen
mkdir -p data

echo ""
echo "  STITCH.TEST  →  http://localhost:2344"
echo ""

python3 server_upload.py
