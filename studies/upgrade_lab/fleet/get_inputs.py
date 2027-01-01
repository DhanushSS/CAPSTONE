"""Fetch and verify exactly four public CAM archives."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'simulation'))
from verdicttrace.bench import data
if __name__=='__main__':
    for source in (data.VEREMI,data.STOP,data.URBAN,data.URBAN_STOP):
        print(data.acquire(Path(sys.argv[1]),source,fetch=True))
