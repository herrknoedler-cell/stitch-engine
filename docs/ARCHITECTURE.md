# STITCH.ENGINE · Architektur

> SVG rein, Stick-Maschinen-Code raus.

Eine acht-stufige Pipeline. Jede Stufe ist ein Modul in `stitch_engine/`,
jede Stufe schreibt strukturierte Felder ans `StitchObject` (oder verwandte
Modelle aus `models.py`). Pipeline-Inspektion ist trivial: `diag.py` und
`diag_routing.py` zeigen den State pro Stufe.

---

## Pipeline-Diagramm

```
SVG Input
    │
    ▼
┌─────────────┐
│  parse      │  stitch_engine/svg_parser.py
└──────┬──────┘  → RawPath-Liste (Koordinaten, Farbe, stroke_width_mm)
       │
       ▼
┌─────────────┐
│  classify   │  stitch_engine/classifier.py
└──────┬──────┘  → StitchObject (Geometrie-Features: linearity,
       │           compactness, n_contours, …)
       ▼
┌─────────────┐
│  route      │  stitch_engine/decision_router.py
└──────┬──────┘  → obj.type ∈ {satin, fill, run} (nach sw + lin)
       │
       ▼
┌─────────────┐
│  assign     │  stitch_engine/param_assigner.py
└──────┬──────┘  → StitchParams (density, angle, underlay-Strategie, …)
       │
       ▼
┌─────────────┐
│  sequence   │  stitch_engine/sequencer.py
└──────┬──────┘  → Reihenfolge der Objekte für den Stickvorgang
       │           (Farb-Wechsel minimieren, Jump-Distanzen optimieren)
       ▼
┌─────────────┐
│  generate   │  stitch_engine/stitch_generator.py
└──────┬──────┘  → Stitches: (x, y, color, jump-flag)
       │
       ▼
┌─────────────┐
│  build      │  stitch_engine/model_builder.py
└──────┬──────┘  → StitchModel (SequenceEntry-Liste, JSON-serialisierbar)
       │
       ▼
┌─────────────┐
│  validate   │  stitch_engine/validator.py
└──────┬──────┘  → Sanity-Checks (Density-Range, Stitch-Length-Plausibilität)
       │
       ▼
StitchModel (stitch.v1-Format, siehe docs/stitch-json-spec.md)
       │
       ▼
┌─────────────┐
│ translate   │  stitch_engine/translator/to_dst.py (+ andere Formate)
└─────────────┘  → .dst / .pes / .exp / .vp3 — Stick-Maschinen-Code
```

Die acht Pipeline-Stufen werden in `server.py` linear aufgerufen:

```python
from stitch_engine.svg_parser       import parse_svg
from stitch_engine.classifier       import classify_objects
from stitch_engine.decision_router  import apply_decision_logic
from stitch_engine.param_assigner   import assign_params
from stitch_engine.sequencer        import sequence_objects
from stitch_engine.stitch_generator import generate_stitches
from stitch_engine.model_builder    import build_model
from stitch_engine.validator        import validate
from stitch_engine.translator.to_dst import translate as translate_dst
```

`translate_dst` ist der erste von mehreren Format-Übersetzern in
`stitch_engine/translator/`. Format-Erweiterung = neues Translator-Modul,
nicht Pipeline-Änderung.

---

## Modul-Verantwortlichkeiten

| Stufe | Modul | Liest aus Object | Schreibt ans Object |
|---|---|---|---|
| parse | `svg_parser.py` | (SVG-String) | `coords`, `color`, `stroke_width_mm` |
| classify | `classifier.py` | `coords` | `linearity`, `compactness`, `n_contours`, `bounding_box`, … |
| route | `decision_router.py` | `stroke_width_mm` (sw), `linearity` (lin) | `type` ∈ {satin, fill, run} |
| assign | `param_assigner.py` | `type`, geometry | `stitch_params` (density, angle, underlay) |
| sequence | `sequencer.py` | `color`, `bounding_box` | `sequence_index` |
| generate | `stitch_generator.py` | `coords`, `stitch_params` | `stitches` (x, y, color, jump) |
| build | `model_builder.py` | `stitches`, `sequence_index` | StitchModel-Aggregat |
| validate | `validator.py` | StitchModel | (raise on invalid) |

Hilfs-Module:

