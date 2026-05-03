"""
stitch_generator.py – Modul 5: Stichpunkte berechnen

V0.1-Implementierung:
  - run:   Stiche entlang offener Polylinie
  - satin: Zigzag-Stiche entlang Spine mit Normale
  - fill:  NotImplementedError

Transitions zwischen Objekten (V0.1):
  Farbwechsel (is_color_change=True im nächsten Sequenzeintrag):
    → TRIM  (flag=4) am letzten Stich-Ort des aktuellen Objekts
    → COLOR_CHANGE (flag=2) am gleichen Ort
    → gehören zum stitch_index_end des AKTUELLEN Objekts
  Kein Farbwechsel (is_color_change=False):
    → keine Transitions-Flags
    → nächstes Objekt beginnt direkt mit flag=0
  Letztes Objekt:
    → END (flag=3) am letzten Stich-Ort
    → gehört zu stitch_index_end des letzten Objekts

Flag-Reihenfolge (kompatibel mit validator.py):
  ... 0 0 0 4 2 0 0 0 ... 0 0 3
          ^TRIM ^COLORCHANGE  ^END

V0.1-Grenzen:
  - Nur M, L, Z in path_d (keine Bézierkurven)
  - JUMP (flag=1) wird nicht erzeugt (kein Sprungstich-Optimierung)
  - Unterlagerstiche werden NICHT generiert

Einheiten:
  - Geometrie intern in mm (float)
  - Ausgabe in 0.1mm-Einheiten (int)
  - Rundung: round(mm * 10) → deterministisch
"""

from __future__ import annotations

import math
import re
from dataclasses import replace
from typing import List, Tuple

from .models import Point2D, SequenceEntry, StitchObject, StitchPoint


# ── Öffentliche API ───────────────────────────────────────────────────────────

def generate_stitches(
    objects: List[StitchObject],
    sequence: List[SequenceEntry],
) -> Tuple[List[StitchObject], List[StitchPoint]]:
    """
    Generiert alle Stichpunkte in Sequenzreihenfolge mit korrekten Transitions.

    Pro Objekt:
      1. stitch_index_start setzen
      2. Typ-spezifische Stiche generieren (run / satin)
      3. Transitions anhängen (gehören zum Index-Bereich dieses Objekts):
           Kein Farbwechsel danach → keine Transitions-Flags
           Farbwechsel danach      → TRIM (flag=4) + COLOR_CHANGE (flag=2)
           Letztes Objekt          → END (flag=3)
      4. stitch_index_end setzen (inkl. Transitions)

    Transition-Stiche werden an der letzten Stich-Position (x, y) platziert.

    Rückgabe:
      - objects_out: Kopien mit gesetzten Indizes, in Eingabe-Reihenfolge
      - stitches:    Flache Liste aller StitchPoints

    Raises:
      KeyError:            object_id nicht in objects
      ValueError:          Leeres path_d, width_mm fehlt, unbekannter type,
                           keine Stiche erzeugt
      NotImplementedError: type == "fill"
    """
    if not objects:
        raise ValueError("objects must not be empty")
    if not sequence:
        raise ValueError("sequence must not be empty")

    obj_by_id    = {obj.id: obj for obj in objects}
    updated: dict[str, StitchObject] = {}
    all_stitches: List[StitchPoint] = []

    for step_idx, entry in enumerate(sequence):
        obj     = obj_by_id[entry.object_id]
        is_last = (step_idx == len(sequence) - 1)

        # ── 1. stitch_index_start ─────────────────────────────────────────────
        start_idx = len(all_stitches)

        # ── 2. Typ-spezifische Stiche ─────────────────────────────────────────
        if obj.type == "run":
            new_stitches = generate_run_stitches(obj)
        elif obj.type == "satin":
            new_stitches = generate_satin_stitches(obj)
        elif obj.type == "fill":
            new_stitches = _generate_fill(obj)
        else:
            raise ValueError(f"{obj.id}: unknown stitch type {obj.type!r}")

        if not new_stitches:
            raise ValueError(f"{obj.id}: no stitches generated for type={obj.type!r}")

        all_stitches.extend(new_stitches)

        # ── 3. Transitions anhängen ───────────────────────────────────────────
        last_x, last_y, _ = all_stitches[-1]

        if is_last:
            # Programm-Ende: END-Flag
            all_stitches.extend(
                _generate_transition(last_x, last_y, is_color_change=False, is_last=True)
            )
        else:
            # Nächstes Objekt: Farbwechsel?
            next_entry = sequence[step_idx + 1]
            all_stitches.extend(
                _generate_transition(last_x, last_y,
                                     is_color_change=next_entry.is_color_change,
                                     is_last=False)
            )

        # ── 4. stitch_index_end ───────────────────────────────────────────────
        end_idx = len(all_stitches) - 1

        updated[obj.id] = replace(obj,
                                  stitch_index_start=start_idx,
                                  stitch_index_end=end_idx)

    objects_out = [updated.get(obj.id, obj) for obj in objects]
    return objects_out, all_stitches


