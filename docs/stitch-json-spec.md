# stitch.json – Datenmodell-Spezifikation V1

**Schema-Version:** 1.0.0  
**Format:** JSON, UTF-8, kein BOM  
**Letztes Update:** 2026-04-15

---

## Kritische Analyse des Vormodells

### Entfernte Felder – mit Begründung

| Feld | Grund |
|------|-------|
| `analysis` (gesamter Block) | Alle 7 Felder sind aus `objects` oder `stitches` ableitbar. `color_count` = `distinct(color_block_index).length`. `object_count` = `objects.length`. `dominant_colors` = Group by color, sort by area. `discarded_*` = Prozesslog, nicht Datenmodell. `has_overlapping_objects` = Status-Flag ohne Export-Relevanz. |
| `input.source_width_mm` / `source_height_mm` | Redundant mit `bounding_box`. Quelldatei-Abmessungen ≠ Stickflächen-Abmessungen. `bounding_box` ist die relevante Größe. |
| `objects[n].layer` | Ableitbar aus `type`: `fill` → 1, `satin`/`run` → 2. Reihenfolge wird durch `sequence` bestimmt, nicht durch dieses Feld. |
| `objects[n].geometry` (Sub-Block) | Sub-Block für ein einziges stickrelevantes Feld (`path_d`) ist Overhead. `is_closed`, `width_mm`, `length_mm`, `area_mm2` sind alle aus `path_d` berechenbar. Klassifizierung ist bereits in `type` gespeichert. |
| `stitch_params.underlay_density_mm` | V1-Fixwert, algorithmisch aus `underlay`-Typ und `pitch_mm` berechnet. Nicht konfigurierbar in V1. |
| `stitch_params.stitch_length_mm` | Aufgelöst in `pitch_mm` (unified field). Separates Null-Feld für nicht-applicable Typen ist Modell-Noise. |
| `sequence[n].color_hex` | In `objects[n].color_hex`. Join via `object_id` (1 Lookup). |
| `sequence[n].color_block_index` | In `objects[n].color_block_index`. |
| `sequence[n].is_first_in_block` | Ableitbar: `step == 0` ODER `objects[prev].color_block_index != objects[this].color_block_index`. |
| `sequence[n].is_last_in_block` | Ableitbar: nächster Step hat `is_color_change = true` ODER ist letzter Step. |
| `connection_to_next: "colorchange"` | War Typ-Vermischung: beschrieb ein Ereignis (Farbwechsel), kein Traversal. Farbwechsel wird durch `is_color_change` des Folge-Steps kodiert. Traversal vor Farbwechsel ist immer `"trim"`. |
| `connection_to_next: "end"` | Redundant: letzte Sequenz-Position ist durch `step == sequence.length - 1` bestimmbar. `"none"` ist präziser. |

**Ergebnis: 15 Felder entfernt. Verbleibende Pflichtfelder: 29.**

### Doppelte Logik – bereinigt

| Problem | Lösung |
|---------|--------|
| `color_hex` in `objects` UND `sequence` | Nur in `objects`. |
| `color_block_index` in `objects` UND `sequence` | Nur in `objects`. |
| `bounding_box` in Float-mm (analysis) und Stiche in Integer-0.1mm | `bounding_box` auf Top-Level, Einheit 0.1mm (Integer), identisch mit `stitches`. |
| `density_mm` (satin/fill) + `stitch_length_mm` (run) als zwei bedingte Felder | Unified als `pitch_mm`: für `run` = Stichlänge, für `satin`/`fill` = Zeilenabstand. |
| `is_first_in_block` + `is_last_in_block` + `is_color_change` beschreiben teilweise dasselbe | `is_color_change` bleibt (nicht trivial ableitbar ohne vorherigen Step). Rest entfernt. |

---

## Top-Level-Struktur

