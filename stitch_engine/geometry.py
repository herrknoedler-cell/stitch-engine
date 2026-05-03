"""
geometry.py – Geometrische Metriken für Decision Logic V2

Berechnet pro Objekt-Polygon vier Metriken aus normalisiertem path_d (mm):

  sw          – Strip Width (mm):   2 × Fläche / Umfang
  compact     – Compactness (0..1): 4π × Fläche / Umfang²
  lin         – Linearität (0..1):  max. Punktdistanz / (Umfang / 2)
  mean_angle  – Mittlerer Winkeländerung entlang Kanten (Grad)

Regeln:
  - Deterministisch, keine Glättung, keine Zufallskomponenten
  - Direkte Berechnung auf vorhandener Geometrie
  - Werte gerundet: sw → 1 Dez., compact/lin → 2 Dez., mean_angle → 1 Dez.
"""

from __future__ import annotations

import math
import re
from typing import List, Tuple

Point = Tuple[float, float]


# ── Öffentliche API ────────────────────────────────────────────────────────────

def compute_geometry_hints(path_d: str) -> dict:
    """
    Berechnet geometry_hints aus normalisiertem path_d.

    Erwartet Koordinaten in mm (Standard-Ausgabe von classifier._normalize_path_d).

    Returns:
        {
            "sw":         float,  # Strip Width in mm, 1 Dezimalstelle
            "compact":    float,  # Compactness 0..1, 2 Dezimalstellen
            "lin":        float,  # Linearität 0..1, 2 Dezimalstellen
            "mean_angle": float,  # Mittlerer Winkel in Grad, 1 Dezimalstelle
        }

    Fallback auf Nullwerte wenn path_d weniger als 2 Punkte enthält.
    """
    points = _parse_points(path_d)

    if len(points) < 2:
        return {"sw": 0.0, "compact": 0.0, "lin": 0.0, "mean_angle": 0.0}

    area      = abs(_shoelace_area(points))
    perimeter = _perimeter(points)

    if perimeter < 1e-9:
        return {"sw": 0.0, "compact": 0.0, "lin": 0.0, "mean_angle": 0.0}

    sw       = round(2.0 * area / perimeter, 1)
    compact  = round(min(4.0 * math.pi * area / (perimeter ** 2), 1.0), 2)
    lin      = round(min(_linearity(points, perimeter), 1.0), 2)
    mean_ang = round(_mean_angle(points), 1)

    return {
        "sw":         sw,
        "compact":    compact,
        "lin":        lin,
        "mean_angle": mean_ang,
    }


# ── Interne Berechnungen ───────────────────────────────────────────────────────

def _parse_points(path_d: str) -> List[Point]:
    """
    Extrahiert Punktliste aus normalisiertem path_d.

    Strategie: alle Zahlen extrahieren und paarweise gruppieren.
    Befehle (M, L, Z) werden ignoriert – kompatibel mit parse_polyline_path_d.
    """
    numbers = list(map(float, re.findall(r'[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?', path_d)))
    return [(numbers[i], numbers[i + 1]) for i in range(0, len(numbers) - 1, 2)]


def _shoelace_area(points: List[Point]) -> float:
    """Shoelace-Formel für Polygon-Fläche (vorzeichenbehaftet)."""
    n    = len(points)
    area = 0.0
    for i in range(n):
        j     = (i + 1) % n
        area += points[i][0] * points[j][1]
        area -= points[j][0] * points[i][1]
    return area / 2.0


def _perimeter(points: List[Point]) -> float:
    """Summe aller Kantenlängen (als geschlossenes Polygon behandelt)."""
    n     = len(points)
    total = 0.0
    for i in range(n):
        j   = (i + 1) % n
        dx  = points[j][0] - points[i][0]
        dy  = points[j][1] - points[i][1]
        total += math.sqrt(dx * dx + dy * dy)
    return total


def _linearity(points: List[Point], perimeter: float) -> float:
    """
    Lin = max. Distanz zwischen zwei Punkten / (Umfang / 2).

    Annäherung via vollständiger Punktpaarung (O(n²)).
    Für typische Pfade (n < ~100 nach Bezier-Approximation) ausreichend.
    Ergebnis auf [0, 1] geclampt.
    """
    max_dist = 0.0
    n        = len(points)
    for i in range(n):
        for j in range(i + 1, n):
            dx = points[j][0] - points[i][0]
            dy = points[j][1] - points[i][1]
            d  = math.sqrt(dx * dx + dy * dy)
            if d > max_dist:
                max_dist = d
    return max_dist / (perimeter / 2.0) if perimeter > 1e-9 else 0.0


def _mean_angle(points: List[Point]) -> float:
    """
    Mittlerer Betrag der Winkeländerungen entlang des Polygons (Grad).

    Berechnung:
      1. Kantenrichtungen in Grad berechnen (atan2)
      2. Absolute Winkeldifferenz zwischen aufeinanderfolgenden Kanten
      3. Mittelwert aller Änderungen

    Interpretation:
      ≈ 0°  → sehr gerade oder glatte Kurve
      > 45° → viele Richtungswechsel (Zickzack, Strich)
    """
    n = len(points)
    if n < 3:
        return 0.0

    edge_angles: List[float] = []
    for i in range(n):
        j  = (i + 1) % n
        dx = points[j][0] - points[i][0]
        dy = points[j][1] - points[i][1]
        if dx * dx + dy * dy > 1e-12:
            edge_angles.append(math.degrees(math.atan2(dy, dx)))

    if len(edge_angles) < 2:
        return 0.0

    changes: List[float] = []
    m = len(edge_angles)
    for i in range(m):
        j    = (i + 1) % m
        diff = abs(edge_angles[j] - edge_angles[i])
        if diff > 180.0:
            diff = 360.0 - diff
        changes.append(diff)

    return sum(changes) / len(changes)
