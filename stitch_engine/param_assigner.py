"""
param_assigner.py – Modul 3: StitchObject-Liste → StitchObject-Liste mit Params

V1-Fixwerte werden pro type zugewiesen.
Für satin: width_mm kommt aus obj.stroke_width_mm (vom Classifier gesetzt).
"""

from __future__ import annotations

from dataclasses import replace
from typing import List

from .models import RawPath, StitchObject, StitchParams


V1_PARAMS = {
    "run": {
        "pitch_mm":              2.5,
        "angle_deg":             None,
        "width_mm":              None,
        "underlay":              "none",
        "pull_compensation_mm":  0.0,
        "min_stitch_length_mm":  1.5,
        "max_stitch_length_mm":  2.5,
    },
    "satin": {
        "pitch_mm":              0.4,
        "angle_deg":             0,
        "width_mm":              None,   # wird aus stroke_width_mm überschrieben
        "underlay":              "centerline",
        "pull_compensation_mm":  0.2,
        "min_stitch_length_mm":  1.5,
        "max_stitch_length_mm":  2.5,
    },
    "fill": {
        "pitch_mm":              0.45,
        "angle_deg":             0,
        "width_mm":              None,
        "underlay":              "edge_walk+grid",
        "pull_compensation_mm":  0.2,
        "min_stitch_length_mm":  1.5,
        "max_stitch_length_mm":  2.5,
    },
}


def assign_params(
    objects: List[StitchObject],
    raw_paths: List[RawPath],   # wird für V0.1-Kompatibilität mitgeführt, aber nicht genutzt
) -> List[StitchObject]:
    """
    Setzt StitchParams für jedes Objekt nach V1-Fixwerten.
    Für satin: width_mm aus obj.stroke_width_mm.

    Raises:
      ValueError: Wenn type=="satin" und stroke_width_mm == 0.0.
      KeyError:   Wenn type unbekannt.
    """
    result = []
    for obj in objects:
        base = dict(V1_PARAMS[obj.type])

        if obj.type == "satin":
            if obj.stroke_width_mm <= 0.0:
                raise ValueError(
                    f"{obj.id}: satin requires stroke_width_mm > 0, got {obj.stroke_width_mm}"
                )
            base["width_mm"] = obj.stroke_width_mm

        params = StitchParams(**base)
        result.append(replace(obj, stitch_params=params))
    return result