```json
{
  "version":      "1.0.0",
  "input":        { ... },
  "bounding_box": { ... },
  "objects":      [ ... ],
  "sequence":     [ ... ],
  "stitches":     [ ... ]
}
```

| Feld           | Typ      | Pflicht | Beschreibung |
|----------------|----------|---------|--------------|
| `version`      | `string` | ja      | Schema-Version. V1: immer `"1.0.0"`. |
| `input`        | `object` | ja      | Quelldatei-Metadaten und Vorverarbeitungs-Flags. |
| `bounding_box` | `object` | ja      | Ausdehnung der Stickerei in 0.1mm-Einheiten. |
| `objects`      | `array`  | ja      | Stich-Objekte mit Geometrie und Parametern. Min. 1 Element. |
| `sequence`     | `array`  | ja      | Geordnete Produktionsreihenfolge. `sequence.length == objects.length`. |
| `stitches`     | `array`  | ja      | Alle Stichpunkte als `[x, y, flag]`. In Produktionsreihenfolge. |

---

## Input-Block

```json
"input": {
  "source_filename":  "logo.svg",
  "source_format":    "svg",
  "vectorized":       false,
  "text_outlined":    false,
  "created_at":       "2026-04-15T12:00:00Z",
  "engine_version":   "1.0.0"
}
```

| Feld              | Typ       | Pflicht | Beschreibung |
|-------------------|-----------|---------|--------------|
| `source_filename` | `string`  | ja      | Dateiname inkl. Extension. Kein Pfad. Max. 255 Zeichen. |
| `source_format`   | `string`  | ja      | Enum: `"svg"` \| `"png"` \| `"eps"` \| `"ai"` \| `"pdf"`. |
| `vectorized`      | `boolean` | ja      | `true` wenn Raster-Input via Potrace vektorisiert wurde. |
| `text_outlined`   | `boolean` | ja      | `true` wenn Text-Elemente in Pfade konvertiert wurden. |
| `created_at`      | `string`  | ja      | ISO 8601 UTC. Format: `YYYY-MM-DDTHH:MM:SSZ`. |
| `engine_version`  | `string`  | ja      | Engine-Version im Format `MAJOR.MINOR.PATCH`. |

---

## Bounding-Box-Block

```json
"bounding_box": {
  "x_min": 0,
  "y_min": 0,
  "x_max": 1200,
  "y_max": 800
}
```

**Einheit:** Integer, 0.1mm. Identisch mit Stich-Koordinaten. Konvertierung: `wert / 10.0 = mm`.

| Feld    | Typ       | Pflicht | Bedingung |
|---------|-----------|---------|-----------|
| `x_min` | `integer` | ja      | ≥ 0 |
| `y_min` | `integer` | ja      | ≥ 0 |
| `x_max` | `integer` | ja      | > `x_min` |
| `y_max` | `integer` | ja      | > `y_min` |

Koordinatenursprung: links oben. X-Achse: nach rechts positiv. Y-Achse: nach unten positiv.

Verwendung: DST-Header-Felder `+X`, `-X`, `+Y`, `-Y` werden aus Stich-Deltas berechnet, nicht direkt aus `bounding_box`. `bounding_box` beschreibt die Designgröße, nicht den Maschinenverfahrweg.

---

## Objekt-Struktur

```json
"objects": [
  {
    "id":                  "obj_001",
    "type":                "satin",
    "color_hex":           "#E30613",
    "color_block_index":   0,
    "path_d":              "M 0.0 0.0 L 20.0 0.0 L 20.0 2.0 L 0.0 2.0 Z",
    "stitch_params": {
      "pitch_mm":              0.4,
      "angle_deg":             0,
      "underlay":              "centerline",
      "pull_compensation_mm":  0.2,
      "min_stitch_length_mm":  1.5,
      "max_stitch_length_mm":  2.5
    },
    "stitch_index_start":  0,
    "stitch_index_end":    203
  }
]
```

### Basis-Felder

