"""
models.py – Shared Dataclasses und Typ-Aliase für STITCH.ENGINE V0.1

Alle Module importieren ausschließlich von hier.
Keine Logik. Keine Imports außer stdlib.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Tuple


# ── Typ-Aliase ────────────────────────────────────────────────────────────────

# (x, y) in mm – float, SVG-Koordinatensystem, Ursprung links oben
Point2D = Tuple[float, float]

# (x, y, flag) in 0.1mm-Einheiten (Integer) – Ausgabeformat für stitches-Array
StitchPoint = Tuple[int, int, int]

# Affin-2D-Transformationsmatrix: (a, b, c, d, e, f)
# Entspricht: | a  c  e |
#             | b  d  f |
#             | 0  0  1 |
# Identität: (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
TransformMatrix = Tuple[float, float, float, float, float, float]

IDENTITY_MATRIX: TransformMatrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


# ── Rohdaten aus SVG-Parser ───────────────────────────────────────────────────

@dataclass
class RawPath:
    """
    Ein Pfad-Element direkt aus dem SVG, noch nicht normalisiert.
    Ausgabe von svg_parser.parse_svg().

    path_d_raw: Pfad-String aus SVG. Koordinaten in SVG user units.
                V0.1-Constraint: darf nur absolute M, L, Z enthalten.
                Kurven (C, Q, A) und relative Befehle (m, l) sind nicht unterstützt.

    transform: Akkumulierte affine Matrix aller Vorfahren-Gruppen bis zur Wurzel,
               multipliziert mit eigenem transform-Attribut.
               Wird in classify_objects() auf Koordinaten angewendet.
    """

    path_d_raw: str
    fill_color: Optional[str]        # Format: "#RRGGBB". None wenn kein fill oder fill="none".
    stroke_color: Optional[str]      # Format: "#RRGGBB". None wenn kein stroke oder stroke="none".
    stroke_width_mm: float           # In mm. 0.0 wenn kein stroke.
    transform: TransformMatrix       # Akkumulierte Transform-Matrix (SVG user units → mm eingeschlossen).


# ── Stichparameter ────────────────────────────────────────────────────────────

@dataclass
class StitchParams:
    """
    Vollständige Stichparameter für ein StitchObject.
    Wird von param_assigner.assign_params() befüllt.
    Alle Felder sind nach assign_params() gesetzt (keine None-Werte außer angle_deg und width_mm
    nach den definierten Typ-Regeln).
    """

    pitch_mm: float
    # run:   Stichlänge entlang Spine. Typwert: 2.5.
    # satin: Abstand zwischen Kreuzstichen entlang Spine. Typwert: 0.4.
    # fill:  Abstand zwischen Füllzeilen. Typwert: 0.45.
    # Invariante: > 0.0

    angle_deg: Optional[int]
    # Stichwinkel in Grad, 0–179.
    # run:   None  (Richtung folgt Spine-Tangente, kein fixer Winkel)
    # satin: 0 in V0.1 (Tangenten-Berechnung: V0.2)
    # fill:  45 (V1-Fixwert)

    width_mm: Optional[float]
    # satin: Breite der Kolumne in mm. > 0.0. Kommt aus stroke_width_mm des RawPath.
    # run:   None
    # fill:  None
    # Validierungsregeln V-21, V-22, V-23 prüfen Konsistenz mit type.

    underlay: str
    # Enum: "none" | "centerline" | "edge_walk" | "edge_walk+grid"
    # V0.1: Feld wird korrekt gesetzt, aber Unterlagerstiche werden NICHT generiert.

    pull_compensation_mm: float
    # Verbreiterung pro Seite in mm.
    # run: 0.0. satin/fill: 0.2 (V1-Fixwert).
    # Invariante: >= 0.0

    min_stitch_length_mm: float
    # V1-Fixwert: 1.5. Invariante: > 0.0.

    max_stitch_length_mm: float
    # V1-Fixwert: 2.5. Invariante: >= min_stitch_length_mm.


# ── Stich-Objekt ──────────────────────────────────────────────────────────────

@dataclass
class StitchObject:
    """
    Ein klassifiziertes, parametrisiertes Stich-Objekt.

    Lebenszyklus:
      Nach classify_objects():  id, type, color_hex, color_block_index, path_d gesetzt.
                                stitch_params = None. Indices = -1.
      Nach assign_params():     stitch_params gesetzt.
      Nach generate_stitches(): stitch_index_start, stitch_index_end gesetzt.
    """

    id: str
    # Format: "obj_001", "obj_002", ... (dreistellig, nullgepadded)
    # Eindeutig innerhalb eines stitch.json.

    type: str
    # Enum: "satin" | "fill" | "run"

    color_hex: str
    # Format: "#RRGGBB", Großbuchstaben.

    color_block_index: int
    # 0-basiert. Objekte gleicher Farbe tragen denselben Index.
    # Reihenfolge der Blöcke: erste Erscheinung in der Dokumentreihenfolge.

    path_d: str
    # Normalisierter SVG-Pfad-String.
    # Invarianten:
    #   - Nur absolute Befehle: M, L, (Z für fill)
    #   - Koordinaten in mm (Float, mindestens 1 Dezimalstelle)
    #   - satin: kein Z, offene Polylinie
    #   - fill:  endet mit Z, geschlossenes Polygon
    #   - run:   kein Z, offene Polylinie

    stitch_params: Optional[StitchParams] = field(default=None)
    # None bis assign_params() aufgerufen wurde.

    # Internes Pipeline-Feld: vom Classifier gesetzt, von assign_params gelesen.
    # Nicht im JSON-Output (model_builder serialisiert es nicht).
    stroke_width_mm: float = field(default=0.0)

    geometry_hints: Optional[dict] = field(default=None)
    # Geometrische Metriken: sw, compact, lin, mean_angle.
    # Gesetzt von decision_router.apply_decision_logic().
    # None wenn Decision Logic nicht aufgerufen wurde.

    decision: Optional[dict] = field(default=None)
    # Entscheidungs-Log: type + based_on (sw, lin).
    # Gesetzt von decision_router.apply_decision_logic().
    # None wenn Decision Logic nicht aufgerufen wurde.

    stitch_index_start: int = field(default=-1)
    # Index in stitches-Array (inklusiv). -1 bis generate_stitches() aufgerufen wurde.

    stitch_index_end: int = field(default=-1)
    # Index in stitches-Array (inklusiv). -1 bis generate_stitches() aufgerufen wurde.
    # Beinhaltet trailing Transition-Flags (4, 2) wenn dieses Objekt letztes im Farbblock ist.


# ── Sequenz-Eintrag ───────────────────────────────────────────────────────────

@dataclass
class SequenceEntry:
    """
    Ein Eintrag in der Produktionsreihenfolge.
    Ausgabe von sequencer.sequence_objects().
    """

    step: int
    # 0-basiert. Lückenlos aufsteigend. Identisch mit Array-Index.

    object_id: str
    # Referenz auf StitchObject.id. Muss in objects-Liste existieren.

    is_color_change: bool
    # True: vor diesem Objekt findet ein Farbwechsel statt (flag 2 im Stich-Stream).
    # Invariante: immer False wenn step == 0.

    connection_to_next: str
    # Enum: "stitch" | "jump" | "trim" | "none"
    # "none" nur beim letzten Element (step == len(sequence) - 1).
    # Regeln:
    #   distance ≤ 3.0 mm  → "stitch"
    #   3.0 < distance ≤ 10.0 mm → "jump"
    #   distance > 10.0 mm  → "trim"
    #   letztes Objekt      → "none"

    distance_to_next_mm: float
    # Euklidischer Abstand in mm vom Endpunkt dieses Objekts zum Startpunkt des nächsten.
    # 0.0 wenn connection_to_next == "none".


# ── Validierungsergebnis ──────────────────────────────────────────────────────

@dataclass
class ValidationError:
    """Ein einzelner Validierungsfehler oder eine Warnung."""

    rule_id: str
    # Format: "V-01" bis "V-23" für FATAL, "W-01" / "W-02" für WARNING.

    message: str
    # Beschreibung des Fehlers mit konkretem Wert, z. B.:
    # "V-11: flag=3 at index 14, expected only at last position (29)"

    fatal: bool
    # True  → FATAL: Export unmöglich.
    # False → WARNING: Export möglich, Ergebnis ggf. fehlerhaft.


@dataclass
class ValidationResult:
    """Gesamtergebnis der Validierung eines stitch.json-Dicts."""

    valid: bool
    # True wenn kein einziger FATAL-Fehler vorhanden.

    errors: List[ValidationError] = field(default_factory=list)
    # Enthält alle FATAL-Fehler und alle WARNINGs.
    # Leer wenn valid == True und keine Warnings.
