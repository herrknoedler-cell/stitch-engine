"""
model_builder.py – Modul 6: Alles → dict (stitch.json)

Verantwortlichkeit:
  Dataclasses und Stich-Daten zu einem validen stitch.json-Dict zusammensetzen.

Keine Validierungslogik.
Keine Berechnungen außer Bounding-Box und Timestamp.
Nur deterministisches Mapping.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import List

from .models import SequenceEntry, StitchObject, StitchParams, StitchPoint

SCHEMA_VERSION: str = "1.0.0"
ENGINE_VERSION: str  = "1.0.0"

print("  [MB] model_builder.py V2 geladen – stitch_params+indices im dict ✓")


# ── Öffentliche API ───────────────────────────────────────────────────────────

def build_model(
    source_path: str,
    source_type: str,
    has_text: bool,
    was_vectorized: bool,
    objects: List[StitchObject],
    sequence: List[SequenceEntry],
    stitches: List[StitchPoint],
) -> dict:
    """
    Baut vollständiges stitch.json-Dict aus allen Eingaben.

    Reihenfolge der Top-Level-Felder entspricht stitch-json-spec.md V1.0.0:
      version → input → bounding_box → objects → sequence → stitches

    Raises:
      ValueError: Wenn objects oder stitches leer.
      ValueError: Wenn kein Stich mit flag==0 vorhanden (Bounding-Box nicht berechenbar).
      ValueError: Wenn StitchObject.stitch_params None ist.
      ValueError: Wenn StitchObject.stitch_index_start == -1.
    """
    if not objects:
        raise ValueError("objects must not be empty")
    if not stitches:
        raise ValueError("stitches must not be empty")

    # Koordinaten normalisieren: Minimum auf (0, 0) verschieben.
    # Nötig wenn SVG-Koordinaten oder Fill-Rotation negative Werte erzeugen.
    stitches = _normalize_coordinates(list(stitches))

    return {
        "version":      SCHEMA_VERSION,
        "input":        _build_input_block(source_path, source_type, has_text, was_vectorized),
        "bounding_box": _build_bounding_box(stitches),
        "objects":      [_build_object_entry(obj) for obj in objects],
        "sequence":     [_build_sequence_entry(entry) for entry in sequence],
        "stitches":     [list(s) for s in stitches],
    }


# ── Interne Funktionen ────────────────────────────────────────────────────────

def _build_input_block(
    source_path: str,
    source_type: str,
    has_text: bool,
    was_vectorized: bool,
) -> dict:
    """
    Baut den input-Block.

    source_filename: Dateiname ohne Pfad (os.path.basename).
    created_at:      Aktueller UTC-Timestamp.
    """
    return {
        "source_filename": os.path.basename(source_path),
        "source_format":   source_type,
        "vectorized":      was_vectorized,
        "text_outlined":   has_text,
        "created_at":      _utc_now(),
        "engine_version":  ENGINE_VERSION,
    }


def _build_bounding_box(stitches: List[StitchPoint]) -> dict:
    """
    Berechnet Bounding-Box aus Stichkoordinaten.

    Berücksichtigt ausschließlich Stiche mit flag == 0 (STITCH).
    Transitions (flag 1, 2, 3, 4) fließen nicht ein.
    Alle Werte in 0.1mm-Einheiten (Integer).

    Raises:
      ValueError: Wenn kein einziger Stich mit flag == 0 vorhanden ist.
    """
    normal = [s for s in stitches if s[2] == 0]
    if not normal:
        raise ValueError(
            "Cannot compute bounding_box: no stitches with flag=0 (STITCH) found"
        )
    xs = [s[0] for s in normal]
    ys = [s[1] for s in normal]
    return {
        "x_min": min(xs),
        "y_min": min(ys),
        "x_max": max(xs),
        "y_max": max(ys),
    }


def _build_object_entry(obj: StitchObject) -> dict:
    """
    Konvertiert StitchObject in JSON-dict.
    """
    if obj.stitch_params is None:
        raise ValueError(
            f"{obj.id}: stitch_params is None — assign_params() must be called first"
        )
    if obj.stitch_index_start == -1:
        raise ValueError(
            f"{obj.id}: stitch_index_start == -1 — generate_stitches() must be called first"
        )

    # Satin-Pfade müssen offen sein (kein Z) – Validator V-22.
    path_d = obj.path_d
    if obj.type == "satin" and path_d.strip().upper().endswith("Z"):
        path_d = path_d.strip()[:-1].strip()

    return {
        "id":                  obj.id,
        "type":                obj.type,
        "color_hex":           obj.color_hex,
        "color_block_index":   obj.color_block_index,
        "path_d":              path_d,
        "stitch_params":       _build_stitch_params(obj.stitch_params),
        "stitch_index_start":  obj.stitch_index_start,
        "stitch_index_end":    obj.stitch_index_end,
    }


def _build_stitch_params(params: StitchParams) -> dict:
    """
    Konvertiert StitchParams-Dataclass in JSON-dict.
    None-Werte (angle_deg für run, width_mm für run/fill) werden als JSON null serialisiert.
    """
    return {
        "pitch_mm":              params.pitch_mm,
        "angle_deg":             params.angle_deg,
        "width_mm":              params.width_mm,
        "underlay":              params.underlay,
        "pull_compensation_mm":  params.pull_compensation_mm,
        "min_stitch_length_mm":  params.min_stitch_length_mm,
        "max_stitch_length_mm":  params.max_stitch_length_mm,
    }


def _build_sequence_entry(entry: SequenceEntry) -> dict:
    """Konvertiert SequenceEntry-Dataclass in JSON-dict."""
    return {
        "step":                entry.step,
        "object_id":           entry.object_id,
        "is_color_change":     entry.is_color_change,
        "connection_to_next":  entry.connection_to_next,
        "distance_to_next_mm": entry.distance_to_next_mm,
    }


def _normalize_coordinates(stitches: list) -> list:
    """
    Verschiebt alle Stichkoordinaten so, dass x_min=0 und y_min=0.
    Transition-Flags (1,2,3,4) werden mitbewegt, aber nicht zur Berechnung genutzt.
    """
    normal = [s for s in stitches if s[2] == 0]
    if not normal:
        return stitches
    x_min = min(s[0] for s in normal)
    y_min = min(s[1] for s in normal)
    if x_min >= 0 and y_min >= 0:
        return stitches   # bereits positiv, nichts zu tun
    dx = -x_min if x_min < 0 else 0
    dy = -y_min if y_min < 0 else 0
    return [(s[0] + dx, s[1] + dy, s[2]) for s in stitches]


def _utc_now() -> str:
    """
    Gibt aktuellen UTC-Timestamp als ISO-8601-String zurück.
    Format: "YYYY-MM-DDTHH:MM:SSZ"
    """
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
