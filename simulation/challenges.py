"""Live, non-destructive evidence demonstration. Creates fresh disposable data."""
from pathlib import Path
from tempfile import TemporaryDirectory
from verdicttrace import pipeline, ghosttrace


def run():
    with TemporaryDirectory() as tmp:
        root = Path(tmp)/"lab"
        rows, _, anchor = pipeline.run(root, groups=1)
        primary = root/"records/0001.json"
        replica = root/"witness/copies/0001.json"
        receipt = root/"witness/receipt.json"
        original = primary.read_bytes()
        receipt_data = receipt.read_bytes()

        def check(stage, expected):
            audit = ghosttrace.verify(root, **anchor)
            actual = (audit["records"][0]["status"] if audit["anchor"] == "verified"
                      else audit["anchor"])
            print(f"{stage:<36} {actual}")
            if actual != expected:
                raise RuntimeError(f"Expected {expected}, got {actual}")

        print(f"Isolated trial | {len(rows)} records | no saved evidence is changed")
        check("Original record", "verified")
        primary.write_bytes(original + b" ")
        check("One extra byte", "mismatch")
        primary.unlink()
        check("Primary missing, copy retained", "recoverable")
        primary.write_bytes(replica.read_bytes())
        check("Restored from matching copy", "verified")
        primary.unlink()
        replica.unlink()
        check("Both payloads missing", "unavailable")
        receipt.unlink()
        check("Witness outage", "receipt_unavailable")
        receipt.write_bytes(receipt_data)
        primary.write_bytes(original)
        check("Restored primary and receipt", "verified")


if __name__ == "__main__":
    run()
