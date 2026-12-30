"""Strict file boundaries. The detector only receives decoded observations."""
import csv
import json
import re
import struct
from collections import defaultdict
from dataclasses import dataclass, asdict
from pathlib import Path

CAN_FIELDS = ("case", "tx_ms", "seen_ms", "actor", "lane", "can_id", "data")
V2X_FIELDS = {"case", "tx_ms", "seen_ms", "actor", "lane", "x_cm", "speed_cms", "accel_cmps2"}
# Artificial, isolated eight-byte CAN payload for this lab. No vehicle DBC.
# Signed acceleration, unsigned speed, signed longitudinal position.
FRAME = struct.Struct(">hHi")


@dataclass(frozen=True)
class Observation:
    tx_ms: int
    seen_ms: int
    actor: str
    lane: int
    x_cm: int
    speed_cms: int
    accel_cmps2: int


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def write_json(path, value):
    Path(path).write_bytes(canonical(value) + b"\n")


def write_rows(path, values):
    with Path(path).open("wb") as f:
        for row in values:
            f.write(canonical(row) + b"\n")


def _unique(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("duplicate JSON key")
    return obj


def read_rows(path):
    with Path(path).open(encoding="utf-8") as f:
        for index, line in enumerate(f, 1):
            try:
                value = json.loads(line, object_pairs_hook=_unique)
                if not isinstance(value, dict):
                    raise ValueError("expected one JSON object")
                yield value
            except ValueError as err:
                raise ValueError(f"{Path(path).name}:{index} {err}") from err


def number(v, low, high):
    if type(v) is not int or not low <= v <= high:
        raise ValueError(f"expected integer within {low}..{high}")
    return v


def token(v):
    if not isinstance(v, str) or not re.fullmatch("[a-zA-Z0-9_-]{1,40}", v):
        raise ValueError("expected an opaque ID")
    return v


def _observation(o):
    tx = number(o["tx_ms"], 0, 10_000_000)
    # Lab time is synchronized. Reject time travel.
    return Observation(tx, number(o["seen_ms"], tx, 10_000_000), token(o["actor"]),
                       number(o["lane"], 1, 12), number(o["x_cm"], -10**7, 10**7),
                       number(o["speed_cms"], 0, 10000),
                       number(o["accel_cmps2"], -4000, 4000))


def read_can(path):
    groups = defaultdict(list)
    with Path(path).open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        if tuple(reader.fieldnames or ()) != CAN_FIELDS:
            raise ValueError("CAN column mismatch, unexpected field or label")
        for i, row in enumerate(reader, 2):
            try:
                if None in row or row["can_id"] != "0x451" or not re.fullmatch(
                        r"[0-9a-fA-F]{16}", row["data"] or ""):
                    raise ValueError("unexpected frame ID or payload length")
                accel, speed, x = FRAME.unpack(bytes.fromhex(row["data"]))
                for key in ("tx_ms", "seen_ms", "lane"):
                    if not re.fullmatch("[0-9]{1,8}", row[key] or ""):
                        raise ValueError("expected decimal field")
                    row[key] = int(row[key])
                obs = _observation(dict(row, x_cm=x, speed_cms=speed, accel_cmps2=accel))
                groups[token(row["case"])].append(obs)
            except (TypeError, ValueError) as err:
                raise ValueError(f"CAN line {i}: {err}") from err
    return dict(groups)


def read_v2x(path):
    groups = defaultdict(list)
    for i, row in enumerate(read_rows(path), 1):
        if set(row) != V2X_FIELDS:
            raise ValueError(f"V2X line {i}: unexpected field, missing value or label")
        groups[token(row["case"])].append(_observation(row))
    return dict(groups)


def write_inputs(folder, can, radio):
    with (folder / "can.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAN_FIELDS, lineterminator="\n")
        w.writeheader()
        for case, history in can.items():
            for o in history:
                payload = FRAME.pack(o.accel_cmps2, o.speed_cms, o.x_cm)
                w.writerow(dict(case=case, tx_ms=o.tx_ms, seen_ms=o.seen_ms, actor=o.actor,
                                lane=o.lane, can_id="0x451", data=payload.hex()))
    write_rows(folder / "v2x.jsonl",
               (dict(case=case, **asdict(o)) for case, rows in radio.items() for o in rows))
