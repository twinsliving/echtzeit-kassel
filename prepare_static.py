"""Weekly step: download the gtfs.de static feed (germany/nv_free, CC BY 4.0 / CC BY-SA sources) and keep only the
Kassel study area. Writes
  static/current/{stops,routes,trips,stop_times,calendar,calendar_dates,agency}.txt.gz   (Kassel subset)
  static/archive/YYYY-MM-DD/...                                                     (copy for later analysis)
  static/current/area_stops.txt                                                     (stop_id list for record.py)

The study area is a bounding box around the city of Kassel (KVG tram and bus network); see BBOX.
Run:  python prepare_static.py            (downloads ~280 MB, needs ~1 GB RAM)
      python prepare_static.py feed.zip   (use a local copy)
"""
from __future__ import annotations

import csv
import datetime as dt
import gzip
import io
import shutil
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).parent
URL = "https://download.gtfs.de/germany/nv_free/latest.zip"
# Kassel city plus adjacent tram termini (Baunatal, Vellmar, Hessisch Lichtenau would need a larger box);
# lon_min, lat_min, lon_max, lat_max (WGS84)
BBOX = (9.36, 51.26, 9.56, 51.37)
KEEP_FILES = ["agency.txt", "routes.txt", "trips.txt", "stop_times.txt", "stops.txt", "calendar.txt",
              "calendar_dates.txt"]


def download(dest: Path) -> Path:
    for attempt in range(4):
        try:
            with urllib.request.urlopen(URL, timeout=300) as r, open(dest, "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
            return dest
        except Exception as e:
            print("download retry", attempt, e, file=sys.stderr)
            time.sleep(30)
    raise SystemExit("static feed download failed")


def rows(z: zipfile.ZipFile, name: str):
    with z.open(name) as fh:
        yield from csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8-sig"))


def write(path: Path, header, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header, extrasaction="ignore")
        w.writeheader()
        w.writerows(data)


def main():
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else download(HERE / "_static.zip")
    z = zipfile.ZipFile(src)
    lon0, lat0, lon1, lat1 = BBOX
    stops = [r for r in rows(z, "stops.txt")
             if r.get("stop_lat") and lon0 <= float(r["stop_lon"]) <= lon1 and lat0 <= float(r["stop_lat"]) <= lat1]
    stop_ids = {r["stop_id"] for r in stops}
    # trips that serve at least two stops inside the box (excludes regional trains that merely touch Kassel Hbf)
    count = {}
    st_keep = []
    st_header = None
    with z.open("stop_times.txt") as fh:
        rd = csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8-sig"))
        st_header = rd.fieldnames
        for r in rd:
            if r["stop_id"] in stop_ids:
                count[r["trip_id"]] = count.get(r["trip_id"], 0) + 1
    trip_ids = {t for t, n in count.items() if n >= 2}
    with z.open("stop_times.txt") as fh:
        for r in csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8-sig")):
            if r["trip_id"] in trip_ids:
                st_keep.append(r)
    trips = [r for r in rows(z, "trips.txt") if r["trip_id"] in trip_ids]
    route_ids = {r["route_id"] for r in trips}
    service_ids = {r["service_id"] for r in trips}
    routes = [r for r in rows(z, "routes.txt") if r["route_id"] in route_ids]
    all_stop_ids = {r["stop_id"] for r in st_keep}
    stops_all = [r for r in rows(z, "stops.txt") if r["stop_id"] in all_stop_ids]
    out = HERE / "static" / "current"
    # skip if the study-area timetable did not change (keeps the repository small)
    import hashlib
    digest = hashlib.md5("".join(f"{r['trip_id']},{r['stop_sequence']},{r['stop_id']},{r['arrival_time']},"
                                 f"{r['departure_time']}\n" for r in st_keep).encode()).hexdigest()
    hfile = out / "hash.txt"
    if hfile.exists() and hfile.read_text().strip() == digest:
        print("study-area timetable unchanged; nothing written")
        if src.name == "_static.zip":
            src.unlink()
        return
    if out.exists():
        shutil.rmtree(out)
    tables = {
        "stops": stops_all, "trips": trips, "routes": routes, "stop_times": st_keep,
        "agency": list(rows(z, "agency.txt")),
    }
    names = set(z.namelist())
    if "calendar.txt" in names:
        tables["calendar"] = [r for r in rows(z, "calendar.txt") if r["service_id"] in service_ids]
    if "calendar_dates.txt" in names:
        tables["calendar_dates"] = [r for r in rows(z, "calendar_dates.txt") if r["service_id"] in service_ids]
    for name, data in tables.items():
        if data:
            write(out / f"{name}.txt.gz", list(data[0].keys()), data)
    (out / "area_stops.txt").write_text("\n".join(sorted(stop_ids)) + "\n", encoding="utf-8")
    hfile.write_text(digest + "\n", encoding="utf-8")
    stamp = dt.date.today().isoformat()
    arch = HERE / "static" / "archive" / stamp
    if arch.exists():
        shutil.rmtree(arch)
    shutil.copytree(out, arch)
    print(f"stops in box {len(stop_ids)}, trips {len(trip_ids)}, routes {len(routes)}, stop_times {len(st_keep)}")
    if src.name == "_static.zip":
        src.unlink()


if __name__ == "__main__":
    main()
