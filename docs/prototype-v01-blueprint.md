# STITCH.ENGINE – Prototyp V0.1: Technischer Bauplan

**Zielkette:** SVG → stitch.v1.min.json  
**Letztes Update:** 2026-04-15

---

## Dateistruktur

```
stitch_engine/
├── models.py            # Shared Dataclasses
├── svg_parser.py        # Modul 1: SVG → RawPath[]
├── classifier.py        # Modul 2: RawPath[] → StitchObject[]
├── param_assigner.py    # Modul 3: StitchObject[] → ParameterizedObject[]
├── sequencer.py         # Modul 4: ParameterizedObject[] → SequenceEntry[]
├── stitch_generator.py  # Modul 5: → Stiche + Index-Zuweisung
├── model_builder.py     # Modul 6: Alles → stitch.json dict
├── validator.py         # Modul 7: stitch.json dict → ValidationResult
├── writer.py            # Modul 8: → Datei
└── engine.py            # Einstiegspunkt: convert(svg_path, output_path)
```

---

## Shared Dataclasses (`models.py`)

```python
from dataclasses import dataclass, field
from typing import Optional, List, Tuple

@dataclass
class RawPath:
    path_d: str                  # Rohpfad aus SVG (noch nicht normalisiert)
    fill_color: Optional[str]    # #RRGGBB oder None
    stroke_color: Optional[str]  # #RRGGBB oder None
    stroke_width_mm: float       # in mm, 0.0 wenn kein Stroke
    transform_matrix: Tuple[float, float, float, float, float, float]
    # (a, b, c, d, e, f) — 2D-Affin-Matrix. Identity = (1,0,0,1,0,0)

@dataclass
class StitchParams:
    pitch_mm: float
    angle_deg: Optional[int]     # None für run
    width_mm: Optional[float]    # nur für satin, sonst None
    underlay: str
    pull_compensation_mm: float
    min_stitch_length_mm: float
    max_stitch_length_mm: float

@dataclass
class StitchObject:
    id: str
    type: str                    # "satin" | "fill" | "run"
    color_hex: str               # #RRGGBB
    color_block_index: int
    path_d: str                  # normalisiert, Koordinaten in mm, nur M L Z
    stitch_params: Optional[StitchParams] = None
    stitch_index_start: int = -1
    stitch_index_end: int = -1

@dataclass
class SequenceEntry:
    step: int
    object_id: str
    is_color_change: bool
    connection_to_next: str      # "stitch" | "jump" | "trim" | "none"
    distance_to_next_mm: float

@dataclass
class ValidationError:
    rule_id: str
    message: str
    fatal: bool                  # True = FATAL, False = WARNING

@dataclass
class ValidationResult:
    valid: bool                  # False wenn mind. 1 FATAL-Fehler
    errors: List[ValidationError] = field(default_factory=list)
```

---

## Modul 1: `svg_parser.py`

**Verantwortlichkeit:** SVG-Datei lesen, alle `<path>`, `<rect>`, `<circle>`, `<line>`, `<polyline>`, `<polygon>`-Elemente extrahieren, Farben und Transforms auslesen, Pfade normalisieren.

**Input:** `str` – Dateipfad  
**Output:** `List[RawPath]`

```python
def parse_svg(filepath: str) -> List[RawPath]:
    """
    Liest SVG-Datei, extrahiert alle Pfadelemente.
    Gibt RawPath-Objekte in Dokumentreihenfolge zurück.
    """

def _resolve_color(element, attribute: str) -> Optional[str]:
    """
    Liest fill oder stroke aus Element-Attributen.
    Gibt #RRGGBB zurück oder None.
    V0.1: keine CSS-Klassen, keine Vererbung über <style>.
    """

def _resolve_stroke_width_mm(element, viewbox_scale: float) -> float:
    """
    Liest stroke-width aus Attributen, konvertiert in mm.
    V0.1: Einheit muss px sein, Konvertierung mit 3.7795 px/mm (96dpi).
    """

def _compute_transform_matrix(transform_attr: str) -> Tuple[float, float, float, float, float, float]:
    """
    Parsed transform-Attribut-String in affine Matrix.
    V0.1: unterstützt nur translate(x,y) und scale(s) und matrix(a,b,c,d,e,f).
    """

def _accumulate_transforms(element, tree) -> Tuple:
    """
    Multipliziert Transforms aller Eltern-Gruppen bis zur Wurzel.
    """

def _normalize_viewbox(svg_root) -> float:
    """
    Berechnet Skalierungsfaktor von SVG user units zu mm.
    Nutzt viewBox + width/height-Attribute.
    Gibt mm_per_unit zurück.
    """

def _shape_to_path_d(element) -> str:
    """
    Konvertiert <rect>, <circle>, <line>, <polyline>, <polygon>
    in äquivalenten path_d-String.
    """
```

