"""
sequencer.py – Modul 4: List[StitchObject] → List[SequenceEntry]

Reihenfolge:
  1. Farbblöcke nach erstem Erscheinen (color_block_index aufsteigend)
  2. Innerhalb jedes Blocks: fill vor satin/run
  3. Innerhalb jedes Blocks: Nearest-Neighbor (greedy)
"""

from __future__ import annotations

import math
import re
from typing import Dict, List, Tuple

from .models import Point2D, SequenceEntry, StitchObject

THRESHOLD_STITCH_MM: float = 3.0
THRESHOLD_JUMP_MM:   float = 10.0


# ── Öffentliche API ───────────────────────────────────────────────────────────

def sequence_objects(objects: List[StitchObject]) -> List[SequenceEntry]:
    """
    Bestimmt Produktionsreihenfolge und gibt SequenceEntry-Liste zurück.
    Raises: ValueError wenn objects leer.
    """
    if not objects:
        raise ValueError("objects must not be empty")

    groups  = _group_by_color_block(objects)
    ordered: List[StitchObject] = []

    for block_idx in sorted(groups.keys()):
        block   = groups[block_idx]
        block   = _sort_by_layer(block)
        start   = ordered[-1] if ordered else None
        start_p = _get_end_point(start) if start else (0.0, 0.0)
        ordered.extend(_nearest_neighbor_order(block, start_p))

    entries: List[SequenceEntry] = []
    for step, obj in enumerate(ordered):
        is_last        = (step == len(ordered) - 1)
        is_color_change = (
            step > 0 and
            obj.color_block_index != ordered[step - 1].color_block_index
        )

        if is_last:
            conn     = "none"
            dist     = 0.0
        else:
            nxt      = ordered[step + 1]
            dist     = _euclidean(_get_end_point(obj), _get_start_point(nxt))
            conn     = _connection_type(dist)

        entries.append(SequenceEntry(
            step                = step,
            object_id           = obj.id,
            is_color_change     = is_color_change,
            connection_to_next  = conn,
            distance_to_next_mm = dist,
        ))

    return entries


# ── Interne Funktionen ────────────────────────────────────────────────────────

def _group_by_color_block(
    objects: List[StitchObject],
) -> Dict[int, List[StitchObject]]:
    groups: Dict[int, List[StitchObject]] = {}
    for obj in objects:
        groups.setdefault(obj.color_block_index, []).append(obj)
    return groups


def _sort_by_layer(objects: List[StitchObject]) -> List[StitchObject]:
    def key(o: StitchObject) -> int:
        return 0 if o.type == "fill" else 1
    return sorted(objects, key=key)


def _nearest_neighbor_order(
    objects: List[StitchObject],
    start_pos: Point2D,
) -> List[StitchObject]:
    remaining = list(objects)
    result:    List[StitchObject] = []
    current    = start_pos

    while remaining:
        closest   = min(remaining, key=lambda o: _euclidean(current, _get_start_point(o)))
        result.append(closest)
        current   = _get_end_point(closest)
        remaining.remove(closest)

    return result


def _get_start_point(obj: StitchObject) -> Point2D:
    pts = _path_points(obj.path_d)
    return pts[0]


def _get_end_point(obj: StitchObject) -> Point2D:
    pts = _path_points(obj.path_d)
    return pts[-1]


def _path_points(path_d: str) -> List[Point2D]:
    nums = list(map(float, re.findall(r'[-+]?\d*\.?\d+', path_d)))
    pts  = [(nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]
    return pts if pts else [(0.0, 0.0)]


def _euclidean(a: Point2D, b: Point2D) -> float:
    return math.hypot(b[0] - a[0], b[1] - a[1])


def _connection_type(distance_mm: float) -> str:
    if distance_mm <= THRESHOLD_STITCH_MM:
        return "stitch"
    if distance_mm <= THRESHOLD_JUMP_MM:
        return "jump"
    return "trim"
