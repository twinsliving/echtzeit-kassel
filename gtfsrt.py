"""Minimal, dependency-free decoder for GTFS-Realtime protobuf feeds.

Only the fields needed for schedule-adherence work are decoded (TripUpdates and VehiclePositions).
Field numbers follow the official gtfs-realtime.proto (https://gtfs.org/realtime/reference/).
No third-party packages are required, so the recorder runs on a bare Python installation
(e.g. a GitHub Actions runner) and offline tests do not depend on PyPI.
"""
from __future__ import annotations

import struct


def _varint(buf: bytes, i: int):
    shift = result = 0
    while True:
        b = buf[i]
        i += 1
        result |= (b & 0x7F) << shift
        if not b & 0x80:
            return result, i
        shift += 7


def _fields(buf: bytes):
    """Yield (field_number, wire_type, value) for one protobuf message."""
    i, n = 0, len(buf)
    while i < n:
        key, i = _varint(buf, i)
        fn, wt = key >> 3, key & 7
        if wt == 0:
            v, i = _varint(buf, i)
        elif wt == 1:
            v = buf[i:i + 8]; i += 8
        elif wt == 2:
            ln, i = _varint(buf, i)
            v = buf[i:i + ln]; i += ln
        elif wt == 5:
            v = buf[i:i + 4]; i += 4
        else:  # groups (3/4) are not used in GTFS-RT
            raise ValueError(f"unsupported wire type {wt}")
        yield fn, wt, v


def _sint(v: int) -> int:
    """int32/int64 fields are two's complement varints."""
    return v - (1 << 64) if v >= (1 << 63) else v


def _str(v: bytes) -> str:
    return v.decode("utf-8", "replace")


def _trip(buf):
    d = {}
    for fn, wt, v in _fields(buf):
        if fn == 1: d["trip_id"] = _str(v)
        elif fn == 2: d["start_time"] = _str(v)
        elif fn == 3: d["start_date"] = _str(v)
        elif fn == 4: d["trip_schedule_relationship"] = v
        elif fn == 5: d["route_id"] = _str(v)
        elif fn == 6: d["direction_id"] = v
    return d


def _vehicle_desc(buf):
    d = {}
    for fn, wt, v in _fields(buf):
        if fn == 1: d["vehicle_id"] = _str(v)
        elif fn == 2: d["vehicle_label"] = _str(v)
    return d


def _event(buf):
    d = {}
    for fn, wt, v in _fields(buf):
        if fn == 1: d["delay"] = _sint(v)
        elif fn == 2: d["time"] = _sint(v)
    return d


def _stu(buf):
    d = {}
    for fn, wt, v in _fields(buf):
        if fn == 1: d["stop_sequence"] = v
        elif fn == 2:
            e = _event(v); d["arr_delay"] = e.get("delay"); d["arr_time"] = e.get("time")
        elif fn == 3:
            e = _event(v); d["dep_delay"] = e.get("delay"); d["dep_time"] = e.get("time")
        elif fn == 4: d["stop_id"] = _str(v)
        elif fn == 5: d["stu_schedule_relationship"] = v
    return d


def _trip_update(buf):
    trip, veh, stus, ts, delay = {}, {}, [], None, None
    for fn, wt, v in _fields(buf):
        if fn == 1: trip = _trip(v)
        elif fn == 2: stus.append(_stu(v))
        elif fn == 3: veh = _vehicle_desc(v)
        elif fn == 4: ts = v
        elif fn == 5: delay = _sint(v)
    return trip, veh, stus, ts, delay


def _position(buf):
    d = {}
    for fn, wt, v in _fields(buf):
        if fn == 1: d["lat"] = struct.unpack("<f", v)[0]
        elif fn == 2: d["lon"] = struct.unpack("<f", v)[0]
    return d


def _vehicle_position(buf):
    d = {}
    for fn, wt, v in _fields(buf):
        if fn == 1: d.update(_trip(v))
        elif fn == 2: d.update(_position(v))
        elif fn == 3: d["current_stop_sequence"] = v
        elif fn == 4: d["current_status"] = v
        elif fn == 5: d["vp_timestamp"] = v
        elif fn == 7: d["stop_id"] = _str(v)
        elif fn == 8: d.update(_vehicle_desc(v))
    return d


def parse_feed(data: bytes):
    """Return (header_timestamp, trip_update_rows, vehicle_position_rows).

    trip_update_rows: one dict per StopTimeUpdate, carrying trip and vehicle fields.
    """
    header_ts = None
    tu_rows, vp_rows = [], []
    for fn, wt, v in _fields(data):
        if fn == 1:
            for hf, _, hv in _fields(v):
                if hf == 3:
                    header_ts = hv
        elif fn == 2:
            for ef, _, ev in _fields(v):
                if ef == 3:
                    trip, veh, stus, ts, delay = _trip_update(ev)
                    for s in stus:
                        row = {**trip, **veh, **s, "tu_timestamp": ts, "trip_delay": delay}
                        tu_rows.append(row)
                elif ef == 4:
                    vp_rows.append(_vehicle_position(ev))
    return header_ts, tu_rows, vp_rows
