# Tech-Schulden

Lebende Liste — offene Findings sowie ein Audit-Trail über bereits
aufgelöste Bugs (Postmortem-Format: Symptom, Root Cause, Fix, Lesson).

---

## V5 Pipeline-Integration-Bugs (April 2026, alle gefixt)

Vier Bugs aus der V5-Stabilisierung. Alle hatten ein gemeinsames Muster:
**Field-Naming-Mismatches zwischen Pipeline-Stufen** — eine Stufe schrieb
ein Feld, eine spätere Stufe las es unter einem anderen Namen, lokale
Stufen-Tests sahen den Fehler nicht, erst der End-to-End-Lauf hat's
gefangen.

### Bug 1 — `apply_decision_logic` nie aufgerufen

|              |                                                          |
| ------------ | -------------------------------------------------------- |
| **Status**   | RESOLVED April 2026                                      |
| **Symptom**  | Alle Objekte landeten ohne `obj.type`-Feld bei `assign_params`. → KeyError oder defaultete-zu-`run`-Verhalten. |
| **Root Cause** | In einer Refactor-Iteration des `server.py`-Pipeline-Aufrufs wurde `apply_decision_logic(objects)` zwischen `classify` und `assign_params` weggelassen. Die Stufe lebte als Modul, wurde aber nicht mehr verlinkt. |
| **Fix**      | Aufruf von `apply_decision_logic` zwischen `classify_objects` und `assign_params` in `server.py` re-eingebaut. Plus E2E-Smoke ergänzt. |
| **Lesson**   | Pipeline-Aufruf-Reihenfolge ist topologisch sortiert; eine Stufe weglassen ist immer ein Bug. Future-Refactors: vor dem Commit `python tests/e2e_test.py samples/voyager200.svg` durchlaufen lassen — der zeigt fehlende Felder. |
| **Detail-Postmortem** | Per Thomas — Symptom-Trace und Fix-Commit folgen, sobald aus dem alten STITCH-Verzeichnis hervorgesucht. |

### Bug 2 — `obj.stitch_type` vs. `obj.type`

