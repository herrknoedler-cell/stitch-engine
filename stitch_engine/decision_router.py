"""
decision_router.py – STITCH.ENGINE V5
Klassifiziert StitchObjects anhand geometry_hints (stroke_width, linearity, n_contours).

geometry_hints kann sein:
  - None              → Fallback: stroke_width_mm vom StitchObject direkt lesen
  - dict              → {"stroke_width": x, "linearity": y, "n_contours": z}
  - GeometryHints     → Dataclass mit .stroke_width, .linearity, .n_contours
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional

# ── Schwellwerte ─────────────────────────────────────────────────────────────
SW_RUN_MAX:           float = 0.6
SW_SATIN_MAX:         float = 6.0
LIN_RUN_MIN:          float = 0.80
SW_NARROW_MAX:        float = 1.5
LIN_NARROW_MIN:       float = 0.35
N_MULTICONTOUR_FILL:  int   = 5


# ── Datenklassen ─────────────────────────────────────────────────────────────
@dataclass
class GeometryHints:
    stroke_width: float = 0.0
    linearity:    float = 0.0
    n_contours:   int   = 1
    is_closed:    bool  = False


# ── Hilfsfunktion: hints sicher lesen egal welcher Typ ───────────────────────
def _get_hint(hints, key: str, default):
    """
    Liest einen Wert aus geometry_hints.
    Funktioniert mit: dict, Dataclass-Objekt, None.
    """
    if hints is None:
        return default
    if isinstance(hints, dict):
        return hints.get(key, default)
    return getattr(hints, key, default)


# ── Routing-Logik ─────────────────────────────────────────────────────────────
def route(obj) -> object:
    """
    Überschreibt obj.stitch_type anhand geometry_hints.

    Regeln (Priorität absteigend):
      1. n_contours > N_MULTICONTOUR_FILL  → fill   (Komposit-Pfad)
      2. sw <= SW_RUN_MAX                  → run    (sehr schmale Linie)
      3. lin >= LIN_RUN_MIN                → run    (sehr linear)
      4. sw < SW_NARROW_MAX & lin > LIN_NARROW_MIN → run
      5. sw < SW_SATIN_MAX                 → satin
      6. sw >= SW_SATIN_MAX                → fill
    """
    h = obj.geometry_hints

    # stroke_width: geometry_hints hat Priorität, Fallback auf stroke_width_mm
    sw = _get_hint(h, 'stroke_width', None)
    if sw is None:
        sw = getattr(obj, 'stroke_width_mm', 0.0) or 0.0

    lin = _get_hint(h, 'linearity',  0.0)
    nc  = _get_hint(h, 'n_contours', 1)

    # Kein geometry_hints und kein stroke → Classifier-Entscheidung beibehalten
    if h is None and sw == 0.0:
        return obj

    # Regel 1: Komposit-Pfad (viele Konturen)
    if nc > N_MULTICONTOUR_FILL:
        obj.stitch_type = "fill"
        return obj

    # Regel 2: Sehr schmale Linie
    if sw <= SW_RUN_MAX:
        obj.stitch_type = "run"
        return obj

    # Regel 3: Sehr linear (z.B. Grundlinie VOYAGER, lin=0.99)
    if lin >= LIN_RUN_MIN:
        obj.stitch_type = "run"
        return obj

    # Regel 4: Schmal + mäßig linear
    if sw < SW_NARROW_MAX and lin > LIN_NARROW_MIN:
        obj.stitch_type = "run"
        return obj

    # Regel 5: Schmale Bahn → Satin
    if sw < SW_SATIN_MAX:
        obj.stitch_type = "satin"
        return obj

    # Regel 6: Große Fläche → Fill
    obj.stitch_type = "fill"
    return obj


def apply_decision_logic(objects: List) -> List:
    """Wendet route() auf alle Objekte an und gibt die aktualisierte Liste zurück."""
    return [route(obj) for obj in objects]
