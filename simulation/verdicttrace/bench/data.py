"""Read pinned archives in memory without extracting or executing supplied programs."""
import csv
import hashlib
import io
import json
import math
import os
import re
import tempfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from zipfile import ZipFile


@dataclass(frozen=True)
class Source:
    record: str
    filename: str
    size: int
    sha256: str

    @property
    def url(self):
        return f"https://zenodo.org/records/{self.record}/files/{self.filename}?download=1"


GEM = Source("18283067", "GEM_CAN_Dataset_R2.zip", 2_438_377,
             "4cf59d12bd12986473f66e8942cf977872ca8a7b80ab4c25c99a368707334c3a")
VEREMI = Source("19665762", "InTAS_highway_2_feignedBraking.zip", 20_835_110,
                "248e81a6ba14bbcbb7c6a7c39f4db8ddb619a627823d66b4d23e699bbce8f00e")
STOP = Source("19665762", "InTAS_highway_2_suddenStop.zip", 19_494_560,
              "7e2f453239badfe9ea48bcbc2e9d76b47bc2ef1af24fc676df72e237fd6a5cd3")
URBAN = Source("19665762", "InTAS_urban_2_feignedBraking.zip", 158_056_155,
               "57771389d5e0c555be03c51e89a890c4bd3f01b5e2d68c00c3647565690a5993")
URBAN_STOP = Source("19665762", "InTAS_urban_2_suddenStop.zip", 145_800_015,
                    "5e86de83e0b221ef1fd23083675dccbecd829435d8b1b742a0365372d3f8653c")


def check(path, spec):
    sha = hashlib.sha256()
    with path.open("rb") as f:
        while block := f.read(1024*1024):
            sha.update(block)
    if path.stat().st_size != spec.size or sha.hexdigest() != spec.sha256:
        raise ValueError(f"{spec.filename} has unexpected size or checksum. Preserve it and use a clean directory.")
    return path


def acquire(folder, spec, fetch=False):
    dst = Path(folder)/spec.filename
    if dst.exists():
        return check(dst, spec)
    if not fetch:
        raise FileNotFoundError(f"No {dst}. Run with --fetch or obtain the exact version from {spec.url}")
    dst.parent.mkdir(exist_ok=True, parents=True)
    request = urllib.request.Request(spec.url, headers={"User-Agent": "VerdictTrace/0.2 academic benchmark"})
    with tempfile.TemporaryDirectory(dir=dst.parent) as tmp:
        partial = Path(tmp)/"archive"
        with urllib.request.urlopen(request, timeout=90) as response, partial.open("xb") as f:
            if not response.geturl().startswith("https://"):
                raise ValueError("Expected secure download")
            total = 0
            while block := response.read(262144):
                total += len(block)
                if total > spec.size:
                    raise ValueError("Archive exceeds pinned size")
                f.write(block)
        check(partial, spec)
        if dst.exists():
            return check(dst, spec)
        os.replace(partial, dst)
    return dst


@dataclass(frozen=True)
class Frame:
    channel: int
    payload: bytes


@dataclass
class Capture:
    frames: list
    truth: list
    categories: list
    reversals: int
    adjacent_ties: int
    timestamps: list


def read_can_stream(stream, scenario):
    """Ground truth and capture metadata are kept outside the model inputs."""
    reader = csv.DictReader(stream, strict=True)
    fields = ["timestamp", "arbitration_id", "dlc"] + [f"data{i}" for i in range(8)] + ["label"]
    if scenario:
        fields.append("Attack_Type")
    if reader.fieldnames != fields:
        raise ValueError("Unexpected GEM-CAN columns")
    result = Capture([], [], [], 0, 0, [])
    for i, r in enumerate(reader, 2):
        try:
            if None in r or None in r.values():
                raise ValueError("wrong number of fields")
            stamp = float(r["timestamp"])
            if not math.isfinite(stamp) or stamp < 0:
                raise ValueError("invalid timestamp")
            if not re.fullmatch(r"[0-9a-fA-F]{1,8}", r["arbitration_id"]):
                raise ValueError("bad arbitration ID")
            channel = int(r["arbitration_id"], 16)
            if channel > 0x1fffffff or r["dlc"] != "8":
                raise ValueError("expected eight-byte release profile")
            octets = [r[f"data{n}"] for n in range(8)]
            if not all(re.fullmatch(r"[0-9a-fA-F]{1,2}", value) for value in octets):
                raise ValueError("malformed hex byte")
            if r["label"] not in ("0", "1"):
                raise ValueError("expected binary label")
            category = r.get("Attack_Type", "Normal")
            y = int(r["label"])
            if not category or (category == "Normal") != (y == 0):
                raise ValueError("inconsistent label")
            result.frames.append(Frame(channel, bytes(int(v, 16) for v in octets)))
            result.truth.append(y)
            result.categories.append(category)
            if result.timestamps:
                result.reversals += stamp < result.timestamps[-1]
                result.adjacent_ties += stamp == result.timestamps[-1]
            result.timestamps.append(stamp)
        except (ValueError, TypeError) as err:
            raise ValueError(f"Invalid GEM-CAN record {i}: {err}") from err
    if not result.frames:
        raise ValueError("empty capture")
    return result


