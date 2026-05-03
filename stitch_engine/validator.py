"""
validator.py – Modul 7: dict → ValidationResult

23 Validierungsregeln (V-01 bis V-23) + 2 Warnings (W-01, W-02).
Jede Regel ist eine eigenständige Funktion – isoliert testbar.
validate() sammelt alle Fehler, bricht nicht beim ersten ab.
"""

from __future__ import annotations

from typing import List, Optional, Set

from .models import ValidationError, ValidationResult


# ── Konstanten ────────────────────────────────────────────────────────────────

_REQUIRED_TOP_LEVEL: Set[str] = {
    "version", "input", "bounding_box", "objects", "sequence", "stitches",
}
_REQUIRED_INPUT: Set[str] = {
    "source_filename", "source_format", "vectorized",
    "text_outlined", "created_at", "engine_version",
}
_REQUIRED_BBOX: Set[str] = {"x_min", "y_min", "x_max", "y_max"}

_REQUIRED_OBJECT: Set[str] = {
    "id", "type", "color_hex", "color_block_index", "path_d",
    "stitch_params", "stitch_index_start", "stitch_index_end",
}
_REQUIRED_STITCH_PARAMS: Set[str] = {
    "pitch_mm", "angle_deg", "width_mm", "underlay",
    "pull_compensation_mm", "min_stitch_length_mm", "max_stitch_length_mm",
}
_REQUIRED_SEQUENCE: Set[str] = {
    "step", "object_id", "is_color_change",
    "connection_to_next", "distance_to_next_mm",
}

_VALID_FLAGS: Set[int] = {0, 1, 2, 3, 4}
_VALID_TYPES: Set[str] = {"run", "fill", "satin"}
_VALID_CONNECTIONS: Set[str] = {"stitch", "jump", "trim", "none"}

_MACHINE_LIMIT_UNITS: int = 4000   # 400 mm in 0.1mm-Einheiten (W-02)
_MIN_PITCH_WARN: float = 0.2       # (W-01)


# ── Öffentliche API ───────────────────────────────────────────────────────────

def validate(model: dict) -> ValidationResult:
    """
    Führt alle Validierungsregeln aus und gibt ValidationResult zurück.
    Bricht nicht beim ersten Fehler ab – sammelt alle Fehler.
    valid == True nur wenn kein einziger FATAL-Fehler vorhanden.
    """
    rules = [
        _v01, _v02, _v03, _v04, _v05, _v06, _v07,
        _v08, _v09, _v10, _v11, _v12, _v13, _v14,
        _v15, _v16, _v17, _v18, _v19, _v20, _v21,
        _v22, _v23, _w01, _w02,
    ]

    errors: List[ValidationError] = []
    for rule in rules:
        try:
            result = rule(model)
            if result is not None:
                errors.append(result)
        except Exception as exc:
            # Regel ist gecrasht – strukturelles Problem im Model
            rule_label = rule.__name__.lstrip("_").upper().replace("_", "-")
            errors.append(ValidationError(
                rule_id=rule_label,
                message=f"Rule check raised unexpected exception: {exc}",
                fatal=True,
            ))

    valid = not any(e.fatal for e in errors)
    return ValidationResult(valid=valid, errors=errors)


# ── FATAL-Regeln ──────────────────────────────────────────────────────────────

def _v01(model: dict) -> Optional[ValidationError]:
    """version == "1.0.0" """
    v = model.get("version")
    if v != "1.0.0":
        return _err("V-01", f"version must be '1.0.0', got {v!r}")
    return None


