# STITCH.ENGINE – Statusprotokoll
**Stand: 16. April 2026, Abend — Sitzung abgeschlossen**

---

## Schnellstart

```bash
# Engine + Workbench (Port 2343)
bash ~/Documents/Claude/Projects/STITCH.ENGINE/stitch_start.sh

# Test-Upload-System (Port 2344)
bash ~/Documents/Claude/Projects/STITCH.ENGINE/test_start.sh
```

Browser:
- Workbench → http://localhost:2343
- STITCH.TEST → http://localhost:2344

---

## Was heute erledigt wurde

### ✅ V5: Decision Router – LIN_RUN_MIN auf 0.80 gesetzt

**Problem war:** `obj_003` (A) und `obj_005` (G) wurden mit `lin=0.74` als RUN geroutet → Buchstabenkörper leer.

**Fix:** `stitch_engine/decision_router.py`
```python
LIN_RUN_MIN: float = 0.80   # war: 0.70 (V3), 0.85 (V2)
```

**Ergebnis voyager200.svg (16 Objekte):**
```
obj_001  SATIN  sw=2.6  lin=0.46  →  V-Buchstabe
obj_002  SATIN  sw=2.6  lin=0.32  →  O-Buchstabe
obj_003  SATIN  sw=2.9  lin=0.74  →  A-Buchstabe  ✓ (war fälschlich RUN)
obj_004  RUN    sw=0.6  lin=0.35  →  Innenform A
obj_005  SATIN  sw=2.9  lin=0.74  →  G-Buchstabe  ✓ (war fälschlich RUN)
obj_006  SATIN  sw=2.6  lin=0.50  →  Y-Buchstabe
obj_007  SATIN  sw=2.5  lin=0.38  →  E-Buchstabe
obj_008  SATIN  sw=2.3  lin=0.37  →  R-Buchstabe
obj_009  SATIN  sw=2.6  lin=0.40  →  R-Buchstabe
obj_010  FILL   n=35             →  Kompass-Ring (Multi-Kontur)
obj_011  RUN    sw=1.2  lin=0.41  →  Kompass-Markierung NE
obj_012  RUN    sw=1.2  lin=0.38  →  Kompass-Markierung NW
obj_013  RUN    sw=1.2  lin=0.36  →  Kompass-Markierung N
obj_014  SATIN  sw=1.1  lin=0.31  →  Kleines Element
obj_015  RUN    sw=3.8  lin=0.99  →  Grundlinie VOYAGER
obj_016  SATIN  sw=1.8  lin=0.34  →  Unterstrich/Band
```
→ **run=5, satin=10, fill=1 — visuell von Thomas bestätigt ✓**

---

### ✅ V6: Workbench – Debug-Overlay + Sidebar-Erweiterung

`workbench.html` wurde komplett neu geschrieben (V0.3, ~1160 Zeilen).

**Neue Features:**
- **Debug-Overlay** (Toggle-Button im Header): farbige Bounding-Box-Flächen pro Objekt (run=rot, satin=grün, fill=blau)
- **Winkel-Visualisierung**: weißer Pfeil durch Objektzentrum zeigt `angle_deg` — nur im Debug-Modus
- **Typ-Verteilung** im Sidebar (Run / Satin / Fill mit Zähler)
- **B×H editierbar**: Breite und Höhe pro Objekt als Eingabefelder — Seitenverhältnis gekoppelt, Skalierung wird beim „Neu berechnen" angewendet (path_d + width_mm werden proportional skaliert)
- **Angle-Slider** für Satin und Fill (0°–179°, Schritt 5°)
- **Geometry-Hints** (sw, lin) pro Karte sichtbar

**Technische Fixes in workbench.html:**
- **BBox-Einheiten-Bug behoben**: Stich-Koordinaten in `model.stitches` sind in **0.1mm-Einheiten** (Integer), nicht mm. `wMm`/`hMm` werden jetzt korrekt durch 10 geteilt → Anzeige zeigt echte Millimeter.
- `xMin/xMax/yMin/yMax/cxMm/cyMm` bleiben in 0.1mm für `tf.x()` / `tf.y()` (Canvas-Koordinaten)

---

### ✅ Satin-Winkel-Test: Vorbereitung abgeschlossen

**Ziel:** Verstehen ob und wie `angle_deg` das visuelle Stich-Ergebnis beeinflusst.

**Erstellt:**
- `satin_test_V_diagonal.svg` — V-Buchstabe isoliert (sw=2.6, lin=0.46)
- `satin_test_O_kreisfoermig.svg` — O-Buchstabe isoliert (sw=2.6, lin=0.32)
- `satin_test_R_komplex.svg` — R-Buchstabe isoliert (sw=2.6, lin=0.40)
- `SATIN_WINKEL_TEST.md` — vollständiges Testprotokoll mit Winkel-Matrix (0°/45°/90°/135°)

