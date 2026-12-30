"""Restore the recorded inputs offline. Verify every file against the original study."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
RECORDS = ROOT / "records"
STUDIES = ("speed", "motion", "checkpoint")
DRIVE = re.compile(r"(?:data/[a-z_]+|gap_inputs)/[0-9]{6}\.json\.gz")


def digest(data):
    return sha256(data).hexdigest()


def expected_inputs(study):
    manifest = ROOT / study / "MANIFEST.sha256"
    expected = {}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        signature, relative = line.split("  ", 1)
        if DRIVE.fullmatch(relative):
            expected[f"{study}/{relative}"] = signature
    if not expected:
        raise ValueError(f"No input files found in {manifest}")
    return expected


def restore(studies):
    expected = {}
    for study in studies:
        expected.update(expected_inputs(study))
    index = json.loads((RECORDS / "index.json").read_text(encoding="utf-8"))
    added = kept = 0
    for name, info in index.items():
        folders = [d for d in info["destinations"] if d.split("/")[0] in studies]
        if not folders:
            continue
        if not re.fullmatch(r"[0-9]{6}-[0-9]{6}\.zip", name):
            raise ValueError(f"Invalid archive name {name}")
        archive = RECORDS / name
        if digest(archive.read_bytes()) != info["sha256"]:
            raise ValueError(f"Archive checksum mismatch in {name}")
        with ZipFile(archive) as bundle:
            for entry in bundle.infolist():
                if not re.fullmatch(r"[0-9]{6}\.json\.gz", entry.filename):
                    raise ValueError(f"Invalid entry {entry.filename}")
                data = bundle.read(entry)
                signature = digest(data)
                for folder in folders:
                    key = f"{folder}/{entry.filename}"
                    if expected.pop(key, None) != signature:
                        raise ValueError(f"Unexpected, repeated or changed input {key}")
                    target = ROOT / key
                    if target.resolve() != target:
                        raise ValueError(f"Refusing a symbolic link in {key}")
                    if target.exists():
                        if digest(target.read_bytes()) != signature:
                            raise ValueError(f"Keeping modified file {key}. Move it before retrying.")
                        kept += 1
                        continue
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with target.open("xb") as handle:
                        handle.write(data)
                    added += 1
    if expected:
        raise ValueError(f"Missing {len(expected)} inputs, including {next(iter(expected))}")
    print(f"Verified {added + kept:,} inputs. Restored {added:,} and kept {kept:,} unchanged.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", choices=STUDIES, nargs="?", help="Default is all three studies")
    args = parser.parse_args()
    restore([args.study] if args.study else STUDIES)
