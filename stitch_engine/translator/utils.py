"""
utils.py – STITCH.ENGINE Translator: Gemeinsame Hilfsfunktionen

Wird von allen Format-Translatoren verwendet (to_dst, to_jef, to_vp3 ...).
Keine Format-spezifische Logik hier – nur neutrale Hilfsfunktionen.
"""

from __future__ import annotations

from typing import List, Tuple

# ── Typen ─────────────────────────────────────────────────────────────────────

# Stichpunkt: [x, y, flag]  (x/y in 0.1mm-Einheiten, Integer)
StitchPoint = List[int]

# Flag-Konstanten (identisch mit stitch.json)
FLAG_STITCH       = 0   # Normaler Stich
FLAG_JUMP         = 1   # Sprung (keine Nadel)
FLAG_COLOR_CHANGE = 2   # Farbwechsel
FLAG_END          = 3   # Programmende
FLAG_TRIM         = 4   # Faden schneiden


# ── Koordinaten ───────────────────────────────────────────────────────────────

def to_relative(stitches: List[StitchPoint]) -> List[Tuple[int, int, int]]:
    """
    Konvertiert absolute Koordinaten in relative Bewegungen (Delta X / Delta Y).

    Input:  [[x1,y1,f], [x2,y2,f], ...]  (absolut)
    Output: [(dx1,dy1,f), (dx2,dy2,f), ...]  (relativ zum Vorgänger)

    Erster Stich: dx/dy = 0 (Startpunkt, keine Bewegung).
    """
    result = []
    prev_x, prev_y = 0, 0

    for stitch in stitches:
        x, y, flag = int(stitch[0]), int(stitch[1]), int(stitch[2])
        dx = x - prev_x
        dy = y - prev_y
        result.append((dx, dy, flag))
        prev_x, prev_y = x, y

    return result


def split_large_step(
    dx: int,
    dy: int,
    flag: int,
    max_step: int,
) -> List[Tuple[int, int, int]]:
    """
    Teilt einen zu großen Schritt in mehrere kleinere Schritte auf.

    Zu große Schritte entstehen bei Sprüngen zwischen weit entfernten Objekten.
    Alle Zwischenschritte werden als JUMP markiert, nur der letzte
    trägt das originale Flag.

    Args:
        dx, dy:   Relative Bewegung in 0.1mm-Einheiten
        flag:     Original-Flag des Stiches
        max_step: Maximale Schrittweite pro Stich (Format-abhängig)

    Returns:
        Liste von (dx, dy, flag) Tuples
    """
    result = []
    remaining_x = dx
    remaining_y = dy

    while abs(remaining_x) > max_step or abs(remaining_y) > max_step:
        step_x = max(-max_step, min(max_step, remaining_x))
        step_y = max(-max_step, min(max_step, remaining_y))

        # Zwischenstiche immer als JUMP – nie als echter Stich
        result.append((step_x, step_y, FLAG_JUMP))

        remaining_x -= step_x
        remaining_y -= step_y

    # Letzter Schritt mit originalem Flag
    result.append((remaining_x, remaining_y, flag))
    return result


def filter_null_moves(
    stitches: List[Tuple[int, int, int]]
) -> List[Tuple[int, int, int]]:
    """
    Entfernt Nullbewegungen (dx=0, dy=0) aus der Stichliste.

    Nullbewegungen entstehen z.B. wenn zwei aufeinanderfolgende Punkte
    identische Koordinaten haben. Viele Maschinen reagieren darauf mit
    Fehler oder undefinierten Verhalten.

    Color-Change und End-Flags werden NICHT entfernt, auch wenn dx=dy=0.
    """
    result = []
    for dx, dy, flag in stitches:
        if dx == 0 and dy == 0 and flag not in (FLAG_COLOR_CHANGE, FLAG_END, FLAG_TRIM):
            continue
        result.append((dx, dy, flag))
    return result


def apply_safety_rules(
    stitches: List[StitchPoint],
    max_step: int,
) -> List[Tuple[int, int, int]]:
    """
    Wendet alle Sicherheitsregeln auf eine absolute Stichliste an.

    Reihenfolge:
      1. Absolute → Relative Koordinaten
      2. Große Schritte aufteilen
      3. Nullbewegungen entfernen

    Args:
        stitches: Absolute Stichliste aus stitch.json
        max_step: Maximale Schrittweite (Format-spezifisch)

    Returns:
        Sichere, relative Stichliste
    """
    # Schritt 1: Absolut → Relativ
    relative = to_relative(stitches)

    # Schritt 2: Große Schritte aufteilen
    expanded = []
    for dx, dy, flag in relative:
        if abs(dx) > max_step or abs(dy) > max_step:
            expanded.extend(split_large_step(dx, dy, flag, max_step))
        else:
            expanded.append((dx, dy, flag))

    # Schritt 3: Nullbewegungen entfernen
    safe = filter_null_moves(expanded)

    return safe


# ── Statistiken ───────────────────────────────────────────────────────────────

def count_stitch_types(
    stitches: List[Tuple[int, int, int]]
) -> dict:
    """
    Zählt Stiche nach Typ.

    Returns:
        { "stitches": int, "jumps": int, "trims": int,
          "color_changes": int, "total": int }
    """
    counts = {
        "stitches":      0,
        "jumps":         0,
        "trims":         0,
        "color_changes": 0,
        "total":         0,
    }
    for _, _, flag in stitches:
        counts["total"] += 1
        if flag == FLAG_STITCH:
            counts["stitches"] += 1
        elif flag == FLAG_JUMP:
            counts["jumps"] += 1
        elif flag == FLAG_TRIM:
            counts["trims"] += 1
        elif flag == FLAG_COLOR_CHANGE:
            counts["color_changes"] += 1
    return counts


def bounding_box(
    stitches: List[StitchPoint],
) -> dict:
    """
    Berechnet Bounding Box der absoluten Stichliste.

    Returns:
        { "min_x", "max_x", "min_y", "max_y",
          "width_mm", "height_mm" }
        Alle Werte in 0.1mm-Einheiten außer width_mm/height_mm.
    """
    normal = [s for s in stitches if int(s[2]) == FLAG_STITCH]
    if not normal:
        return {"min_x": 0, "max_x": 0, "min_y": 0, "max_y": 0,
                "width_mm": 0.0, "height_mm": 0.0}

    xs = [int(s[0]) for s in normal]
    ys = [int(s[1]) for s in normal]

    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)

    return {
        "min_x":     min_x,
        "max_x":     max_x,
        "min_y":     min_y,
        "max_y":     max_y,
        "width_mm":  round((max_x - min_x) * 0.1, 2),
        "height_mm": round((max_y - min_y) * 0.1, 2),
    }


# ── Einheiten ─────────────────────────────────────────────────────────────────

def mm_to_units(mm: float, units_per_mm: float = 10.0) -> int:
    """
    Konvertiert mm in Maschinen-Einheiten.

    DST:  1 Einheit = 0.1mm  → units_per_mm = 10
    JEF:  1 Einheit = 0.1mm  → units_per_mm = 10
    VP3:  1 Einheit = 0.1mm  → units_per_mm = 10
    """
    return int(round(mm * units_per_mm))


def units_to_mm(units: int, units_per_mm: float = 10.0) -> float:
    """Konvertiert Maschinen-Einheiten in mm."""
    return round(units / units_per_mm, 3)
