"""
server.py – Lokaler HTTP-Server für STITCH.ENGINE Workbench V0.2

Port:    2342
Routen:  GET  /             → workbench.html
         POST /api/convert  → SVG → stitch.json (engine pipeline)

Nur Python-stdlib. Kein Flask. Keine externen Abhängigkeiten.
Starten: python3 server.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer

# Engine aus dem gleichen Verzeichnis laden
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from stitch_engine.svg_parser       import parse_svg
from stitch_engine.classifier       import classify_objects
from stitch_engine.decision_router  import apply_decision_logic
from stitch_engine.param_assigner   import assign_params
from stitch_engine.sequencer        import sequence_objects
from stitch_engine.stitch_generator import generate_stitches
from stitch_engine.model_builder    import build_model
from stitch_engine.validator        import validate
from stitch_engine.models           import StitchObject, StitchParams, SequenceEntry
from stitch_engine.translator.to_dst import translate as translate_dst

PORT           = 2343
WORKBENCH_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "workbench.html")
MAX_SVG_BYTES  = 5 * 1024 * 1024   # 5 MB


# ── Engine-Pipeline ────────────────────────────────────────────────────────────

def recompute_pipeline(model_before: dict, overrides: dict) -> dict:
    """
    Erzeugt model_after aus model_before + geänderten stitch_params.

    overrides: { "obj_001": { "pitch_mm": 0.3, "angle_deg": 30, ... }, ... }

    Nur stitch_params-Felder werden überschrieben.
    Geometrie (path_d), Farben und Sequenz bleiben unverändert.
    """
    # StitchObjects aus JSON rekonstruieren
    objects: list[StitchObject] = []
    for od in model_before["objects"]:
        obj_id = od["id"]
        sp_raw = dict(od["stitch_params"])

        # Overrides anwenden
        if obj_id in overrides:
            for k, v in overrides[obj_id].items():
                if k in sp_raw:
                    sp_raw[k] = v

        sp = StitchParams(
            pitch_mm             = float(sp_raw["pitch_mm"]),
            angle_deg            = sp_raw["angle_deg"],
            width_mm             = sp_raw["width_mm"],
            underlay             = sp_raw["underlay"],
            pull_compensation_mm = float(sp_raw["pull_compensation_mm"]),
            min_stitch_length_mm = float(sp_raw["min_stitch_length_mm"]),
            max_stitch_length_mm = float(sp_raw["max_stitch_length_mm"]),
        )

        objects.append(StitchObject(
            id                = obj_id,
            type              = od["type"],
            color_hex         = od["color_hex"],
            color_block_index = od["color_block_index"],
            path_d            = od["path_d"],
            stitch_params     = sp,
            geometry_hints    = od.get("geometry_hints"),
            decision          = od.get("decision"),
        ))

    # Sequenz rekonstruieren
    sequence: list[SequenceEntry] = [
        SequenceEntry(
            step                = s["step"],
            object_id           = s["object_id"],
            is_color_change     = s["is_color_change"],
            connection_to_next  = s["connection_to_next"],
            distance_to_next_mm = s["distance_to_next_mm"],
        )
        for s in model_before["sequence"]
    ]

    # Stiche neu berechnen
    objects, stitches = generate_stitches(objects, sequence)

    inp = model_before["input"]
    model = build_model(
        source_path    = inp["source_filename"],
        source_type    = inp["source_format"],
        has_text       = inp["text_outlined"],
        was_vectorized = inp["vectorized"],
        objects        = objects,
        sequence       = sequence,
        stitches       = stitches,
    )

    result = validate(model)
    if not result.valid:
        fatal = [e.message for e in result.errors if e.fatal]
        raise ValueError("Recompute-Validierung fehlgeschlagen: " + "; ".join(fatal))

    return model


def run_pipeline(svg_content: str, filename: str) -> dict:
    """
    SVG-String → stitch.json als Python-Dict.
    Schreibt kein Output-File. Gibt das Modell direkt zurück.

    Raises:
      ValueError:  Keine klassifizierbaren Objekte, Validierungsfehler.
      Exception:   Beliebiger Engine-Fehler (wird vom Handler gefangen).
    """
    # SVG in temporäre Datei schreiben (parse_svg braucht einen Dateipfad)
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            suffix=".svg", mode="w", encoding="utf-8", delete=False
        ) as tmp:
            tmp.write(svg_content)
            tmp_path = tmp.name

        # Pipeline (identisch mit engine.convert(), aber ohne Datei-Output)
        raw_paths = parse_svg(tmp_path)

        if not raw_paths:
            raise ValueError("SVG enthält keine verarbeitbaren Pfad-Elemente.")

        objects = classify_objects(raw_paths)

        if not objects:
            raise ValueError(
                "Keine klassifizierbaren Objekte gefunden. "
                "Prüfe stroke-width und fill-Attribute im SVG."
            )

        objects  = apply_decision_logic(objects)
        objects  = assign_params(objects, raw_paths)
        sequence = sequence_objects(objects)
        objects, stitches = generate_stitches(objects, sequence)

        model = build_model(
            source_path    = filename,
            source_type    = "svg",
            has_text       = False,
            was_vectorized = False,
            objects        = objects,
            sequence       = sequence,
            stitches       = stitches,
        )

        result = validate(model)
        if not result.valid:
            fatal_msgs = [e.message for e in result.errors if e.fatal]
            raise ValueError("Validierung fehlgeschlagen: " + "; ".join(fatal_msgs))

        return model

    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


# ── Request Handler ────────────────────────────────────────────────────────────

class WorkbenchHandler(BaseHTTPRequestHandler):

    # ── Logging ────────────────────────────────────────────────────────────────

    def log_message(self, fmt, *args):
        method = self.command
        path   = self.path
        status = args[1] if len(args) > 1 else "?"
        print(f"  {status}  {method:4s}  {path}")

    def log_error(self, fmt, *args):
        pass   # Unterdrückt doppelte Fehlerausgabe von BaseHTTPRequestHandler

    # ── Routing ────────────────────────────────────────────────────────────────

    def do_GET(self):
        if self.path in ("/", "/workbench.html"):
            self._serve_html()
        elif self.path == "/health":
            self._send_json(200, {"status": "ok", "engine": "STITCH.ENGINE V0.1"})
        else:
            self._send_error(404, f"Unbekannte Route: {self.path}")

    def do_POST(self):
        if self.path == "/api/convert":
            self._handle_convert()
        elif self.path == "/api/recompute":
            self._handle_recompute()
        elif self.path == "/api/export":
            self._handle_export()
        else:
            self._send_error(404, f"Unbekannte Route: {self.path}")

    def do_OPTIONS(self):
        # CORS-Preflight (Browser sendet das vor POST-Requests)
        self.send_response(200)
        self._add_cors_headers()
        self.end_headers()

    # ── Handler: GET / ─────────────────────────────────────────────────────────

    def _serve_html(self):
        if not os.path.exists(WORKBENCH_PATH):
            # workbench.html existiert noch nicht → hilfreiche Meldung
            body = (
                b"<!DOCTYPE html><html><body style='font-family:monospace;padding:40px'>"
                b"<h2>STITCH.ENGINE Server l\xc3\xa4uft \xe2\x9c\x93</h2>"
                b"<p>workbench.html wurde noch nicht erstellt.</p>"
                b"<p>Server l\xc3\xa4uft auf <a href='http://localhost:2342'>localhost:2342</a></p>"
                b"<p><code>POST /api/convert</code> ist aktiv.</p>"
                b"</body></html>"
            )
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self._add_cors_headers()
            self.end_headers()
            self.wfile.write(body)
            return

        try:
            with open(WORKBENCH_PATH, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self._add_cors_headers()
            self.end_headers()
            self.wfile.write(data)
        except OSError as e:
            self._send_error(500, f"Datei konnte nicht gelesen werden: {e}")

    # ── Handler: POST /api/convert ─────────────────────────────────────────────

    def _handle_recompute(self):
        """POST /api/recompute  →  { model: {...}, overrides: { obj_id: {param: val} } }"""
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length == 0:
                self._send_error(400, "Body ist leer.")
                return
            raw   = self.rfile.read(length)
            data  = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as e:
            self._send_error(400, f"Ungültiger JSON-Body: {e}")
            return

        model_before = data.get("model")
        overrides    = data.get("overrides", {})

        if not model_before:
            self._send_error(400, "'model' fehlt im Body.")
            return

        try:
            model_after = recompute_pipeline(model_before, overrides)
            self._send_json(200, model_after)
            n_before = sum(1 for s in model_before.get("stitches", []) if s[2] == 0)
            n_after  = sum(1 for s in model_after.get("stitches",  []) if s[2] == 0)
            print(f"        → {n_before:,} → {n_after:,} Stiche")
        except ValueError as e:
            self._send_json(422, {"error": str(e)})
        except NotImplementedError as e:
            self._send_json(501, {"error": f"Nicht implementiert: {e}"})
        except Exception as e:
            import traceback
            print(traceback.format_exc())
            self._send_json(500, {"error": f"Recompute-Fehler: {e}"})

    def _handle_export(self):
        """POST /api/export – stitch.json → DST-Datei als Download"""
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length == 0:
                self._send_error(400, "Body ist leer.")
                return
            raw  = self.rfile.read(length)
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as e:
            self._send_error(400, f"Ungültiger JSON-Body: {e}")
            return

        model       = data.get("model")
        fmt         = data.get("format", "dst").lower().strip()
        design_name = data.get("name", "design")[:16]

        if not model:
            self._send_error(400, "'model' fehlt im Body.")
            return

        if fmt != "dst":
            self._send_json(501, {
                "error":     f"Format '{fmt}' noch nicht implementiert.",
                "available": ["dst"],
                "planned":   ["jef (V2)", "vp3 (V2)", "pes (V3)"],
            })
            return

        try:
            with tempfile.NamedTemporaryFile(suffix=".dst", delete=False) as tmp:
                tmp_path = tmp.name

            stats     = translate_dst(model, tmp_path)
            dst_bytes = open(tmp_path, "rb").read()
            os.unlink(tmp_path)

            filename = f"{design_name}.dst"
            self.send_response(200)
            self.send_header("Content-Type",        "application/octet-stream")
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.send_header("Content-Length",      str(len(dst_bytes)))
            self.send_header("X-Stitch-Count",      str(stats["stitches"]))
            self.send_header("X-Jump-Count",        str(stats["jumps"]))
            self.send_header("X-Trim-Count",        str(stats["trims"]))
            self.send_header("X-Color-Changes",     str(stats["color_changes"]))
            self.send_header("X-Width-MM",          str(stats["width_mm"]))
            self.send_header("X-Height-MM",         str(stats["height_mm"]))
            self._add_cors_headers()
            self.end_headers()
            self.wfile.write(dst_bytes)

            print(f"  [DST] {filename}: "
                  f"{stats['stitches']:,} Stiche  "
                  f"{stats['width_mm']}×{stats['height_mm']} mm  "
                  f"{len(dst_bytes):,} Bytes")

        except ValueError as e:
            self._send_json(422, {"error": str(e)})
        except Exception as e:
            import traceback
            print(traceback.format_exc())
            self._send_json(500, {"error": f"DST-Export-Fehler: {e}"})


    def _handle_export(self):
        import tempfile
        try:
            length = int(self.headers.get("Content-Length", 0))
            raw  = self.rfile.read(length)
            data = json.loads(raw.decode("utf-8"))
        except Exception as e:
            self._send_error(400, str(e)); return
        model = data.get("model")
        design_name = data.get("name", "design")[:16]
        if not model:
            self._send_error(400, "'model' fehlt."); return
        try:
            with tempfile.NamedTemporaryFile(suffix=".dst", delete=False) as tmp:
                tmp_path = tmp.name
            stats = translate_dst(model, tmp_path)
            dst_bytes = open(tmp_path, "rb").read()
            import os; os.unlink(tmp_path)
            filename = f"{design_name}.dst"
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.send_header("Content-Length", str(len(dst_bytes)))
            self.send_header("X-Stitch-Count", str(stats["stitches"]))
            self.send_header("X-Width-MM", str(stats["width_mm"]))
            self.send_header("X-Height-MM", str(stats["height_mm"]))
            self._add_cors_headers()
            self.end_headers()
            self.wfile.write(dst_bytes)
            print(f"  [DST] {filename}: {stats['stitches']:,} Stiche")
        except Exception as e:
            import traceback; print(traceback.format_exc())
            self._send_json(500, {"error": str(e)})

    def _handle_convert(self):
        # Content-Length lesen
        try:
            length = int(self.headers.get("Content-Length", 0))
        except (ValueError, TypeError):
            self._send_error(400, "Content-Length fehlt oder ungültig.")
            return

        if length == 0:
            self._send_error(400, "Body ist leer. SVG-Inhalt als Body senden.")
            return

        if length > MAX_SVG_BYTES:
            self._send_error(413, f"SVG zu groß (max {MAX_SVG_BYTES // 1024} KB).")
            return

        # Body lesen
        raw = self.rfile.read(length)

        # UTF-8 dekodieren
        try:
            svg_content = raw.decode("utf-8")
        except UnicodeDecodeError:
            self._send_error(400, "SVG muss UTF-8-kodiert sein.")
            return

        # Minimaler SVG-Check
        if "<svg" not in svg_content and "<SVG" not in svg_content:
            self._send_error(400, "Body enthält kein gültiges SVG (<svg> fehlt).")
            return

        # Dateiname aus Header (optional)
        filename = self.headers.get("X-Filename", "upload.svg")

        # Pipeline ausführen
        try:
            model = run_pipeline(svg_content, filename)
            self._send_json(200, model)
            stitch_count = len(model.get("stitches", []))
            obj_count    = len(model.get("objects",  []))
            print(f"        → {obj_count} Objekte, {stitch_count} Stiche")

        except ValueError as e:
            # Erwartete Fehler (kein SVG, keine Objekte, Validierung)
            self._send_json(422, {"error": str(e)})

        except NotImplementedError as e:
            # fill-Stiche noch nicht implementiert
            self._send_json(501, {"error": f"Nicht implementiert: {e}"})

        except Exception as e:
            # Unerwarteter Engine-Fehler
            import traceback
            tb = traceback.format_exc()
            print(f"  ENGINE ERROR:\n{tb}")
            self._send_json(500, {"error": f"Engine-Fehler: {type(e).__name__}: {e}"})

    # ── Hilfsmethoden ──────────────────────────────────────────────────────────

    def _send_json(self, status: int, data: dict):
        body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self._add_cors_headers()
        self.end_headers()
        self.wfile.write(body)

    def _send_error(self, status: int, message: str):
        self._send_json(status, {"error": message})

    def _add_cors_headers(self):
        """Erlaubt Browser-Requests von file:// und localhost."""
        self.send_header("Access-Control-Allow-Origin",  "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Filename")


# ── Einstiegspunkt ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", PORT), WorkbenchHandler)

    print()
    print("  ┌─────────────────────────────────────────┐")
    print("  │  STITCH.ENGINE  Workbench Server V0.2   │")
    print("  ├─────────────────────────────────────────┤")
    print(f"  │  URL:   http://localhost:{PORT}            │")
    print(f"  │  Stop:  Ctrl+C                          │")
    print("  └─────────────────────────────────────────┘")
    print()
    print("  Routen:")
    print(f"    GET  /               → workbench.html")
    print(f"    POST /api/convert    → SVG → stitch.json")
    print(f"    POST /api/recompute  → model + overrides → model_after")
    print(f"    GET  /health         → Status-Check")
    print()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Server gestoppt.")
        server.server_close()