def can_data(path):
    captures = []
    base = "GEM_CAN_Dataset_R2/"
    with ZipFile(check(path, GEM)) as z:
        for name in ("GEM_Normal_Driving_Raw_Labeled.csv", "GEM_Attack_Scenario_Raw_Labeled.csv"):
            with z.open(base+name) as f:
                captures.append(read_can_stream(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""),
                                                scenario=len(captures) == 1))
        # Metadata check only. The CSV documentation and raw capture header use different units.
        with z.open(base+"PCAN_Files/GEM_Attack_Scenario_Raw.trc") as trace:
            header, times = [], []
            for line in trace:
                if line.startswith(b";"):
                    header.append(line)
                elif line.strip():
                    times.append(float(line.split()[1]))
            if not any(b"[ms]" in line for line in header) or times != captures[1].timestamps:
                raise ValueError("unexpected raw timestamp provenance")
    return captures


@dataclass(frozen=True)
class Motion:
    received_ns: int
    sent_ns: int
    alias: int
    speed: float
    accel: float
    x: float
    y: float


def finite(v):
    if type(v) not in (int, float) or not math.isfinite(v):
        raise ValueError("expected finite measurement")
    return float(v)


def whole(v):
    if type(v) is not int or v < 0:
        raise ValueError("expected nonnegative integer")
    return v


def decode_cam(row):
    """Allowlist observables. IDs in the separate key are solely for duplicate checks."""
    sent, rcv = whole(row["sendTime"]), whole(row["rcvTime"])
    if sent > rcv:
        raise ValueError("reception before transmission")
    state = row["sender"]
    pos = state["pos"]
    if isinstance(pos, str):
        pos = [float(x) for x in pos.split(",")]
    if not isinstance(pos, list) or len(pos) != 3:
        raise ValueError("expected three-dimensional position")
    x, y, _ = map(finite, pos)
    obs = Motion(rcv, sent, whole(row["sender_alias"]), finite(state["spd"]),
                 finite(state["acl"]), x, y)
    truth = whole(row["attacker"])
    if truth not in (0, 1) or not isinstance(row["sender_id"], str) or not row["sender_id"]:
        raise ValueError("invalid CAM annotation")
    key = (row["sender_id"], whole(row["messageID"]), sent)
    return obs, truth, key


def ordered_messages(rows):
    if not isinstance(rows, list):
        raise ValueError("expected a CAM array")
    last = -1
    for i, row in enumerate(rows, 1):
        try:
            obs, truth, key = decode_cam(row)
            if obs.received_ns < last:
                raise ValueError("unsorted receiver history")
            last = obs.received_ns
            yield obs, truth, key
        except (KeyError, TypeError, ValueError) as err:
            raise ValueError(f"CAM row {i}: {err}") from err


def cam_files(path, split, source=VEREMI):
    if split not in ("Train", "Validation", "Test"):
        raise ValueError("unknown publisher split")
    with ZipFile(check(path, source)) as outer:
        inner = [n for n in outer.namelist() if f"/{split}/" in n and n.endswith(".zip")]
        if len(inner) != 1:
            raise ValueError("missing or ambiguous publisher split")
        with ZipFile(io.BytesIO(outer.read(inner[0]))) as z:
            receivers = set()
            for name in sorted(z.namelist()):
                if not name.endswith(".json"):
                    continue
                receiver = name.replace("\\", "/").rsplit("/", 1)[-1]
                if receiver in receivers or not re.fullmatch(r"veh_\d+\.json", receiver):
                    raise ValueError("unexpected receiver file")
                receivers.add(receiver)
                with z.open(name) as f:
                    yield ordered_messages(json.load(f))
            if not receivers:
                raise ValueError("empty publisher split")
