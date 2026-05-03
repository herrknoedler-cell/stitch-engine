"""
e2e_test.py – Vollständiger V0.1-End-to-End-Testlauf

Ablauf:
  SCHRITT 1 – ENGINE
    convert("test_logo.svg") → model_before (valides stitch.json)

  SCHRITT 2 – MANUELLE KORREKTUR
    Operator ändert manuell nach dem ersten Testproduktionslauf:
      satin.stitch_params.width_mm:  3.0 → 3.4  (Deckung zu schmal)
      satin.stitch_params.pitch_mm:  0.4 → 0.35  (Dichte erhöhen)

  SCHRITT 3 – KORREKTUR ERFASSUNG
    record_correction(model_before, model_after) → CorrectionEvents
    Operator ergänzt Begründungen
    attach_corrections(model_after, events) → model_final

  SCHRITT 4 – VALIDIERUNG
    validate(model_final) → ValidationResult
"""

import copy
import json
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))

from stitch_engine import convert, ValidationResult
from stitch_engine.validator    import validate
from stitch_engine.corrections  import (
    record_correction, attach_corrections, correction_to_dict
)

SEP  = "─" * 62
DSEP = "═" * 62

OUTPUT_BEFORE = "output/model_before.json"
OUTPUT_AFTER  = "output/model_after.json"
OUTPUT_FINAL  = "output/model_final.json"
SVG_INPUT     = "test_logo.svg"


# ══════════════════════════════════════════════════════════════════════════════
# SCHRITT 1: ENGINE → model_before
# ══════════════════════════════════════════════════════════════════════════════

print(DSEP)
print("  SCHRITT 1 – ENGINE")
print(DSEP)
print(f"  Input:  {SVG_INPUT}")
print(f"  Output: {OUTPUT_BEFORE}")
print()

result_before: ValidationResult = convert(SVG_INPUT, OUTPUT_BEFORE)

# Einlesen für Weiterverarbeitung
with open(OUTPUT_BEFORE) as f:
    model_before = json.load(f)

print(f"  convert() → valid={result_before.valid}  errors={len(result_before.errors)}")
if not result_before.valid:
    for e in result_before.errors:
        print(f"    [{e.rule_id}] FATAL: {e.message}")
    sys.exit(1)

print()
print(f"  Objekte:        {len(model_before['objects'])}")
print(f"  Stiche gesamt:  {len(model_before['stitches'])}")
print(f"  Bounding-Box:   {model_before['bounding_box']}")
print()

print("  Erzeugte Objekte:")
for obj in model_before["objects"]:
    sp = obj["stitch_params"]
    print(f"    {obj['id']}  type={obj['type']:6s}  color={obj['color_hex']}  "
          f"pitch={sp['pitch_mm']}  width_mm={sp['width_mm']}")

print()
flags = [s[2] for s in model_before["stitches"]]
print(f"  Flag-Sequenz:   {' '.join(map(str, flags))}")

print()
print(SEP)
print("  model_before – relevante Felder:")
print(SEP)
satin = next(o for o in model_before["objects"] if o["type"] == "satin")
print(f"  satin.id:                     {satin['id']}")
print(f"  satin.path_d:                 {satin['path_d']}")
print(f"  satin.stitch_params.pitch_mm: {satin['stitch_params']['pitch_mm']}")
print(f"  satin.stitch_params.width_mm: {satin['stitch_params']['width_mm']}")


# ══════════════════════════════════════════════════════════════════════════════
# SCHRITT 2: MANUELLE KORREKTUR
# ══════════════════════════════════════════════════════════════════════════════

print()
print(DSEP)
print("  SCHRITT 2 – MANUELLE KORREKTUR  (simuliert)")
print(DSEP)
print()
print("  Beobachtung nach erstem Testproduktionslauf:")
print("    → Satinstich zu wenig Deckung: Stoff scheint durch")
print("    → Stichdichte zu grob: leichte Unregelmäßigkeit sichtbar")
print()
print("  Änderungen:")
print("    satin.stitch_params.width_mm:  3.0  →  3.4  mm")
print("    satin.stitch_params.pitch_mm:  0.4  →  0.35 mm")

model_after = copy.deepcopy(model_before)

