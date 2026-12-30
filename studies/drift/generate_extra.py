"""Regenerate only the two additional cohorts for the retrospective calibration."""
import argparse
from pathlib import Path
import generate_inputs as original

EXTRA = {"sumo_offset": ("standard", 658000, 100),
         "stops_offset": ("stop_start", 660000, 100)}

if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("dest",type=Path)
    args.add_argument("--jobs",type=int,default=4)
    cli = args.parse_args()
    original.FRESH = EXTRA
    original.generate_fresh(cli.dest,cli.jobs)