| Feld                 | Typ       | Pflicht | Beschreibung |
|----------------------|-----------|---------|--------------|
| `id`                 | `string`  | ja      | Eindeutig innerhalb der Datei. Format: `"obj_"` + dreistellige Zahl, nullgepaddet. |
| `type`               | `string`  | ja      | Enum: `"satin"` \| `"fill"` \| `"run"`. |
| `color_hex`          | `string`  | ja      | Format: `#RRGGBB`, Großbuchstaben. |
| `color_block_index`  | `integer` | ja      | 0-basiert. Objekte gleicher Farbe tragen denselben Index. |
| `path_d`             | `string`  | ja      | SVG-Path (`d`-Attribut). Koordinaten in mm (Float). Nur absolute Befehle. Geometrie je nach `type` unterschiedlich: `run` = offene Polylinie (M, L); `satin` = offene Polylinie (M, L), kein Z, beschreibt Mittellinie (Spine); `fill` = geschlossenes Polygon (M, L, Z). |
| `stitch_index_start` | `integer` | ja      | Index des ersten Stichpunkts dieses Objekts in `stitches`. ≥ 0. Transition-Stiche (flags 4, 2, 1) am Ende eines Farbblocks gehören zum vorangehenden Objekt. |
| `stitch_index_end`   | `integer` | ja      | Index des letzten Stichpunkts (inklusiv), einschließlich etwaiger Transition-Flags (4, 2). ≥ `stitch_index_start`. |

### Stichparameter-Block

| Feld                   | Typ              | Pflicht           | Einheit | Beschreibung |
|------------------------|------------------|-------------------|---------|--------------|
| `pitch_mm`             | `number`         | ja                | mm      | Primärer Abstandsparameter. `run`: Stichlänge entlang Spine. `satin`: Abstand zwischen Kreuzstichen entlang Spine. `fill`: Abstand zwischen Füllzeilen. Float, > 0. |
| `angle_deg`            | `integer\|null`  | ja                | Grad    | Stichwinkel 0–179. `null` für `run` (Richtung folgt Spine-Tangente). `satin`: aus Spine-Tangente berechnet, gespeicherter Wert ist der am Startpunkt. `fill`: Default `45`. |
| `width_mm`             | `number\|null`   | ja                | mm      | Breite der Satin-Kolumne (Länge jedes Kreuzstichs ohne Pull-Kompensation). Gilt nur für `satin`. Wert > 0. `null` für `run` und `fill`. V1: konstant entlang des gesamten Spine. |
| `underlay`             | `string`         | ja                | –       | Enum: `"none"` \| `"centerline"` \| `"edge_walk"` \| `"edge_walk+grid"`. |
| `pull_compensation_mm` | `number`         | ja                | mm      | Verbreiterung pro Seite. V1: `0.2` für `satin`/`fill`. `0.0` für `run`. |
| `min_stitch_length_mm` | `number`         | ja                | mm      | V1: `1.5`. Kürzere Stiche werden zusammengeführt. |
| `max_stitch_length_mm` | `number`         | ja                | mm      | V1: `2.5`. Längere Stiche werden aufgeteilt. |

**Satin-Stichgenerations-Algorithmus (V1):**

Einzige Geometriequelle: `path_d` (Spine) + `width_mm` + `pull_compensation_mm`.

```
Für jede Schrittposition P entlang Spine im Abstand pitch_mm:
  1. Tangente t = normalize(P_next - P_prev)   // aus benachbarten Spine-Punkten
  2. Normale n = (-t.y, t.x)                   // senkrecht zur Tangente
  3. half = width_mm / 2 + pull_compensation_mm
  4. Stich von (P - n × half) nach (P + n × half)
```

Stichrichtung alterniert (Zigzag): gerade Schritte von (P - n×half) nach (P + n×half), ungerade umgekehrt. Dies erzeugt den klassischen Satinstich ohne Sprungstiche zwischen den Kreuzungen.

