# V6 — Column-Satin · Briefing

> **Status:** Stub. Inhalt wird von Thomas geliefert.

Original-Briefing (geschrieben am 21. April 2026) liegt **nicht** im
Source-Verzeichnis `~/Documents/Claude/Projects/STITCH.ENGINE/`. Es muss
manuell ins Repo überführt werden, sobald greifbar.

## Bis dahin: was bekannt ist

- **Codename:** V6 Column-Satin
- **Ziel-Version:** V6.1 — Column-Satin-Generator als erste konkrete
  Erweiterung
- **Branch:** `v6-column-satin` (wird in Phase 6 abgezweigt)
- **Baseline:** Tag `v5.0` auf `main` (Phase-5-Output)

## Was V6.1 ändert (vermutlich)

- Verbessertes Satin-Routing für komplexe Buchstaben-Innenflächen
- Neuer Generator-Modus zwischen `satin` und `fill` für schmale,
  länglich-konkave Geometrien (z.B. Buchstaben-Innenkonturen)

## Wo das Briefing-Dokument einfließt, wenn da

Sobald Thomas das Briefing liefert: ersetzt diesen Inhalt komplett.
Erwartete Sektionen (basierend auf SHIKSHA-Build-Pack-Pattern):

- **Status in einem Satz** — Was V6.1 tun soll, in einer Zeile.
- **Edition-Profil / Spec** — Welche Pipeline-Stufen geändert werden,
  welche neuen Module entstehen, welche bestehenden bleiben.
- **Policies** — Was V6.1 NICHT tut (Scope-Schutz).
- **Test-Cases** — Welche Beispiel-SVGs als Pass/Fail-Kriterium gelten.
- **Deploy-Plan** — Schrittfolge bis Production-Tag `v6.1.0`.

## Verwandte Dokumente bis V6_BRIEFING geliefert ist

- [`ARCHITECTURE.md`](ARCHITECTURE.md) — V5-Pipeline (Basis für V6-
  Erweiterung)
- [`SATIN_WINKEL_TEST.md`](SATIN_WINKEL_TEST.md) — Satin-Winkel-
  Beobachtungen aus April-V5-Phase, relevant für V6-Column-Satin-Logic
- [`tech-debt.md`](tech-debt.md) — vier V5-Pipeline-Bugs als Lessons,
  die V6 vermeiden soll (insbesondere Hints-Dict-Schema)
- [`stitch-json-spec.md`](stitch-json-spec.md) — aktuelle stitch-v1-
  Output-Spec; V6 könnte Erweiterungen brauchen
