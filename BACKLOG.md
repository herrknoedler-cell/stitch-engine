# STITCH.ENGINE · Backlog

**Zweck:** Persistenter Speicher für Themen, die wir besprochen, aber nicht sofort umgesetzt haben. Pro Eintrag: Status, Aufwand-Schätzung, Quelle der Diskussion, kurze Notizen.

**Status-Skala:**
- `idea` — angedacht, nicht durchgeplant
- `planned` — durchdacht, wartet auf Slot
- `ready-to-build` — alle Vorbedingungen erfüllt, kann sofort starten
- `in-progress` — wird gerade umgesetzt
- `tech-debt` — Technische Schuld, sollte mal angegangen werden
- `not-now` — bewusst zurückgestellt

**Letzte Aktualisierung:** 2026-05-03

---

## 🪡 V6 — Embroidery-Topologie

### V6.1 — Column-Satin-Generator
- **Status:** in-progress (Branch v6-column-satin)
- **Aufwand:** 1 Tag (~5.5h laut Briefing)
- **Quelle:** V6-Briefing 2026-04-21 (in /docs/V6_BRIEFING.md)
- **Notizen:** MUSS-Feature für V6. Erkennt Dual-Kontur-Pfade (Outer + Inner), rendert Satin zwischen beiden. Der Standard in kommerzieller Stickerei-Software. Algorithmus: Pfad an M-Commands splitten, Outer/Inner identifizieren, äquidistant samplen, Korrespondenz-Matching, Zickzack zwischen den Punkten. Tests gegen `tests/embroidery_test.svg` (O-Form als Hauptfall).

### V6.2 — Composite-Fill mit even-odd-Regel
- **Status:** planned, kommt nach V6.1
- **Aufwand:** 2-3h
- **Quelle:** V6-Briefing 2026-04-21
- **Notizen:** Multi-Kontur-Pfade (Kompass im voyager200, Buchstaben mit Löchern) brauchen Scanline-Fill mit korrekter Hole-Behandlung. Drop-in-Replacement für `fill_generator.py` als `composite_fill_generator.py`. Router wählt ab `n_contours >= 2`.

### V6.3 — SVG-Sanity-Check / Preflight
- **Status:** planned, SOLL-Feature
- **Aufwand:** 1h
- **Quelle:** V6-Briefing 2026-04-21
- **Notizen:** Neues Modul `stitch_engine/svg_sanity.py`, läuft vor `parse_svg`. Liefert `SvgSanityReport` mit Verdict (`embroidery-ready` | `needs-preprocessing` | `display-svg`). Workbench zeigt Report. Engine warnt bei display-svg, blockt nicht.

### V6.4 — Satin-Winkel aus Pfadrichtung
- **Status:** planned, kosmetisch
- **Aufwand:** 1-2h
- **Quelle:** V6-Briefing 2026-04-21
- **Notizen:** Aktuell alle Satin-Stiche horizontal (angle_deg=0). Bei Column-Satin: Winkel automatisch aus lokaler Pfad-Tangente (immer senkrecht zur Mittelkurve). Bei klassischem Satin: Median-Winkel aus den ersten N Segmenten.

### V6.5 — Centerline-Extraction (oder V7)
- **Status:** idea, möglicherweise V7
- **Aufwand:** hoch (algorithmisch anspruchsvoll)
- **Quelle:** V6-Briefing 2026-04-21
- **Notizen:** Voronoi medial axis / Straight Skeleton, um aus einer Outline (Single-Kontur) eine Mittellinie zu extrahieren. Daraus synthetisches Dual-Kontur. Risiko: Edge-Cases bei Y/T/K. Kandidat für V7, außer scipy.spatial.Voronoi oder shapely reicht für 80%-Prototyp.

---

## 🧵 V7+ Roadmap

### Centerline-Extraction (Vollausbau)
- **Status:** idea
- **Aufwand:** hoch
- **Notizen:** Wenn V6.5 nicht reicht, in V7 sauber umsetzen.

### venv statt System-Python
- **Status:** tech-debt (in tech-debt.md detailliert)
- **Aufwand:** 1-2h
- **Quelle:** Phase 0 Audit 2026-05-03
- **Notizen:** Aktuell läuft STITCH auf System-Python ohne venv. Bei Hetzner-Update kann Pipeline brechen. Migration: venv unter `/opt/stitch.engine/venv`, requirements.txt als deklarative Quelle, systemd ExecStart anpassen, runtime-snapshot.txt löschen. Sollte **vor V7 spätestens** geschehen.

### FastAPI/Flask-Migration
- **Status:** idea
- **Aufwand:** mittel
- **Quelle:** ARCHITECTURE.md (raw http.server-Statement)
- **Notizen:** Aktuell `http.server` mit `BaseHTTPRequestHandler`. Bewusste Minimal-Entscheidung. Wenn V7+ mehr Routes braucht (Auth, Multi-Step Uploads, Websockets), Migration zu FastAPI sinnvoll. Pattern aus SHIKSHA-Repo verfügbar.