**Unterlegerstrategie nach Typ (V1-Fixwerte):**

| `type` | `underlay`          | `angle_deg`        | `width_mm` | `pull_compensation_mm` |
|--------|---------------------|--------------------|------------|------------------------|
| `run`  | `"none"`            | `null`             | `null`     | `0.0`                  |
| `satin`| `"centerline"`      | von Spine-Tangente | > 0        | `0.2`                  |
| `fill` | `"edge_walk+grid"`  | `45`               | `null`     | `0.2`                  |

**Unterlegerdichte (V1-Fixwerte, nicht im JSON gespeichert):**

| `underlay`         | Dichte |
|--------------------|--------|
| `"centerline"`     | 2.5 mm |
| `"edge_walk"`      | = `pitch_mm` des Objekts |
| `"grid"`           | 3 × `pitch_mm` des Objekts |
| `"edge_walk+grid"` | beide oben kombinierten Regeln |

### Index-Logik

`stitch_index_start` und `stitch_index_end` definieren den Slice von `stitches`, der zu diesem Objekt gehört.

- Alle Stiche von Index `stitch_index_start` bis `stitch_index_end` (inklusiv) gehören zu diesem Objekt.
- Objekte müssen `stitches` lückenlos und überlappungsfrei abdecken.
- D.h.: `obj[n].stitch_index_end + 1 == obj[n+1].stitch_index_start` für alle `n`.
- Leere Objekte (0 Stiche) sind ungültig. Jedes Objekt muss ≥ 1 Stich haben.

---

## Sequenz-Struktur

```json
"sequence": [
  {
    "step":                0,
    "object_id":           "obj_002",
    "is_color_change":     false,
    "connection_to_next":  "jump",
    "distance_to_next_mm": 5.4
  },
  {
    "step":                1,
    "object_id":           "obj_001",
    "is_color_change":     false,
    "connection_to_next":  "trim",
    "distance_to_next_mm": 18.2
  },
  {
    "step":                2,
    "object_id":           "obj_005",
    "is_color_change":     true,
    "connection_to_next":  "stitch",
    "distance_to_next_mm": 2.1
  },
  {
    "step":                3,
    "object_id":           "obj_003",
    "is_color_change":     false,
    "connection_to_next":  "none",
    "distance_to_next_mm": 0.0
  }
]
```

| Feld                  | Typ       | Pflicht | Beschreibung |
|-----------------------|-----------|---------|--------------|
| `step`                | `integer` | ja      | 0-basiert. Lückenlos aufsteigend. Identisch mit Array-Index. |
| `object_id`           | `string`  | ja      | Referenz auf `objects[n].id`. Muss existieren. |
| `is_color_change`     | `boolean` | ja      | `true` wenn vor diesem Objekt ein Farbwechsel stattfindet. Immer `false` bei `step == 0`. |
| `connection_to_next`  | `string`  | ja      | Enum: `"stitch"` \| `"jump"` \| `"trim"` \| `"none"`. Traversal-Typ zum Startpunkt des nächsten Objekts. |
| `distance_to_next_mm` | `number`  | ja      | Distanz in mm. Float. `0.0` wenn `connection_to_next == "none"`. |

**Traversal-Regeln:**

| `connection_to_next` | Bedingung | Resultierende Flags im Stich-Stream |
|----------------------|-----------|--------------------------------------|
| `"stitch"`           | Abstand ≤ 3.0 mm, gleicher Farbblock | Verbindungsstiche mit Flag `0` |
| `"jump"`             | Abstand 3.0–10.0 mm, gleicher Farbblock | Sprungstiche mit Flag `1` |
| `"trim"`             | Abstand > 10.0 mm ODER letztes Objekt im Farbblock | Flag `4`, dann Flag `1` bis Ziel |
| `"none"`             | Letztes Element der Sequenz | Direkt Flag `3` nach letztem Flag `0` |