**V0.1-Grenzen:** Nur Attribut-basierte Farben (kein `<style>`-Block, keine CSS-Klassen). Transforms: nur `translate`, `scale`, `matrix`. Keine `<use>`-Elemente. Keine verschachtelten SVGs.

---

## Modul 2: `classifier.py`

**Verantwortlichkeit:** Jeden `RawPath` einem Stichtyp zuweisen, Farbtransform normalisieren, Farbblöcke gruppieren.

**Input:** `List[RawPath]`  
**Output:** `List[StitchObject]`

```python
def classify_objects(raw_paths: List[RawPath]) -> List[StitchObject]:
    """
    Hauptfunktion. Ruft für jeden RawPath _classify_single auf,
    dann _assign_color_blocks, dann _normalize_all_paths.
    Gibt vollständige StitchObject-Liste zurück.
    """

def _classify_single(path: RawPath) -> str:
    """
    Klassifizierungslogik:
      path ist offen  ODER  nur stroke, kein fill  ODER  stroke_width < 3mm
        → "run"  wenn stroke_width_mm < 0.8mm
        → "satin" wenn 0.8mm ≤ stroke_width_mm < 7mm
      path ist geschlossen UND fill_color vorhanden
        → "fill"
    """

def _is_path_closed(path_d: str) -> bool:
    """Prüft ob path_d mit 'Z' oder 'z' endet."""

def _apply_transform_to_path(path_d: str, matrix: Tuple) -> str:
    """
    Wendet affine Transform-Matrix auf alle Koordinaten in path_d an.
    Gibt normalisierten path_d in mm zurück.
    """

def _parse_points(path_d: str) -> List[Tuple[float, float]]:
    """
    Extrahiert alle Koordinatenpaare aus path_d (nur M, L, Z).
    Gibt Liste von (x, y) zurück.
    """

def _assign_color_blocks(objects: List[StitchObject]) -> List[StitchObject]:
    """
    Gruppiert Objekte nach color_hex, weist color_block_index zu.
    Reihenfolge der Farbblöcke: erste Erscheinung in der Dokumentreihenfolge.
    """

def _generate_id(index: int) -> str:
    """Gibt 'obj_001', 'obj_002', ... zurück."""
```

**Klassifizierungsregel (V1-Final):**

| Bedingung | Typ |
|-----------|-----|
| Pfad offen + stroke_width < 0.8 mm | `run` |
| Pfad offen + 0.8 mm ≤ stroke_width < 7 mm | `satin` (Spine = path_d, width = stroke_width) |
| Pfad geschlossen + fill_color vorhanden | `fill` |
| Pfad geschlossen + kein fill_color | ignoriert (kein Output) |

---

## Modul 3: `param_assigner.py`

**Verantwortlichkeit:** Stichparameter für jedes Objekt nach V1-Fixwerten setzen.

**Input:** `List[StitchObject]`  
**Output:** `List[StitchObject]` (mit befülltem `stitch_params`)

```python
# V1-Fixwerte. Nicht konfigurierbar in V0.1.
V1_DEFAULTS: dict = {
    "run": {
        "pitch_mm": 2.5,
        "angle_deg": None,
        "width_mm": None,
        "underlay": "none",
        "pull_compensation_mm": 0.0,
        "min_stitch_length_mm": 1.5,
        "max_stitch_length_mm": 2.5,
    },
    "satin": {
        "pitch_mm": 0.4,
        "angle_deg": 0,           # Platzhalter; wird in Phase D aus Spine-Tangente überschrieben
        "width_mm": None,         # wird aus RawPath.stroke_width_mm übernommen
        "underlay": "centerline",
        "pull_compensation_mm": 0.2,
        "min_stitch_length_mm": 1.5,
        "max_stitch_length_mm": 2.5,
    },
    "fill": {
        "pitch_mm": 0.45,
        "angle_deg": 45,
        "width_mm": None,
        "underlay": "edge_walk+grid",
        "pull_compensation_mm": 0.2,
        "min_stitch_length_mm": 1.5,
        "max_stitch_length_mm": 2.5,
    },
}

def assign_params(objects: List[StitchObject]) -> List[StitchObject]:
    """
    Kopiert V1_DEFAULTS je nach type.
    Für satin: überschreibt width_mm mit stroke_width_mm aus Geometrie.
    Für satin: angle_deg bleibt 0 in V0.1 (echte Tangenten-Berechnung in V0.2).
    """

def _extract_width_from_path(obj: StitchObject) -> float:
    """
    Für satin: stroke_width_mm wurde beim Parsen aus SVG ausgelesen
    und ist über den Klassifikationspfad in obj gespeichert.
    V0.1: wird als separates Attribut im StitchObject mitgeführt.
    """
```

