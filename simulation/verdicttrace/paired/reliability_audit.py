"""Check the prediction/label join and rebuild the review study from saved traces."""

import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from .. import io
from . import paired_data

ROOT = Path(__file__).parent
COHORTS = {
    "confirm": tuple(range(921, 926)),
    "validation": tuple(range(931, 936)),
    "new": tuple(range(901, 906)),
    "repeat": tuple(range(911, 916)),
    "previous": tuple(range(801, 806)),
}
PROFILES = ("early", "mixed", "late", "lossy", "absent", "spike", "combined")
RULES = ("prior", "checked", "resilient", "quality")
CONDITIONS = ("ordinary", "copy", "blend", "shifted", "shifted_copy", "dropout", "smooth", "bias")
FIELDS = (
    "tp",
    "fp",
    "tn",
    "cleared_positive",
    "review_events",
    "cases",
    "cases_12s",
    "benign_only_cases",
    "positive_in_updates",
    "benign_blocked",
    "positive_blocked",
    "recovered",
    "lost",
    "extra_false",
    "removed_false",
    "isolated_reviews",
    "positives",
    "n",
)
ISSUES = {"paired_uncertainty", "missing_input"}
TABLES = ("overall", "by_seed", "by_cause", "gates")


def rate(n, d):
    return round(n / d, 7) if d else None


def stats(row):
    values = dict(zip(FIELDS, map(int, row), strict=True))
    tp, fp, p, n = (values[k] for k in ("tp", "fp", "positives", "n"))
    reviews, cases = values["review_events"], values["cases"]
    return dict(
        values,
        precision=rate(tp, tp + fp),
        recall=rate(tp, p),
        f1=rate(2 * tp, p + tp + fp),
        missed=p - tp,
        review_fraction=rate(reviews, n),
        fewer_cases=reviews - cases,
        bundle_saving=rate(reviews - cases, reviews),
    )


def validate_ticket(entries, index, lifetime):
    """Reconstruct the expected routing independently, including size and time limits."""
    current = {}
    heads = set()
    benign_heads = set()
    for item, label, action in entries:
        verdict, reason = action[:2]
        head = action[index]
        available = item["time"]
        eid = item["event_id"]
        if verdict == "benign":
            if head is not None:
                raise ValueError("clearance entered queue")
            continue
        expected = eid
        if verdict == "unknown" and reason in ISSUES:
            group = item["actor"], reason, tuple(item["missing"])
            ticket = current.get(group)
            if ticket is None or available - ticket[1] > lifetime or ticket[2] == 3:
                ticket = [eid, available, 0]
                current[group] = ticket
            ticket[2] += 1
            expected = ticket[0]
        if head != expected:
            raise ValueError("missing or incorrectly grouped review")
        if head == eid:
            heads.add(head)
            benign_heads.add(head)
        if label["suspicious"]:
            benign_heads.discard(head)
    return heads, benign_heads


def count_drive(pairs, profile, arm, causes):
    items = [(r, t, r["reviews"][profile][arm]) for r, t in pairs]
    heads, benign_heads = validate_ticket(items, 2, 30_000)
    short, _ = validate_ticket(items, 3, 12_000)
    counts = [0] * len(FIELDS)
    for r, t, (v, reason, head, _) in items:
        base = r["reviews"][profile]["prior"][0]
        pos = t["suspicious"]
        alarm, clear, before = v == "suspicious", v == "benign", base == "suspicious"
        if v not in {"suspicious", "benign", "unknown"} or (clear and base != "benign"):
            raise ValueError("invalid decision or new clearance")
        if r["missing"] and v != "unknown":
            raise ValueError("missing pair did not abstain")
        if (not clear and not head) or (alarm and head != r["event_id"]):
            raise ValueError("decision lost or alert grouped")
        stopped = alarm and r["hold_outcome"] == "blocked"
        update = not clear and head != r["event_id"]
        event = (
            pos and alarm,
            not pos and alarm,
            not pos and clear,
            pos and clear,
            not clear,
            r["event_id"] in heads,
            r["event_id"] in short,
            r["event_id"] in benign_heads,
            pos and update,
            not pos and stopped,
            pos and stopped,
            pos and alarm and not before,
            pos and before and not alarm,
            not pos and alarm and not before,
            not pos and before and not alarm,
            reason == "isolated_sample",
            pos,
            1,
        )
        counts = [x + y for x, y in zip(counts, event, strict=True)]
        cause = causes[t["cause"]]
        cause[v] += 1
        cause["updates"] += int(update)
        cause["shadow_holds"] += int(stopped)
    return counts


