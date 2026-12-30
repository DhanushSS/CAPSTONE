# VerdictTrace · Position drift and short gaps

[One-page report](../../reports/VerdictTrace_Drift_Benchmarks.pdf) · [Offline comparison](VerdictTrace_Drift_Lab.html) · [Technical note](PAPER.md) · [Main results](results/benchmarks.csv) · [Distance correction](results/offset_summary.csv) · [Timing](results/timing.csv)

Two speed channels can copy the wrong car. The new reviewer checks the reported speeds without trusting the longitudinal position records. An optional experiment supplies one additional simulated distance per second. All inputs are synthetic. There is no connection to a vehicle.

On 200 new SUMO drives, the combined rule identified **2,614 of 3,000** shared faults still open after earlier decisions. The previous fixed-offset checkpoint identified **1,559**. The combined rule requires a reliable extra measurement and a minimum gap between faults. In a deliberately short one-second healthy gap, it raised 954 false alarms in 1,000 trials. Keep these options disabled when their assumptions cannot be justified.

Download the HTML file and open it locally. Choose a drive set and condition to see which methods failed. In the speed and distance experiment, try **Both position tracks drift** and **Extra distance reading drifts**. In the correction experiment, try **Ten-second distance error**. All 77 views run offline.

## Quick verification

Use Python 3.12 with assertions enabled. Start in this directory within a clone or extracted repository. The verification and replay use the standard library. This study reads the ZIP archives directly, including the earlier ones under [records](../records). It does not require the input restoration step used by the older studies.

```sh
python3 -B verify.py
python3 -B -m unittest test_drift
```

## Recompute the tables

Choose a new output directory. The main replay creates it. Use fewer workers on smaller computers. Each script refuses to overwrite existing results.

```sh
python3 -B replay_study.py repeat --jobs 4
python3 -B drift_summary.py repeat
python3 -B timing.py repeat
python3 -B audit.py repeat
python3 -B offset_test.py repeat --jobs 4
python3 -B offset_summary.py repeat
python3 -B verify.py --compare repeat
python3 -B viewer.py comparison.html --results repeat
```

The saved study includes all individual decisions. CSV fields named for methods use 1 for a new shared-source diagnosis and 0 otherwise. A zero can mean either an earlier answer or an abstention. Check the earlier column in the main table and prior in the correction table. Files ending in `_drives.csv` record input fingerprints and measurements or correction limits. One-second travel is stored as 120 pipe-separated micrometre values with empty entries for unavailable readings. The comparison files contain paired intervals and the counts of newly detected and lost cases.

## Optional traffic reconstruction

The five new archives contain a gzip-compressed JSON record per drive. Rebuilding the underlying simulated trajectories requires SUMO 1.26.0, NumPy 2.3.5 and SimPy 4.1.1. The replay above works without those packages. This example uses a Unix shell.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r ../checkpoint/previous/simulator/sumo_study/requirements.txt
python -B generate_inputs.py fresh --jobs 4
python -B generate_extra.py extra --jobs 4
python -B verify.py --inputs fresh extra
```

| Seed ranges | Drives | Role |
| --- | ---: | --- |
| 648000–648299 and 650000–650199 | 500 | Previous SUMO and stop-and-start inputs |
| 654000–654199 and 656000–656099 | 300 | New main comparison |
| 658000–658099 and 660000–660099 | 200 | New distance correction check |
| 646000–646099 | 100 | Previously recorded timing examples, analyzed separately |

The first three rows cover 1,000 distinct drives. The correction experiment reuses the first 800. The gap examples use an earlier set and deliberately bypass the classifier. Do not pool repeated conditions as independent drives.

## Using a reviewer

- [evidence.py](evidence.py) contains the observation-only method. Supply arrival timestamps in milliseconds, speeds in micrometres per second and distance in micrometres. The inputs start at tick one. Reference and distance records must already meet their reporting deadlines. With no explicit assumptions the entry point leaves the previous result in place.
- [calibration.py](calibration.py) offers a separate retrospective correction for one constant bias over a two-minute recording. It requires the entire log, a caller-supplied limit on affected seconds, and the same timing premises for bridging.
- [PLAN.md](PLAN.md) and [OFFSET_PLAN.md](OFFSET_PLAN.md) show the order of the two studies. The first results motivated the second. The SHA-256 lists check file integrity only. Neither analysis was externally preregistered.
- [audit.py](audit.py) separately reconstructs the primary busy-link speed and distance evidence. It enumerates the admissible pairs and uses the recorded earlier eligibility. It does not validate the upstream classifier or supply an external data source.