---

## Modul 4: `sequencer.py`

**Verantwortlichkeit:** Optimale Produktionsreihenfolge bestimmen (Schichtung + Nearest-Neighbor).

**Input:** `List[StitchObject]`  
**Output:** `List[SequenceEntry]`

```python
def sequence_objects(objects: List[StitchObject]) -> List[SequenceEntry]:
    """
    1. Sortiere Objekte: fill vor satin/run (layer-sort)
    2. Gruppiere nach color_block_index
    3. Innerhalb jeder Gruppe: Nearest-Neighbor-Reihenfolge
    4. Baue SequenceEntry-Liste auf
    """

def _layer_sort_key(obj: StitchObject) -> int:
    """fill → 0, satin → 1, run → 1. Bestimmt Reihenfolge innerhalb eines Farbblocks."""

def _nearest_neighbor(
    objects: List[StitchObject],
    start_pos: Tuple[float, float]
) -> List[StitchObject]:
    """
    Greedy Nearest-Neighbor.
    start_pos: Endpunkt des vorherigen Objekts (oder (0,0) für erstes Objekt).
    Distanzmetrik: euklidisch zwischen Endpunkten.
    """

def _get_start_point(obj: StitchObject) -> Tuple[float, float]:
    """Ersten M-Befehl aus path_d extrahieren → (x, y) in mm."""

def _get_end_point(obj: StitchObject) -> Tuple[float, float]:
    """Letzten L-Befehl (oder einzigen M-Befehl) aus path_d → (x, y) in mm."""

def _classify_connection(distance_mm: float) -> str:
    """
    ≤ 3.0 mm → "stitch"
    3.0–10.0 mm → "jump"
    > 10.0 mm → "trim"
    """
```

---

## Modul 5: `stitch_generator.py`

**Verantwortlichkeit:** Stichpunkte für jedes Objekt berechnen, Transitions einfügen, Index-Grenzen setzen.

**Input:** `List[StitchObject]`, `List[SequenceEntry]`  
**Output:** `Tuple[List[StitchObject], List[List[int]]]`  
— Objekte mit gesetzten `stitch_index_start/end`, flaches Stich-Array

