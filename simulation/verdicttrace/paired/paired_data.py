"""Two time-aligned, asynchronous views of one synthetic drive, using the lab codec."""

from dataclasses import dataclass
from itertools import accumulate, pairwise
from pathlib import Path

from .. import io
from ..lab.drives import harmonic, piecewise
from ..sim.scenes import key, rng

SIZES = {"train": 80, "calibration": 40, "holdout": 60, "transfer": 60}
CAUSES = {
    "nominal": (),
    "benign_update": (),
    "sensor_drift": (),
    "sensor_fault": (),
    "lookalike_shift": ("can",),
    "unrelated_actor": (),
    "radio_outage": (),
    "can_shift": ("can",),
    "v2x_shift": ("v2x",),
    "dual_shift": ("can", "v2x"),
}
STEP_MS = 100
WIDTH = 60


@dataclass(frozen=True)
class Event:
    event_id: str
    drive: str
    actor: str
    lane: int
    tick_ms: int
    can: tuple
    v2x: tuple


def generate_drive(
    seed,
    split,
    number,
    *,
    observe_source=None,
    smooth=False,
    shared_bias=False,
    observe_capture=None,
):
    """An optional simulator hook samples the physical source before transmission.

    It uses separate random streams and must never affect the original observations.
    Smooth onset and pre-readout bias are opt-in simulator controls only.
    observe_capture receives the noisy, quantized sample at the sensor interface.
    Its position before downstream changes is an additional experimental assumption.
    """
    if split not in SIZES or type(number) is not int or number < 0:
        raise ValueError("invalid drive")
    drive = key("paired-v1", seed, split, number)
    motion = rng(drive, "trajectory")
    shift = split == "transfer"
    speed = (piecewise if shift else harmonic)(motion, "brake")
    distance = list(accumulate(((a + b) * 0.05 for a, b in pairwise(speed)), initial=0.0))
    order = list(CAUSES)
    rng(drive, "schedule").shuffle(order)
    for j, cause in enumerate(order):
        event = key(drive, "window", j)
        setup = rng(event, "scene")
        start = j * WIDTH
        actor, lane = key(drive, "actor"), setup.randint(1, 3)
        sign = setup.choice((-1, 1))
        magnitude = setup.uniform(0.32, 1.6) * sign
        onset = setup.randint(10, 28)
        streams = []
        for side in ["can", "v2x"]:
            radio = side == "v2x"
            noise = rng(event, side)
            gain = (1.6 if shift else 1.0) * (1.2 if radio else 1.0)
            step = (2 if radio else 1) * (2 if cause == "benign_update" else 1)
            samples = []
            delay = (22, 210) if radio and shift else ((18, 115) if radio else (2, 35))
            source = key(event, "other") if radio and cause == "unrelated_actor" else actor
            for t in range(step, WIDTH + 1, step):
                if (radio and cause == "radio_outage") or noise.random() < (
                    0.08 if shift else 0.015
                ):
                    continue
                tick = start + t
                # Motion is shared. Labels describe the observation process, never a feature.
                rate = (speed[tick] - speed[tick - step]) * 10 / step
                progress = min(1.0, max(0.0, (t - onset) / 19))
                if smooth:
                    progress = progress**2 * (3 - 2 * progress)
                sensor_delta = transport_delta = 0.0
                if cause == "sensor_fault" and not radio:
                    sensor_delta = 0.59 * magnitude * progress
                elif cause == "sensor_drift" and not radio:
                    sensor_delta = 0.24 * magnitude * t / WIDTH
                elif cause == "lookalike_shift" and not radio:
                    transport_delta = 0.59 * magnitude * progress
                elif cause in ("can_shift", "v2x_shift", "dual_shift") and side in CAUSES[cause]:
                    transport_delta = magnitude * progress
                tx = tick * STEP_MS
                # Preserve the original draw order and measurements. A retained
                # sample contains the sensor error, including its original noise.
                seen = tx + noise.randint(*delay)
                location = round((distance[tick] + noise.gauss(0, 0.055 * gain)) * 100)
                velocity = round(max(0.0, speed[tick] + noise.gauss(0, 0.06 * gain)) * 100)
                error = noise.gauss(0, 0.19 * gain)
                sensor = rate + sensor_delta
                delivered = sensor + transport_delta
                if observe_capture is not None:
                    observe_capture(event, side, source, lane, tx, round((sensor + error) * 100))
                samples.append(
                    io.Observation(
                        tx, seen, source, lane, location, velocity, round((delivered + error) * 100)
                    )
                )
                if observe_source is not None:
                    # Faults occur at the sensor and propagate to both interfaces.
                    # Transport deviations occur after the optional readout.
                    upstream = delivered if shared_bias else sensor
                    observe_source(event, side, samples[-1], upstream, gain)
            streams.append(tuple(sorted(samples, key=lambda a: a.seen_ms)))
        label = {
            "event_id": event,
            "cause": cause,
            "layers": list(CAUSES[cause]),
            "suspicious": bool(CAUSES[cause]),
        }
        yield Event(event, drive, actor, lane, (start + WIDTH) * STEP_MS + 120, *streams), label


def write_split(folder, split, size, seed):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    can, radio, events, answers = {}, {}, [], []
    for i in range(size):
        for event, label in generate_drive(seed, split, i):
            eid = event.event_id
            if eid in can:
                raise ValueError("duplicate event")
            can[eid], radio[eid] = event.can, event.v2x
            events.append(
                {k: getattr(event, k) for k in ("event_id", "drive", "actor", "lane", "tick_ms")}
            )
            answers.append(label)
    io.write_inputs(folder, can, radio)
    io.write_rows(folder / "events.jsonl", events)
    io.write_rows(folder / "truth.jsonl", answers)


def read_events(folder):
    """Input parser has no dependency on the answer key."""
    can = io.read_can(folder / "can.csv")
    radio = io.read_v2x(folder / "v2x.jsonl")
    seen = set()
    for m in io.read_rows(folder / "events.jsonl"):
        if set(m) != {"event_id", "drive", "actor", "lane", "tick_ms"}:
            raise ValueError("event schema mismatch")
        eid = io.token(m["event_id"])
        if eid in seen:
            raise ValueError("duplicate event")
        seen.add(eid)
        io.token(m["drive"])
        io.token(m["actor"])
        io.number(m["lane"], 1, 12)
        io.number(m["tick_ms"], 1, 10_000_000)
        yield Event(**m, can=tuple(can.get(eid, ())), v2x=tuple(radio.get(eid, ())))
    if (set(can) | set(radio)) - seen:
        raise ValueError("unmatched telemetry")


def answers(folder, ids):
    labels = {}
    for r in io.read_rows(folder / "truth.jsonl"):
        eid = r["event_id"]
        if (
            eid in labels
            or r["layers"] != list(CAUSES[r["cause"]])
            or r["suspicious"] is not bool(r["layers"])
        ):
            raise ValueError("invalid answer record")
        labels[eid] = r
    if set(labels) != set(ids):
        raise ValueError("label coverage mismatch")
    return labels
