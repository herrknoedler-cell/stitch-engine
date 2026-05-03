"""
diag_routing.py – Routing-Analyse: geometry_hints + Entscheidung pro Objekt
Aufruf: python3 diag_routing.py voyager200.svg
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if len(sys.argv) < 2:
    print("Aufruf: python3 diag_routing.py /pfad/zur/datei.svg")
    sys.exit(1)

svg_path = sys.argv[1]

from stitch_engine.svg_parser      import parse_svg
from stitch_engine.classifier      import classify_objects
from stitch_engine.geometry        import compute_geometry_hints
from stitch_engine.decision_router import (
    SW_RUN_MAX, SW_SATIN_MAX, LIN_RUN_MIN,
    SW_NARROW_MAX, LIN_NARROW_MIN, N_MULTICONTOUR_FILL,
)

raw_paths = parse_svg(svg_path)
objects   = classify_objects(raw_paths)

print()
print(f"{'ID':<10} {'class_type':<8} {'sw':>6} {'lin':>6} {'n_cont':>7} {'compact':>8} {'mean_ang':>9}  {'→ Decision'}")
print("─" * 82)

counts = {"run": 0, "satin": 0, "fill": 0}

for obj in objects:
    hints      = compute_geometry_hints(obj.path_d)
    sw         = hints["sw"]
    lin        = hints["lin"]
    comp       = hints["compact"]
    ang        = hints["mean_angle"]
    n_contours = obj.path_d.count('M') + obj.path_d.count('m')

    # Aktuelle Routing-Logik spiegeln (V4)
    if n_contours > N_MULTICONTOUR_FILL:
        decision = f"fill  (n_contours={n_contours} > {N_MULTICONTOUR_FILL}, Komposit)"
        dtype    = "fill"
    elif sw <= SW_RUN_MAX:
        decision = f"run   (sw={sw:.2f} <= {SW_RUN_MAX})"
        dtype    = "run"
    elif lin > LIN_RUN_MIN:
        decision = f"run   (lin={lin:.2f} > {LIN_RUN_MIN})"
        dtype    = "run"
    elif sw < SW_NARROW_MAX and lin > LIN_NARROW_MIN:
        decision = f"run   (sw={sw:.2f} < {SW_NARROW_MAX} & lin={lin:.2f} > {LIN_NARROW_MIN})"
        dtype    = "run"
    elif sw < SW_SATIN_MAX:
        decision = f"satin (sw={sw:.1f} < {SW_SATIN_MAX})"
        dtype    = "satin"
    else:
        decision = f"fill  (sw={sw:.1f} >= {SW_SATIN_MAX})"
        dtype    = "fill"

    counts[dtype] += 1
    marker = "⚠️ " if dtype == "satin" and lin > 0.6 else "   "
    print(f"{obj.id:<10} {obj.type:<8} {sw:>6.2f} {lin:>6.2f} {n_contours:>7} {comp:>8.2f} {ang:>9.1f}  {marker}{decision}")

print("─" * 82)
print(f"Gesamt: run={counts['run']}  satin={counts['satin']}  fill={counts['fill']}")
print()
print("Aktuelle Schwellwerte (V4):")
print(f"  N_MULTICONTOUR_FILL = {N_MULTICONTOUR_FILL}   (n_contours > this → fill, Komposit-Pfad)")
print(f"  SW_RUN_MAX          = {SW_RUN_MAX}   (sw <= this          → run)")
print(f"  LIN_RUN_MIN         = {LIN_RUN_MIN}   (lin > this          → run)")
print(f"  SW_NARROW_MAX       = {SW_NARROW_MAX}   (sw < this & lin > LIN_NARROW_MIN → run)")
print(f"  LIN_NARROW_MIN      = {LIN_NARROW_MIN}  (lin > this & sw < SW_NARROW_MAX  → run)")
print(f"  SW_SATIN_MAX        = {SW_SATIN_MAX}   (sw < this           → satin, else fill)")
print()
print("Legende: ⚠️  = als satin geroutet, aber lin > 0.6 (verdächtig linear)")
