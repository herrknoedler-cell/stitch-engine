"""
classifier.py – Modul 2: List[RawPath] → List[StitchObject]

Klassifizierungsregeln (V1):
  Pfad offen + stroke_width < 0.8 mm          → run
  Pfad offen + 0.8 mm ≤ stroke_width < 7 mm   → satin  (stroke_width_mm gespeichert)
  Pfad geschlossen + fill_color vorhanden      → fill
  Sonst                                        → verworfen
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from .models import Point2D, RawPath, StitchObject, TransformMatrix

MIN_SATIN_WIDTH_MM: float = 0.8
MAX_SATIN_WIDTH_MM: float = 7.0


# ── Öffentliche API ───────────────────────────────────────────────────────────

def classify_objects(raw_paths: List[RawPath]) -> List[StitchObject]:
    """
    Klassifiziert alle RawPaths und gibt StitchObject-Liste zurück.
    Nicht klassifizierbare Pfade werden verworfen (kein Fehler).
    """
    objects: List[StitchObject] = []
    idx = 0

    for raw in raw_paths:
        normalized = _normalize_path_d(raw.path_d_raw, raw.transform)
        if not normalized:
            continue

        obj_type = _classify_type(raw, normalized)
        if obj_type is None:
            continue

            # Satin-Pfad muss offen sein (kein Z) – Validator V-22
        if obj_type == "satin" and normalized.strip().upper().endswith("Z"):
            normalized = normalized.strip()[:-1].strip()

        color = _dominant_color(raw, obj_type)

        objects.append(StitchObject(
            id               = _make_id(idx),
            type             = obj_type,
            color_hex        = color,
            color_block_index= 0,          # wird in _assign_color_blocks gesetzt
            path_d           = normalized,
            stroke_width_mm  = raw.stroke_width_mm,
        ))
        idx += 1

    return _assign_color_blocks(objects)


# ── Interne Funktionen ────────────────────────────────────────────────────────

def _normalize_path_d(path_d_raw: str, transform: TransformMatrix) -> str:
    """
    Konvertiert beliebige SVG-Pfadbefehle in absolutes M, L, Z.
    Unterstützt: M m L l H h V v Z z C c S s Q q (Bezier → Liniensegmente)
    Wendet Transform-Matrix auf alle Koordinaten an.
    """
    import math as _math

    if not path_d_raw or not path_d_raw.strip():
        return ""

    a, b, c_m, d, e, f = transform   # c_m = Matrix-c (nicht Befehl)

    def tx(px: float, py: float) -> str:
        nx = a * px + c_m * py + e
        ny = b * px + d  * py + f
        return f"{nx:.4f} {ny:.4f}"

    # Bezier-Approximation: kubisch (16 Schritte), quadratisch (8 Schritte)
    CUBIC_STEPS    = 16
    QUADRATIC_STEPS = 8

    def cubic_bezier_pts(p0, p1, p2, p3, steps):
        pts = []
        for i in range(1, steps + 1):
            t  = i / steps
            mt = 1 - t
            x  = mt**3*p0[0] + 3*mt**2*t*p1[0] + 3*mt*t**2*p2[0] + t**3*p3[0]
            y  = mt**3*p0[1] + 3*mt**2*t*p1[1] + 3*mt*t**2*p2[1] + t**3*p3[1]
            pts.append((x, y))
        return pts

    def quadratic_bezier_pts(p0, p1, p2, steps):
        pts = []
        for i in range(1, steps + 1):
            t  = i / steps
            mt = 1 - t
            x  = mt**2*p0[0] + 2*mt*t*p1[0] + t**2*p2[0]
            y  = mt**2*p0[1] + 2*mt*t*p1[1] + t**2*p2[1]
            pts.append((x, y))
        return pts

    # Pfad tokenisieren: Befehle + Zahlen
    raw_tokens = re.findall(
        r'([MmLlHhVvZzCcSsQq])|([+-]?\d*\.?\d+(?:[eE][+-]?\d+)?)',
        path_d_raw
    )

    cmd_blocks: List[tuple] = []
    cur_cmd:  Optional[str] = None
    cur_nums: List[float]   = []

    for letter, number in raw_tokens:
        if letter:
            if cur_cmd is not None:
                cmd_blocks.append((cur_cmd, cur_nums))
            cur_cmd  = letter
            cur_nums = []
        elif number:
            cur_nums.append(float(number))
    if cur_cmd is not None:
        cmd_blocks.append((cur_cmd, cur_nums))

    result: List[str] = []
    cx = cy = 0.0    # aktuelle Position
    sx = sy = 0.0    # Subpfad-Start (für Z)
    lx = ly = 0.0    # letzter Kontrollpunkt (für S/s smooth cubic)

    for cmd, nums in cmd_blocks:

        if cmd in ('Z', 'z'):
            result.append("Z")
            cx, cy = sx, sy
            lx, ly = cx, cy

        elif cmd in ('M', 'm'):
            pairs = [(nums[i], nums[i+1]) for i in range(0, len(nums)-1, 2)]
            for idx, (dx, dy) in enumerate(pairs):
                if cmd == 'm': cx += dx; cy += dy
                else:          cx  = dx; cy  = dy
                if idx == 0:
                    sx, sy = cx, cy
                    result.append("M " + tx(cx, cy))
                else:
                    result.append("L " + tx(cx, cy))
            lx, ly = cx, cy

        elif cmd in ('L', 'l'):
            pairs = [(nums[i], nums[i+1]) for i in range(0, len(nums)-1, 2)]
            for dx, dy in pairs:
                if cmd == 'l': cx += dx; cy += dy
                else:          cx  = dx; cy  = dy
                result.append("L " + tx(cx, cy))
            lx, ly = cx, cy

        elif cmd in ('H', 'h'):
            for val in nums:
                cx = cx + val if cmd == 'h' else val
                result.append("L " + tx(cx, cy))
            lx, ly = cx, cy

        elif cmd in ('V', 'v'):
            for val in nums:
                cy = cy + val if cmd == 'v' else val
                result.append("L " + tx(cx, cy))
            lx, ly = cx, cy

        elif cmd in ('C', 'c'):
            # 6 Zahlen pro Segment: cp1x cp1y cp2x cp2y ex ey
            seg = 6
            for i in range(0, len(nums) - seg + 1, seg):
                n = nums[i:i+seg]
                if cmd == 'c':
                    p1 = (cx+n[0], cy+n[1]); p2 = (cx+n[2], cy+n[3])
                    ep = (cx+n[4], cy+n[5])
                else:
                    p1 = (n[0], n[1]); p2 = (n[2], n[3]); ep = (n[4], n[5])
                for px, py in cubic_bezier_pts((cx,cy), p1, p2, ep, CUBIC_STEPS):
                    result.append("L " + tx(px, py))
                lx, ly = p2
                cx, cy = ep

        elif cmd in ('S', 's'):
            # 4 Zahlen pro Segment: cp2x cp2y ex ey (cp1 = Spiegelung von letztem cp2)
            seg = 4
            for i in range(0, len(nums) - seg + 1, seg):
                n = nums[i:i+seg]
                p1 = (2*cx - lx, 2*cy - ly)   # gespiegelter Kontrollpunkt
                if cmd == 's':
                    p2 = (cx+n[0], cy+n[1]); ep = (cx+n[2], cy+n[3])
                else:
                    p2 = (n[0], n[1]);        ep = (n[2], n[3])
                for px, py in cubic_bezier_pts((cx,cy), p1, p2, ep, CUBIC_STEPS):
                    result.append("L " + tx(px, py))
                lx, ly = p2
                cx, cy = ep

        elif cmd in ('Q', 'q'):
            # 4 Zahlen pro Segment: cpx cpy ex ey
            seg = 4
            for i in range(0, len(nums) - seg + 1, seg):
                n = nums[i:i+seg]
                if cmd == 'q':
                    p1 = (cx+n[0], cy+n[1]); ep = (cx+n[2], cy+n[3])
                else:
                    p1 = (n[0], n[1]);        ep = (n[2], n[3])
                for px, py in quadratic_bezier_pts((cx,cy), p1, ep, QUADRATIC_STEPS):
                    result.append("L " + tx(px, py))
                lx, ly = p1
                cx, cy = ep

    return " ".join(result)


def _classify_type(path: RawPath, normalized_path_d: str) -> Optional[str]:
    closed = _is_closed(normalized_path_d)

    # VORHER:
    # if closed and path.fill_color is not None:
    #     return "fill"
    # if path.stroke_color is not None:
    #     ...
    # return None

    # NACHHER:
    if closed and path.fill_color is not None:
        return "fill"

    if not closed and path.stroke_color is not None:
        w = path.stroke_width_mm
        if w < MIN_SATIN_WIDTH_MM:
            return "run"
        if w < MAX_SATIN_WIDTH_MM:
            return "satin"

    # NEU: offene Pfade ohne stroke → run (sichtbare Linie annehmen)
    if not closed and path.stroke_color is None and path.fill_color is None:
        return "run"

    return None


def _dominant_color(path: RawPath, object_type: str) -> str:
    if object_type == "fill":
        if path.fill_color is None:
            raise ValueError("fill object has no fill_color")
        return path.fill_color
    if path.stroke_color is None:
        raise ValueError(f"{object_type} object has no stroke_color")
    return path.stroke_color


def _is_closed(path_d: str) -> bool:
    return path_d.strip().upper().endswith("Z")


def _assign_color_blocks(objects: List[StitchObject]) -> List[StitchObject]:
    color_map: Dict[str, int] = {}
    result:    List[StitchObject] = []
    for obj in objects:
        if obj.color_hex not in color_map:
            color_map[obj.color_hex] = len(color_map)
        from dataclasses import replace
        result.append(replace(obj, color_block_index=color_map[obj.color_hex]))
    return result


def _make_id(index: int) -> str:
    return f"obj_{index + 1:03d}"
