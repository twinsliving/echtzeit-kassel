"""One recording step (run every 5 minutes by .github/workflows/record.yml, or by hand).

1. Download the nationwide GTFS-Realtime feed of gtfs.de (TripUpdates, no account needed, CC BY-SA 4.0).
2. Keep only trips of the Kassel study area (trip list from static/current, written by prepare_static.py).
3. Keep only stop events close to 'now' (predicted time between now-WINDOW_PAST and now+WINDOW_FUTURE). This is the
   information needed to reconstruct observed stop times later (the last prediction before a vehicle passes a stop,
   and the stop's final value while it remains in the feed) and keeps the repository small.
4. Write data/YYYY-MM-DD/HHMMSS.csv.gz (UTC poll time). Failures are logged to data/YYYY-MM-DD/gaps.csv.

No credentials are used or needed. Pure Python standard library (gtfsrt.py decodes the protobuf).
"""
from __future__ import annotations

import csv
import datetime as dt
import gzip
import io
import os
import sys
import time
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).parent))
from gtfsrt import parse_feed  # noqa: E402

HERE = Path(__file__).parent
FEED_URL = os.environ.get("FEED_URL", "https://realtime.gtfs.de/realtime-free.pb")
WINDOW_PAST = 20 * 60     # s; stops predicted/observed up to 20 min ago (> 5-min poll interval + feed latency)
WINDOW_FUTURE = 10 * 60   # s; and up to 10 min ahead
TZ = ZoneInfo("Europe/Berlin")
OUT_COLS = ["poll_utc", "feed_ts", "trip_id", "start_date", "trip_rel", "stop_sequence", "stop_id",
            "sched_arr", "sched_dep", "arr_delay", "dep_delay", "arr_time", "dep_time", "stu_rel"]


def log_gap(day_dir: Path, poll: dt.datetime, reason: str):
    day_dir.mkdir(parents=True, exist_ok=True)
    f = day_dir / "gaps.csv"
    new = not f.exists()
    with open(f, "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["poll_utc", "reason"])
        w.writerow([poll.strftime("%Y-%m-%dT%H:%M:%SZ"), reason[:200]])


def fetch(url: str, tries: int = 3) -> bytes:
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "timetable-stability-recorder/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as e:  # network or HTTP error -> retry with back-off
            last = e
            time.sleep(10 * (i + 1))
    raise RuntimeError(f"feed unavailable: {last}")


def load_schedule():
    """trip_id -> {stop_sequence: (stop_id, arr_s, dep_s)} for the study area (seconds after service-day noon-12h)."""
    path = HERE / "static" / "current" / "stop_times.txt.gz"
    sched = {}
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            def sec(t):
                if not t:
                    return None
                h, m, s = (int(x) for x in t.split(":"))
                return h * 3600 + m * 60 + s
            sched.setdefault(r["trip_id"], {})[int(r["stop_sequence"])] = (
                r["stop_id"], sec(r["arrival_time"]), sec(r["departure_time"]))
    return sched


def service_day_start(start_date: str) -> dt.datetime:
    """GTFS times count from noon minus 12 h of the service day (equals midnight except on DST change days)."""
    d = dt.datetime.strptime(start_date, "%Y%m%d")
    noon = dt.datetime(d.year, d.month, d.day, 12, tzinfo=TZ)
    return noon - dt.timedelta(hours=12)


def main(out_root: Path = HERE / "data"):
    poll = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    day_dir = out_root / poll.strftime("%Y-%m-%d")
    try:
        data = fetch(FEED_URL)
        feed_ts, tu_rows, _ = parse_feed(data)
    except Exception as e:
        log_gap(day_dir, poll, f"fetch/parse: {e}")
        print("GAP", e)
        return 0  # do not fail the workflow; the gap is documented
    sched = load_schedule()
    now = poll.timestamp()
    keep = []
    seq_lookup = {}
    for r in tu_rows:
        tid = r.get("trip_id")
        trip = sched.get(tid)
        if trip is None:
            continue
        seq = r.get("stop_sequence")
        if seq is None or seq not in trip:  # match by stop_id if sequence is missing
            key = (tid, r.get("stop_id"))
            if key not in seq_lookup:
                seq_lookup[key] = next((s for s, v in trip.items() if v[0] == r.get("stop_id")), None)
            seq = seq_lookup[key]
            if seq is None:
                continue
        stop_id, sa, sd = trip[seq]
        start_date = r.get("start_date") or poll.astimezone(TZ).strftime("%Y%m%d")
        base = service_day_start(start_date).timestamp()
        delay = r.get("dep_delay") if r.get("dep_delay") is not None else r.get("arr_delay")
        t_ev = r.get("dep_time") or r.get("arr_time")
        if t_ev is None:
            ref = sd if sd is not None else sa
            if ref is None:
                continue
            t_ev = base + ref + (delay or 0)
        if not (now - WINDOW_PAST <= t_ev <= now + WINDOW_FUTURE):
            continue
        keep.append({
            "poll_utc": poll.strftime("%Y-%m-%dT%H:%M:%SZ"), "feed_ts": feed_ts, "trip_id": tid,
            "start_date": start_date, "trip_rel": r.get("trip_schedule_relationship"), "stop_sequence": seq,
            "stop_id": stop_id, "sched_arr": sa, "sched_dep": sd, "arr_delay": r.get("arr_delay"),
            "dep_delay": r.get("dep_delay"), "arr_time": r.get("arr_time"), "dep_time": r.get("dep_time"),
            "stu_rel": r.get("stu_schedule_relationship"),
        })
    if not keep:
        log_gap(day_dir, poll, f"no study-area rows (feed rows {len(tu_rows)}, feed_ts {feed_ts})")
        print("GAP no rows")
        return 0
    day_dir.mkdir(parents=True, exist_ok=True)
    out = day_dir / (poll.strftime("%H%M%S") + ".csv.gz")
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=OUT_COLS)
    w.writeheader()
    w.writerows(keep)
    with gzip.open(out, "wt", encoding="utf-8", newline="") as fh:
        fh.write(buf.getvalue())
    print(f"ok {out.relative_to(HERE)} rows={len(keep)} trips={len({k['trip_id'] for k in keep})} feed_rows={len(tu_rows)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
