# STITCH.ENGINE – Konvertierungs-Engine: Technische Pipeline

**Status:** In Arbeit  
**Format-Entscheidung (Final):** Internes Masterformat = `stitch.json` · Primärer Export = DST  
**Letztes Update:** 2026-04-15

---

## Übersicht

```
Logo-Datei (SVG / PNG / EPS)
    │
    ▼
[A] Input-Normalisierung
    │  → normalisiertes SVG (Koordinatensystem, Farben, Pfadstruktur)
    ▼
[B] Geometrie-Vereinfachung
    │  → vereinfachtes SVG (stickbare Geometrien, keine Submillimeter-Details)
    ▼
[C] Segmentierung
    │  → Objekt-Liste mit Typ-Annotation (Linie / Fläche / Kontur)
    ▼
[D] Stichlogik
    │  → parametrisierte Stich-Objekte (Typ, Dichte, Winkel, Unterleger)
    ▼
[E] Sequenzierung
    │  → geordnete Stich-Sequenz (Farb-Reihenfolge, Sprungstich-Optimierung)
    ▼
[F] Export-Vorbereitung → stitch.json
    │  → maschinenunabhängige Stichpunkt-Darstellung
    ▼
[G] DST-Export
       → binäre .dst-Datei
```

---

## Phase A – Input-Normalisierung

**Ziel:** Einheitliches, sauberes SVG als Basis für alle Folge-Phasen.

**Input:** Beliebige Logo-Datei (SVG, PNG, AI, EPS, PDF)

