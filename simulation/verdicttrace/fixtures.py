"""Generate eight counterfactuals per base drive, with truth kept out of features."""
import hashlib
from random import Random
from .io import Observation, write_inputs, write_rows, write_json, number

# Family, validity of the braking alert, hidden cause, expected observable pattern.
# Cause is never passed to the detector. A source fault can invalidate an alert
# without making it malicious. Each entry represents one warning opportunity.
FAMILIES = (
    ("genuine",     "valid",     "normal",             "consistent"),
    ("rate_change", "valid",     "authorized_change",  "cadence_change"),
    ("sensor",      "fault",     "sensor_fault",       "external_conflict"),
    ("local",       "valid",     "can_anomaly",        "local_conflict"),
    ("external",    "malicious", "v2x_anomaly",        "outside_envelope"),
    ("coordinated", "malicious", "shared_bad_input",   "both_wrong"),
    ("unrelated",   "valid",     "different_actor",    "unpaired"),
    ("ambiguous",   "malicious", "misleading_report",  "external_conflict"),
)


def _history(actor, lane, x, speed, accel, interval, lag, *, claim=None):
    samples = []
    for t in (-2 * interval, -interval, 0):
        velocity = speed + round(accel * t / 1000)
        position = x + round(speed * t / 1000 + accel * t * t / 2_000_000)
        value = claim if claim is not None and t == 0 else accel
        samples.append(Observation(1000 + t, 1000 + t + lag, actor, lane,
                                   position, velocity, value))
    return samples


def build(folder, groups=12, seed=51):
    number(groups, 1, 240)
    number(seed, 0, 2**31-1)
    folder.mkdir(parents=True, exist_ok=False)
    rng = Random(seed)
    can, radio, endpoints, truth = {}, {}, [], []
    for group in range(groups):
        speed, x = rng.randint(1450, 2600), rng.randint(5000, 19000)
        braking = -rng.randrange(480, 801, 20)
        jitter = rng.randint(-28, 28)
        actor = f"track{rng.randrange(100,999)}"
        lane = rng.randint(1, 3)
        latency = rng.randint(7, 22)
        for j, (family, validity, cause, target) in enumerate(FAMILIES):
            case = hashlib.sha256(f"vt1/{seed}/{group}/{j}".encode()).hexdigest()[:12]
            # The follower's CAN carries its own perception track of the lead.
            # It never reads a remote vehicle's private bus.
            physical = braking if validity == "valid" else 0
            local_accel = braking if family == "coordinated" else physical
            remote_accel = braking if family == "coordinated" else physical
            other = family == "unrelated"
            if other:
                local_accel = 0
            can[case] = _history("other" if other else actor, lane, x+jitter, speed,
                                 local_accel, 50 if family == "rate_change" else 100, 4,
                                 claim=0 if family == "local" else None)
            # Two hidden causes share exactly the same visible observations.
            claim = braking if family in ("sensor", "ambiguous") else None
            if family == "external":
                claim = -1830
            radio[case] = _history(actor, lane, x, speed, remote_accel, 100, latency,
                                   claim=claim)
            truth.append(dict(case=case, group=group+1, family=family, validity=validity,
                              cause=cause, expected_pattern=target, physical_accel=physical))
            # Transport varies independently of labels, shared by every policy.
            # Same schedule for every member of the paired base run.
            mode = {2: "loss", 5: "unobserved", 8: "late", 10: "bypass"}.get(
                group % 12, "normal")
            endpoints.append(dict(case=case, mode=mode, delay_ms=18 + group % 7))
    write_inputs(folder, can, radio)
    write_rows(folder/"truth.jsonl", truth)
    write_rows(folder/"channel.jsonl", endpoints)
    write_json(folder/"manifest.json", dict(schema="vt-lab/1", groups=groups, seed=seed,
               events=len(truth), frames=3*len(truth), reports=3*len(truth),
               classification="synthetic integration fixtures", event_ms=1000))
