"""
svg_parser.py – Modul 1: SVG-Datei → List[RawPath]

V0.1-Constraints:
  - Nur Attribut-basierte Farben (kein <style>-Block)
  - SVG-Pfade: nur absolute M, L, Z
  - Transforms: nur translate, scale, matrix
  - Elemente: <path>, <rect>, <line>, <polyline>, <polygon>
  - Keine <use>-, <symbol>-, <text>-Elemente
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import List, Optional, Tuple

from .models import IDENTITY_MATRIX, RawPath, TransformMatrix

SVG_NS   = "http://www.w3.org/2000/svg"
_TAGS    = {f"{{{SVG_NS}}}{t}" for t in ("path", "rect", "line", "polyline", "polygon")}
_GROUP   = f"{{{SVG_NS}}}g"

# Benannte Farben (Subset für häufige Testfälle)
_NAMED_COLORS: dict = {
    "black": "#000000", "white": "#FFFFFF", "red": "#FF0000",
    "green": "#008000", "blue": "#0000FF", "none": None,
}


# ── Öffentliche API ───────────────────────────────────────────────────────────

def parse_svg(filepath: str) -> List[RawPath]:
    """
    Parst SVG-Datei und gibt Liste von RawPath-Objekten zurück.
    Raises: FileNotFoundError, ValueError.
    """
    tree = ET.parse(filepath)
    root = tree.getroot()

    mm_per_unit = _compute_mm_per_unit(root)
    # Scale-Matrix: user units → mm
    scale_matrix: TransformMatrix = (mm_per_unit, 0.0, 0.0, mm_per_unit, 0.0, 0.0)

    return _traverse(root, scale_matrix, mm_per_unit)


# ── Traversierung ─────────────────────────────────────────────────────────────

def _traverse(
    node:       ET.Element,
    parent_tf:  TransformMatrix,
    mm_per_unit: float,
) -> List[RawPath]:
    results: List[RawPath] = []
    for child in node:
        tag = child.tag

        if tag == _GROUP:
            own_tf = _parse_transform(child.get("transform", ""))
            accumulated = _multiply(parent_tf, own_tf)
            results.extend(_traverse(child, accumulated, mm_per_unit))

        elif tag in _TAGS:
            own_tf = _parse_transform(child.get("transform", ""))
            tf     = _multiply(parent_tf, own_tf)
            rp     = _element_to_raw_path(child, tf, mm_per_unit)
            if rp is not None:
                results.append(rp)

    return results


def _element_to_raw_path(
    el:          ET.Element,
    transform:   TransformMatrix,
    mm_per_unit: float,
) -> Optional[RawPath]:
    path_d = _shape_to_path_d(el)
    if not path_d:
        return None

    fill_color   = _resolve_color(el, "fill")
    stroke_color = _resolve_color(el, "stroke")
    stroke_w     = _resolve_stroke_width(el, mm_per_unit)

    # SVG-Spezifikation: fehlendes fill-Attribut = schwarz (currentColor).
    # Illustrator schreibt keinen fill="#000000" wenn die Farbe schwarz ist.
    # → Bei geschlossenem Pfad ohne explizite Farbe: fill="#000000" annehmen.
    if fill_color is None and stroke_color is None:
        if "Z" in path_d or "z" in path_d:
            fill_color = "#000000"

    return RawPath(
        path_d_raw      = path_d,
        fill_color      = fill_color,
        stroke_color    = stroke_color,
        stroke_width_mm = stroke_w,
        transform       = transform,
    )


# ── Geometrie ─────────────────────────────────────────────────────────────────

def _shape_to_path_d(el: ET.Element) -> str:
    tag = el.tag.split("}")[-1]   # ohne Namespace

    if tag == "path":
        return el.get("d", "").strip()

    if tag == "rect":
        x  = float(el.get("x",      "0"))
        y  = float(el.get("y",      "0"))
        w  = float(el.get("width",  "0"))
        h  = float(el.get("height", "0"))
        if w == 0 or h == 0:
            return ""
        return f"M {x} {y} L {x+w} {y} L {x+w} {y+h} L {x} {y+h} Z"

    if tag == "line":
        x1 = el.get("x1", "0");  y1 = el.get("y1", "0")
        x2 = el.get("x2", "0");  y2 = el.get("y2", "0")
        return f"M {x1} {y1} L {x2} {y2}"

    if tag in ("polyline", "polygon"):
        pts = re.findall(r'[-+]?\d*\.?\d+', el.get("points", ""))
        if len(pts) < 4:
            return ""
        pairs = [f"{pts[i]} {pts[i+1]}" for i in range(0, len(pts) - 1, 2)]
        d = "M " + " L ".join(pairs)
        return d + " Z" if tag == "polygon" else d

    return ""


# ── Farben ────────────────────────────────────────────────────────────────────

def _resolve_color(el: ET.Element, attr: str) -> Optional[str]:
    raw = el.get(attr, "").strip().lower()
    if not raw or raw == "none":
        return None
    if raw in _NAMED_COLORS:
        return _NAMED_COLORS[raw]
    if raw.startswith("#"):
        hex_val = raw[1:].upper()
        if len(hex_val) == 3:
            hex_val = "".join(c * 2 for c in hex_val)
        return f"#{hex_val}"
    m = re.match(r'rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)', raw)
    if m:
        r, g, b = int(m.group(1)), int(m.group(2)), int(m.group(3))
        return f"#{r:02X}{g:02X}{b:02X}"
    return None


def _resolve_stroke_width(el: ET.Element, mm_per_unit: float) -> float:
    raw = el.get("stroke-width", "").strip()
    if not raw:
        return 0.0
    if raw.endswith("mm"):
        return float(raw[:-2])
    if raw.endswith("px"):
        return float(raw[:-2]) * 25.4 / 96.0
    try:
        return float(raw) * mm_per_unit
    except ValueError:
        return 0.0


# ── ViewBox / Skalierung ──────────────────────────────────────────────────────

def _compute_mm_per_unit(root: ET.Element) -> float:
    """Berechnet mm pro SVG-User-Unit aus viewBox + width."""
    viewbox = root.get("viewBox", root.get("viewbox", ""))
    if not viewbox:
        raise ValueError("SVG has no viewBox attribute")

    vb_nums = list(map(float, re.findall(r'[-+]?\d*\.?\d+', viewbox)))
    if len(vb_nums) < 4:
        raise ValueError(f"Cannot parse viewBox: {viewbox!r}")
    vb_width = vb_nums[2]
    if vb_width == 0:
        raise ValueError("viewBox width is 0")

    width_attr = root.get("width", "")
    if not width_attr:
        return 1.0   # Fallback: 1 unit = 1 mm

    physical_mm = _parse_length_to_mm(width_attr)
    return physical_mm / vb_width


def _parse_length_to_mm(value: str) -> float:
    """Parst SVG-Längenangabe in mm. Unterstützt mm, px, cm, in, pt."""
    v = value.strip()
    conversions = {"mm": 1.0, "cm": 10.0, "in": 25.4,
                   "px": 25.4 / 96.0, "pt": 25.4 / 72.0}
    for unit, factor in conversions.items():
        if v.endswith(unit):
            return float(v[:-len(unit)]) * factor
    return float(re.findall(r'[\d.]+', v)[0])   # kein Suffix → user units


# ── Transformationen ──────────────────────────────────────────────────────────

def _parse_transform(s: str) -> TransformMatrix:
    if not s or not s.strip():
        return IDENTITY_MATRIX

    s = s.strip()

    m = re.match(r'matrix\(([^)]+)\)', s)
    if m:
        vals = list(map(float, re.findall(r'[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?', m.group(1))))
        if len(vals) >= 6:
            return tuple(vals[:6])           # type: ignore[return-value]

    m = re.match(r'translate\(([^)]+)\)', s)
    if m:
        vals = list(map(float, re.findall(r'[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?', m.group(1))))
        tx   = vals[0] if len(vals) > 0 else 0.0
        ty   = vals[1] if len(vals) > 1 else 0.0
        return (1.0, 0.0, 0.0, 1.0, tx, ty)

    m = re.match(r'scale\(([^)]+)\)', s)
    if m:
        vals = list(map(float, re.findall(r'[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?', m.group(1))))
        sx   = vals[0]
        sy   = vals[1] if len(vals) > 1 else sx
        return (sx, 0.0, 0.0, sy, 0.0, 0.0)

    return IDENTITY_MATRIX


def _multiply(parent: TransformMatrix, child: TransformMatrix) -> TransformMatrix:
    """Matrixmultiplikation: result = parent × child."""
    pa, pb, pc, pd, pe, pf = parent
    ca, cb, cc, cd, ce, cf = child
    return (
        pa * ca + pc * cb,
        pb * ca + pd * cb,
        pa * cc + pc * cd,
        pb * cc + pd * cd,
        pa * ce + pc * cf + pe,
        pb * ce + pd * cf + pf,
    )