|              |                                                          |
| ------------ | -------------------------------------------------------- |
| **Status**   | RESOLVED April 2026                                      |
| **Symptom**  | Workbench-UI zeigte Stitch-Type als `undefined`. Pipeline-State an späterer Stufe inkonsistent. |
| **Root Cause** | Eine Stufe (vermutlich `decision_router`) schrieb `obj.stitch_type`, eine andere (`param_assigner` oder Workbench-JS) las `obj.type`. Field-Drift zwischen Modulen. |
| **Fix**      | Normalisiert auf `obj.type` (kürzer, in JSON kompakter, Workbench liest's so). `decision_router.py` schreibt explizit `obj.type`. |
| **Lesson**   | **Field-Naming-Audit vor jedem Refactor.** `grep -rn "stitch_type\|\.type" stitch_engine/` zeigt Mismatches. In Architektur-Doku als Regel verankert (`docs/ARCHITECTURE.md` → "Field-Naming-Disziplin"). |
| **Detail-Postmortem** | Per Thomas — bei Bedarf. |

### Bug 3 — Hints-Keys: `sw` / `lin` vs. `stroke_width` / `linearity`

|              |                                                          |
| ------------ | -------------------------------------------------------- |
| **Status**   | RESOLVED April 2026                                      |
| **Symptom**  | Decision-Router routete Objekte falsch — Buchstaben-Innenformen wurden als RUN statt SATIN. |
| **Root Cause** | Das Hints-Dict, das von `classifier` an `decision_router` gereicht wird, hatte in einer Version Short-Keys (`sw`, `lin`) und in einer anderen Long-Keys (`stroke_width`, `linearity`). Decision-Router las nur eine Variante. |
| **Fix**      | Vereinheitlicht auf Short-Keys (`sw`, `lin`) — kürzere Pipeline-Notation, Workbench-Display zeigt sie ebenfalls so. |
| **Lesson**   | **Hints-Dicts brauchen ein Schema** — entweder pydantic-Model oder ein zentrales Konstanten-Modul. Aktuell ist's ein Dict mit Konvention. Ein V6-Refactor-Kandidat: `Hints` als `dataclass` in `models.py`. |
| **Detail-Postmortem** | Per Thomas — bei Bedarf. |

### Bug 4 — `stroke_width_mm` Propagation

|              |                                                          |
| ------------ | -------------------------------------------------------- |
| **Status**   | RESOLVED April 2026                                      |
| **Symptom**  | `decision_router` bekam `stroke_width_mm = 0.0` für Objekte, die im SVG eine echte stroke-width hatten. → Objekte wurden falsch klassifiziert (RUN statt SATIN). |
| **Root Cause** | `svg_parser` extrahierte `stroke_width_mm` korrekt aus dem SVG, der Wert wurde aber bei der Übergabe an `classifier` (oder der Übergabe von `classifier` an `decision_router`) nicht durchpropagiert. |
| **Fix**      | `stroke_width_mm` als First-Class-Field auf `RawPath` und `StitchObject` etabliert; Propagation explizit in `classify_objects` testbar. |
| **Lesson**   | Felder, die durch mehrere Stufen müssen, brauchen einen Propagation-Test. `tests/diag.py` dumpt jetzt das Feld pro Object, sodass Mismatches sofort sichtbar sind. |
| **Detail-Postmortem** | Per Thomas — bei Bedarf. |

---

## Deploy-Pipeline-Bugs (3. Mai 2026, alle gefixt im Phase-3-Sprint)

Vier Bugs während des ersten echten `sync.sh --confirmed`-Laufs. Alle
durch dasselbe Sicherheitsnetz gefangen: **Pre-Sync-Backup** und
`set -e`. Production-Service blieb stabil; jeder Bug hat zu einem
sync.sh-Fix geführt.

### Bug 5 — Multi-Line `$DELETIONS` Argument bricht ssh-Aufruf

|              |                                                          |
| ------------ | -------------------------------------------------------- |
| **Status**   | RESOLVED 2026-05-03 (Commit `6799e7f`)                  |
| **Symptom**  | Pre-Sync-Backup hat nur 1 von 35 Files gemoved. Skript exitete mit Code 127, restliche 34 Items als "command not found" auf Remote interpretiert. |
| **Root Cause** | `$DELETIONS` ist ein Multi-Line-String. Übergabe als 3. Argument an `ssh user@host bash -s ARG1 ARG2 "$DELETIONS" <<'REMOTE'` führt dazu, dass die Remote-Shell den Befehl an den Newlines zerlegt. Statement 1 = `bash -s ARG1 ARG2 'first_path' <<'REMOTE'…` (führt heredoc-Skript aus, $3 nur erste Zeile). Statement 2-35 = jeweils `'pfad'` als Befehl → `command not found`. |
| **Fix**      | base64-Encoding der Liste vor ssh-Übergabe, decode auf Remote. base64 ist single-line, ssh-safe. |
| **Lesson**   | **Multi-Line-Args via SSH brauchen Encoding (base64), nicht naive String-Übergabe.** ssh kann Newlines in Argumenten nicht sicher transportieren — die Remote-Shell wendet ihre eigene Shell-Parsing-Logik an. Generell: alles was strukturierte Daten an Remote schickt, sollte encoded sein. |

### Bug 6 — `rsync --chown` nicht verfügbar in macOS-rsync 2.6.x

|              |                                                          |
| ------------ | -------------------------------------------------------- |
| **Status**   | RESOLVED 2026-05-03 (Commit `9684605` → `68911d4`)       |
| **Symptom**  | `rsync: unrecognized option '--chown=www-data:www-data'`. Dry-Run schlug fehl. |
| **Root Cause** | `--chown` und `--chmod` als rsync-Flags sind erst ab rsync 3.1 verfügbar. macOS shipt mit Apple's vendored rsync 2.6.9 (alte BSD-Variante). Ich hatte die Flags eingebaut, ohne die Version zu prüfen. |
| **Fix**      | Ownership/Perms-Normalisierung **nach** dem rsync via separaten ssh-Step (`chown -R www-data:www-data` + `find -type d/f -exec chmod`). Funktioniert mit jeder rsync-Version. |
| **Lesson**   | **macOS-rsync ≠ Linux-rsync.** Bei Cross-Plattform-Deploys mit verschiedenen Service-Accounts braucht es einen post-sync Ownership-Step server-seitig statt rsync-Flag. Generell: rsync-Featureset prüfen, nicht annehmen. |

### Bug 7 — Cross-User Owner+Perms (root cause, fix in Bug 6)

|              |                                                          |
| ------------ | -------------------------------------------------------- |
| **Status**   | RESOLVED 2026-05-03 (Commit `68911d4`)                   |
| **Symptom**  | Erster `--confirmed`-Lauf: rsync durch, aber Service-Restart-Fail mit `Permission denied: /opt/stitch.engine/server.py`. Service crashlooped (`activating` State). |
| **Root Cause** | rsync `-a` überträgt mit `-pog` (perms, owner, group). Mac-Files hatten 600-Perms (`-rw-------`) und Owner UID 501 (`thomasknodler`). Auf Linux-Server kein UID 501 → blieb numerisch. www-data konnte server.py nicht lesen. |
| **Fix**      | Post-rsync ssh-Step: `chown -R www-data:www-data /opt/stitch.engine && find -type d -exec chmod 755 + && find -type f -exec chmod 644 +`. Setzt definierte Werte, unabhängig von Source-State. |
| **Lesson**   | Bei Cross-User-Deploys NIE annehmen, dass Source-Owner/Perms am Ziel passen. Post-sync explizit normalisieren. |

### Bug 8 — Smoke-Regex zu strikt für formatierten JSON

|              |                                                          |
| ------------ | -------------------------------------------------------- |
| **Status**   | RESOLVED 2026-05-03 (Commit `79a5f7b`)                   |
| **Symptom**  | Smoke-Output `✗ code=200 body={"status": "ok", ...}` — Code war 200 und Body korrekt, aber Smoke wertete als Fail. |
| **Root Cause** | Mein grep-Pattern war `'"status":"ok"'` (kein Whitespace). server.py liefert formatiertes JSON mit Space nach Colon: `"status": "ok"`. Strict match → no match. |
| **Fix**      | grep `-E '"status"[[:space:]]*:[[:space:]]*"ok"'` — toleriert optional whitespace. |
| **Lesson**   | Bei Content-Smoke-Tests entweder echtes JSON parsen (`python3 -m json.tool` oder `jq`) oder regex mit Whitespace-Toleranz. Nie naiv string-match auf strukturierten Output. |

---

## Verallgemeinerte Lessons aus den Deploy-Bugs

1. **Multi-Line-Args via SSH brauchen Encoding (base64), nicht naive
   String-Übergabe.** Plus generell: strukturierte Daten an Remote
   immer encoded transportieren.
2. **macOS-rsync ≠ Linux-rsync.** Cross-Plattform-Deploys mit
   verschiedenen Service-Accounts brauchen einen post-sync Ownership-
   Step **server-seitig** statt rsync-Flag. Damit ist die Lösung
   rsync-version-agnostisch.

---

## Open Items (nicht Service-kritisch)

### System-Python ohne `venv`

|              |                                                          |
| ------------ | -------------------------------------------------------- |
| **Risiko**   | Low — heute |
| **Konkret**  | Service läuft mit `/usr/bin/python3` direkt, keine `venv`. Wenn das System-Python upgraded wird (Ubuntu-Update, Major-Python-Bump), könnte das die Pipeline brechen. |
| **Pfad**     | `requirements.txt` + venv-Setup. `docs/runtime-snapshot.txt` (per `pip freeze` auf Server) als Audit-Source für künftige V6+-Migration zur venv. |
| **Plan**     | Eigener Mini-Sprint, nicht-blockierend. Später, wenn V6 fertig oder externe Deps dazukommen. |

### Kein `/static/`-Block in nginx

|              |                                                          |
| ------------ | -------------------------------------------------------- |
| **Risiko**   | Future-Concern — heute kein Issue |
| **Konkret**  | nginx proxypassed alles an Port 2343. Kein `/static/`-Alias auf eine Asset-Directory. Falls V6+ Frontend-Assets (CSS/JS-Bundles, Fonts) statisch ausliefern soll, muss nginx erweitert werden. |
| **Pfad**     | `location /static/ { alias /opt/stitch.engine/static/; expires 7d; … }` analog zum SHIKSHA-Pattern. |
| **Plan**     | Wenn V6 oder später konkret Frontend-Assets braucht. |

---

## Wie ein neuer Eintrag aussieht

```markdown
### <kurze Beschreibung des Bugs / Findings>

|              |                                                          |
| ------------ | -------------------------------------------------------- |
| **Status**   | RESOLVED YYYY-MM-DD (Commit hash) **oder** OPEN          |
| **Symptom**  | <was sah man im Log / im Bericht / in der UI>            |
| **Root Cause** | <was war wirklich los>                                 |
| **Fix**      | <was wurde gemacht>                                      |
| **Lesson**   | <verallgemeinerte Lehre>                                 |
```