Wenn `is_color_change == true`: das vorherige Objekt hat immer `connection_to_next = "trim"`. Nach dem Trim kommt Flag `2` im Stich-Stream. Nach Flag `2` kommt Flag `0` (erster Stich des neuen Farbblocks).

---

## Stich-Datenstruktur

`stitches` ist ein flaches Array aller Stichpunkte, in Produktionsreihenfolge. Format: Array von 3-Element-Arrays.

```json
"stitches": [
  [0,    10,  0],
  [25,   10,  0],
  [250,  10,  1],
  [251,  10,  0],
  [275,  10,  0],
  [275,  10,  4],
  [275,  10,  2],
  [275,  10,  0],
  [300,  15,  0],
  [300,  15,  3]
]
```

### Feld-Definitionen

| Index | Name   | Typ       | Einheit | Wertebereich | Beschreibung |
|-------|--------|-----------|---------|--------------|--------------|
| `[0]` | `x`    | `integer` | 0.1 mm  | 0 – 32767    | X-Koordinate ab Ursprung links oben. |
| `[1]` | `y`    | `integer` | 0.1 mm  | 0 – 32767    | Y-Koordinate ab Ursprung links oben. |
| `[2]` | `flag` | `integer` | –       | 0, 1, 2, 3, 4 | Stich-Flag. Siehe Tabelle unten. |

Konvertierung: `x_mm = x / 10.0`, `y_mm = y / 10.0`

Praktisches Maschinenlimit: x, y ≤ 4000 (= 400 mm). Werte bis 32767 sind strukturell valide, aber nur für Maschinen mit entsprechendem Verfahrweg.

### Flag-Definitionen

| Flag | Name           | Bedeutung | Vorgänger | Nachfolger |
|------|----------------|-----------|-----------|------------|
| `0`  | `STITCH`       | Normalstich. Nadel sticht durch Stoff. | beliebig | beliebig |
| `1`  | `JUMP`         | Sprungstich. Maschine verfährt ohne Stich. | beliebig | `0`, `1`, `2`, `4` |
| `2`  | `COLOR_CHANGE` | Farbwechsel. Maschine hält, Faden wird gewechselt. | `4` | `0` |
| `3`  | `END`          | Programmende. Maschine hält vollständig an. | `0` oder `4` | keiner. Muss letzter Eintrag sein. |
| `4`  | `TRIM`         | Fadenschnitt. | beliebig | `1` oder `0` |

**Keine weiteren Flags notwendig für V1.** DST-natives Encoding:
- Flag `0` → normales Stich-Byte
- Flag `1` → Bit 2 gesetzt
- Flag `2` → Bit 3 gesetzt (nach vorherigem Trim-Byte)
- Flag `3` → END-Marker `0x00 0x00 0xF3`
- Flag `4` → DST hat kein natives Trim. V1: Trim wird als definierte Jump-Sequenz kodiert (maschinenabhängig; Standard: 3 aufeinanderfolgende Jump-Bytes mit Nulldelta).

### Gültige Flag-Sequenzmuster

```
Normaler Verlauf:         ... 0 0 0 0 ...
Sprung (kurz):            ... 0 1 0 0 ...
Sprung (lang, > 12.1 mm): ... 0 1 1 1 0 ...      (mehrere 1er für Overflow-Handling)
Fadenschnitt + Neustart:  ... 0 4 1 0 0 ...
Farbwechsel:              ... 0 4 2 0 0 ...
Programmende:             ... 0 3              oder ... 0 4 3
```

---

## Validierungsregeln

### FATAL – Export wird abgebrochen

