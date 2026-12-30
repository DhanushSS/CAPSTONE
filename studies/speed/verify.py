"""Check package checksums and optionally compare a regenerated results folder."""
import gzip
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def payload(path):
    value = path.read_bytes()
    return gzip.decompress(value) if path.suffix == '.gz' else value


def main():
    lines = (ROOT/'MANIFEST.sha256').read_text().splitlines()
    count = 0
    for line in lines:
        digest, name = line.split('  ', 1)
        path = (ROOT/name).resolve()
        if not path.is_relative_to(ROOT) or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise SystemExit('Checksum mismatch for ' + name)
        count += 1
    print('Verified', count, 'package files.')
    if len(sys.argv) == 2:
        directory = Path(sys.argv[1])
        expected = ROOT/'results'
        names = {p.name for p in expected.iterdir() if p.is_file()}
        if {p.name for p in directory.iterdir() if p.is_file()} != names:
            raise SystemExit('The regenerated result filenames differ.')
        for name in sorted(names):
            if payload(expected/name) != payload(directory/name):
                raise SystemExit('Output differs in ' + name)
        print('Matched all', len(names), 'regenerated result files.')


if __name__ == '__main__':
    main()
