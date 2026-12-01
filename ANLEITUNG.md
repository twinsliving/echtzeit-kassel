# Echtzeit-Rekorder Kassel in der GitHub-Cloud – Anleitung

Dieser Ordner zeichnet die Echtzeitdaten (GTFS-Realtime) für Kassel alle 5 Minuten auf – kostenlos auf GitHub,
ohne dass dein Laptop läuft. Du brauchst nur dein GitHub-Konto. Zeitaufwand zum Einrichten: etwa 15 Minuten.

## Was aufgezeichnet wird

- **Quelle:** bundesweiter Echtzeit-Feed von gtfs.de, `https://realtime.gtfs.de/realtime-free.pb`
  (ohne Konto, Aktualisierung alle 10 s, Lizenz CC BY-SA 4.0; Hessen-Daten stammen aus „SIRI Hessen“, ebenfalls
  CC BY-SA). Dazu einmal täglich der Sollfahrplan von gtfs.de (`germany/nv_free`), gefiltert auf Kassel.
- **Gebiet:** Rechteck um Kassel (`BBOX` in `prepare_static.py`): alle Fahrten mit mindestens zwei Halten darin.
- **Je Abruf:** nur Halte, die gerade passiert werden oder kurz bevorstehen (20 min zurück, 10 min voraus) – das
  reicht, um später die Ist-Zeit jedes Halts zu rekonstruieren, und hält das Repository klein (geschätzt
  1–3 MB pro Tag).
- **Ablage:** `data/JJJJ-MM-TT/HHMMSS.csv.gz` (Uhrzeit in UTC); Ausfälle in `data/JJJJ-MM-TT/gaps.csv`.
  Der Sollfahrplan liegt in `static/current/` und (bei jeder Änderung) in `static/archive/JJJJ-MM-TT/`.

**Wichtig – Abdeckung (Stand 27.11.2026, eigener Test):** Im gtfs.de-Feed waren für Kassel nur ein Teil der
Straßenbahnfahrten (Linien 1, 3–8) mit Echtzeit vertreten, Busse von KVG und NVV gar nicht. Der Feed enthält
außerdem **keine Fahrzeug- und keine Umlaufnummer**; Umläufe werden später heuristisch rekonstruiert (im Paper,
Anhang B, an Zürcher Daten geprüft). Prüfe nach dem ersten Tag, wie viele Fahrten ankommen (Schritt 5).

## Schritt 1: Neues Repository anlegen

1. Auf <https://github.com> anmelden, oben rechts **+** → **New repository**.
2. Name z. B. `echtzeit-kassel`, Sichtbarkeit **Public**.
   - Warum öffentlich: Öffentliche Repositories haben unbegrenzte Actions-Minuten. Ein privates Repository hat
     2 000 Minuten pro Monat; ein Lauf alle 5 Minuten braucht rund 8 600 Minuten pro Monat und würde abbrechen.
   - Die Lizenz CC BY-SA erlaubt die öffentliche Weitergabe, wenn Quelle und Lizenz genannt werden – das steht in
     der beigefügten `README.md`.
3. Haken bei „Add a README file“ **nicht** setzen. **Create repository**.

## Schritt 2: Dateien hochladen

Hochzuladen ist der **Inhalt** dieses Ordners `recorder/` (nicht der Ordner selbst):
`record.py`, `gtfsrt.py`, `prepare_static.py`, `README.md`, `.gitignore`, der Ordner `.github/` und der Ordner
`static/` (enthält bereits den Kassel-Fahrplan vom 27.11.2026).

**Variante A – Weboberfläche (ohne Programme):**
1. Im neuen Repository auf **uploading an existing file** klicken.
2. Die Dateien und Ordner aus dem Explorer in das Browserfenster ziehen.
   Achtung: Ordner, die mit einem Punkt beginnen (`.github`), blendet Windows teils aus und der Browser lädt sie
   manchmal nicht mit. Prüfe nach dem Hochladen, dass `.github/workflows/record.yml` im Repository zu sehen ist.
   Falls nicht: **Add file → Create new file**, als Namen `.github/workflows/record.yml` eintippen (die
   Schrägstriche legen die Ordner an), Inhalt aus der lokalen Datei hineinkopieren, **Commit changes**.
   Dasselbe für `.github/workflows/static.yml`.
3. Unten **Commit changes**.

**Variante B – mit Git (falls installiert), im Ordner `recorder`:**
```
git init
git add .
git commit -m "Rekorder Kassel"
git branch -M main
git remote add origin https://github.com/DEIN-NAME/echtzeit-kassel.git
git push -u origin main
```

## Schritt 3: Schreibrechte für Actions einschalten

Repository → **Settings** → **Actions** → **General** → ganz unten „Workflow permissions“:
**Read and write permissions** auswählen → **Save**. (Ohne das kann der Rekorder die Daten nicht speichern.)

## Schritt 4: Ersten Lauf manuell starten