def _v02(model: dict) -> Optional[ValidationError]:
    """Alle 33 Pflichtfelder vorhanden und korrekte Container-Typen."""

    # Top-Level
    missing = _REQUIRED_TOP_LEVEL - set(model.keys())
    if missing:
        return _err("V-02", f"Missing top-level fields: {sorted(missing)}")

    # input
    inp = model.get("input")
    if not isinstance(inp, dict):
        return _err("V-02", f"input must be an object, got {type(inp).__name__}")
    missing = _REQUIRED_INPUT - set(inp.keys())
    if missing:
        return _err("V-02", f"Missing input fields: {sorted(missing)}")

    # bounding_box
    bbox = model.get("bounding_box")
    if not isinstance(bbox, dict):
        return _err("V-02", f"bounding_box must be an object, got {type(bbox).__name__}")
    missing = _REQUIRED_BBOX - set(bbox.keys())
    if missing:
        return _err("V-02", f"Missing bounding_box fields: {sorted(missing)}")

    # objects
    objects = model.get("objects")
    if not isinstance(objects, list):
        return _err("V-02", f"objects must be an array, got {type(objects).__name__}")
    for i, obj in enumerate(objects):
        if not isinstance(obj, dict):
            return _err("V-02", f"objects[{i}] must be an object")
        missing = _REQUIRED_OBJECT - set(obj.keys())
        if missing:
            return _err("V-02", f"objects[{i}] missing fields: {sorted(missing)}")
        params = obj.get("stitch_params")
        if not isinstance(params, dict):
            return _err("V-02", f"objects[{i}].stitch_params must be an object, got {type(params).__name__}")
        missing = _REQUIRED_STITCH_PARAMS - set(params.keys())
        if missing:
            return _err("V-02", f"objects[{i}].stitch_params missing fields: {sorted(missing)}")

    # sequence
    sequence = model.get("sequence")
    if not isinstance(sequence, list):
        return _err("V-02", f"sequence must be an array, got {type(sequence).__name__}")
    for i, entry in enumerate(sequence):
        if not isinstance(entry, dict):
            return _err("V-02", f"sequence[{i}] must be an object")
        missing = _REQUIRED_SEQUENCE - set(entry.keys())
        if missing:
            return _err("V-02", f"sequence[{i}] missing fields: {sorted(missing)}")

    # stitches
    stitches = model.get("stitches")
    if not isinstance(stitches, list):
        return _err("V-02", f"stitches must be an array, got {type(stitches).__name__}")
    for i, s in enumerate(stitches):
        if not isinstance(s, (list, tuple)) or len(s) != 3:
            return _err("V-02", f"stitches[{i}] must be [x, y, flag] (3 elements), got {s!r}")

    return None


def _v03(model: dict) -> Optional[ValidationError]:
    """len(sequence) == len(objects)"""
    objects  = model.get("objects", [])
    sequence = model.get("sequence", [])
    if not isinstance(objects, list) or not isinstance(sequence, list):
        return None  # V-02 fängt das ab
    if len(sequence) != len(objects):
        return _err("V-03",
            f"sequence.length ({len(sequence)}) != objects.length ({len(objects)})")
    return None


def _v04(model: dict) -> Optional[ValidationError]:
    """Alle object_id in sequence referenzieren existierende ids in objects."""
    objects  = model.get("objects", [])
    sequence = model.get("sequence", [])
    if not isinstance(objects, list) or not isinstance(sequence, list):
        return None
    valid_ids = {obj["id"] for obj in objects if isinstance(obj, dict) and "id" in obj}
    for i, entry in enumerate(sequence):
        if not isinstance(entry, dict):
            continue
        oid = entry.get("object_id")
        if oid not in valid_ids:
            return _err("V-04", f"sequence[{i}].object_id {oid!r} not found in objects")
    return None


def _v05(model: dict) -> Optional[ValidationError]:
    """sequence[n].step ist lückenlos 0, 1, 2, ... ohne Duplikate."""
    sequence = model.get("sequence", [])
    if not isinstance(sequence, list):
        return None
    steps = [e.get("step") for e in sequence if isinstance(e, dict)]
    for i, step in enumerate(steps):
        if not isinstance(step, int):
            return _err("V-05", f"sequence[{i}].step must be int, got {step!r}")
        if step != i:
            return _err("V-05", f"sequence[{i}].step must be {i}, got {step}")
    return None


def _v06(model: dict) -> Optional[ValidationError]:
    """
    stitch_index_start / stitch_index_end decken stitches vollständig ab.
    Keine Lücken, keine Überlappungen.
    Prüfung: sortiert nach stitch_index_start, dann n.end + 1 == (n+1).start.
    """
    objects  = model.get("objects", [])
    stitches = model.get("stitches", [])
    if not isinstance(objects, list) or not isinstance(stitches, list):
        return None
    if not objects or not stitches:
        return None  # V-07 / V-08 greifen

    try:
        sorted_objs = sorted(objects, key=lambda o: o["stitch_index_start"])
    except (KeyError, TypeError):
        return None  # V-02 fängt fehlende Felder ab

    n = len(stitches)

    first_start = sorted_objs[0]["stitch_index_start"]
    if first_start != 0:
        obj_id = sorted_objs[0].get("id", "[0]")
        return _err("V-06", f"{obj_id}: stitch_index_start must be 0, got {first_start}")

    last_end = sorted_objs[-1]["stitch_index_end"]
    if last_end != n - 1:
        obj_id = sorted_objs[-1].get("id", f"[{len(sorted_objs)-1}]")
        return _err("V-06",
            f"{obj_id}: stitch_index_end must be {n-1} (last stitch index), got {last_end}")

    for i in range(len(sorted_objs) - 1):
        curr_end   = sorted_objs[i]["stitch_index_end"]
        next_start = sorted_objs[i + 1]["stitch_index_start"]
        if curr_end + 1 != next_start:
            id_a = sorted_objs[i].get("id", f"[{i}]")
            id_b = sorted_objs[i + 1].get("id", f"[{i+1}]")
            return _err("V-06",
                f"Gap or overlap between {id_a} (end={curr_end}) "
                f"and {id_b} (start={next_start})")

    return None


