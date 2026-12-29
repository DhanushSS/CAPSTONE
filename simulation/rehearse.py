"""Reproduce the frozen example and show the panel a compact local check."""
from pathlib import Path
from tempfile import TemporaryDirectory
from demo import has_signing
from verdicttrace import ghosttrace, pipeline

PIN = "7a2a5a93cc3800414f2492a99577afc1aa87189197a2e4c86eb60faff2f54aa1"
KEY = "3b59fac7de69a89006fbb28ec02bdfcc2c3e97a5161d98f707c05a7a631b2d55"


def require(condition, message):
    if not condition:
        raise SystemExit("Check failed | " + message)


def main():
    reference = Path(__file__).resolve().parent/"reference"
    key = KEY if has_signing() else None
    audit = ghosttrace.verify(reference, pin=PIN, public_key=key)
    require(audit["ok"], str(audit.get("anchor")) + " | inspect the numbered files and copies")
    print("Frozen records |", audit["counts"]["verified"], "verified")
    print("Witness signature |", "verified" if key else "skipped, standard-library pin check only")
    with TemporaryDirectory() as tmp:
        out = Path(tmp)/"trial"
        rows, stats, anchor = pipeline.run(out)
        require(anchor["pin"] == PIN, "fresh run changed the receipt pin")
        for name in ("decisions.jsonl", "endpoint.jsonl", "scored.jsonl", "summary.json",
                     "inputs/can.csv", "inputs/v2x.jsonl", "inputs/channel.jsonl",
                     "inputs/truth.jsonl", "inputs/manifest.json"):
            require((out/name).read_bytes() == (reference/name).read_bytes(), name)
        print(f"Fresh replay | {len(rows)} events and all exported data matched")
        for method, result in stats.items():
            print(f"{method:12} | valid stops {result['valid']['blocked']:2} | "
                  f"malicious stops {result['malicious']['blocked']:2} | "
                  f"unresolved {result['outcomes']['unknown']}")
    print("This checks reproducibility on fixed synthetic inputs only.")


if __name__ == "__main__":
    main()