1. Reiter **Actions**. Falls GitHub fragt, ob Workflows aktiviert werden sollen: **I understand my workflows,
   go ahead and enable them**.
2. Links **static** wählen → **Run workflow** → **Run workflow**. Dauert 2–5 Minuten (lädt den Fahrplan).
3. Danach links **record** → **Run workflow**. Der Lauf bleibt etwa 5,5 Stunden aktiv (gelber Punkt), nimmt alle
   5 Minuten auf und speichert alle 30 Minuten. Am Ende startet er den nächsten Lauf selbst.
4. Ab jetzt läuft `record` als Kette ohne Pause, `static` täglich um 02:17 UTC. Der Zeitplan „alle 30 Minuten“
   ist nur eine Reserve: Er startet die Kette neu, falls sie einmal abreißt; solange ein Lauf aktiv ist, beendet
   sich der Reservelauf nach wenigen Sekunden (grün, ohne Daten). Hintergrund: GitHub startet geplante Läufe
   unzuverlässig; im Test kam statt alle 5 Minuten nur etwa alle 7 Stunden ein Lauf.

## Schritt 5: Prüfen, ob Daten ankommen

- Im Reiter **Code** erscheint ein Ordner `data/` mit Tagesordnern und `.csv.gz`-Dateien.
- Im Reiter **Actions** sieht man jeden Lauf; im Protokoll steht z. B. `ok data/... rows=96 trips=13`.
- Nach einem Tag: Anzahl der Dateien im Tagesordner zählen. Ideal wären 288 (tagsüber; nachts fehlen Dateien
  wegen Betriebsruhe). Kurze Lücken beim Wechsel von einem Lauf zum nächsten (1–2 Minuten) sind normal.
- Unter **Actions → record** sollte immer genau ein Lauf gelb (aktiv) sein. Ist keiner aktiv und kommen seit
  Stunden keine Dateien mehr: **Run workflow** drücken, dann läuft die Kette wieder.
- Viele Einträge in `gaps.csv` mit „no study-area rows“ nachts sind normal (Betriebsruhe).

## Schritt 6: Laufen lassen

- **Dauer:** mindestens 4, besser 8 Wochen, mit Schulzeit **und** Ferien (Hessen: Weihnachtsferien bzw.
  Osterferien). Beispiel: Start Anfang Dezember, Ende Ende Januar.
- **Grenzen:** Repository möglichst unter 1 GB (bei 1–3 MB/Tag kein Problem), keine Datei über 100 MB.
  GitHub schaltet geplante Workflows in öffentlichen Repositories nach 60 Tagen **ohne Aktivität im Repository**
  ab. Die Commits des Rekorders sind Aktivität; sicherheitshalber nach etwa 7 Wochen einmal im Reiter Actions
  nachsehen, ob noch Läufe kommen (falls abgeschaltet: **Enable workflow**).
- Fällt der gtfs.de-Feed aus, bricht der Lauf nicht ab, sondern schreibt den Ausfall in `gaps.csv`.

## Schritt 7: Stoppen und Daten herunterladen

1. **Stoppen:** Actions → links **record** → oben rechts **…** → **Disable workflow**. Dasselbe für **static**.
   Danach den gerade aktiven (gelben) record-Lauf öffnen → **Cancel workflow run**. Die seit dem letzten
   Speichern aufgenommenen Daten (höchstens 30 Minuten) gehen dabei verloren; wer sie behalten will, wartet
   nach dem Deaktivieren einfach bis zu 5,5 Stunden, bis der Lauf von selbst endet.
2. **Herunterladen:** Reiter **Code** → grüner Knopf **Code** → **Download ZIP**.
3. ZIP entpacken und den Inhalt nach `Paper_Fahrplanstabilitaet/recorder/` legen (bestehende Dateien ersetzen),
   sodass `recorder/data/JJJJ-MM-TT/…` und `recorder/static/archive/…` dort liegen.

## Schritt 8: Auswertung

Im Ordner `Paper_Fahrplanstabilitaet`:
```
python adapters.py recorder/data
set DATASET=kassel
python analysis.py
```
(in PowerShell statt `set`: `$env:DATASET="kassel"`). `adapters.py` wandelt die Aufzeichnung in dasselbe Format
um wie das Zürcher Archiv; danach laufen alle Auswertungen unverändert. Hinweise: Für Kassel fehlen Fahrzeug- und
Umlaufnummern (Umläufe werden rekonstruiert), und Ist-Zeiten aus 5-Minuten-Abrufen haben eine kleine Unschärfe,
die im Paper (Anhang B) beziffert ist.

## Lokal testen (optional)

```
python prepare_static.py        # lädt ca. 280 MB, filtert Kassel (dauert einige Minuten)
python record.py                # ein Abruf, schreibt data/<heute>/<uhrzeit>.csv.gz
```
Benötigt nur Python 3.10+ ohne Zusatzpakete.
