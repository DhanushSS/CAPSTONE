"""Rebuild or check the website snapshot against the tracked single-laptop study."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


SITE = Path(__file__).resolve().parents[1]
ROOT = SITE.parent
SIM = ROOT / "simulation"
REPORTS = ROOT / "reports"
STUDY = SIM / "verdicttrace" / "paired"
EXPERIMENT = "VerdictTrace_Single_Lab/experiment/"
WITNESSES = ("primary", "replica")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def payload(file, element_id):
    script = re.search(r'<script [^>]*?id="' + element_id + r'"[^>]*>(.*?)</script>',
                       file.read_text(encoding="utf-8"), re.S)
    require(script, f"Missing {element_id} in {file.name}")
    return json.loads(script[1])


def encode(obj):
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def validate_case(case, seq, raw, signatures):
    event = json.loads(raw)
    require(case["seq"] == seq and case["digest"] == sha256(raw).hexdigest()
            and case["signatures"] == signatures, f"Incorrect case reference at {seq}")
    for key in ("assessment", "signals", "fleet", "tick_ms", "evidence"):
        require(event[key] == case[key], f"{key} differs at {seq}")
    require(case["event_id"] == event["delivery"]["event_id"]
            and case["received"] == event["delivery"]["observed"]
            and case["shadow"] == event["shadow"]["observed"], f"Delivery mismatch at {seq}")


def ledger_from_kit(kit, data):
    anchors = data["anchors"]
    require(json.loads(kit.read(EXPERIMENT + "witnesses.json")) == anchors,
            "Witness checkpoints differ")
    keys = {name: Ed25519PublicKey.from_public_bytes(bytes.fromhex(anchors[name]["key"]))
            for name in WITNESSES}
    tips = {name: "0" * 64 for name in WITNESSES}
    ledger = []
    # Receipt 1 covers the manifest. The remaining receipts cover cases 2 to 501.
    for seq in range(1, len(data["cases"]) + 2):
        bodies, records = [], []
        for name in WITNESSES:
            base = f"{EXPERIMENT}{name}/outbox/{seq:06}"
            raw = kit.read(base + ".data")
            signed = kit.read(base + ".receipt")
            record = json.loads(signed)
            expected = {"seq": seq, "previous": tips[name], "digest": sha256(raw).hexdigest(),
                        "retained": True, "schema": "ghosttrace-store-1"}
            require(encode(record) == signed and record["item"] == expected,
                    f"Broken {name} receipt at {seq}")
            keys[name].verify(bytes.fromhex(record["signature"]), encode(record["item"]))
            tips[name] = sha256(signed).hexdigest()
            bodies.append(raw)
            records.append(record)
        require(bodies[0] == bodies[1], f"Witness copies differ at {seq}")
        if seq > 1:
            validate_case(data["cases"][seq - 2], seq, bodies[0],
                          [r["signature"] for r in records])
        ledger.append([bodies[0].decode(), *records])
    for name in WITNESSES:
        require(len(ledger) == anchors[name]["count"] and tips[name] == anchors[name]["tip"],
                f"Unexpected checkpoint for {name}")
    return ledger


def build_data():
    files = {}
    checksums = (REPORTS / "VerdictTrace_Single_SHA256SUMS").read_text(encoding="utf-8")
    for file in ("VerdictTrace_Single_Lab.zip", "VerdictTrace_Single_Lab.html",
                 "VerdictTrace_Single_Checkpoint.json"):
        raw = (REPORTS / file).read_bytes()
        require(f"{sha256(raw).hexdigest()}  reports/{file}" in checksums.splitlines(),
                f"Study checksum differs for {file}")
        files[file] = raw
    files["checksums.txt"] = checksums.replace("  reports/", "  ").encode()
    data = payload(REPORTS / "VerdictTrace_Single_Lab.html", "payload")
    refs = payload(SIM / "docs/research/VerdictTrace_Evidence_Index.html", "data")
    require(len(refs) == 155 and all(s["u"].startswith("https://") for s in refs),
            "Review changes to the research index before updating the site")
    require(len(data["cases"]) == 500 and len(data["overall"]) == 24,
            "Review changes to the study before updating the site")
    with ZipFile(REPORTS / "VerdictTrace_Single_Lab.zip") as kit:
        files["receipts.json"] = encode(ledger_from_kit(kit, data))
    files["sources.json"] = encode(refs)
    files["cases.json"] = encode(data.pop("cases"))
    data.pop("by_cause")
    results = STUDY / "results/single"
    for src, dst in [("overall.csv", "VerdictTrace_Single_Benchmarks.csv"),
                     ("by_cause.csv", "VerdictTrace_Single_Causes.csv")]:
        files[dst] = (results / src).read_bytes()
    for f in ("by_seed.csv", "prevalence.csv", "intervals.json", "routing.json"):
        files[f] = (results / f).read_bytes()
    files["protocol.md"] = (STUDY / "SINGLE_PROTOCOL.md").read_bytes()
    for f in (SIM / "docs/VerdictTrace_6.1.1_Overview.pdf",
              SIM / "docs/research/VerdictTrace_Research_Review.pdf",
              REPORTS / "VerdictTrace_Drift_Benchmarks.pdf"):
        files[f.name] = f.read_bytes()
    outputs = {SITE / "dist/research" / k: v for k, v in files.items()}
    outputs[SITE / "dist/data.js"] = b"window.VT=" + encode(data) + b";\n"
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare without writing files")
    args = parser.parse_args()
    outputs = build_data()
    changed = [p for p, raw in outputs.items() if not p.exists() or p.read_bytes() != raw]
    if args.check and changed:
        raise SystemExit("Out of sync: " + ", ".join(str(p.relative_to(ROOT)) for p in changed))
    for path in changed:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(outputs[path])
    print(f"Checked {len(outputs)} outputs and both receipt chains. Updated {len(changed)} files.")


if __name__ == "__main__":
    main()