### DST-Export auf echter Stick-Maschine testen
- **Status:** idea
- **Aufwand:** logistisch (echte Maschine, echtes Garn)
- **Quelle:** V6-Briefing 2026-04-21
- **Notizen:** V5 erzeugt DST-Files, aber nie auf einer realen Maschine validiert. Vor Marktreife: physischer Test. Gegen voyager200 oder einfacheres Logo.

### Mehr Test-Cases in tests/fixtures/
- **Status:** idea, laufend
- **Aufwand:** laufend
- **Notizen:** Aktuell `_o_klaus` (O-Form mit Innenloch) + `_v_thomas` (V-Form). Sinnvoll wären: Linie (klassisches Satin), Stern mit Loch (Composite-Fill), komplexer Kompass (Multi-Kontur), kursiver Schriftzug (Centerline-Test).

---

## 🌐 Operations

### Domain-Switch zu stitchengine.pro
- **Status:** planned, DNS schon registriert
- **Aufwand:** 1h
- **Quelle:** Cowork-Session 2026-05-03
- **Notizen:** DNS-Records bei united-domains setzen (A → 88.99.174.186 für Apex + www). nginx-Block für stitchengine.pro analog shiksha.world. certbot --nginx für Let's Encrypt. Soft-Launch: stitch.tun.zone läuft parallel weiter, später 301-Redirect oder Wegfall.

### /static/ nginx-Block, falls je Frontend-Assets serviert werden
- **Status:** idea
- **Aufwand:** 30 Min
- **Quelle:** Phase 0 Audit 2026-05-03
- **Notizen:** Aktuell kein `/static/`-Block in nginx, weil STITCH keine Assets ausliefert (workbench.html ist self-contained). Wenn V6+ Vorschau-Bilder, Render-Previews oder Frontend-Bundles serviert: Pattern aus SHIKSHA-Repo (`/etc/nginx/sites-available/shiksha.world`) übernehmen.

### macOS-rsync 2.6.x Limitierung dokumentieren
- **Status:** done (in tech-debt.md eingetragen) ✓
- **Notizen:** Cross-Plattform-Deploy-Lessons aus dem Phase-3-Bug-Hunt. Bleibt als Postmortem-Eintrag.

---

## 🤝 Cross-Plattform mit SHIKSHA

### Edition-Eintrag in shiksha.world (mit external_url)
- **Status:** planned, im SHIKSHA-Backlog detailliert
- **Aufwand:** 30 Min (auf SHIKSHA-Seite)
- **Cross-Reference:** Siehe SHIKSHA_BACKLOG.md → "STITCH als 7. Edition in shiksha.world"

### RELATED_PRODUCTS.md im STITCH-Repo
- **Status:** idea
- **Aufwand:** 30 Min
- **Quelle:** Cowork-Session 2026-05-03
- **Notizen:** Verweis auf SHIKSHA-Repo + shiksha.world. Plus ein Hinweis im README.md, dass STITCH zur SHIKSHA-Familie gehört (eigenständiges Produkt, gemeinsame Marken-DNA).

---

## 📚 Test-Artefakte (für V6.1)

### tests/embroidery_test.svg bauen
- **Status:** ready-to-build
- **Aufwand:** 30 Min
- **Quelle:** V6-Briefing 2026-04-21
- **Notizen:** Minimales SVG mit 4 Elementen: O (zwei konzentrische Kreise r=20, r=17), V (zwei V-förmige Outlines mit 3mm Offset), Gerade Linie (klassisches Satin), Stern mit Loch (Composite-Fill).

### tests/V6_routing_reference.json
- **Status:** ready-to-build
- **Aufwand:** 15 Min
- **Quelle:** V6-Briefing 2026-04-21
- **Notizen:** Erwartete Router-Ausgabe für embroidery_test.svg: O→column_satin, V→column_satin, Linie→satin, Stern→composite_fill.

### tests/visual_check_V6.md
- **Status:** ready-to-build
- **Aufwand:** 15 Min
- **Quelle:** V6-Briefing 2026-04-21
- **Notizen:** Checkliste für visuelle Validierung: Test-O Ring aus Satin-Stichen, Test-V Satin-Füllung mit Tangenten-Winkel, Test-Linie sauberer Stab, Test-Stern Innenkreis leer, voyager200 VOYAGER-Buchstaben gefüllt.

---

## Pflege-Hinweise

- **Wann aktualisieren?** Wenn ein Eintrag erledigt ist, Status auf `done` setzen oder Eintrag streichen. Wenn neue Themen vertagt werden, in passende Sektion einordnen.
- **Wer schreibt rein?** Thomas oder Claude (in Cowork oder Claude Code).
- **Cross-Reference:** SHIKSHA-spezifische Themen sind im SHIKSHA-Repo `BACKLOG.md`. Hier nur STITCH + Cross-Plattform-Themen.
- **Priorität:** V6.1 (in-progress) > V6.2-V6.4 > Operations > V7+ Roadmap.
