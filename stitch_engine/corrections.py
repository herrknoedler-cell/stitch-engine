"""
corrections.py – Strukturierte Erfassung manueller Korrekturen

Zweck:
  Jede Änderung am generierten stitch.json-Modell wird als CorrectionEvent
  gespeichert. Korrekturen werden nicht bewertet oder interpretiert –
  nur sichtbar gemacht und strukturiert.

Schema-Erweiterung:
  stitch.v1.min.json erhält ein optionales Top-Level-Feld:
    "corrections": [CorrectionEvent, ...]
  Dieses Feld ist in V0.1 optional. validator.py prüft es nicht.

Hauptfunktionen:
  record_correction(before, after) → List[CorrectionEvent]
    Vergleicht zwei Modell-Dicts und gibt alle erkannten Änderungen zurück.

  attach_corrections(model, events) → dict
    Fügt Korrekturen als 'corrections'-Feld in ein Modell-Dict ein.

  correction_to_dict(event) → dict
    Serialisiert ein CorrectionEvent in ein JSON-kompatibles Dict.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional


# ── Korrektur-Typen ───────────────────────────────────────────────────────────

CorrectionType = Literal[
    "density_change",       # pitch_mm geändert
    "width_change",         # width_mm geändert (satin)
    "angle_change",         # angle_deg geändert
    "stitch_type_change",   # type geändert (z.B. run → satin)
    "sequence_change",      # Reihenfolge oder Verbindungstyp geändert
    "object_removed",       # Objekt aus Modell entfernt
    "object_split",         # Objekt in mehrere aufgeteilt (manuell gesetzt)
    "object_merged",        # Mehrere Objekte zusammengefasst (manuell gesetzt)
    "other",                # Alles andere
]

# Mapping: stitch_params-Feld → CorrectionType
_PARAM_TO_TYPE: Dict[str, CorrectionType] = {
    "pitch_mm":              "density_change",
    "width_mm":              "width_change",
    "angle_deg":             "angle_change",
    "underlay":              "other",
    "pull_compensation_mm":  "other",
    "min_stitch_length_mm":  "other",
    "max_stitch_length_mm":  "other",
}


# ── Dataclass ─────────────────────────────────────────────────────────────────

@dataclass
class CorrectionEvent:
    """
    Ein einzelnes Korrektur-Ereignis.

    object_id:
      ID des betroffenen Objekts (z.B. "obj_001").
      "__sequence__" für sequenz-weite Änderungen.

    parameter:
      Vollständiger Feldpfad der geänderten Eigenschaft.
      Beispiele: "stitch_params.width_mm", "type", "sequence.order"

    old_value / new_value:
      Wert vor bzw. nach der Änderung.
      Primitive Typen (float, int, str, None) oder Listen für sequence.order.

    correction_type:
      Semantische Kategorie der Änderung. Siehe CorrectionType.

    reason:
      Freitext-Begründung. Leer wenn auto-erkannt, auszufüllen vom Operator.

    timestamp:
      ISO-8601-UTC-String. Wird automatisch auf Erstellungszeitpunkt gesetzt
      wenn None übergeben.
    """

    object_id:       str
    parameter:       str
    old_value:       Any
    new_value:       Any
    correction_type: CorrectionType
    reason:          str
    timestamp:       Optional[str] = field(default=None)

    def __post_init__(self) -> None:
        if self.timestamp is None:
            self.timestamp = _utc_now()


# ── Öffentliche API ───────────────────────────────────────────────────────────

def record_correction(
    model_before: dict,
    model_after:  dict,
) -> List[CorrectionEvent]:
    """
    Vergleicht zwei stitch.json-Dicts und gibt alle erkannten Änderungen zurück.

    Verglichene Ebenen:
      - Objekt-Ebene: type, stitch_params (alle Felder)
      - Sequenz-Ebene: Reihenfolge der object_ids, connection_to_next

    Nicht verglichen (V0.1):
      - path_d (Geometrieänderungen)
      - color_hex, color_block_index
      - stitch_index_start / end (werden neu berechnet)
      - stitches-Array direkt

    Rückgabe:
      Liste von CorrectionEvents, chronologisch in dieser Reihenfolge:
        1. Entfernte Objekte (object_removed)
        2. Geänderte Typen (stitch_type_change)
        3. Geänderte stitch_params (density_change / width_change / ...)
        4. Sequenz-Änderungen (sequence_change)

    Rückgabe ist leer wenn keine Unterschiede festgestellt wurden.
    """
    events: List[CorrectionEvent] = []

    before_objs: Dict[str, dict] = {
        o["id"]: o for o in model_before.get("objects", [])
        if isinstance(o, dict) and "id" in o
    }
    after_objs: Dict[str, dict] = {
        o["id"]: o for o in model_after.get("objects", [])
        if isinstance(o, dict) and "id" in o
    }

    # 1. Entfernte Objekte
    for obj_id in before_objs:
        if obj_id not in after_objs:
            events.append(CorrectionEvent(
                object_id       = obj_id,
                parameter       = "object",
                old_value       = obj_id,
                new_value       = None,
                correction_type = "object_removed",
                reason          = "",
            ))

    # 2. Geänderte Objekte (type + stitch_params)
    for obj_id, after_obj in after_objs.items():
        if obj_id not in before_objs:
            continue    # neues Objekt – kein Korrektur-Event

        before_obj = before_objs[obj_id]

        # type-Änderung
        before_type = before_obj.get("type")
        after_type  = after_obj.get("type")
        if before_type != after_type:
            events.append(CorrectionEvent(
                object_id       = obj_id,
                parameter       = "type",
                old_value       = before_type,
                new_value       = after_type,
                correction_type = "stitch_type_change",
                reason          = "",
            ))

        # stitch_params – feldweise
        before_params = before_obj.get("stitch_params") or {}
        after_params  = after_obj.get("stitch_params") or {}

        for param, corr_type in _PARAM_TO_TYPE.items():
            before_val = before_params.get(param)
            after_val  = after_params.get(param)
            if before_val != after_val:
                events.append(CorrectionEvent(
                    object_id       = obj_id,
                    parameter       = f"stitch_params.{param}",
                    old_value       = before_val,
                    new_value       = after_val,
                    correction_type = corr_type,
                    reason          = "",
                ))

    # 3. Sequenz-Änderungen
    events.extend(_compare_sequence(model_before, model_after))

    return events


def attach_corrections(
    model:  dict,
    events: List[CorrectionEvent],
) -> dict:
    """
    Fügt Korrekturen als 'corrections'-Feld in eine Kopie des Modell-Dicts ein.

    Überschreibt ein bestehendes 'corrections'-Feld.
    Gibt neues Dict zurück (verändert das Original nicht).
    """
    out = copy.copy(model)
    out["corrections"] = [correction_to_dict(e) for e in events]
    return out


def correction_to_dict(event: CorrectionEvent) -> dict:
    """Serialisiert CorrectionEvent in JSON-kompatibles Dict."""
    return {
        "object_id":        event.object_id,
        "parameter":        event.parameter,
        "old_value":        event.old_value,
        "new_value":        event.new_value,
        "correction_type":  event.correction_type,
        "reason":           event.reason,
        "timestamp":        event.timestamp,
    }


# ── Interne Hilfsfunktionen ───────────────────────────────────────────────────

def _compare_sequence(
    model_before: dict,
    model_after:  dict,
) -> List[CorrectionEvent]:
    """
    Vergleicht Sequenz-Reihenfolge und connection_to_next-Felder.
    Gibt Liste von CorrectionEvents zurück (leer wenn identisch).
    """
    events: List[CorrectionEvent] = []

    before_ids = [e.get("object_id") for e in model_before.get("sequence", [])]
    after_ids  = [e.get("object_id") for e in model_after.get("sequence", [])]

    if before_ids != after_ids:
        events.append(CorrectionEvent(
            object_id       = "__sequence__",
            parameter       = "sequence.order",
            old_value       = before_ids,
            new_value       = after_ids,
            correction_type = "sequence_change",
            reason          = "",
        ))

    # connection_to_next pro Objekt
    before_entries: Dict[str, dict] = {
        e.get("object_id"): e
        for e in model_before.get("sequence", [])
        if isinstance(e, dict)
    }
    after_entries: Dict[str, dict] = {
        e.get("object_id"): e
        for e in model_after.get("sequence", [])
        if isinstance(e, dict)
    }

    for obj_id, after_entry in after_entries.items():
        if obj_id not in before_entries:
            continue
        before_conn = before_entries[obj_id].get("connection_to_next")
        after_conn  = after_entry.get("connection_to_next")
        if before_conn != after_conn:
            events.append(CorrectionEvent(
                object_id       = obj_id,
                parameter       = "sequence.connection_to_next",
                old_value       = before_conn,
                new_value       = after_conn,
                correction_type = "sequence_change",
                reason          = "",
            ))

    return events


def _utc_now() -> str:
    """Aktueller UTC-Timestamp im Format YYYY-MM-DDTHH:MM:SSZ."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
