# Satin-Winkel-Test – Isolierter Qualitätstest
Stand: 16. April 2026

## Ziel
Verstehen, ob und wie `angle_deg` in `param_assigner.py` das visuelle Ergebnis
der Satin-Stiche beeinflusst – ohne Routing oder Pipeline zu verändern.

---

## Test-Objekte

Drei SVG-Dateien mit echten VOYAGER-Buchstaben-Geometrien (garantiert SATIN-Routing):

| Datei | Buchstabe | sw | lin | Charakter |
|---|---|---|---|---|
| `satin_test_V_diagonal.svg` | V | 2.6mm | 0.46 | diagonal, zwei Arme |
| `satin_test_O_kreisfoermig.svg` | O | 2.6mm | 0.32 | kreisförmig, geschlossen |
| `satin_test_R_komplex.svg` | R | 2.6mm | 0.40 | komplex, gerade + Kurve |

---

## Testablauf pro Objekt

### Schritt 1: Winkel setzen
In `stitch_engine/param_assigner.py`, Zeile ~28:
```python
"satin": {
    "pitch_mm":  0.4,
    "angle_deg": 0,    # ← HIER ÄNDERN: 0, 45, 90, 135
    ...
}
```

### Schritt 2: Server neu starten
```bash
bash ~/Documents/Claude/Projects/STITCH.ENGINE/stitch_start.sh
```

### Schritt 3: SVG laden
In der Workbench (localhost:2343) auf „SVG laden" klicken und die Test-SVG wählen.

### Schritt 4: Screenshot / Notiz
Visuelles Ergebnis notieren (siehe Auswertungstabelle unten).

---

## Winkel-Matrix

Jeden Winkel für jedes Objekt testen und Ergebnis eintragen:

| Winkel | V (diagonal) | O (kreisförmig) | R (komplex) |
|--------|-------------|-----------------|-------------|
| 0°     | | | |
| 45°    | | | |
| 90°    | | | |
| 135°   | | | |

**Bewertungsskala:**
- ✅ Gut – Stiche laufen sinnvoll quer zur Form
- ⚠️ Akzeptabel – leichte Unregelmäßigkeiten
- ❌ Schlecht – Stiche laufen parallel zur Form (kein Zickzack-Effekt)

---

## Erwartungen (Hypothesen)

**V (diagonal, zwei Arme):**
- 0° (horizontal): Stiche quer durch beide Arme → sollte okay sein
- 45°: Stiche parallel zu einem Arm → wahrscheinlich suboptimal für diesen Arm
- 90° (vertikal): Stiche quer zu horizontalen Elementen → interessant

**O (kreisförmig):**
- Jeder feste Winkel wird an manchen Stellen des Kreises gut passen,
  an anderen schlecht → zeigt Grenze von fixem angle_deg am deutlichsten
- 45° könnte visuell ausgewogensten Kompromiss liefern

**R (komplex, gerade + Kurve):**
- Gemischtes Ergebnis erwartet: der gerade Stamm bevorzugt anderen Winkel
  als die Kurve des R → Kandidat für spätere geometrie-basierte Ableitung

---

## Offene Fragen nach dem Test

1. Gibt es einen Winkel der für alle drei Formen besser ist als 0°?
2. Bei welcher Form ist der Unterschied am deutlichsten sichtbar?
3. Lohnt sich eine automatische Winkelberechnung aus der Pfadgeometrie?
   (Aufwand: hoch – nur wenn Testergebnis das klar zeigt)

---

## Technische Notiz: Warum diese Buchstaben?

Einfache geometrische Formen (Linien, Rechtecke) werden mit V5-Routing
als RUN klassifiziert (lin ≥ 0.80). Die VOYAGER-Buchstaben-Pfade haben
natürliche Komplex-Geometrie (lin = 0.32–0.46) und landen sicher als SATIN.
Die Test-SVGs sind daher direkt aus voyager200.svg extrahiert –
ein Objekt pro Datei, isoliert testbar.
