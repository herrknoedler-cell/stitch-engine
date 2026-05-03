"""
engine.py – Einstiegspunkt: SVG → stitch.json

Verbindet alle Module in der definierten Reihenfolge.
Keine eigene Logik außer dem Pipeline-Durchlauf.
"""

from __future__ import annotations

from .classifier    import classify_objects
from .model_builder import build_model
from .models        import ValidationResult
from .param_assigner import assign_params
from .sequencer     import sequence_objects
from .stitch_generator import generate_stitches
from .svg_parser    import parse_svg
from .validator     import validate
from .writer        import write_json


def convert(svg_path: str, output_path: str) -> ValidationResult:
    """
    Vollständige Pipeline: SVG-Datei → stitch.json.

    Schritte:
      1. parse_svg:          SVG lesen → List[RawPath]
      2. classify_objects:   RawPath[] klassifizieren → List[StitchObject]
      3. assign_params:      Stichparameter setzen → List[StitchObject]
      4. sequence_objects:   Reihenfolge bestimmen → List[SequenceEntry]
      5. generate_stitches:  Stichpunkte berechnen →
                               (List[StitchObject], List[StitchPoint])
      6. build_model:        stitch.json-Dict bauen → dict
      7. validate:           Alle 23 Regeln prüfen → ValidationResult
      8. write_json:         Nur wenn valid == True → Datei schreiben

    Rückgabe: ValidationResult.
      valid == True:  Datei wurde geschrieben.
      valid == False: Datei wurde NICHT geschrieben.
                      Fehler sind in result.errors aufgelistet.

    Raises:
      FileNotFoundError: svg_path existiert nicht.
      ValueError: SVG enthält keine verarbeitbaren Pfade.
    """
    raw_paths = parse_svg(svg_path)
    objects   = classify_objects(raw_paths)
    objects   = assign_params(objects, raw_paths)
    sequence  = sequence_objects(objects)
    objects, stitches = generate_stitches(objects, sequence)
    model  = build_model(
        source_path    = svg_path,
        source_type    = "svg",
        has_text       = False,
        was_vectorized = False,
        objects        = objects,
        sequence       = sequence,
        stitches       = stitches,
    )
    result = validate(model)
    if result.valid:
        write_json(model, output_path)
    return result