satin_after = next(o for o in model_after["objects"] if o["type"] == "satin")
satin_after["stitch_params"]["width_mm"]  = 3.4
satin_after["stitch_params"]["pitch_mm"]  = 0.35

print()
print(SEP)
print("  model_after – geänderte Felder:")
print(SEP)
print(f"  satin.stitch_params.pitch_mm: {satin_after['stitch_params']['pitch_mm']}")
print(f"  satin.stitch_params.width_mm: {satin_after['stitch_params']['width_mm']}")


# ══════════════════════════════════════════════════════════════════════════════
# SCHRITT 3: KORREKTUR-ERFASSUNG
# ══════════════════════════════════════════════════════════════════════════════

print()
print(DSEP)
print("  SCHRITT 3 – KORREKTUR-ERFASSUNG")
print(DSEP)
print()

events = record_correction(model_before, model_after)

print(f"  Erkannte CorrectionEvents: {len(events)}")
print()

# Operator ergänzt Begründungen
reasons = {
    "stitch_params.width_mm":  "Testlauf #1: Stoff scheint bei 3.0mm durch – Deckbreite erhöht",
    "stitch_params.pitch_mm":  "Testlauf #1: Stichbild unregelmäßig – Dichte erhöht",
}
for event in events:
    if event.parameter in reasons:
        event.reason = reasons[event.parameter]

for i, e in enumerate(events, 1):
    print(f"  Event {i}:")
    print(f"    object_id:       {e.object_id}")
    print(f"    parameter:       {e.parameter}")
    print(f"    correction_type: {e.correction_type}")
    print(f"    old_value:       {e.old_value}")
    print(f"    new_value:       {e.new_value}")
    print(f"    reason:          {e.reason}")
    print(f"    timestamp:       {e.timestamp}")
    print()

model_final = attach_corrections(model_after, events)

# Speichern
with open(OUTPUT_AFTER, "w", encoding="utf-8") as f:
    json.dump(model_after, f, indent=2, ensure_ascii=False)
with open(OUTPUT_FINAL, "w", encoding="utf-8") as f:
    json.dump(model_final, f, indent=2, ensure_ascii=False)

print(f"  model_after  → {OUTPUT_AFTER}")
print(f"  model_final  → {OUTPUT_FINAL}")


# ══════════════════════════════════════════════════════════════════════════════
# SCHRITT 4: VALIDIERUNG
# ══════════════════════════════════════════════════════════════════════════════

print()
print(DSEP)
print("  SCHRITT 4 – VALIDIERUNG")
print(DSEP)
print()

result_final = validate(model_final)

print(f"  validate(model_before).valid:  {result_before.valid}")
print(f"  validate(model_final).valid:   {result_final.valid}")
print(f"  Errors:                        {len(result_final.errors)}")

if result_final.errors:
    for e in result_final.errors:
        sev = "FATAL" if e.fatal else "WARN"
        print(f"    [{e.rule_id}] {sev}: {e.message}")

print()

# ══════════════════════════════════════════════════════════════════════════════
# ZUSAMMENFASSUNG
# ══════════════════════════════════════════════════════════════════════════════

print(DSEP)
print("  ZUSAMMENFASSUNG")
print(DSEP)
print()
print(f"  SVG Input:          {SVG_INPUT}")
print(f"  Objekte:            {len(model_final['objects'])}")
print(f"  Stiche:             {len(model_final['stitches'])}")
print(f"  CorrectionEvents:   {len(model_final['corrections'])}")
print(f"  model_before valid: {result_before.valid}")
print(f"  model_final  valid: {result_final.valid}")
print()
print("  Datenfluss:")
print(f"    SVG → convert() → model_before (valid)")
print(f"    Operator → 2 Änderungen → model_after")
print(f"    record_correction() → {len(events)} Events (mit Begründung)")
print(f"    attach_corrections() → model_final (valid)")
print()
print("  Wo die Engine endet → wo der Mensch eingreift → wie es zurückfließt:")
print("    Engine-Grenze:      nach convert() / vor manuellem Eingriff")
print("    Menschlicher Input: stitch_params.width_mm, stitch_params.pitch_mm")
print("    Rückfluss:          CorrectionEvents im model_final['corrections']")