**Output:** Normalisiertes SVG  
- Koordinatensystem: Ursprung links oben, Einheit mm  
- Farbmodell: RGB-Hex (#RRGGBB), keine Gradienten  
- Pfade: nur `<path>`, `<rect>`, `<circle>` → alle in `<path>` konvertiert  
- Metadaten, Clipping-Pfade, Layer-Strukturen: entfernt

**Verarbeitungsschritte:**
1. Format-Detektion (MIME / Extension)
2. Rasterbilder → Vektorisierung via Potrace (Bitmaps → SVG-Pfade)
3. SVG-Bereinigung: Elemente normalisieren, viewBox auf physische Maße setzen
4. Farbprofile auf RGB reduzieren (kein CMYK, keine Transparenz)
5. Transformationen (rotate, translate, scale) auf absolute Koordinaten auflösen

**Zentrale Entscheidungen:**
- Schwellenwert für Vektorisierung (Rasterbilder): `threshold = 128` (Graustufe)
- Ziel-Auflösung für Rasterkonvertierung: 300 dpi vor Vektorisierung
- Mindestgröße eines Pfades nach Normalisierung: 0.5 mm (kleinere Pfade verwerfen)

**Risiken / Fehlerquellen:**
- Rasterbilder mit geringem Kontrast → schlechte Vektorisierung → manuelle Nachbesserung nötig
- Gradienten sind nicht stickbar → werden auf nächste Volltonfarbe quantisiert
- AI/EPS mit proprietären Elementen → Parser-Fehler möglich

---

## Phase B – Geometrie-Vereinfachung

**Ziel:** Stickbare Geometrie erzeugen – keine zu feinen Linien, keine Sub-Millimeter-Details, keine für Stickmaschinen irrelevanten Kurven.

**Input:** Normalisiertes SVG (Phase A)

**Output:** Vereinfachtes SVG  
- Pfade mit reduzierter Knotenzahl (Stickmaschinen brauchen keine Bézier-Präzision)  
- Keine Elemente unter 1 mm Ausdehnung  
- Offene Pfade geschlossen, wenn Endpunkte < 0.3 mm auseinander

**Verarbeitungsschritte:**
1. Douglas-Peucker-Vereinfachung auf alle Pfade (`epsilon = 0.3 mm`)
2. Elemente unter Mindestgröße (< 1 mm Breite oder Höhe) verwerfen → Protokoll
3. Kurven in Polygone interpolieren (Schrittweite: 0.2 mm)
4. Offene Pfade schließen, wenn Lücke < 0.3 mm
5. Innen-Konturen (Löcher) explizit markieren (Winding Rule: `evenodd`)

**Zentrale Entscheidungen:**
- `epsilon = 0.3 mm`: ausreichend für Stickpräzision, erhält Logo-Identität
- Mindestgröße `1 mm`: unter dieser Grenze ist keine saubere Stickung möglich
- Polygonschrittweite `0.2 mm`: entspricht der Auflösung moderner Stickmaschinen

**Risiken / Fehlerquellen:**
- Zu großes epsilon zerstört charakteristische Logo-Details (z.B. Schriftzüge)
- Innen-Konturen falsch erkannt → Löcher werden als Füllstich überdeckt
- Sehr feine Linien (< 0.8 mm) können nach Vereinfachung verschwinden → Warnung ausgeben

---

## Phase C – Segmentierung in Objekte

**Ziel:** Pfade semantisch in stickbare Objekte mit eindeutigem Typ klassifizieren.

**Input:** Vereinfachtes SVG (Phase B)

**Output:** Strukturierte Objekt-Liste  
```json
[
  { "id": "obj_01", "type": "satin", "color": "#1A1A1A", "path": [...], "width_mm": 2.5 },
  { "id": "obj_02", "type": "fill",   "color": "#E30613", "path": [...], "area_mm2": 45.3 },
  ...
]
```

**Verarbeitungsschritte:**
1. Pfade nach Füllfarbe gruppieren (gleiche Farbe = potenziell gleicher Farbblock)
2. Pro Pfad: effektive Breite berechnen (Bounding-Box Schmalseite)
3. Typ-Klassifikation:
   - Breite < 3 mm → `satin` (Satinstich oder Laufstich je nach Breite)
   - Breite ≥ 3 mm → `fill` (Füllstich)
   - Offene Pfade ohne Fläche → `run` (Laufstich / Kontur)
4. Überlappungsanalyse: überlappende Objekte bekommen Priorität (unteres Objekt zuerst)
5. Außenkontur vs. Innenkontur markieren

**Zentrale Entscheidungen:**
- Schwellenwert Satin/Füll: `3 mm` – darunter ist ein Füllstich technisch problematisch
- Satinstich-Grenze oben: `7 mm` – darüber wird Satin unbrauchbar (Faden-Pull), Fallback → Füllstich
- Farbgruppiering: Toleranz `ΔE < 5` im Lab-Farbraum (kleine Farbabweichungen zusammenführen)

**Risiken / Fehlerquellen:**
- Breiten-Berechnung über Bounding-Box ungenau bei diagonalen Pfaden → Typ-Fehler möglich
- Farbtoleranz-Schwelle falsch → zu viele oder zu wenige Farbblöcke
- Komplexe Logo-Strukturen mit vielen Überlappungen → Prioritäts-Konflikte

---

## Phase D – Stichlogik

**Ziel:** Für jedes Objekt vollständige Stichparameter definieren: Typ, Dichte, Richtung, Unterleger.

**Input:** Objekt-Liste mit Typ-Annotation (Phase C)

**Output:** Parametrisierte Stich-Objekte  
```json
{
  "id": "obj_01",
  "type": "satin",
  "params": {
    "density_mm": 0.4,
    "angle_deg": 45,
    "underlay": "centerline",
    "pull_compensation_mm": 0.2
  }
}
```

**Verarbeitungsschritte pro Objekt-Typ:**

**Laufstich (`run`):**
- Stichlänge: `2.5 mm` (Standard), `1.5 mm` für Kurven mit Radius < 3 mm
- Kein Unterleger

**Satinstich (`satin`):**
- Stichwinkel = Tangente des Pfades (automatisch berechnet)
- Dichte: `0.4 mm` (Abstand zwischen parallelen Stichen)
- Unterleger: Centerline Walk (1 Laufstich entlang der Mittellinie, Dichte `2.5 mm`)
- Pull-Kompensation: `+0.2 mm` pro Seite (Materialzug ausgleichen)
- Grenzfall > 7 mm Breite → Downgrade auf Füllstich mit automatischer Warnung

**Füllstich (`fill`):**
- Füllwinkel: `45°` (Default), konfigurierbar pro Farbblock
- Dichte: `0.45 mm`
- Muster: Zick-Zack (alternierend pro Reihe, 50% Versatz)
- Unterleger: Edge Walk (Kontur-Laufstich) + Grid (90° zum Füllwinkel, `3× Stichdichte`)
- Minimale Füllgröße: `4 mm²` – kleinere Flächen als Satinstich behandeln

**Zentrale Entscheidungen:**
- Dichte `0.4–0.45 mm`: Standard für mittelschwere Stoffe (Poloshirt, Jacke)
- Unterleger immer aktiv: ohne Unterleger Materialverzug bei Füllflächen
- Pull-Kompensation immer `+0.2 mm`: empirischer Richtwert, wird durch Feedback-Loop angepasst

**Risiken / Fehlerquellen:**
- Falsch berechneter Stichwinkel → optisch unruhige Satinstiche
- Zu hohe Dichte bei feinem Material → Nadeldichte beschädigt Stoff
- Unterleger bei sehr kleinen Objekten erhöht Fadendichte → Materialaufwurf

---

## Phase E – Sequenzierung

**Ziel:** Optimale Reihenfolge der Stich-Objekte: minimale Sprungstiche, korrekte Schichtung, minimale Farbwechsel.

**Input:** Parametrisierte Stich-Objekte (Phase D)

**Output:** Geordnete Stich-Sequenz  
```json
[
  { "ref": "obj_04", "connection_to_next": "jump" },
  { "ref": "obj_02", "connection_to_next": "trim" },
  { "ref": "obj_01", "connection_to_next": "colorchange" },
  ...
]
```

**Verarbeitungsschritte:**
1. **Schicht-Sortierung:** Unterleger → Füllstiche → Satinstiche → Laufstiche/Konturen
2. **Farbblock-Bildung:** Objekte gleicher Farbe zusammenfassen (Farbwechsel-Minimierung)
3. **Pfad-Optimierung innerhalb eines Farbblocks:** Nearest-Neighbor-Algorithmus (Startpunkt = Endpunkt des vorherigen Objekts)
4. **Verbindungsstich-Entscheidung:**  
   - Entfernung zum nächsten Objekt ≤ `3 mm` → Verbindungsstich (kein Sprung, kein Fadenschnitt)  
   - Entfernung `3–10 mm` → Sprungstich mit Fadenschnitt-Flag  
   - Entfernung > `10 mm` → Fadenschnitt + Neustart
5. **Farbwechsel-Marker** zwischen Farbblöcken einfügen

**Zentrale Entscheidungen:**
- Schwellenwert Verbindungsstich: `3 mm` (Maschinenwert, darunter ist Sprung sichtbar)
- Nearest-Neighbor statt globalem Optimum: ausreichend für V1, recheneffizient
- Schicht-Reihenfolge fix: Unterleger zuerst ist Produktionsstandard

**Risiken / Fehlerquellen:**
- Nearest-Neighbor erzeugt lokal optimale, global suboptimale Sequenz
- Falsche Schicht-Reihenfolge → obere Schicht überdeckt nicht vollständig
- Zu viele Farbwechsel bei ähnlichen Farben (Toleranz-Fehler aus Phase C)

---

## Phase F – Export-Vorbereitung → stitch.json

**Ziel:** Maschinenunabhängige, vollständige Darstellung aller Stichpunkte als internes Masterformat.

**Input:** Geordnete Stich-Sequenz (Phase E)

**Output:** `stitch.json`

**Schema:**
```json
{
  "meta": {
    "source_file": "logo.svg",
    "created_at": "2026-04-15T12:00:00Z",
    "dimensions_mm": { "width": 80.0, "height": 60.0 },
    "stitch_count": 4821,
    "color_count": 3,
    "estimated_runtime_min": 12
  },
  "colorblocks": [
    {
      "index": 0,
      "color_hex": "#1A1A1A",
      "thread_id": null,
      "stitch_count": 1204,
      "stitches": [
        [1250, 800, 0],
        [1252, 803, 0],
        [1890, 1200, 1],
        ...
      ]
    }
  ]
}
```

**Stich-Flag-Werte:**
| Flag | Bedeutung |
|------|-----------|
| `0`  | Normalstich |
| `1`  | Sprungstich |
| `2`  | Farbwechsel |
| `3`  | Stop / Ende |
| `4`  | Fadenschnitt |

**Koordinaten:** Integer, Einheit `0.1 mm` (= 1 DST-Unit)  
Beispiel: `x = 1250` → `125.0 mm` ab Ursprung

**Verarbeitungsschritte:**
1. Stichpunkte aus Pfaden interpolieren (entsprechend Stichdichte Phase D)
2. Alle Koordinaten in 0.1-mm-Units konvertieren und runden
3. Flags aus Sequenzierungs-Daten (Phase E) zuweisen
4. Metadaten berechnen (Stichdichte, Abmessungen, Farbzahl)
5. JSON serialisieren und validieren (Schema-Check)

**Zentrale Entscheidungen:**
- Auflösung `0.1 mm` = DST-Standard → kein Konvertierungsverlust beim Export
- `thread_id = null` in V1: Thread-Matching kommt in V2
- Alle Informationen in `stitch.json` vollständig → DST-Export braucht kein separates Kontextwissen

**Risiken / Fehlerquellen:**
- Rundungsfehler bei Koordinatenkonvertierung akkumulieren sich → max. 0.05 mm Abweichung akzeptabel
- Sehr hohe Stichdichte → JSON-Dateigröße > 50 MB → Performance-Problem bei Parse
- Inkonsistente Flag-Sequenz (z.B. Farbwechsel ohne vorherigen Stop) → DST-Fehler

---

## Phase G – DST-Export

**Ziel:** Valide, maschinell lesbare Tajima DST-Datei aus `stitch.json` erzeugen.

**Input:** `stitch.json` (Phase F)

**Output:** `output.dst` (binäre Datei, Tajima DST-Format)

**DST-Dateistruktur:**
- Header: 512 Bytes (ASCII, Fixed-Format)
- Datenteil: 3 Bytes pro Stich (relatives Delta + Flag-Bits)

**Header-Felder (Pflicht für V1):**
```
LA:  <Dateiname ohne Extension, max 16 Zeichen>
ST:  <Stichdichte (Integer)>
CO:  <Anzahl Farbwechsel>
+X:  <maximaler X-Delta in positiver Richtung>
-X:  <maximaler X-Delta in negativer Richtung>
+Y:  <maximaler Y-Delta in positiver Richtung>
-Y:  <maximaler Y-Delta in negativer Richtung>
AX:  <Endposition X relativ zu Startposition>
AY:  <Endposition Y relativ zu Startposition>
MX:  0
MY:  0
PD:  ******
```

**Byte-Encoding pro Stich (3 Bytes):**
- Delta X und Y jeweils als relative Werte in 0.1-mm-Units
- Max. Delta pro Stich: `±121 Units` (= ±12.1 mm)
- Für größere Abstände: Sprungstich-Sequenz einfügen (mehrere 3-Byte-Blöcke mit JUMP-Flag)
- Flag-Bits: Bit 0–1 = Y-Vorzeichen, Bit 2 = Jump, Bit 3 = Color Change, Bit 6–7 immer gesetzt (DST-Sync)

**Verarbeitungsschritte:**
1. Header aus `stitch.json`-Metadaten befüllen
2. Absolute Koordinaten in relative Deltas konvertieren (Δx = x_n - x_{n-1})
3. Delta-Overflow-Prüfung: Δ > 121 → Aufteilung in Sprungstich-Subsequenzen
4. Bytes kodieren (DST-Bit-Encoding)
5. END-Marker schreiben: `0x00 0x00 0xF3`
6. Datei validieren: Header-Prüfung, Byte-Count, END-Marker vorhanden

**Zentrale Entscheidungen:**
- Maschinen-ID im Header (`LA`): Dateiname ohne Erweiterung (max. 16 Zeichen, ASCII)
- Delta-Overflow-Strategie: Sprungstich-Einfügung (keine Fehlermeldung, automatisch aufgelöst)
- Validierung vor Ausgabe: DST ohne gültigen END-Marker → Datei wird nicht geschrieben

**Risiken / Fehlerquellen:**
- Falsches Bit-Encoding → Datei nicht lesbar auf Maschine
- Delta-Overflow nicht korrekt aufgelöst → Maschinenfehler / Absturz
- Header-Felder falsch berechnet (insbesondere `+X/-X/+Y/-Y`) → Maschine zentriert falsch
- Farbwechsel-Count im Header stimmt nicht mit Daten überein → Maschinen-Warnung

---

## Entscheidungen (Final, V1)

| ID | Entscheidung | Begründung |
|----|-------------|------------|
| Q-01 | Vektorisierung: **Potrace**. SVG bleibt bevorzugtes Input-Format. | Stabil, schnell, keine Multi-Library-Architektur. |
| Q-02 | Text: **immer in Pfade konvertieren (Outlining)**, keine Ausnahme. | Stichlogik arbeitet ausschließlich auf Geometrie. |
| Q-03 | Pull-Kompensation: **0.2 mm (Fixwert)**. Kein dynamisches Modell in V1. | Konsistente Vergleichswerte für Learning-Loop. |
| Q-04 | Sequenzierung: **Nearest-Neighbor**. Kein TSP, keine komplexe Optimierung. | Komplexitätsreduktion, stabile Pipeline Vorrang. |

---

## Nächster Schritt

→ **stitch.json** Vollspezifikation (eigenständiges Dokument)  
→ Danach: erster Prototyp (Python)