# ── Stich-Generatoren ─────────────────────────────────────────────────────────

def generate_run_stitches(obj: StitchObject) -> List[StitchPoint]:
    """
    Generiert Laufstiche entlang Spine.

    1. path_d → Polylinie parsen
    2. Polylinie in pitch_mm-Schritten abtasten
    3. Jeden Punkt → StitchPoint mit flag=0

    Raises:
      ValueError: Wenn path_d leer oder nicht parsbar.
    """
    if not obj.path_d or not obj.path_d.strip():
        raise ValueError(f"{obj.id}: path_d is empty")

    assert obj.stitch_params is not None
    spine  = parse_polyline_path_d(obj.path_d)
    sampled = sample_polyline(spine, obj.stitch_params.pitch_mm)
    return [_to_stitch(x, y, 0) for x, y in sampled]


def generate_satin_stitches(obj: StitchObject) -> List[StitchPoint]:
    """
    Generiert Satinstiche entlang Spine (Zigzag).

    Algorithmus:
      1. path_d → Spine parsen (offene Polylinie)
      2. Spine in pitch_mm-Schritten resampled
      3. Für jeden Punkt P[i]:
           t, n = tangent_normal(resampled, i)
           half = width_mm / 2 + pull_compensation_mm
           A = P[i] - n * half
           B = P[i] + n * half
           i gerade:  emit [A, flag=0], [B, flag=0]
           i ungerade: emit [B, flag=0], [A, flag=0]

    Raises:
      ValueError: Wenn path_d leer, width_mm None oder <= 0.
    """
    if not obj.path_d or not obj.path_d.strip():
        raise ValueError(f"{obj.id}: path_d is empty")

    assert obj.stitch_params is not None
    params = obj.stitch_params

    if params.width_mm is None or params.width_mm <= 0:
        raise ValueError(
            f"{obj.id}: satin requires width_mm > 0, got {params.width_mm!r}"
        )

    spine   = parse_polyline_path_d(obj.path_d)
    sampled = sample_polyline(spine, params.pitch_mm)
    half    = params.width_mm / 2.0 + params.pull_compensation_mm

    result: List[StitchPoint] = []
    for i, p in enumerate(sampled):
        _, n = tangent_normal(sampled, i)
        ax, ay = p[0] - n[0] * half, p[1] - n[1] * half
        bx, by = p[0] + n[0] * half, p[1] + n[1] * half
        if i % 2 == 0:
            result.append(_to_stitch(ax, ay, 0))
            result.append(_to_stitch(bx, by, 0))
        else:
            result.append(_to_stitch(bx, by, 0))
            result.append(_to_stitch(ax, ay, 0))

    return result


# ── Geometrie-Utilities ───────────────────────────────────────────────────────

def parse_polyline_path_d(path_d: str) -> List[Point2D]:
    """
    Parst normalisierten path_d-String in Liste von (x_mm, y_mm)-Punkten.

    Unterstützt: absolute M, L, Z (V0.1-Constraint).
    Strategie: alle Zahlen der Reihe nach extrahieren, in Paare gruppieren.
    Z wird ignoriert (trägt keine Koordinaten).

    Raises:
      ValueError: Weniger als 2 Koordinaten → kein gültiger Pfad.
    """
    numbers = list(map(float, re.findall(r'[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?', path_d)))
    if len(numbers) < 2:
        raise ValueError(
            f"path_d contains fewer than 2 numbers: {path_d!r}"
        )
    # Paare bilden; überschüssige Zahl am Ende verwerfen
    points: List[Point2D] = [
        (numbers[i], numbers[i + 1])
        for i in range(0, len(numbers) - 1, 2)
    ]
    if not points:
        raise ValueError(f"No coordinate pairs in path_d: {path_d!r}")
    return points


