"""
diag.py – Pipeline-Diagnose: Was steckt wirklich in model["objects"][0]?
Aufruf: python3 diag.py /pfad/zur/datei.svg
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if len(sys.argv) < 2:
    print("Aufruf: python3 diag.py /pfad/zur/datei.svg")
    sys.exit(1)

svg_path = sys.argv[1]

from stitch_engine.svg_parser       import parse_svg
from stitch_engine.classifier       import classify_objects
from stitch_engine.decision_router  import apply_decision_logic
from stitch_engine.param_assigner   import assign_params
from stitch_engine.sequencer        import sequence_objects
from stitch_engine.stitch_generator import generate_stitches
from stitch_engine.model_builder    import build_model
from stitch_engine.validator        import validate

print("\n=== PIPELINE DIAGNOSE ===\n")

raw_paths = parse_svg(svg_path)
print(f"[1] parse_svg:          {len(raw_paths)} RawPaths")

objects = classify_objects(raw_paths)
print(f"[2] classify_objects:   {len(objects)} Objekte  →  {[o.type for o in objects[:5]]}...")

objects = apply_decision_logic(objects)
print(f"[3] decision_logic:     types = {[o.type for o in objects[:5]]}...")
for o in objects[:3]:
    print(f"      {o.id}  type={o.type}  stroke_width_mm={o.stroke_width_mm}  stitch_params={o.stitch_params}")

objects = assign_params(objects, raw_paths)
print(f"[4] assign_params:      OK")
for o in objects[:3]:
    print(f"      {o.id}  stitch_params={o.stitch_params}")

sequence = sequence_objects(objects)
print(f"[5] sequence_objects:   {len(sequence)} Einträge")

objects, stitches = generate_stitches(objects, sequence)
print(f"[6] generate_stitches:  {len(stitches)} Stiche")
for o in objects[:3]:
    print(f"      {o.id}  start={o.stitch_index_start}  end={o.stitch_index_end}")

model = build_model(
    source_path    = svg_path,
    source_type    = "svg",
    has_text       = False,
    was_vectorized = False,
    objects        = objects,
    sequence       = sequence,
    stitches       = stitches,
)
print(f"[7] build_model:        OK")
print(f"      objects[0].keys() = {sorted(model['objects'][0].keys())}")
print(f"      objects[0].stitch_params = {model['objects'][0].get('stitch_params')}")
print(f"      objects[0].stitch_index_start = {model['objects'][0].get('stitch_index_start')}")

result = validate(model)
print(f"\n[8] validate:           valid={result.valid}")
for e in result.errors:
    print(f"      [{e.rule_id}] {'FATAL' if e.fatal else 'WARN'}: {e.message}")

print("\n=== ENDE ===")
