"""Run the pinned simulation generator with disjoint seeds in a new directory."""
import argparse
from pathlib import Path
import subprocess
import sys

STUDIES = Path(__file__).resolve().parents[1]
BIAS = STUDIES / 'bias'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--repeat',action='store_true')
    args = parser.parse_args()
    dest = args.destination.resolve()
    dest.mkdir(parents=True, exist_ok=False)
    text = (BIAS / ('confirm_generate.py' if args.repeat else 'generate.py')).read_text()
    replacements = [('720000','930000'),('722000','932000')] if args.repeat else [('710000', '910000'), ('712000', '912000'),
                                  ('714000', '914000'), ('714100', '914100'), ('713999', '913999')]
    for original, replacement in replacements:
        assert original in text
        text = text.replace(original, replacement)
    generator = dest / 'generate.py'
    generator.write_text(text)
    subprocess.run([sys.executable, '-B', str(generator), str(STUDIES), str(BIAS / 'rebuild'),
                    str(dest / 'raw'), str(dest / 'data'), '--jobs', '4'], check=True)


if __name__ == '__main__':
    main()