| Modul | Zweck |
|---|---|
| `models.py` | Datenklassen — `StitchObject`, `StitchParams`, `SequenceEntry`, `StitchModel` |
| `geometry.py` | Polygon- und Path-Berechnungen — Length, Centroid, Linearity, Bounding-Box |
| `corrections.py` | User-driven Param-Overrides für die Workbench-Edit-Funktion |
| `engine.py` | Re-compute-Pipeline für inkrementelle Änderungen aus der Workbench |
| `writer.py` | StitchModel → JSON-Datei |

---

## Stack-Entscheidung: raw `http.server` statt FastAPI / Flask

`server.py` baut auf `http.server.BaseHTTPRequestHandler` aus der stdlib.
**Bewusst, nicht versehentlich.** Begründung:

- **Kein dependency-Layer.** Die Pipeline ist ein PCM-Tool, kein Web-
  Service-Framework-Use-Case. FastAPI/Flask würden Async/Routing/Pydantic-
  Validierung mitbringen, die wir nicht brauchen.
- **System-Python ohne venv.** Solange wir keine externen Pakete ziehen,
  läuft die Engine auf jedem Linux-System mit Python 3.10+. Das ist Teil
  der "stuf'-für-Stuf' inspizierbar"-Philosophie — nichts Verstecktes,
  nichts zu installieren, kein dependency-conflict-Risiko.
- **Endpoints sind 4.** GET `/`, GET `/health`, plus drei POSTs für die
  Pipeline-Aufrufe. Kein REST-API-Generator nötig.
- **Tradeoffs**: weniger ergonomisch beim Schreiben (manuelles JSON-
  Encoding, manuelles CORS, kein DI-Container). Akzeptiert.

Falls eine spätere Version (V7+) mehr Endpoints / mehr Routing-Logik
braucht, ist das Migration-Material — kein Bug. Die `BaseHTTPRequestHandler`-
Logik wäre dann nicht mehr angemessen.

---

## Field-Naming-Disziplin

> Module schreiben nur ins Object. Felder werden gelesen, geschrieben,
> nie überraschend umbenannt.

V5 hatte vier Pipeline-Integrations-Bugs (siehe
[`tech-debt.md`](tech-debt.md) — alle gefixt), die alle in derselben
Familie waren: **Field-Naming-Mismatches** zwischen Stufen.

Pattern, das geholfen hat:

1. **Vor jedem Refactor**: grep alle Stufen nach den geänderten Feld-
   Namen. Schreibt eine Stufe `obj.foo`, lesen alle anderen Stufen
   wirklich `obj.foo` (nicht `obj.foo_v2`)?
2. **Diagnostik-Tools** (`tests/diag.py`, `tests/diag_routing.py`)
   dumpen den State pro Object pro Stufe — Field-Mismatches werden
   bei Run sichtbar.
3. **Nicht eine Stufe isoliert testen**: ein Stufen-Refactor muss durch
   die ganze Pipeline gehen. `tests/e2e_test.py` ist der Standard-
   Regressions-Lauf.

---

## Versions-Sequenz

| Version | Status | Branch / Tag | Highlights |
|---|---|---|---|
| **V5** | stable | `main`, Tag `v5.0` | Acht-Stufen-Pipeline, Workbench-UI mit Edit + Re-compute, vier V5-Integrations-Bugs gefixt |
| **V6** | in development | `v6-column-satin` | **Column-Satin-Generator** als V6.1 — verbessertes Satin-Routing für komplexe Buchstaben-Innenflächen |
| **V7** | TBA | — | offen |

V6-Briefing: [`V6_BRIEFING.md`](V6_BRIEFING.md).

---

## Diagramm-Quelle für künftige Updates

Die obige ASCII-Pipeline kann mit jedem neuen Modul erweitert werden.
**Wichtig**: nicht in der Mitte einfügen — die Reihenfolge ist topologisch
sortiert. Neue Stufen kommen an die richtige Stelle (vor oder nach einer
bestehenden Stufe), und das Modul bekommt eine eigene `.py`-Datei in
`stitch_engine/`.

Bei Format-Erweiterung (nicht Pipeline-Erweiterung): neuer Translator-
Modul in `stitch_engine/translator/`, in `server.py` als zusätzlicher
Import + neuer Export-Endpoint registrieren.
