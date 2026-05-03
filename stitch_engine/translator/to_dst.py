"""
to_dst.py – STITCH.ENGINE Translator: stitch.json → Tajima DST

Tajima DST ist das universelle Profi-Stickereiformat.
Kompatibel mit: Toyota Expert ESP 9000, Tajima, ZSK, Barudan
               und fast allen anderen professionellen Stickmaschinen.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
FORMAT-SPEZIFIKATION: Tajima DST
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Aufbau:
  [512 Bytes Header] [N × 3 Bytes Stiche] [3 Bytes EOF]

Header (512 Bytes, ASCII):
  LA:  Design-Name (16 Zeichen)
  ST:  Stichanzahl gesamt
  CO:  Anzahl Farbwechsel
  +X:  max X-Ausdehnung (0.1mm)
  -X:  max X-Ausdehnung links (0.1mm, positiv)
  +Y:  max Y-Ausdehnung oben (0.1mm)
  -Y:  max Y-Ausdehnung unten (0.1mm, positiv)
  AX:  Endposition X (relativ zu Mitte)
  AY:  Endposition Y (relativ zu Mitte)
  MX:  Maschinenoffset X
  MY:  Maschinenoffset Y
  PD:  Programm-ID

Stich (3 Bytes):
  Byte 0: y-Daten (Bit-kodiert)
  Byte 1: x-Daten (Bit-kodiert)
  Byte 2: Befehlsflags

Bit-Encoding (Bytes 0 und 1):
  Bit 7: +121  (Achse positiv, großer Schritt)
  Bit 6: -121  (Achse negativ, großer Schritt)
  Bit 5: +27   (Achse positiv, mittlerer Schritt)
  Bit 4: -27   (Achse negativ, mittlerer Schritt)
  Bit 3: +9    (Achse positiv, kleiner Schritt)
  Bit 2: -9    (Achse negativ, kleiner Schritt)
  Bit 1: +3    (Achse positiv, mini Schritt)
  Bit 0: -3    (Achse negativ, mini Schritt) ← bei Y invertiert

Befehlsflags (Byte 2):
  0x03: Normaler Stich
  0x83: Jump (Bit 7 gesetzt)
  0xC3: Color Change (Bit 6+7 gesetzt)
  0xF3: End of File

EOF-Marker: 0x00 0x00 0xF3

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Aufruf:
  from translator.to_dst import translate
  result = translate(model, "/pfad/output.dst")

CLI:
  python3 to_dst.py model.json output.dst
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import List, Tuple

from .utils import (
    FLAG_COLOR_CHANGE, FLAG_END, FLAG_JUMP, FLAG_STITCH, FLAG_TRIM,
    apply_safety_rules, bounding_box, count_stitch_types,
)

# ── DST-Konstanten ────────────────────────────────────────────────────────────

DST_HEADER_BYTES = 512
DST_MAX_STEP     = 121        # max. Schrittweite in 0.1mm-Einheiten (≈12.1mm)
DST_EOF          = bytes([0x00, 0x00, 0xF3])

# DST Bit-Gewichte für Koordinaten-Encoding
# Reihenfolge: (Bit-Position, Wert)
_DST_WEIGHTS = [
    (7, 121),
    (6, -121),
    (5, 27),
    (4, -27),
    (3, 9),
    (2, -9),
    (1, 3),
    (0, -3),
]


# ── Öffentliche API ───────────────────────────────────────────────────────────

def translate(model: dict, output_path: str) -> dict:
    """
    Übersetzt stitch.json → Tajima DST-Datei.

    Das ist die einzige Funktion die von außen aufgerufen wird.
    Die Engine wird nicht verändert – dieser Translator ist
    eine reine Übersetzungsschicht.

    Args:
        model:       stitch.json als Python-Dict
        output_path: Zieldatei, z.B. "design.dst"

    Returns:
        Debug-Dict mit Statistiken:
        {
          "stitches":      int,   normaler Stiche
          "jumps":         int,   Sprünge
          "trims":         int,   Trims
          "color_changes": int,   Farbwechsel
          "width_mm":      float,
          "height_mm":     float,
          "file_bytes":    int,
          "output_path":   str,
        }

    Raises:
        ValueError: Keine Stiche im Modell
        IOError:    Datei kann nicht geschrieben werden
    """
    raw_stitches = model.get("stitches", [])
    if not raw_stitches:
        raise ValueError("Modell enthält keine Stiche (stitches=[]).")

    # ── Schritt 1: Sicherheitsregeln anwenden ─────────────────────────────────
    # absolute → relativ, große Schritte aufteilen, Nullbewegungen entfernen
    safe_stitches = apply_safety_rules(raw_stitches, DST_MAX_STEP)

    # ── Schritt 2: DST-Bytes erzeugen ─────────────────────────────────────────
    dst_records = _encode_all(safe_stitches)

    # ── Schritt 3: Statistiken + Bounding Box ─────────────────────────────────
    stats  = count_stitch_types(safe_stitches)
    bbox   = bounding_box(raw_stitches)   # Original-Koordinaten für BB
    name   = _extract_name(model, output_path)

    # ── Schritt 4: Header bauen ───────────────────────────────────────────────
    header = _build_header(
        name           = name,
        total_stitches = stats["total"],
        color_changes  = stats["color_changes"],
        bbox           = bbox,
    )

    # ── Schritt 5: Datei schreiben ────────────────────────────────────────────
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    with open(out, "wb") as f:
        f.write(header)
        for record in dst_records:
            f.write(record)
        f.write(DST_EOF)

    file_bytes = out.stat().st_size

    return {
        "stitches":      stats["stitches"],
        "jumps":         stats["jumps"],
        "trims":         stats["trims"],
        "color_changes": stats["color_changes"],
        "width_mm":      bbox["width_mm"],
        "height_mm":     bbox["height_mm"],
        "file_bytes":    file_bytes,
        "output_path":   str(out.resolve()),
    }


# ── Encoding ──────────────────────────────────────────────────────────────────

def _encode_all(
    stitches: List[Tuple[int, int, int]]
) -> List[bytes]:
    """Kodiert alle Stiche als DST-Byte-Records."""
    records = []
    for dx, dy, flag in stitches:
        records.append(_encode_stitch(dx, dy, flag))
    return records


def _encode_stitch(dx: int, dy: int, flag: int) -> bytes:
    """
    Kodiert einen einzelnen Stich als 3 DST-Bytes.

    DST-Koordinatensystem:
      +X = rechts, -X = links  (identisch mit SVG)
      +Y = unten,  -Y = oben   (DST: Y-Achse invertiert zu SVG)

    Daher: dy wird invertiert.
    """
    # Y-Achse in DST ist invertiert
    dst_dy = -dy

    b0 = _encode_axis(dst_dy)   # Byte 0: Y
    b1 = _encode_axis(dx)       # Byte 1: X
    b2 = _flag_to_dst(flag)     # Byte 2: Befehl

    return bytes([b0, b1, b2])


def _encode_axis(value: int) -> int:
    """
    Kodiert einen Achswert (-121 bis +121) als DST-Byte.

    DST verwendet ein Vorzeichen-Bit-Schema:
    Positive und negative Werte werden durch separate Bits kodiert.
    Die Bits haben Gewichte: 121, 27, 9, 3 (jeweils + und -)
    """
    byte = 0
    remaining = value

    for bit_pos, weight in _DST_WEIGHTS:
        if weight > 0 and remaining >= weight:
            byte |= (1 << bit_pos)
            remaining -= weight
        elif weight < 0 and remaining <= weight:
            byte |= (1 << bit_pos)
            remaining -= weight

    return byte


def _flag_to_dst(flag: int) -> int:
    """
    Konvertiert Engine-Flag in DST-Befehlsbyte.

      Engine FLAG_STITCH (0)       → 0x03 (normaler Stich)
      Engine FLAG_JUMP   (1)       → 0x83 (Jump)
      Engine FLAG_COLOR_CHANGE (2) → 0xC3 (Farbwechsel)
      Engine FLAG_END    (3)       → 0xF3 (End, wird als EOF-Marker gesondert behandelt)
      Engine FLAG_TRIM   (4)       → 0x83 (Trim → Jump in DST V1)
    """
    mapping = {
        FLAG_STITCH:       0x03,
        FLAG_JUMP:         0x83,
        FLAG_COLOR_CHANGE: 0xC3,
        FLAG_END:          0xF3,
        FLAG_TRIM:         0x83,   # V1: Trim als Jump
    }
    return mapping.get(flag, 0x03)


# ── Header ────────────────────────────────────────────────────────────────────

def _build_header(
    name:           str,
    total_stitches: int,
    color_changes:  int,
    bbox:           dict,
) -> bytes:
    """
    Baut den 512-Byte Tajima DST Header.

    Felder werden durch 0x0D (CR) getrennt.
    Rest wird mit 0x20 (Space) aufgefüllt.
    Letztes Byte: 0x1A (traditioneller Datei-Ende-Marker).
    """
    min_x = bbox["min_x"]
    max_x = bbox["max_x"]
    min_y = bbox["min_y"]
    max_y = bbox["max_y"]

    # Zentrum des Designs
    cx = (max_x + min_x) // 2
    cy = (max_y + min_y) // 2

    plus_x  = max(0,  max_x - cx)
    minus_x = max(0, -(min_x - cx))
    plus_y  = max(0,  max_y - cy)
    minus_y = max(0, -(min_y - cy))

    # Name: max 16 Zeichen, ASCII-sicher
    name_safe = name[:16].encode("ascii", errors="replace").decode("ascii")
    name_field = name_safe.ljust(16)

    lines = [
        f"LA:{name_field}",
        f"ST:{total_stitches:07d}",
        f"CO:{color_changes:03d}",
        f"+X:{plus_x:05d}",
        f"-X:{minus_x:05d}",
        f"+Y:{plus_y:05d}",
        f"-Y:{minus_y:05d}",
        f"AX:{0:+06d}",
        f"AY:{0:+06d}",
        f"MX:{0:+06d}",
        f"MY:{0:+06d}",
        f"PD:******",
    ]

    header_str   = "\r".join(lines) + "\r"
    header_bytes = header_str.encode("ascii")

    # Auf 512 Bytes bringen
    padded = bytearray(512)
    length = min(len(header_bytes), 511)
    padded[:length] = header_bytes[:length]

    # Rest mit Spaces auffüllen
    for i in range(length, 511):
        padded[i] = 0x20

    # Letztes Byte: EOF-Marker
    padded[511] = 0x1A

    return bytes(padded)


# ── Hilfsfunktionen ───────────────────────────────────────────────────────────

def _extract_name(model: dict, output_path: str) -> str:
    """Extrahiert Design-Name aus Modell oder Dateinamen."""
    source = model.get("input", {}).get("source_filename", "")
    if source:
        return Path(source).stem[:16]
    return Path(output_path).stem[:16]


# ── CLI ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print()
        print("  STITCH.ENGINE → Tajima DST Translator")
        print()
        print("  Verwendung:")
        print("    python3 to_dst.py input.json output.dst")
        print()
        print("  Beispiel:")
        print("    python3 to_dst.py model.json voyager200.dst")
        print()
        sys.exit(1)

    input_path  = sys.argv[1]
    output_path = sys.argv[2]

    if not os.path.exists(input_path):
        print(f"  Fehler: {input_path} nicht gefunden.")
        sys.exit(1)

    with open(input_path, "r", encoding="utf-8") as f:
        model = json.load(f)

    print()
    print(f"  Übersetze: {input_path}")
    print(f"  → {output_path}")
    print()

    result = translate(model, output_path)

    print("  ┌─────────────────────────────────────┐")
    print("  │  DST Export abgeschlossen            │")
    print("  ├─────────────────────────────────────┤")
    print(f"  │  Normale Stiche:  {result['stitches']:>8,}           │")
    print(f"  │  Sprünge:         {result['jumps']:>8,}           │")
    print(f"  │  Trims:           {result['trims']:>8,}           │")
    print(f"  │  Farbwechsel:     {result['color_changes']:>8,}           │")
    print(f"  │  Breite:          {result['width_mm']:>7.1f} mm        │")
    print(f"  │  Höhe:            {result['height_mm']:>7.1f} mm        │")
    print(f"  │  Dateigröße:      {result['file_bytes']:>8,} Bytes     │")
    print("  └─────────────────────────────────────┘")
    print()
    print(f"  ✓ {output_path}")
    print()
