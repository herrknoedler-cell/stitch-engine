"""
translator – STITCH.ENGINE Format-Übersetzungsschicht

Prinzip:
  Die Engine produziert neutrales stitch.json.
  Der Translator übersetzt in maschinenspezifische Formate.
  Die Engine wird NIEMALS angepasst.

Verfügbare Translatoren:
  to_dst.py  → Tajima DST  – Toyota ESP 9000, Tajima, ZSK, Barudan  (V1)
  to_jef.py  → Janome JEF  – Janome Profi-Maschinen                  (V2, geplant)
  to_vp3.py  → Pfaff VP3   – Pfaff, Husqvarna Viking                 (V2, geplant)
  to_pes.py  → Brother PES – Brother, Babylock                       (V3, geplant)

Verwendung:
  from stitch_engine.translator.to_dst import translate
  result = translate(model_dict, "output.dst")

  result = {
    "stitches":      int,
    "jumps":         int,
    "trims":         int,
    "color_changes": int,
    "width_mm":      float,
    "height_mm":     float,
    "file_bytes":    int,
    "output_path":   str,
  }
"""

SUPPORTED_FORMATS = {
    "dst": {
        "module":      "to_dst",
        "description": "Tajima DST – Toyota ESP 9000, Tajima, ZSK, Barudan",
        "status":      "V1 – verfügbar",
        "extension":   ".dst",
    },
    "jef": {
        "module":      "to_jef",
        "description": "Janome JEF – Janome Profi-Maschinen",
        "status":      "V2 – geplant",
        "extension":   ".jef",
    },
    "vp3": {
        "module":      "to_vp3",
        "description": "Pfaff VP3 – Pfaff, Husqvarna Viking",
        "status":      "V2 – geplant",
        "extension":   ".vp3",
    },
    "pes": {
        "module":      "to_pes",
        "description": "Brother PES – Brother, Babylock",
        "status":      "V3 – geplant",
        "extension":   ".pes",
    },
}