def read_seed(raw, seed, seen, manifest):
    path = raw / f"labels-{seed}.jsonl"
    labels = {r["event_id"]: r for r in io.read_rows(path)}
    if len(labels) != 1200 or seen.intersection(labels):
        raise ValueError("label overlap")
    seen.update(labels)
    manifest[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    digest = hashlib.sha256()
    groups = defaultdict(lambda: defaultdict(list))
    views = defaultdict(set)
    source = raw / f"events-{seed}.jsonl.gz"
    with gzip.open(source, "rb") as stream:
        for line in stream:
            digest.update(line)
            rec = json.loads(line)
            condition, eid = rec["condition"], rec["event_id"]
            if condition not in CONDITIONS or eid in views[condition]:
                raise ValueError("duplicate or invalid view")
            if rec["masked"] and (condition != "dropout" or "v2x" not in rec["missing"]):
                raise ValueError("masking failure")
            label = labels[eid]
            if label["suspicious"] is not bool(paired_data.CAUSES[label["cause"]]):
                raise ValueError("invalid label")
            views[condition].add(eid)
            groups[condition][rec["drive"]].append((rec, label))
    if views["ordinary"] | views["shifted"] != set(labels):
        raise ValueError("missing windows")
    for group in CONDITIONS:
        expected = "ordinary" if group in ("ordinary", "copy", "blend", "bias") else "shifted"
        if len(groups[group]) != 60 or views[group] != views[expected]:
            raise ValueError("incomplete or unpaired drive set")
        for pairs in groups[group].values():
            if (
                Counter(t["cause"] for _, t in pairs) != Counter(paired_data.CAUSES.keys())
                or len({r["actor"] for r, _ in pairs}) != 1
                or [r["time"] for r, _ in pairs] != list(range(6120, 60121, 6000))
            ):
                raise ValueError("invalid drive schedule")
    manifest[source.name] = digest.hexdigest()
    return groups


def weights():
    """One set of draws preserves all within-drive, method and profile pairings."""
    gen = np.random.default_rng(90105)
    return np.column_stack(
        [gen.multinomial(60, np.full(60, 1 / 60), size=2000) for _ in range(5)]
    ).astype(float)


def intervals(block, draws):
    totals = (draws @ block.reshape(300, -1).astype(float)).reshape(len(draws), len(RULES), -1)
    tp, fp, _, _, reviews, cases = totals.transpose(2, 0, 1)[:6]
    f1 = 2 * tp / (1200 + tp + fp)
    metrics = {
        "f1": f1,
        "delta_f1": f1 - f1[:, [0]],
        "delta_fp": fp - fp[:, [0]],
        "case_reduction": 1 - cases / reviews[:, [0]],
        "review_delta": reviews - reviews[:, [0]],
    }
    result = [{} for _ in RULES]
    for name, values in metrics.items():
        low, high = np.quantile(values, (0.025, 0.975), axis=0)
        for k in range(len(RULES)):
            result[k][name + "_low"] = float(low[k].round(7))
            result[k][name + "_high"] = float(high[k].round(7))
    return result


def historical(table):
    old_profiles = {
        "early": "journal",
        "late": "late",
        "lossy": "lossy",
        "mixed": "mixed",
        "absent": "motion",
    }
    with (ROOT / "results" / "targets" / "overall.csv").open() as f:
        past = {
            (r["condition"], r["policy"]): r for r in csv.DictReader(f) if r["cohort"] == "fresh"
        }
    matched = 0
    for row in table:
        if (
            row["cohort"] != "previous"
            or row["rule"] != "prior"
            or row["profile"] not in old_profiles
        ):
            continue
        original = past[row["condition"], old_profiles[row["profile"]]]
        for field in ("tp", "fp", "tn", "cleared_positive", "benign_blocked", "positive_blocked"):
            if row[field] != int(original[field]):
                raise ValueError("historical mismatch " + field)
        matched += 1
    if matched != 40:
        raise ValueError("missing historical controls")
    return matched


def gates(rows):
    wanted = {"ordinary": 95, "copy": 90, "bias": 80, "dropout": 85}
    for r in rows:
        name = r["condition"]
        if name not in wanted:
            continue
        group = {k: r[k] for k in ("cohort", "profile", "condition", "rule")}
        limit = wanted[name]
        yield dict(
            group,
            metric="f1",
            target=f">={limit}%",
            value=r["f1"],
            passed=200 * r["tp"] >= limit * (r["positives"] + r["tp"] + r["fp"]),
        )
        if name == "copy":
            yield dict(group, metric="fp", target="<100", value=r["fp"], passed=r["fp"] < 100)


def analyze(raw, folder, traces=None):
    all_rows, seed_rows, cause_rows = [], [], []
    seen = set()
    hashes = {}
    draws = weights()
    for cohort, seeds in COHORTS.items():
        grouped = defaultdict(list)
        causes = defaultdict(lambda: defaultdict(Counter))
        for seed in seeds:
            groups = read_seed(raw, seed, seen, hashes)
            if traces is not None and traces[seed] != hashes[f"events-{seed}.jsonl.gz"]:
                raise ValueError("trace changed during scoring")
            for name in CONDITIONS:
                for profile in PROFILES:
                    key = {"cohort": cohort, "condition": name, "profile": profile}
                    block = np.asarray(
                        [
                            [
                                count_drive(pairs, profile, arm, causes[name, profile, arm])
                                for arm in RULES
                            ]
                            for pairs in groups[name].values()
                        ],
                        dtype=int,
                    )
                    grouped[name, profile].append(block)
                    for i, arm in enumerate(RULES):
                        seed_rows.append(
                            dict(key, rule=arm, seed=seed, **stats(block[:, i].sum(axis=0)))
                        )
        for (name, profile), blocks in grouped.items():
            combined = np.concatenate(blocks)
            uncertainty = intervals(combined, draws)
            base = stats(combined[:, 0].sum(axis=0))
            for i, arm in enumerate(RULES):
                key = {"cohort": cohort, "condition": name, "profile": profile, "rule": arm}
                result = stats(combined[:, i].sum(axis=0))
                if (
                    result["tp"] - base["tp"] != result["recovered"] - result["lost"]
                    or result["fp"] - base["fp"] != result["extra_false"] - result["removed_false"]
                    or result["review_events"] < base["review_events"]
                ):
                    raise ValueError("invalid transitions")
                all_rows.append(
                    dict(
                        key,
                        **result,
                        **uncertainty[i],
                        case_reduction=rate(
                            base["review_events"] - result["cases"], base["review_events"]
                        ),
                        delta_vs_bundled_prior=result["cases"] - base["cases"],
                        delta_reviews=result["review_events"] - base["review_events"],
                    )
                )
                for cause in paired_data.CAUSES:
                    c = causes[name, profile, arm][cause]
                    cause_rows.append(
                        dict(
                            key,
                            cause=cause,
                            alerts=c["suspicious"],
                            cleared=c["benign"],
                            unknown=c["unknown"],
                            updates=c["updates"],
                            shadow_holds=c["shadow_holds"],
                        )
                    )
        print("Audited", cohort, flush=True)
    checks = historical(all_rows)
    tables = dict(
        zip(TABLES, (all_rows, seed_rows, cause_rows, list(gates(all_rows))), strict=True)
    )
    files = {}
    for name, rows in tables.items():
        path = folder / (name + ".csv")
        with path.open("x", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        files[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    io.write_json(
        folder / "manifest.json",
        {
            "cohorts": COHORTS,
            "historical_controls": checks,
            "windows": len(seen),
            "uncompressed_sha256": hashes,
            "table_sha256": files,
            "bootstrap": len(draws),
        },
    )


def verify(folder, expected):
    for name in ["manifest.json", *(k + ".csv" for k in TABLES)]:
        if (folder / name).read_bytes() != (expected / name).read_bytes():
            raise ValueError("replay differs in " + name)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("raw", type=Path)
    args = cli.parse_args()
    with TemporaryDirectory() as tmp:
        analyze(args.raw, Path(tmp))
        verify(Path(tmp), ROOT / "results" / "reliability")
    print("Saved individual decisions, review routes and tables match the replay.")