def sample_polyline(
    points: List[Point2D],
    pitch_mm: float,
) -> List[Point2D]:
    """
    Resampled Polylinie auf äquidistante Punkte im Abstand pitch_mm.

    Algorithmus:
      1. Segmentlängen und kumulierte Bogenlängen berechnen
      2. Zielpositionen: 0, pitch_mm, 2×pitch_mm, ..., n×pitch_mm
         wobei n = floor(total / pitch_mm)
      3. Letzten Originalpunkt immer einfügen wenn er nicht bereits enthalten
      4. Interpolation: linear innerhalb jedes Segments

    Rundung: _mm_to_unit() → round(mm * 10) → konsistent

    Raises:
      ValueError: Wenn points < 2 oder pitch_mm <= 0.
    """
    if len(points) < 2:
        raise ValueError(f"sample_polyline needs at least 2 points, got {len(points)}")
    if pitch_mm <= 0:
        raise ValueError(f"pitch_mm must be > 0, got {pitch_mm}")

    # Kumulierte Bogenlängen
    cum: List[float] = [0.0]
    for i in range(len(points) - 1):
        d = math.hypot(
            points[i + 1][0] - points[i][0],
            points[i + 1][1] - points[i][1],
        )
        cum.append(cum[-1] + d)
    total = cum[-1]

    if total < 1e-9:
        # Entarteter Pfad – alle Punkte am gleichen Ort
        return [points[0]]

    # Zielpositionen entlang der Bogenlänge
    n_steps  = int(total / pitch_mm)
    targets  = [i * pitch_mm for i in range(n_steps + 1)]

    # Letzten Originalpunkt anhängen, wenn er nicht schon getroffen wird
    if abs(targets[-1] - total) > 1e-6:
        targets.append(total)

    # Interpolieren
    result: List[Point2D] = []
    seg = 0                          # aktueller Segment-Index

    for target_d in targets:
        target_d = max(0.0, min(total, target_d))

        # Segment finden, das target_d enthält
        while seg < len(cum) - 2 and cum[seg + 1] < target_d - 1e-9:
            seg += 1

        seg_start = cum[seg]
        seg_end   = cum[seg + 1]
        seg_len   = seg_end - seg_start

        if seg_len < 1e-9:
            result.append(points[seg])
        else:
            t = (target_d - seg_start) / seg_len
            t = max(0.0, min(1.0, t))
            x = points[seg][0] + t * (points[seg + 1][0] - points[seg][0])
            y = points[seg][1] + t * (points[seg + 1][1] - points[seg][1])
            result.append((x, y))

    return result


def tangent_normal(
    points: List[Point2D],
    i: int,
) -> Tuple[Point2D, Point2D]:
    """
    Berechnet normalisierte Tangente und Normale an Punkt index i.

    Tangente:
      i == 0:         normalize(points[1] - points[0])
      i == last:      normalize(points[-1] - points[-2])
      sonst:          normalize(points[i+1] - points[i-1])

    Normale: n = (-t.y, t.x)   (90° Linksdrehung)

    Rückgabe: (tangent, normal), beide normalisiert.

    Raises:
      ValueError: Wenn points < 2.
      ValueError: Wenn Tangenten-Länge 0 (identische Nachbarpunkte).
    """
    if len(points) < 2:
        raise ValueError("tangent_normal needs at least 2 points")

    n = len(points)
    if i == 0:
        dx = points[1][0] - points[0][0]
        dy = points[1][1] - points[0][1]
    elif i >= n - 1:
        dx = points[-1][0] - points[-2][0]
        dy = points[-1][1] - points[-2][1]
    else:
        dx = points[i + 1][0] - points[i - 1][0]
        dy = points[i + 1][1] - points[i - 1][1]

    length = math.hypot(dx, dy)
    if length < 1e-9:
        raise ValueError(
            f"tangent at index {i} has zero length "
            f"(identical neighboring points: {points[max(0,i-1)]} / {points[min(n-1,i+1)]})"
        )

    tx, ty = dx / length, dy / length
    nx, ny = -ty, tx            # 90° Linksdrehung

    return (tx, ty), (nx, ny)


def mm_to_units(mm: float) -> int:
    """
    Konvertiert mm in 0.1mm-Integer-Units.
    Formel: round(mm * 10)
    Beispiele: 1.0 → 10, 1.25 → 13 (round half to even), 2.4 → 24
    """
    return round(mm * 10)


# ── Transitions-Generator ────────────────────────────────────────────────────

def _generate_transition(
    last_x: int,
    last_y: int,
    is_color_change: bool,
    is_last: bool,
) -> List[StitchPoint]:
    """
    Erzeugt Transitions-Stiche nach dem letzten Inhaltsstich eines Objekts.
    Alle Transitions-Stiche werden an (last_x, last_y) platziert.

    is_last=True:
      → [(last_x, last_y, 3)]   # END

    is_last=False, is_color_change=True:
      → [(last_x, last_y, 4),   # TRIM
         (last_x, last_y, 2)]   # COLOR_CHANGE

    is_last=False, is_color_change=False:
      → []   # keine Transitions-Flags; nächstes Objekt beginnt direkt mit flag=0

    Flag-Reihenfolge erfüllt validator.py-Regeln:
      V-12: flag=2 direkt nach flag=4 ✓
      V-13: nach flag=2 folgt flag=0 (erster Stich des nächsten Objekts) ✓
      V-10/V-11: flag=3 nur einmal, am Ende ✓
    """
    if is_last:
        return [(last_x, last_y, 3)]
    if is_color_change:
        return [
            (last_x, last_y, 4),   # TRIM
            (last_x, last_y, 2),   # COLOR_CHANGE
        ]
    return []