```python
def generate_stitches(
    objects: List[StitchObject],
    sequence: List[SequenceEntry]
) -> Tuple[List[StitchObject], List[List[int]]]:
    """
    Iteriert über sequence. Für jedes Objekt:
      1. Generiere Stiche für das Objekt (je nach type)
      2. Setze stitch_index_start
      3. Wenn letztes Objekt im Farbblock → Transition (trim + ggf. color_change) anhängen
      4. Wenn letztes Objekt gesamt → END-Flag anhängen
      5. Setze stitch_index_end
    Gibt modifizierte Objekte und vollständiges stitches-Array zurück.
    """

# ── Kern-Geometrie-Utilities ─────────────────────────────────────────────────

def _parse_polyline(path_d: str) -> List[Tuple[float, float]]:
    """
    'M x0 y0 L x1 y1 L x2 y2' → [(x0,y0), (x1,y1), (x2,y2)]
    Ignoriert Z. Gibt Koordinaten in mm zurück.
    """

def _resample_polyline(
    points: List[Tuple[float, float]],
    pitch_mm: float
) -> List[Tuple[float, float]]:
    """
    Resampled Polylinie auf äquidistante Punkte im Abstand pitch_mm.
    Algorithmus: kumulierte Bogenlänge, lineare Interpolation zwischen Segmenten.
    Letzter Punkt der Originalkurve wird immer eingeschlossen.
    """

def _tangent_normal(
    points: List[Tuple[float, float]],
    i: int
) -> Tuple[Tuple[float, float], Tuple[float, float]]:
    """
    Tangente an Punkt i: normalize(points[min(i+1, n-1)] - points[max(i-1, 0)])
    Normale: (-t.y, t.x)
    Gibt (tangent, normal) zurück, beide normalisiert.
    """

def _mm_to_units(mm: float) -> int:
    """round(mm * 10) → Integer in 0.1mm-Einheiten."""

def _point_to_units(x_mm: float, y_mm: float) -> Tuple[int, int]:
    """Konvertiert (x, y) in mm zu (x, y) in 0.1mm-Integers."""

# ── Stich-Generatoren ─────────────────────────────────────────────────────────

def _generate_run(obj: StitchObject) -> List[List[int]]:
    """
    1. Polylinie aus path_d parsen
    2. Entlang Polylinie in pitch_mm-Schritten abtasten (_resample_polyline)
    3. Jeden Punkt → [x, y, 0] (STITCH)
    Gibt Liste von [x, y, 0]-Tripeln zurück.
    """

def _generate_satin(obj: StitchObject) -> List[List[int]]:
    """
    1. Spine aus path_d parsen (_parse_polyline)
    2. Spine in pitch_mm-Schritten resampled (_resample_polyline)
    3. Für jeden Punkt P[i]:
         t, n = _tangent_normal(resampled, i)
         half = width_mm/2 + pull_compensation_mm
         A = P - n * half  →  (_mm_to_units(A.x), _mm_to_units(A.y))
         B = P + n * half  →  (_mm_to_units(B.x), _mm_to_units(B.y))
         wenn i gerade:  emit [A.x, A.y, 0], [B.x, B.y, 0]
         wenn i ungerade: emit [B.x, B.y, 0], [A.x, A.y, 0]
    Keine Sprungstiche zwischen Kreuzungen (Zigzag ist lückenlos).
    """

def _generate_fill(obj: StitchObject) -> List[List[int]]:
    """
    1. Polygon aus path_d parsen (_parse_polyline, geschlossen)
    2. Rotiere Polygon um angle_deg (für Scan-Linien-Berechnung)
    3. Bestimme Y-Bereich (y_min bis y_max des rotierten Polygons)
    4. Erzeuge horizontale Scan-Linien bei y = y_min, y_min+pitch_mm, ..., y_max
    5. Für jede Scan-Linie: schneide mit Polygon-Kanten (even-odd rule)
    6. Sortiere Schnittpunkte, erzeuge Stich-Segmente links→rechts (ungerade) / rechts→links (gerade)
    7. Rotiere Stichpunkte zurück um -angle_deg
    8. Konvertiere in 0.1mm-Integers
    V0.1: kein Pull-Kompensation für Fill, kein Unterleger
    """

def _generate_transition(
    from_pos: Tuple[int, int],
    to_pos: Tuple[int, int],
    connection_type: str,
    is_color_change: bool
) -> List[List[int]]:
    """
    Erzeugt Transition-Stiche zwischen zwei Objekten.
    connection_type == "trim":  [from_x, from_y, 4]
    connection_type == "jump":  [from_x, from_y, 1] (ggf. mehrere für große Distanzen)
    connection_type == "stitch": Verbindungsstiche mit flag 0 (werden in V0.1 nicht erzeugt,
                                  der nächste Stich beginnt direkt)
    is_color_change == True:    fügt [from_x, from_y, 2] nach Trim an
    """
```

---

## Modul 6: `model_builder.py`

**Verantwortlichkeit:** Alle verarbeiteten Daten zu einem validen stitch.json-Dict zusammensetzen.

**Input:** `filepath: str`, `List[StitchObject]`, `List[SequenceEntry]`, `List[List[int]]`  
**Output:** `dict` (direkt serialisierbar als JSON)

