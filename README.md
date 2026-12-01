# Real-time recorder Kassel (GTFS-Realtime)

Records the stop-level real-time information of the Kassel public transport network every 5 minutes with GitHub
Actions. Setup instructions (German): `ANLEITUNG.md`.

## Data sources and licence

- Real-time: gtfs.de, `https://realtime.gtfs.de/realtime-free.pb`, licence CC BY-SA 4.0 (gtfs.de; underlying
  source for Hesse: SIRI Hessen, CC BY-SA). Source: gtfs.de / DELFI e.V. and contributing transport associations.
- Schedule: gtfs.de `germany/nv_free` GTFS, filtered to the Kassel study area.

All data in `data/` and `static/` are derived from these sources and are redistributed under **CC BY-SA 4.0**
(https://creativecommons.org/licenses/by-sa/4.0/). The code (`*.py`, workflows) may be reused freely.

## Files

- `record.py` – one recording step (pure Python, no packages); `gtfsrt.py` – protobuf decoder.
- `prepare_static.py` – daily timetable refresh for the study area.
- `.github/workflows/record.yml` (chained 5.5-h runs, snapshot every 5 min; cron every 30 min only restarts a broken chain), `commit_push.sh`, `.github/workflows/static.yml` (daily).