# ── Fill-Generator ────────────────────────────────────────────────────────────

def _generate_fill(obj: StitchObject) -> List[StitchPoint]:
    """
    Füllstiche via Scan-Line-Algorithmus.
    Polygon wird um angle_deg rotiert → horizontale Scan-Lines schneiden es →
    Stiche werden zurückrotiert. Zigzag-Richtung pro Zeile alternierend.
    V0.1: kein Unterleger, keine Pull-Kompensation.
    """
    if not obj.path_d or not obj.path_d.strip():
        raise ValueError(f"{obj.id}: path_d is empty")

    assert obj.stitch_params is not None
    pitch_mm  = obj.stitch_params.pitch_mm
    angle_deg = obj.stitch_params.angle_deg or 45

    polygon = parse_polyline_path_d(obj.path_d)
    if len(polygon) < 3:
        raise ValueError(f"{obj.id}: fill polygon needs at least 3 points")

    # Doppelten Schlusspunkt entfernen
    if math.hypot(polygon[-1][0] - polygon[0][0],
                  polygon[-1][1] - polygon[0][1]) < 1e-6:
        polygon = polygon[:-1]

    center  = _polygon_centroid(polygon)
    rotated = _rotate_polygon(polygon, angle_deg, center)
    _, y_min, _, y_max = _polygon_bbox(rotated)

    result: List[StitchPoint] = []
    row = 0
    y   = y_min + pitch_mm / 2

    while y <= y_max + 1e-6:
        xs = sorted(_scanline_intersections(rotated, y))

        # Paare (Eintrittspunkt, Austrittspunkt)
        for idx in range(0, len(xs) - 1, 2):
            x0, x1 = xs[idx], xs[idx + 1]
            if x1 - x0 < 1e-6:
                continue

            # Stiche entlang der Zeile, Richtung nach Zeilennummer
            num = max(1, int((x1 - x0) / pitch_mm) + 1)
            pts_rot = []
            for k in range(num):
                t  = k / max(num - 1, 1)
                xp = x0 + t * (x1 - x0) if row % 2 == 0 else x1 - t * (x1 - x0)
                pts_rot.append((xp, y))

            # Zurückrotieren
            for px, py in _rotate_polygon(pts_rot, -angle_deg, center):
                result.append(_to_stitch(px, py, 0))

        y   += pitch_mm
        row += 1

    return result if result else [_to_stitch(polygon[0][0], polygon[0][1], 0)]


# ── Geometrie-Helpers für Fill ────────────────────────────────────────────────

def _rotate_polygon(
    points: List[Point2D],
    angle_deg: float,
    center: Point2D,
) -> List[Point2D]:
    """Rotiert Punkte um center um angle_deg Grad."""
    rad = math.radians(angle_deg)
    cos_a, sin_a = math.cos(rad), math.sin(rad)
    cx, cy = center
    result = []
    for px, py in points:
        dx, dy = px - cx, py - cy
        result.append((cx + dx * cos_a - dy * sin_a,
                        cy + dx * sin_a + dy * cos_a))
    return result


def _polygon_centroid(points: List[Point2D]) -> Point2D:
    n = len(points)
    return (sum(p[0] for p in points) / n,
            sum(p[1] for p in points) / n)


def _polygon_bbox(
    points: List[Point2D],
) -> Tuple[float, float, float, float]:
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def _scanline_intersections(
    polygon: List[Point2D],
    y: float,
) -> List[float]:
    """X-Schnittpunkte einer horizontalen Scan-Linie mit dem Polygon (Even-Odd)."""
    xs = []
    n  = len(polygon)
    for i in range(n):
        p1 = polygon[i]
        p2 = polygon[(i + 1) % n]
        y1, y2 = p1[1], p2[1]
        if (y1 <= y < y2) or (y2 <= y < y1):
            t = (y - y1) / (y2 - y1)
            xs.append(p1[0] + t * (p2[0] - p1[0]))
    return xs


# ── Interne Hilfsfunktion ─────────────────────────────────────────────────────

def _to_stitch(x_mm: float, y_mm: float, flag: int) -> StitchPoint:
    """Konvertiert (x_mm, y_mm, flag) in StitchPoint (0.1mm-Integer-Einheiten)."""
    return (mm_to_units(x_mm), mm_to_units(y_mm), flag)