def _v07(model: dict) -> Optional[ValidationError]:
    """stitch_index_start <= stitch_index_end für alle Objekte (min. 1 Stich)."""
    for obj in model.get("objects", []):
        if not isinstance(obj, dict):
            continue
        start = obj.get("stitch_index_start")
        end   = obj.get("stitch_index_end")
        obj_id = obj.get("id", "?")
        if not isinstance(start, int) or not isinstance(end, int):
            continue  # V-02 fängt das ab
        if start > end:
            return _err("V-07",
                f"{obj_id}: stitch_index_start ({start}) > stitch_index_end ({end})")
    return None


def _v08(model: dict) -> Optional[ValidationError]:
    """stitches ist nicht leer."""
    stitches = model.get("stitches", [])
    if not isinstance(stitches, list) or len(stitches) == 0:
        return _err("V-08", "stitches must not be empty")
    return None


def _v09(model: dict) -> Optional[ValidationError]:
    """stitches[0][2] == 0 (erster Stich ist STITCH)."""
    stitches = model.get("stitches", [])
    if not isinstance(stitches, list) or not stitches:
        return None
    s = stitches[0]
    if not isinstance(s, (list, tuple)) or len(s) < 3:
        return None
    if s[2] != 0:
        return _err("V-09", f"First stitch must have flag=0 (STITCH), got flag={s[2]}")
    return None


def _v10(model: dict) -> Optional[ValidationError]:
    """stitches[-1][2] == 3 (letzter Stich ist END)."""
    stitches = model.get("stitches", [])
    if not isinstance(stitches, list) or not stitches:
        return None
    s = stitches[-1]
    if not isinstance(s, (list, tuple)) or len(s) < 3:
        return None
    if s[2] != 3:
        return _err("V-10", f"Last stitch must have flag=3 (END), got flag={s[2]}")
    return None


def _v11(model: dict) -> Optional[ValidationError]:
    """flag == 3 erscheint genau einmal, an letzter Position."""
    stitches = model.get("stitches", [])
    if not isinstance(stitches, list) or not stitches:
        return None
    positions = [
        i for i, s in enumerate(stitches)
        if isinstance(s, (list, tuple)) and len(s) >= 3 and s[2] == 3
    ]
    if len(positions) == 0:
        return _err("V-11", "flag=3 (END) not found in stitches")
    if len(positions) > 1:
        return _err("V-11",
            f"flag=3 (END) appears {len(positions)} times, must appear exactly once "
            f"(at last position). Found at indices: {positions}")
    if positions[0] != len(stitches) - 1:
        return _err("V-11",
            f"flag=3 (END) at index {positions[0]}, must be at last index ({len(stitches)-1})")
    return None


def _v12(model: dict) -> Optional[ValidationError]:
    """flag == 2 (COLOR_CHANGE) muss immer direkt nach flag == 4 (TRIM) stehen."""
    stitches = model.get("stitches", [])
    if not isinstance(stitches, list):
        return None
    for i, s in enumerate(stitches):
        if not isinstance(s, (list, tuple)) or len(s) < 3:
            continue
        if s[2] == 2:
            if i == 0:
                return _err("V-12",
                    f"flag=2 (COLOR_CHANGE) at index 0 has no predecessor")
            prev = stitches[i - 1]
            if not isinstance(prev, (list, tuple)) or len(prev) < 3 or prev[2] != 4:
                prev_flag = prev[2] if isinstance(prev, (list, tuple)) and len(prev) >= 3 else "?"
                return _err("V-12",
                    f"flag=2 (COLOR_CHANGE) at index {i} must be preceded by "
                    f"flag=4 (TRIM), got flag={prev_flag} at index {i-1}")
    return None