| ID    | Regel |
|-------|-------|
| V-01  | `version == "1.0.0"` |
| V-02  | Alle Pflichtfelder vorhanden (alle 29 definierten Felder) |
| V-03  | `sequence.length == objects.length` |
| V-04  | Alle `sequence[n].object_id`-Werte referenzieren existierende `objects[n].id` |
| V-05  | `sequence[n].step` ist lückenlos 0, 1, 2, ... ohne Duplikate |
| V-06  | `stitch_index_start` und `stitch_index_end` aller Objekte decken `stitches` vollständig ab: kein Gap, keine Überlappung, `obj[n].end + 1 == obj[n+1].start` |
| V-07  | `stitch_index_start <= stitch_index_end` für alle Objekte (min. 1 Stich pro Objekt) |
| V-08  | `stitches` ist nicht leer |
| V-09  | `stitches[0][2] == 0` (erster Stich ist STITCH) |
| V-10  | `stitches[last][2] == 3` (letzter Stich ist END) |
| V-11  | Flag `3` erscheint genau einmal, an letzter Position |
| V-12  | Flag `2` erscheint immer direkt nach Flag `4` |
| V-13  | Nach Flag `2` folgt direkt Flag `0` |
| V-14  | Alle `x`-Werte: `0 ≤ x ≤ 32767` |
| V-15  | Alle `y`-Werte: `0 ≤ y ≤ 32767` |
| V-16  | Alle Flag-Werte aus {0, 1, 2, 3, 4} |
| V-17  | Anzahl Flag `2` == Anzahl distinkter `color_block_index`-Werte in `objects` − 1 |
| V-18  | `bounding_box.x_max > bounding_box.x_min` |
| V-19  | `bounding_box.y_max > bounding_box.y_min` |
| V-20  | `stitch_params.pitch_mm > 0` für alle Objekte |

| V-21  | Wenn `type == "satin"`: `width_mm` ist nicht `null` UND `width_mm > 0` |
| V-22  | Wenn `type == "satin"`: `path_d` endet nicht mit `Z` und enthält kein `Z` (offene Polylinie) |
| V-23  | Wenn `type != "satin"`: `width_mm` ist `null` |

### WARNING – Export wird fortgesetzt, Warnung wird geloggt

| ID    | Regel |
|-------|-------|
| W-01  | `pitch_mm < 0.2` für ein beliebiges Objekt (Risiko: Materialschaden durch zu hohe Stichdichte) |
| W-02  | `x_max > 4000` ODER `y_max > 4000` in `bounding_box` (Risiko: Design überschreitet Standardmaschinenbereich von 400 mm) |

**23 Regeln gesamt (21 FATAL + 2 WARNING).**

---

## Pflichtfelder-Referenz (vollständig)

```
version
input.source_filename
input.source_format
input.vectorized
input.text_outlined
input.created_at
input.engine_version
bounding_box.x_min
bounding_box.y_min
bounding_box.x_max
bounding_box.y_max
objects[n].id
objects[n].type
objects[n].color_hex
objects[n].color_block_index
objects[n].path_d
objects[n].stitch_params.pitch_mm
objects[n].stitch_params.angle_deg
objects[n].stitch_params.width_mm
objects[n].stitch_params.underlay
objects[n].stitch_params.pull_compensation_mm
objects[n].stitch_params.min_stitch_length_mm
objects[n].stitch_params.max_stitch_length_mm
objects[n].stitch_index_start
objects[n].stitch_index_end
sequence[n].step
sequence[n].object_id
sequence[n].is_color_change
sequence[n].connection_to_next
sequence[n].distance_to_next_mm
stitches[n][0]
stitches[n][1]
stitches[n][2]
```

**33 Pflichtfelder.**  
Keine optionalen Felder in V1. Keine Reservierungen. Keine V2-Kommentare im Modell.

Hinweis zu `width_mm`: Das Feld ist für alle Objekte vorhanden. Wert für `satin`: Float > 0. Wert für `run` und `fill`: `null`. Dies ist kein optionales Feld – der explizite `null`-Wert ist Pflicht und wird durch V-22/V-23 validiert.