```python
def build_model(
    source_filepath: str,
    source_format: str,
    vectorized: bool,
    text_outlined: bool,
    objects: List[StitchObject],
    sequence: List[SequenceEntry],
    stitches: List[List[int]]
) -> dict:
    """Baut vollständiges stitch.json-Dict aus allen Eingaben."""

def _build_input_block(
    source_filepath: str,
    source_format: str,
    vectorized: bool,
    text_outlined: bool
) -> dict:
    """Erzeugt input-Block. created_at = aktueller UTC-Timestamp."""

def _compute_bounding_box(stitches: List[List[int]]) -> dict:
    """
    x_min = min(s[0] for s in stitches mit flag 0 oder flag 1)
    x_max = max(...)
    y_min / y_max analog
    Nur Stiche mit flag 0 (STITCH) einfließen lassen – keine Transitions.
    """

def _build_object_entry(obj: StitchObject) -> dict:
    """Konvertiert StitchObject in JSON-dict gemäß Schema."""

def _build_sequence_entry(entry: SequenceEntry) -> dict:
    """Konvertiert SequenceEntry in JSON-dict."""
```

---

## Modul 7: `validator.py`

**Verantwortlichkeit:** Alle 23 Validierungsregeln gegen ein stitch.json-Dict prüfen.

**Input:** `dict`  
**Output:** `ValidationResult`

```python
def validate(model: dict) -> ValidationResult:
    """
    Führt alle FATAL- und WARNING-Regeln aus.
    Sammelt alle Fehler, bricht NICHT beim ersten Fehler ab.
    valid = True nur wenn keine FATAL-Fehler.
    """

# Jede Regel ist eine eigene Funktion für Testbarkeit:
def _v01_version(model: dict) -> Optional[ValidationError]: ...
def _v02_required_fields(model: dict) -> Optional[ValidationError]: ...
def _v03_sequence_length(model: dict) -> Optional[ValidationError]: ...
def _v04_object_ids(model: dict) -> Optional[ValidationError]: ...
def _v05_steps_sequential(model: dict) -> Optional[ValidationError]: ...
def _v06_index_coverage(model: dict) -> Optional[ValidationError]: ...
def _v07_index_start_lte_end(model: dict) -> Optional[ValidationError]: ...
def _v08_stitches_not_empty(model: dict) -> Optional[ValidationError]: ...
def _v09_first_flag_zero(model: dict) -> Optional[ValidationError]: ...
def _v10_last_flag_end(model: dict) -> Optional[ValidationError]: ...
def _v11_end_once_at_last(model: dict) -> Optional[ValidationError]: ...
def _v12_colorchange_after_trim(model: dict) -> Optional[ValidationError]: ...
def _v13_stitch_after_colorchange(model: dict) -> Optional[ValidationError]: ...
def _v14_x_range(model: dict) -> Optional[ValidationError]: ...
def _v15_y_range(model: dict) -> Optional[ValidationError]: ...
def _v16_valid_flags(model: dict) -> Optional[ValidationError]: ...
def _v17_colorchange_count(model: dict) -> Optional[ValidationError]: ...
def _v18_bbox_x(model: dict) -> Optional[ValidationError]: ...
def _v19_bbox_y(model: dict) -> Optional[ValidationError]: ...
def _v20_pitch_positive(model: dict) -> Optional[ValidationError]: ...
def _v21_satin_width_mm(model: dict) -> Optional[ValidationError]: ...
def _v22_satin_path_open(model: dict) -> Optional[ValidationError]: ...
def _v23_non_satin_width_null(model: dict) -> Optional[ValidationError]: ...
def _w01_pitch_density(model: dict) -> Optional[ValidationError]: ...
def _w02_bbox_machine_limit(model: dict) -> Optional[ValidationError]: ...
```

---

## Modul 8: `writer.py`

**Verantwortlichkeit:** Validiertes Dict auf Disk schreiben.

**Input:** `dict`, `output_path: str`  
**Output:** Datei auf Disk

```python
def write_json(model: dict, output_path: str) -> None:
    """
    Serialisiert model als JSON.
    indent=2, ensure_ascii=False, no BOM.
    Wirft RuntimeError wenn output_path nicht schreibbar.
    """
```

---

## Einstiegspunkt: `engine.py`

```python
def convert(svg_path: str, output_path: str) -> ValidationResult:
    """
    Vollständige Pipeline.
    Bei FATAL-Fehler in Validierung: kein Write, Fehler zurückgeben.
    """
    raw_paths   = parse_svg(svg_path)
    objects     = classify_objects(raw_paths)
    objects     = assign_params(objects)
    sequence    = sequence_objects(objects)
    objects, stitches = generate_stitches(objects, sequence)
    model       = build_model(svg_path, "svg", False, False, objects, sequence, stitches)
    result      = validate(model)
    if result.valid:
        write_json(model, output_path)
    return result
```

