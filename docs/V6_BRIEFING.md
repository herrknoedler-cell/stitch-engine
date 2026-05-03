# STITCH.ENGINE V6 — Briefing für morgen

**Stand:** 21. April 2026, abends — Handover-Dokument für den V6-Start.

---

## 1. Ausgangslage

### Was gestern/heute erreicht wurde (V5)

- Pipeline V5 läuft sauber: `parse → classify → route → assign → sequence → generate → build → validate`
- Routing für `voyager200.svg` formal korrekt: 5 RUN / 10 SATIN / 1 FILL
- Vier Pipeline-Integration-Bugs gefixt:
  - `apply_decision_logic()` wurde in `engine.py` nie aufgerufen
  - Router schrieb `obj.stitch_type` statt `obj.type` (Routing-Ergebnis wurde verworfen)
  - Router las Hints-Keys `stroke_width`/`linearity` statt `sw`/`lin`
  - `stroke_width_mm` wurde nicht propagiert → Validator blockte Satin
- Production: STITCH.ENGINE läuft unter `https://stitch.tun.zone/` (Hetzner, systemd + nginx + Let's Encrypt)

### Was heute Abend klar wurde

Das Routing ist formal richtig — die erzeugte Datei ist trotzdem nicht stickbar. Grund: `voyager200.svg` ist ein **Display-SVG** (Logo für Print/Web), kein **Embroidery-SVG**. Die Generatoren behandeln die Pfade naiv und erzeugen visuelles Chaos.

---

## 2. Diagnose: Warum der Screenshot Chaos zeigt

### Der Input

- VOYAGER-Buchstaben: geschlossene Outline-Pfade (Außen- + Innenkontur). Die Form wird per `fill` dargestellt, nicht per `stroke`. Keine Mittellinie, nur ein Umriss.
- Kompass (`obj_010`): ein `<path>` mit 35 Sub-Konturen (Ring, Strahlen, Sterne, Zacken, Pfeile — alles M…M…M…).
- N/W/S, Grundlinie, Unterstrich: ebenfalls filled Outline-Pfade.
- **Kein Objekt im SVG hat eine echte Embroidery-Topologie.**

### Was die aktuellen Generatoren daraus machen

- `satin_generator` legt Zickzack quer zur Pfadrichtung mit fester Breite an. Bei einer Buchstaben-Outline läuft er um die Außenkante — Ergebnis: ein 2.6 mm breiter Zickzack-Rahmen um das V, nicht durch den Stamm. Bei O/A/G mit Innenloch kommen Überkreuzungen dazu.
- `fill_generator` füllt alle 35 Kompass-Sub-Konturen gemeinsam mit parallelen Linien, ohne even-odd-Regel. Deshalb laufen Füllstiche kreuz und quer durch Strahlen und Zwischenräume.
- `run_generator` läuft Outlines als 1-px-Linie ab — bei `obj_015` (Grundlinie, 3.8 mm dick) ignoriert er die Breite und zeichnet nur eine dünne Linie.

### Die Kernerkenntnis

Das Routing ordnet Objekten einen Stichtyp zu. Aber **keine Entscheidung im Router kann einem Generator beibringen, was zwischen zwei Konturen ist.** Dafür fehlen die entsprechenden Generatoren.

---

## 3. V6-Scope (was gebaut werden muss)

### V6.1 — Column-Satin-Generator [MUSS, Kern von V6]

**Problem:** Buchstaben-Outlines brauchen Zickzack zwischen Außen- und Innenkontur, nicht entlang einer einzelnen Linie.

**Feature:** Neuer Generator, der Dual-Kontur-Pfade erkennt (Outline außen + innen) und Satin zwischen beiden rendert. Das ist der Standard in kommerzieller Stickerei-Software.

**Algorithmus (grob):**

1. Pfad an M-Commands in Sub-Konturen splitten.
2. Outer/Inner identifizieren (größte Bounding-Area = Outer).
3. Beide Konturen äquidistant samplen (gleiche Punktanzahl, z. B. proportional zur Länge).
4. Korrespondenz-Matching: Punkt `i` auf Outer ↔ Punkt `i` auf Inner (ggf. mit Offset-Suche per minimaler Gesamtdistanz).
5. Zickzack zwischen `(outer[i], inner[i], outer[i+1], inner[i+1])`.
6. Pitch = Abstand benachbarter Samples in Pfadrichtung.

**Integration:**

- Neuer Typ `column_satin` in `decision_router.py` zusätzlich zu `satin`.
- `assign_params` bekommt für `column_satin` eigene Parameter (pitch, density, underlay).
- `stitch_generator.py` dispatcht auf `column_satin_generator.py` (neue Datei).
- Routing-Regel: `satin` + `n_contours == 2` + beide closed → `column_satin`. Sonst bleibt es stroke-basiertes Satin (alter Generator als Fallback).

### V6.2 — Composite-Fill mit even-odd-Regel [MUSS]

**Problem:** Multi-Kontur-Pfade (Kompass, jede Schrift mit Löchern) werden derzeit flächenweise gefüllt, ohne Löcher zu respektieren.

**Feature:** Fill-Generator erkennt Sub-Konturen und respektiert SVG `even-odd` / `nonzero` winding rule.

**Algorithmus:**

1. Sub-Konturen wie bei V6.1 splitten.
2. Für jede Zeile der parallelen Fill-Linien: Scanline-Algorithmus, Schnittpunkte mit allen Sub-Konturen sammeln, nach `x` sortieren.
3. Even-odd: Linien-Segmente zwischen ungeraden/geraden Paaren zeichnen.
4. Ergebnis: saubere Füllung mit Löchern an den richtigen Stellen.

**Integration:** Drop-in-Replacement für `fill_generator.py`, sauber getrennt als `composite_fill_generator.py`, Router wählt ab `n_contours >= 2`.

### V6.3 — SVG-Sanity-Check / Preflight [SOLL]

**Problem:** Die Engine nimmt heute jedes SVG ohne Prüfung an. Wir wissen erst nach dem Rendern, dass es nicht stickbar ist.

**Feature:** Neues Modul `stitch_engine/svg_sanity.py`, das vor `parse_svg` läuft und einen Report liefert.

**Report-Struktur:**

```python
@dataclass
class SvgSanityReport:
    total_paths: int
    closed_outlines: int        # Buchstaben-Kandidaten
    composite_paths: int        # n_contours > 5
    stroke_paths: int           # echte Embroidery-Paths
    empty_fills: int            # fill=none, stroke=none
    verdict: str                # "embroidery-ready" | "needs-preprocessing" | "display-svg"
    warnings: List[str]
    recommendations: List[str]
```

**Verdict-Logik (erste Iteration):**

- `stroke_paths / total_paths > 0.7` → embroidery-ready
- `closed_outlines + composite_paths > total_paths / 2` → display-svg
- Sonst → needs-preprocessing

**Integration:** CLI-Flag `--sanity` für Preview, Workbench zeigt Report oben rechts, Engine warnt (aber blockt nicht) bei display-svg.

### V6.4 — Satin-Winkel aus Pfadrichtung [SOLL, kosmetisch]

**Problem:** Alle Satin-Stiche sind horizontal (`angle_deg=0`), auch bei schrägen Buchstabenstämmen.

**Feature:** Bei Column-Satin ist der Winkel automatisch aus der lokalen Pfad-Tangente bestimmt (immer senkrecht zur Mittelkurve). Bei klassischem Satin: Median-Winkel aus den ersten N Segmenten.

**Integration:** In `param_assigner.py` bei `type == column_satin` `angle_deg` als `None` setzen (= "use tangent"), Generator respektiert das.

### V6.5 — Centerline-Extraction [KANN, evtl. V7]

**Problem:** Einzel-Kontur-Outlines (ein "I", ein "|") haben keine zweite Kontur für Column-Satin.

**Feature:** Voronoi medial axis / Straight Skeleton, um aus einer Outline eine Mittellinie zu extrahieren. Daraus wird dann synthetisches Dual-Kontur erzeugt (Mittellinie ± halbe Wandstärke).

**Risiko:** Algorithmisch anspruchsvoll, viele Edge Cases (konkave Ecken, Verzweigungen bei Y/T/K). Kandidat für V7, außer ein kleines externes Modul (`scipy.spatial.Voronoi` oder `shapely`) reicht für einen 80%-Prototypen.

---

## 4. Konkrete Roadmap für morgen (Tag 1 V6)

| Schritt | Aufgabe | Zeit | Output |
|---|---|---|---|
| 1 | Test-SVG `embroidery_test.svg` bauen | 30 min | Isolierter Test-Input mit O, V, Stern mit Loch, Gerade |
| 2 | `column_satin_generator.py` Skelett + Matching-Algorithmus | 2 h | Grundgerüst, läuft durch Test-O |
| 3 | Router erweitern: `column_satin` als eigener Typ | 30 min | Routing-Tabelle erkennt Dual-Kontur |
| 4 | Visual-Validierung an `embroidery_test.svg` | 30 min | O zeigt Satin zwischen zwei Kreisen |
| 5 | `svg_sanity.py` + Workbench-Integration | 1 h | Report für `voyager200.svg` sagt "display-svg" |
| 6 | `voyager200.svg` mit V6.1 erneut durchjagen | 30 min | Buchstaben sollten jetzt gefüllt aussehen (Kompass noch nicht) |
| 7 | Commit + Deploy auf `stitch.tun.zone` | 30 min | V6.1 live |

**Gesamt Tag 1:** ~5.5 h, machbar.

V6.2 (Composite-Fill) käme an Tag 2 dran (2–3 h), dann ist der Kompass visuell auch sauber. V6.3/4 an Tag 3.

---

## 5. Test-Artefakte (Tag-1-Voraussetzung)

### `tests/embroidery_test.svg`

Minimales SVG mit 4 Elementen, jedes testet genau einen Codepfad:

```
1. O (zwei konzentrische Kreise r=20, r=17, Mittelpunkt 30,30)
   → soll als column_satin gerendert werden, Zickzack zwischen den Kreisen

2. V (zwei V-förmige Outlines mit 3 mm Offset)
   → column_satin, Zickzack im V-Stamm

3. Gerade Linie (x1=10,y1=80 bis x2=90,y2=80, stroke-width=3)
   → klassisches Satin (ein stroke, kein Dual)

4. Stern mit Loch (5-zackiger Stern, innen Kreis ausgespart)
   → composite_fill mit even-odd
```

### `tests/V6_routing_reference.json`

Erwartete Router-Ausgabe für `embroidery_test.svg`:

```json
{
  "obj_001": "column_satin",
  "obj_002": "column_satin",
  "obj_003": "satin",
  "obj_004": "composite_fill"
}
```

### `tests/visual_check_V6.md`

Checkliste für visuelle Validierung:

- Test-O: Ring aus Satin-Stichen zwischen den beiden Kreisen, kein Chaos in der Mitte
- Test-V: Satin-Füllung im V-Stamm, Winkel senkrecht zur lokalen Tangente
- Test-Linie: sauberer Satin-Stab, horizontal
- Test-Stern: Stern gefüllt, Innenkreis leer
- `voyager200.svg`: VOYAGER-Buchstaben jetzt gefüllt (Kompass noch chaotisch ist OK bis V6.2)

---

## 6. Architektur-Änderungen V6

### Neue Dateien

- `stitch_engine/column_satin_generator.py` (V6.1)
- `stitch_engine/composite_fill_generator.py` (V6.2)
- `stitch_engine/svg_sanity.py` (V6.3)
- `tests/embroidery_test.svg`, `tests/V6_routing_reference.json`

### Geänderte Dateien

- `stitch_engine/decision_router.py` — neuer Typ `column_satin`, Routing-Regel für Dual-Kontur-Erkennung
- `stitch_engine/param_assigner.py` — Parameter-Profile für `column_satin` und `composite_fill`
- `stitch_engine/stitch_generator.py` — Dispatch-Tabelle erweitern
- `stitch_engine/model_builder.py` — Schema-Erweiterung um `column_satin`-Felder
- `stitch_engine/engine.py` — optional: `svg_sanity` als ersten Schritt vor `parse_svg`
- `server.py` — Workbench zeigt Sanity-Report in der Sidebar

### Rückwärtskompatibilität

Alte Pipeline bleibt als Fallback — wenn ein Objekt nicht Dual-Kontur ist, greift der alte `satin_generator`. Bestehende SVGs, die heute schon funktionieren, werden nicht gebrochen.

---

## 7. Risiken & offene Fragen

### Risiken

- **Outer/Inner-Identifikation bei konkaven Shapes** (Innenraum eines C, E, U): Nicht zwei Konturen mit klarer Hülle, sondern eine komplexe Form. Erste Iteration: nur behandeln, wenn genau 2 Sub-Konturen und eine in der anderen → sonst Fallback.
- **Matching bei unterschiedlichen Konturlängen** (O ist symmetrisch, Ö hat Umlautpunkte zusätzlich): Nur den Main-Path matchen, Extras separat routen.
- **Performance Composite-Fill:** Scanline bei 35 Sub-Konturen ist O(n·m) — bei Kompass mit `sw=0.4 mm` und 50×30 mm Fläche = viele Scanlines. Benchmarken, ggf. Numpy-Vektorisierung.

### Fragen an dich

- **Satin-Breite beim Column-Satin:** Aus `sw` übernehmen (wie heute) oder aus Abstand Outer ↔ Inner automatisch berechnen? Zweites wäre robuster, aber ignoriert manuelle Overrides.
- **DST-Export testen:** Vor oder nach V6? Vorher hätten wir eine Baseline (wie sieht eine V5-Datei auf der Maschine aus?), nachher sparen wir einen Upload-Durchgang.
- **`svg_sanity`:** warnen oder blocken? Beim Verdict `display-svg` die Engine abbrechen lassen, oder nur warnen und trotzdem rendern? Mein Vorschlag: nur warnen, weil man einen Quick-Preview will.
- **Mount-Sync-Problem:** Erst lösen oder in V6 erstmal ignorieren und weiter manuell patchen? Hält dich vermutlich 10 min pro Tag auf, Fix könnte 1–2 h kosten.

---

## 8. Nicht-Ziele V6

Damit der Scope nicht explodiert — das sind keine V6-Themen:

- Voronoi-Centerline-Extraction (V7)
- Auto-Pfad-Reparatur (broken SVGs fixen)
- Interaktive Workbench-Editierbarkeit (Pfade im Browser umbauen)
- Auth / Monitoring für `stitch.tun.zone`
- Plugin-Architektur für Custom-Generatoren

---

## 9. Start-Befehl für morgen

```bash
cd ~/Documents/Claude/Projects/STITCH.ENGINE
git checkout -b v6-column-satin
# Schritt 1: Test-SVG bauen
mkdir -p tests
# [embroidery_test.svg manuell in Illustrator oder via Python/svgwrite]
# Schritt 2: Generator-Skelett
touch stitch_engine/column_satin_generator.py
# Los gehts.
```

**Hinweis:** Nach der Migration vom 3. Mai 2026 hat sich der Pfad geändert auf `~/code/stitch-engine`, der Branch `v6-column-satin` ist bereits angelegt und gepusht.

**Erstes Erfolgs-Kriterium (Ende Tag 1):** Der Test-O in `embroidery_test.svg` zeigt in der Workbench einen sauberen Satin-Ring zwischen den beiden Kreisen. Wenn das steht, ist V6.1 grundsätzlich bewiesen und der Rest ist Anwenden desselben Prinzips auf komplexere Formen.

---

## Motto für V6

**Nicht mehr Regeln im Router, sondern bessere Generatoren.**

Das Routing ist gut genug — die Engine muss lernen, mit Embroidery-Topologie umzugehen.
