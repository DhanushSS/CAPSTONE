"""Compare an independent deadline run with the exact five archived files."""
from pathlib import Path
import sys
here=Path(__file__).resolve().parent/'results'
other=Path(sys.argv[1]).resolve()
if other==here or not other.is_dir():raise SystemExit('expected a separate results directory')
names={p.name for p in here.iterdir() if p.is_file() and not p.name.startswith('.')}
if len(names)!=5 or names!={p.name for p in other.iterdir() if p.is_file() and not p.name.startswith('.')}:
    raise SystemExit('result inventories differ')
for name in sorted(names):
    if (other/name).read_bytes()!=(here/name).read_bytes():raise SystemExit('different file '+name)
print('All five outputs match byte for byte.')