---

## Implementierungsreihenfolge

| Schritt | Modul | Begründung |
|---------|-------|------------|
| 1 | `models.py` | Fundament. Alle anderen Module importieren es. |
| 2 | `validator.py` | Kann sofort gegen `stitch.v1.min.json` getestet werden. Kein anderes Modul nötig. |
| 3 | `model_builder.py` | Baut das Zielformat. Testbar mit hartcodierten Eingaben. |
| 4 | `stitch_generator._generate_run` | Einfachster Algorithmus. Braucht nur `_parse_polyline` + `_resample_polyline`. |
| 5 | `stitch_generator._generate_satin` | Kern-Algorithmus. Braucht `_tangent_normal`. Testbar mit einfachem Spine. |
| 6 | `stitch_generator._generate_fill` | Komplexester Algorithmus (Polygon-Clipping). Isoliert testbar. |
| 7 | `stitch_generator` (Integration) | Transitions, Index-Zuweisung, END-Flag, Gesamtfluss. |
| 8 | `sequencer.py` | Nearest-Neighbor. Braucht nur `_get_end_point` aus vorhandenen Pfaden. |
| 9 | `param_assigner.py` | Trivial. Nur Dict-Lookup + width_mm-Übergabe. |
| 10 | `classifier.py` | Braucht funktionierende Geometrie-Utilities. |
| 11 | `svg_parser.py` | Zuletzt. Braucht alle anderen für E2E-Test. |
| 12 | `engine.py` | Wire-Up. Erster echter E2E-Durchlauf mit Test-SVG. |

---

## Teststruktur parallel zur Implementierung

```
tests/
├── test_validator.py       # Gegen stitch.v1.min.json + absichtlich kaputte Varianten
├── test_model_builder.py   # Mit hartcodierten StitchObject-Listen
├── test_run_generator.py   # Linie 10mm, pitch 2.5mm → exakt 5 Stiche erwartet
├── test_satin_generator.py # Spine 8mm, width 2mm, pitch 1mm → 9 Kreuzstiche erwartet
├── test_fill_generator.py  # 10×10mm Quadrat, angle 45°, pitch 0.45mm → prüfe Stichanzahl
├── test_sequencer.py       # 3 Objekte, 2 Farben → prüfe connection_to_next
└── fixtures/
    ├── stitch.v1.min.json  # Bereits vorhanden
    └── test_simple.svg     # Minimalst-SVG: 1 run, 1 satin
```

Für jeden Generator: mindestens 1 Test mit bekanntem mathematischen Ergebnis (Stichanzahl, Koordinaten der ersten/letzten Stiche).

---

## Was bewusst NICHT in V0.1 enthalten ist

| Feature | Begründung |
|---------|------------|
| DST-Export (Phase G) | Eigenes Modul (`dst_exporter.py`), nach stabiler JSON-Pipeline |
| Potrace / Bitmap-Input | Externe Library-Integration, V0.2 |
| Unterleger-Generierung | Unterlagerstiche werden in V0.1 nicht separat berechnet. `underlay`-Feld wird korrekt gesetzt, aber nicht in Stiche übersetzt. |
| CSS-Farbauflösung | Zu komplex für V0.1 – nur Attribut-basierte Farben |
| SVG `<text>` | Muss vor Input outlining werden (Preprocessing-Schritt außerhalb Engine) |
| SVG `<use>`, `<symbol>` | Nicht unterstützt – Fehler wenn vorhanden |
| Transforms außer translate/scale/matrix | Rotate, skewX, skewY: nicht unterstützt |
| Variable Satin-Breite | V1-Constraint: konstante `width_mm` |
| Pull-Kompensation für Fill | V0.1: `pull_compensation_mm` gesetzt, aber nicht auf Fill-Stiche angewendet |
| Satin `angle_deg` aus Tangente | V0.1: fixer Wert `0`. Echte Tangenten-Berechnung: V0.2 |
| CLI / Argparse | Kein CLI in V0.1. Nutzung über `engine.convert()` direkt |
| Logging / Error-Reporting | Nur `ValidationResult`. Kein strukturiertes Logging |
| Performance-Optimierung | Kein Caching, keine Vektorisierung. Python-naive Implementierung |
