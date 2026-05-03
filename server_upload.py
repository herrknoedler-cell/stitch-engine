"""
server_upload.py - STITCH.TEST Upload-Server V1
Port 2344
GET  /        -> stitch_test_form.html
POST /upload  -> speichert Formulardaten + Dateien
"""

from __future__ import annotations
import json, os, re, sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

PORT      = 2344
BASE_DIR  = Path(__file__).parent
DATA_DIR  = BASE_DIR / "data"
FORM_PATH = BASE_DIR / "stitch_test_form.html"
MAX_BYTES = 100 * 1024 * 1024

ALLOWED_EXT = {
    ".jpg", ".jpeg", ".png", ".gif", ".webp",
    ".svg", ".pdf", ".jef", ".pes", ".dst",
    ".exp", ".vp3", ".json", ".txt",
}

TEXT_FIELDS = {
    "project", "motiv", "datum", "sticker", "maschine",
    "material", "garn", "groesse",
    "sticharten", "winkel", "dichte", "unterleger", "reihenfolge",
    "begruendung",
    "rating_optik", "rating_kante", "rating_gleichmaessigkeit",
    "rating_detailtreue", "rating_haptik", "rating_stabilitaet", "rating_effizienz",
    "obs_gut", "obs_probleme", "obs_aenderungen",
    "produktionsreif", "prod_begruendung",
}

FILE_FIELD_MAP = {
    "file_programm":   "programm",
    "file_screenshot": "screenshot",
    "file_front":      "front",
    "file_back":       "back",
}


def slug(text):
    text = text.strip().lower()
    text = re.sub(r"[aouAOU]", lambda m: {"a":"ae","o":"oe","u":"ue","A":"ae","O":"oe","U":"ue"}[m.group()], text)
    text = re.sub(r"[^a-z0-9]+", "_", text)
    return text.strip("_") or "unbekannt"


def safe_ext(filename):
    ext = Path(filename).suffix.lower()
    return ext if ext in ALLOWED_EXT else ""


def make_folder(form_data):
    datum   = (form_data.get("datum") or "")[:10] or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    motiv   = slug(form_data.get("motiv",   "motiv"))
    sticker = slug(form_data.get("sticker", "sticker"))
    base    = datum + "_" + motiv + "_" + sticker
    folder  = DATA_DIR / base
    if folder.exists():
        i = 2
        while (DATA_DIR / (base + "_" + str(i).zfill(2))).exists():
            i += 1
        folder = DATA_DIR / (base + "_" + str(i).zfill(2))
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def parse_multipart(content_type, body):
    m = re.search(r"boundary=([^\s;]+)", content_type)
    if not m:
        raise ValueError("Kein boundary gefunden.")
    boundary = m.group(1).strip('"').encode()

    form_data = {}
    file_data = {}

    for part in body.split(b"--" + boundary)[1:]:
        if part[:2] == b"--":
            break
        if part[:2] == b"\r\n":
            part = part[2:]
        if b"\r\n\r\n" not in part:
            continue

        header_bytes, content = part.split(b"\r\n\r\n", 1)
        if content.endswith(b"\r\n"):
            content = content[:-2]

        headers = {}
        for line in header_bytes.decode("utf-8", errors="replace").splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                headers[k.strip().lower()] = v.strip()

        cd     = headers.get("content-disposition", "")
        name_m = re.search(r'name="([^"]*)"',     cd)
        file_m = re.search(r'filename="([^"]*)"', cd)
        if not name_m:
            continue

        name     = name_m.group(1)
        filename = file_m.group(1) if file_m else None

        if filename:
            ext = safe_ext(filename)
            if ext:
                file_data.setdefault(name, []).append((filename, content))
        elif name in TEXT_FIELDS:
            form_data[name] = content.decode("utf-8", errors="replace").strip()

    return form_data, file_data


class Handler(BaseHTTPRequestHandler):

    def log_message(self, fmt, *args):
        print("  " + (args[1] if len(args) > 1 else "?") + "  " + self.command + "  " + self.path)

    def log_error(self, fmt, *args):
        pass

    def do_GET(self):
        if self.path in ("/", "/stitch_test_form.html"):
            if not FORM_PATH.exists():
                self._err(404, "stitch_test_form.html nicht gefunden.")
                return
            body = FORM_PATH.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self._err(404, "Nicht gefunden.")

    def do_OPTIONS(self):
        self.send_response(200)
        self._cors()
        self.end_headers()

    def do_POST(self):
        if self.path != "/upload":
            self._err(404, "Unbekannte Route.")
            return

        length = int(self.headers.get("Content-Length", 0))
        if length > MAX_BYTES:
            self._err(413, "Upload zu gross.")
            return

        ct = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in ct:
            self._err(400, "Erwartet multipart/form-data.")
            return

        try:
            body = self.rfile.read(length)
            form_data, file_data = parse_multipart(ct, body)
        except Exception as e:
            self._err(400, "Parse-Fehler: " + str(e))
            return

        for req in ("project", "motiv", "datum", "sticker"):
            if not form_data.get(req):
                self._err(400, "Pflichtfeld fehlt: " + req)
                return

        folder = make_folder(form_data)

        form_out = dict(form_data)
        form_out["_saved_at"] = datetime.now(timezone.utc).isoformat()
        form_out["_folder"]   = folder.name
        (folder / "form.json").write_text(
            json.dumps(form_out, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        files_saved = 0
        for field, stem in FILE_FIELD_MAP.items():
            for orig_name, content in file_data.get(field, [])[:1]:
                ext = safe_ext(orig_name)
                if ext:
                    (folder / (stem + ext)).write_bytes(content)
                    files_saved += 1

        for i, (orig_name, content) in enumerate(file_data.get("file_details", []), 1):
            ext = safe_ext(orig_name)
            if ext:
                (folder / ("detail_" + str(i) + ext)).write_bytes(content)
                files_saved += 1

        print("  Gespeichert: " + folder.name + " (" + str(files_saved) + " Datei(en))")
        self._ok({"ok": True, "folder": folder.name, "files_saved": files_saved})

    def _ok(self, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _err(self, code, msg):
        body = json.dumps({"ok": False, "error": msg}).encode("utf-8")
        self.send_response(code)
        self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin",  "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")


if __name__ == "__main__":
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print("STITCH.TEST Upload-Server gestartet")
    print("http://localhost:" + str(PORT))
    print("Daten: " + str(DATA_DIR))
    print("Stoppen mit CTRL+C")
    print("")
    server = HTTPServer(("", PORT), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Server gestoppt.")
        sys.exit(0)