def _v13(model: dict) -> Optional[ValidationError]:
    """Nach flag == 2 (COLOR_CHANGE) muss direkt flag == 0 (STITCH) folgen."""
    stitches = model.get("stitches", [])
    if not isinstance(stitches, list):
        return None
    for i, s in enumerate(stitches):
        if not isinstance(s, (list, tuple)) or len(s) < 3:
            continue
        if s[2] == 2:
            if i + 1 >= len(stitches):
                return _err("V-13",
                    f"flag=2 (COLOR_CHANGE) at index {i} has no successor")
            nxt = stitches[i + 1]
            if not isinstance(nxt, (list, tuple)) or len(nxt) < 3 or nxt[2] != 0:
                nxt_flag = nxt[2] if isinstance(nxt, (list, tuple)) and len(nxt) >= 3 else "?"
                return _err("V-13",
                    f"flag=2 (COLOR_CHANGE) at index {i} must be followed by "
                    f"flag=0 (STITCH), got flag={nxt_flag} at index {i+1}")
    return None


def _v14(model: dict) -> Optional[ValidationError]:
    """Alle x-Werte: 0 ≤ x ≤ 32767."""
    for i, s in enumerate(model.get("stitches", [])):
        if not isinstance(s, (list, tuple)) or len(s) < 1:
            continue
        x = s[0]
        if not isinstance(x, int) or not (0 <= x <= 32767):
            return _err("V-14", f"stitches[{i}].x={x!r} out of range [0, 32767]")
    return None


def _v15(model: dict) -> Optional[ValidationError]:
    """Alle y-Werte: 0 ≤ y ≤ 32767."""
    for i, s in enumerate(model.get("stitches", [])):
        if not isinstance(s, (list, tuple)) or len(s) < 2:
            continue
        y = s[1]
        if not isinstance(y, int) or not (0 <= y <= 32767):
            return _err("V-15", f"stitches[{i}].y={y!r} out of range [0, 32767]")
    return None


def _v16(model: dict) -> Optional[ValidationError]:
    """Alle flag-Werte aus {0, 1, 2, 3, 4}."""
    for i, s in enumerate(model.get("stitches", [])):
        if not isinstance(s, (list, tuple)) or len(s) < 3:
            continue
        flag = s[2]
        if flag not in _VALID_FLAGS:
            return _err("V-16",
                f"stitches[{i}].flag={flag!r} not in {sorted(_VALID_FLAGS)}")
    return None


def _v17(model: dict) -> Optional[ValidationError]:
    """
    Anzahl flag==2 == Anzahl distinkter color_block_index-Werte − 1.
    """
    stitches = model.get("stitches", [])
    objects  = model.get("objects",  [])
    if not isinstance(stitches, list) or not isinstance(objects, list):
        return None

    flag2_count = sum(
        1 for s in stitches
        if isinstance(s, (list, tuple)) and len(s) >= 3 and s[2] == 2
    )
    try:
        distinct_blocks = len({obj["color_block_index"] for obj in objects if isinstance(obj, dict)})
    except KeyError:
        return None  # V-02 fängt fehlende Felder ab

    expected = max(0, distinct_blocks - 1)
    if flag2_count != expected:
        return _err("V-17",
            f"COLOR_CHANGE count (flag=2) must be {expected} "
            f"(distinct color_block_index count - 1 = {distinct_blocks} - 1), "
            f"got {flag2_count}")
    return None


def _v18(model: dict) -> Optional[ValidationError]:
    """bounding_box.x_max > bounding_box.x_min"""
    bbox = model.get("bounding_box", {})
    if not isinstance(bbox, dict):
        return None
    x_min = bbox.get("x_min")
    x_max = bbox.get("x_max")
    if not isinstance(x_min, int) or not isinstance(x_max, int):
        return None  # V-02 fängt das ab
    if x_max <= x_min:
        return _err("V-18", f"bounding_box.x_max ({x_max}) must be > x_min ({x_min})")
    return None


def _v19(model: dict) -> Optional[ValidationError]:
    """bounding_box.y_max > bounding_box.y_min"""
    bbox = model.get("bounding_box", {})
    if not isinstance(bbox, dict):
        return None
    y_min = bbox.get("y_min")
    y_max = bbox.get("y_max")
    if not isinstance(y_min, int) or not isinstance(y_max, int):
        return None
    if y_max <= y_min:
        return _err("V-19", f"bounding_box.y_max ({y_max}) must be > y_min ({y_min})")
    return None


