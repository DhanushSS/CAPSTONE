"""Compare a frozen reimplementation against archived outputs without evaluating any reviewer code."""
import json,sys
from pathlib import Path
BASE=Path(__file__).resolve().parent
def compare(predicted):
    key=json.loads((BASE/'reference'/'key.json').read_text())
    if not isinstance(predicted,dict) or set(predicted)!=set(key) or not all(v in ('unknown','shared') for v in predicted.values()):
        raise ValueError('Supply exactly one shared or unknown answer for each ID.')
    missed=[k for k in key if predicted[k]!=key[k]]
    return dict(total=len(key),matching=len(key)-len(missed),different_ids=missed)
if __name__=='__main__':
    out=compare(json.loads(Path(sys.argv[1]).read_text()))
    print(json.dumps(out,indent=2))
    sys.exit(bool(out['different_ids']))
