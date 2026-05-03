"""
writer.py – Modul 8: dict → Datei
"""

from __future__ import annotations

import json
import os


def write_json(model: dict, output_path: str) -> None:
    """
    Serialisiert model als JSON-Datei (UTF-8, indent=2, kein BOM).
    Erstellt übergeordnete Verzeichnisse wenn nicht vorhanden.

    Raises:
      OSError:   Wenn output_path nicht schreibbar.
      TypeError: Wenn model nicht JSON-serialisierbar.
    """
    parent = os.path.dirname(os.path.abspath(output_path))
    os.makedirs(parent, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(model, f, indent=2, ensure_ascii=False)