def _v20(model: dict) -> Optional[ValidationError]:
    """stitch_params.pitch_mm > 0 für alle Objekte."""
    for obj in model.get("objects", []):
        if not isinstance(obj, dict):
            continue
        params = obj.get("stitch_params", {})
        if not isinstance(params, dict):
            continue
        pitch = params.get("pitch_mm")
        obj_id = obj.get("id", "?")
        if not isinstance(pitch, (int, float)) or pitch <= 0:
            return _err("V-20",
                f"{obj_id}: stitch_params.pitch_mm must be > 0, got {pitch!r}")
    return None


def _v21(model: dict) -> Optional[ValidationError]:
    """Wenn type == 'satin': width_mm ist nicht null und > 0."""
    for obj in model.get("objects", []):
        if not isinstance(obj, dict) or obj.get("type") != "satin":
            continue
        params = obj.get("stitch_params", {})
        if not isinstance(params, dict):
            continue
        width  = params.get("width_mm")
        obj_id = obj.get("id", "?")
        if width is None:
            return _err("V-21", f"{obj_id}: satin requires width_mm != null")
        if not isinstance(width, (int, float)) or width <= 0:
            return _err("V-21",
                f"{obj_id}: satin width_mm must be > 0, got {width!r}")
    return None


def _v22(model: dict) -> Optional[ValidationError]:
    """Wenn type == 'satin': path_d muss offen sein (kein Z / z)."""
    for obj in model.get("objects", []):
        if not isinstance(obj, dict) or obj.get("type") != "satin":
            continue
        path_d = obj.get("path_d", "")
        obj_id = obj.get("id", "?")
        if not isinstance(path_d, str):
            continue
        if _path_is_closed(path_d):
            return _err("V-22",
                f"{obj_id}: satin path_d must be an open polyline (no 'Z'), "
                f"got path ending with Z")
    return None


def _v23(model: dict) -> Optional[ValidationError]:
    """Wenn type != 'satin': width_mm muss null sein."""
    for obj in model.get("objects", []):
        if not isinstance(obj, dict) or obj.get("type") == "satin":
            continue
        params = obj.get("stitch_params", {})
        if not isinstance(params, dict):
            continue
        width  = params.get("width_mm")
        obj_id = obj.get("id", "?")
        if width is not None:
            return _err("V-23",
                f"{obj_id}: non-satin objects must have width_mm == null, "
                f"got {width!r}")
    return None


# ── WARNING-Regeln ────────────────────────────────────────────────────────────

def _w01(model: dict) -> Optional[ValidationError]:
    """pitch_mm < 0.2 → Risiko Materialschaden durch zu hohe Stichdichte."""
    for obj in model.get("objects", []):
        if not isinstance(obj, dict):
            continue
        params = obj.get("stitch_params", {})
        if not isinstance(params, dict):
            continue
        pitch  = params.get("pitch_mm")
        obj_id = obj.get("id", "?")
        if isinstance(pitch, (int, float)) and pitch < _MIN_PITCH_WARN:
            return _err("W-01",
                f"{obj_id}: pitch_mm={pitch} < {_MIN_PITCH_WARN} — "
                f"risk of material damage from excessive stitch density",
                fatal=False)
    return None


def _w02(model: dict) -> Optional[ValidationError]:
    """bounding_box > 400 mm → überschreitet Standardmaschinenbereich."""
    bbox = model.get("bounding_box", {})
    if not isinstance(bbox, dict):
        return None
    x_max = bbox.get("x_max", 0)
    y_max = bbox.get("y_max", 0)
    if not isinstance(x_max, int) or not isinstance(y_max, int):
        return None
    if x_max > _MACHINE_LIMIT_UNITS or y_max > _MACHINE_LIMIT_UNITS:
        x_mm = x_max / 10
        y_mm = y_max / 10
        return _err("W-02",
            f"Design size {x_mm}×{y_mm} mm exceeds standard machine area "
            f"of {_MACHINE_LIMIT_UNITS/10}×{_MACHINE_LIMIT_UNITS/10} mm",
            fatal=False)
    return None


# ── Hilfsfunktionen ───────────────────────────────────────────────────────────

def _err(rule_id: str, message: str, fatal: bool = True) -> ValidationError:
    """Erzeugt ValidationError mit gegebenem rule_id und message."""
    return ValidationError(rule_id=rule_id, message=message, fatal=fatal)


def _path_is_closed(path_d: str) -> bool:
    """
    Gibt True zurück wenn path_d mit 'Z' oder 'z' endet (nach strip()).
    V0.1: reicht für M/L/Z-normalisierte Pfade.
    """
    stripped = path_d.strip()
    return stripped.upper().endswith("Z")
