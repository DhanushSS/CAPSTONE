"""Only this stage and the final analyst view are allowed to open the answer key."""
from collections import Counter
from .io import read_rows


def ratio(n, d):
    return round(n/d, 6) if d else None


def summarize(scored):
    outcomes = Counter(row["delivery"] for row in scored)
    result = dict(total=len(scored), outcomes=dict(outcomes))
    for label in ("valid", "malicious", "fault"):
        rows = [r for r in scored if r["truth"]["validity"] == label]
        blocks = sum(r["delivery"] == "blocked" for r in rows)
        unknown = sum(r["delivery"] == "unknown" for r in rows)
        result[label] = dict(n=len(rows), blocked=blocks, unresolved=unknown,
            confirmed_rate=ratio(blocks, len(rows)), upper_bound=ratio(blocks+unknown, len(rows)))
    answered = [r for r in scored if r["decision"]["hypothesis"] != "unknown"]
    errors = sum(r["truth"]["expected_pattern"] != r["decision"]["pattern"] for r in answered)
    result.update(answers=len(answered), coverage=ratio(len(answered), len(scored)),
                  pattern_errors=errors, pattern_risk=ratio(errors, len(answered)),
                  unintended_receipts=sum(r["decision"]["action"] in ("QUARANTINE", "REJECT")
                                          and r["delivery"] in ("late", "received") for r in scored))
    return result


def grade(rows, truth_file):
    key = list(read_rows(truth_file))
    truth = {r["case"]: r for r in key}
    events = {r["case"] for r in rows}
    if len(truth) != len(key) or set(truth) != events or len(rows) != len(events):
        raise ValueError("one truth and one prediction are required per case")
    return [dict(row, truth=truth[row["case"]]) for row in rows]