**Noch nicht durchgeführt** — das ist die nächste technische Aufgabe.

**Wie der Test läuft:**
1. In `stitch_engine/param_assigner.py` Zeile ~28 ändern: `"angle_deg": 0` → `45` / `90` / `135`
2. Server neu starten: `bash stitch_start.sh`
3. Test-SVG in Workbench laden
4. Ergebnis visuell bewerten (Stiche quer zur Form = gut ✓, parallel = schlecht ✗)

---

### ✅ STITCH.TEST: Testformular + Upload-System (V1)

Neues System zur strukturierten Erfassung von Sticktests.

**Erstellt:**
- `stitch_test_form.html` — Webformular (Sektionen A–G)
- `server_upload.py` — Upload-Backend auf Port 2344 (reine stdlib, kein Flask)
- `test_start.sh` — Startscript

**Formular-Sektionen:**
| Sektion | Inhalt |
|---------|--------|
| A | Basisdaten (Projekt, Motiv, Datum, Sticker, Maschine, Material, Garn, Größe) |
| B | Technische Umsetzung (Sticharten, Winkel, Pitch, Unterleger, Reihenfolge) |
| C | Begründung (Freitext: „Warum so umgesetzt?") |
| D | Bewertung 1–10 (Optik, Kante, Gleichmäßigkeit, Detail, Haptik, Stabilität, Effizienz) |
| E | Beobachtungen (gut gelungen / Probleme / Änderungsideen) |
| F | Produktionsstatus (Checkbox + Begründung) |
| G | Datei-Upload (Programm, Screenshot, Front, Back, Detailbilder) |

**Ordnerstruktur nach Upload:**
```
data/
  2026-04-16_buchstabe_v_thomas/
    form.json       ← alle Felder + Timestamp
    front.jpg
    back.jpg
    detail_1.jpg
    screenshot.png
```

**End-to-End getestet** — 2 vollständige Datensätze inkl. Datei-Upload durchgelaufen ✓

---

## Nächste Schritte (Priorität für morgen)

### 🔴 1. Satin-Winkel-Test durchführen (SATIN_WINKEL_TEST.md)

**Was:** 3 Test-SVGs mit je 4 Winkeln (0°/45°/90°/135°) in Workbench laden und visuell bewerten.

**Wie:**
```python
# stitch_engine/param_assigner.py, ~Zeile 28:
"satin": {
    "pitch_mm":  0.4,
    "angle_deg": 0,    # ← ÄNDERN: 0, 45, 90, 135
    ...
}
```

**Ziel:** Herausfinden ob ein fixer Winkel für alle Buchstaben besser ist als 0° — oder ob geometrie-basierte Ableitung nötig ist.

**Auswertungstabelle ausfüllen** (in `SATIN_WINKEL_TEST.md`):

| Winkel | V (diagonal) | O (kreisförmig) | R (komplex) |
|--------|-------------|-----------------|-------------|
| 0°     | | | |
| 45°    | | | |
| 90°    | | | |
| 135°   | | | |

---

### 🟡 2. Ersten echten Test mit STITCH.TEST erfassen

**Was:** Tatsächlichen Sticktest (z.B. VOYAGER-V mit aktuellem 0°-Winkel) fotografieren und im Formular erfassen.

**Ziel:** System real ausprobieren, bevor 3 Sticker parallel testen.

---

### 🟡 3. Satin-Stichqualität verbessern (nach Winkel-Test)

Je nach Ergebnis des Winkel-Tests:
- **Option A:** Einen fixen Winkel (z.B. 45°) als neuen Standard setzen
- **Option B:** Automatische Winkelberechnung aus Pfadgeometrie implementieren
  - Aufwand: hoch — nur wenn Test zeigt, dass kein fixer Winkel gut genug ist
  - Ansatz: dominante Kantenrichtung aus `path_d` ableiten → `mean_angle` aus `geometry.py` nutzen

---

### 🟢 4. Spätere Erweiterungen (kein Zeitdruck)

- **Test-Vergleichsansicht**: mehrere `form.json`-Datensätze nebeneinander auswerten
- **Engine-Anbindung**: Test-SVG direkt aus dem Formular in die Workbench schieben
- **Automatische Winkelberechnung** in `param_assigner.py`

---

## Aktueller Dateistatus

| Datei | Status | Anmerkung |
|-------|--------|-----------|
| `stitch_engine/decision_router.py` | ✅ V5 final | LIN_RUN_MIN=0.80, visuell bestätigt |
| `stitch_engine/param_assigner.py` | ✅ unverändert | angle_deg=0 (Satin), Winkel-Test ausstehend |
| `stitch_engine/classifier.py` | ✅ stabil | keine Änderungen seit V4 |
| `stitch_engine/geometry.py` | ✅ stabil | sw/compact/lin/mean_angle |
| `workbench.html` | ✅ V0.3 | Debug-Overlay, B×H editierbar, BBox-Fix |
| `server.py` | ✅ stabil | Port 2343, run/recompute Pipeline |
| `stitch_test_form.html` | ✅ neu | STITCH.TEST Formular |
| `server_upload.py` | ✅ neu | Upload-Backend Port 2344 |
| `test_start.sh` | ✅ neu | Startscript STITCH.TEST |
| `SATIN_WINKEL_TEST.md` | 🔴 offen | Winkel-Matrix noch leer |
| `satin_test_V_diagonal.svg` | ✅ bereit | Isolierter V-Buchstabe |
| `satin_test_O_kreisfoermig.svg` | ✅ bereit | Isolierter O-Buchstabe |
| `satin_test_R_komplex.svg` | ✅ bereit | Isolierter R-Buchstabe |

---

## Technische Referenz

### Einheiten-Überblick (wichtig!)

| Ort | Einheit | Erklärung |
|-----|---------|-----------|
| `path_d` im model.objects | **mm** | Ausgabe von `_normalize_path_d()` |
| `model.stitches[i][0/1]` | **0.1mm (Integer)** | Embroidery-Standard-Einheit |
| `model.bounding_box` | **0.1mm (Integer)** | Ditto |
| `stitch_params.width_mm` | **mm** | Satin-Breite |
| `stitch_params.pitch_mm` | **mm** | Stich-Abstand |

→ Für Canvas-Rendering: `tf.x(stitch_x)` erwartet 0.1mm-Wert
→ Für mm-Anzeige: stitch-Koordinaten ÷ 10

### Pipeline-Überblick

```
SVG
 ↓ svg_parser.py       → RawPath (Koordinaten, Farbe, stroke_width_mm)
 ↓ classifier.py       → StitchObject (type=fill/run/satin, path_d in mm)
 ↓ decision_router.py  → StitchObject (type überschrieben per sw/lin/n_contours)  ← V5
 ↓ param_assigner.py   → StitchObject (stitch_params: pitch, width, angle=0)
 ↓ sequencer.py        → SequenceEntry-Liste
 ↓ stitch_generator.py → StitchPoint-Liste [x, y, flag] in 0.1mm
 ↓ model_builder.py    → stitch.json dict
 ↓ validator.py        → ValidationResult
```

### Hilfreiche Diagnose-Befehle

```bash
cd ~/Documents/Claude/Projects/STITCH.ENGINE

# Routing-Tabelle (ohne Server)
python3 diag_routing.py voyager200.svg

# Vollständige Pipeline-Diagnose
python3 diag.py voyager200.svg

# Syntax-Check
python3 -m py_compile stitch_engine/decision_router.py && echo OK

# Port freiräumen falls Server hängt
lsof -ti:2343 | xargs kill -9   # Workbench
lsof -ti:2344 | xargs kill -9   # STITCH.TEST
```

### Decision Router V5 – Regelübersicht

```python
SW_RUN_MAX          = 0.6    # sw ≤ 0.6       → run   (sehr schmale Linie)
SW_SATIN_MAX        = 6.0    # sw ≥ 6.0       → fill  (große Fläche)
LIN_RUN_MIN         = 0.80   # lin ≥ 0.80     → run   (sehr linear)
SW_NARROW_MAX       = 1.5    # sw < 1.5 &
LIN_NARROW_MIN      = 0.35   # lin > 0.35     → run   (schmal + mäßig linear)
N_MULTICONTOUR_FILL = 5      # n_contours > 5 → fill  (Komposit-Pfad)
```

Priorität: Regel 1 (Multi-Kontur) → Regel 2 (sehr schmal) → Regel 3 (sehr linear) → Regel 4 (schmal+mäßig) → Regel 5 (Satin) → Regel 6 (Fill)

---

## Bekannte Eigenheiten

1. **Python-Cache:** Nach `.py`-Änderungen immer `__pycache__` leeren. `stitch_start.sh` macht das automatisch.
2. **Port-Belegung:** Beim Server-Neustart prüfen ob Port frei ist. Beide Startscripts machen das.
3. **Mount-Sync:** Claude-Sandbox-Edits kommen manchmal nicht sofort auf dem Mac an. Im Zweifelsfall in VS Code direkt bearbeiten.
4. **B×H-Skalierung in Workbench:** Nur `path_d` und `width_mm` werden skaliert. `pitch_mm` bleibt fix (ist materialabhängig, nicht designabhängig).
5. **Satin-Pfade:** Müssen offen sein (kein abschließendes `Z`). Das Z-Stripping passiert in `classifier.py` und `model_builder.py`.
