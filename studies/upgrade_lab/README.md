# VerdictTrace research experiments

| Study | What to inspect | Offline viewer |
| --- | --- | --- |
| [Receiver](receiver/README.md) | Trained model, two-window detector, delivery audit and review queue | [Receiver lab](receiver/VerdictTrace_Receiver_Lab.html) |
| [Fleet](fleet/README.md) | Local memory, delayed peer reports and false alerts | [Fleet results](fleet/VerdictTrace_Fleet_Results.html) |
| [Motion, CAN and V2X](PLAN.md) | Speed recovery, sensor errors and public datasets | [Research results](VerdictTrace_Research_Results.html) |

Download an HTML file and open it locally. Run all commands from the repository root. The experiments use the [ec9cce16 baseline](https://github.com/DhanushSS/CAPSTONE/tree/ec9cce16a21e7d75c558f37b3987175bd6473329). No vehicle hardware is involved.

## Verify the saved results

These checks use the Python 3.12 standard library with assertions enabled.

```sh
python3 -B studies/upgrade_lab/receiver/verify.py
python3 -B studies/upgrade_lab/fleet/verify_fleet.py
python3 -B studies/upgrade_lab/verify_results.py
```

## Rerun the 700-drive motion experiment

The repository contains code and aggregate results. Generate the synthetic drives locally in a fresh checkout. The generator uses separate seed ranges for the initial 500 drives and the 200-drive repeat. The receiver demo and the three checks above do not require these drives.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r studies/upgrade_lab/requirements.txt -r studies/bias/requirements.txt
python -B studies/restore.py
python -B studies/upgrade_lab/generate_new.py new-inputs/initial
python -B studies/upgrade_lab/generate_new.py new-inputs/repeat --repeat
python -B studies/upgrade_lab/replay.py my-replay --inputs new-inputs
```

The runner executes eight regression tests and compares six regenerated files with the stored CSV rows. It declines to overwrite existing output directories. The offline numbers concern test cases in this kit. No new performance claim follows from a successful replay.

## Rerun the CAN and V2X comparisons

The third-party archives are excluded. The first command fetches the five public archives from their publishers and verifies the pinned versions, about 330 MiB. Use `--run` instead of `--fetch` for cached files. The second command reruns every comparison, including the synthetic tests. The public models can take several minutes on a laptop. Different numerical library builds may lead to small changes in thresholds. The runner reports any mismatch, including its file and row.

```sh
python -B simulation/benchmark.py --fetch --data public-inputs --out public-baseline
python -B studies/upgrade_lab/replay.py my-full-replay --inputs new-inputs --public public-inputs
```

Sources include [Tavasoli et al., GEM-CAN v2](https://zenodo.org/records/18283067) and [Hermann et al., VeReMi NextGen](https://doi.org/10.5281/zenodo.19665762). See [dataset documentation](https://veremi-dataset.github.io/veremi-nextgen) and the hashes in `simulation/verdicttrace/bench/data.py`. No raw GEM-CAN frames or VeReMi sender histories are redistributed. The team retains its project rights as described in RIGHTS.md.

## Reading the results

The motion and earlier CAN and V2X result files are under `studies/upgrade_lab/results`. The first study was exploratory. REPEAT_PLAN.md documents the 200-drive follow-up written before generation. It was an internal repeat on the same generator family. Public recordings had already been examined. The follow-up models and sensor tests were designed after earlier weaknesses appeared.

| File | What each row means |
| --- | --- |
| speed.csv, repeat.csv | One group, bias condition and method. Recovery is a percentage of previously unresolved shared faults. False counts are new warnings on all other open decisions. Low and high are paired 95% bootstrap endpoints in percentage points against wide, with 5,000 whole-drive samples stratified by traffic type. |
| drive_scores.csv, repeat_drives.csv | Per-drive counts. The same seeds recur across methods and stress conditions. The support indicator concerns the entire model or prefix. A fallback or earlier prefix may still issue warnings. |
| evidence.csv | All 13,669 open checkpoints in the random two-change repeat. Bounds, gap and increment_error are integer micrometres per second. A positive gap indicates disjoint ranges. These are plain diagnostic records. They are unsigned and have no independent forensic witness. |
| stress.csv | Sensitivity to different declared and simulated error levels, dropped observations, persistent offset and source mismatch. This uses the two fixed changes. |
| transfer.csv | Public simulated motion with artificial pairing, sensor samples and faults. Confidence intervals resample pairs. The public recorded attack labels are excluded after source filtering. |
| can.csv, pairs.csv, cadence.csv, can_check.csv | Per-frame comparisons with the calibration and final normal segments, multiple persistence lengths, timing controls, category counts and channel-removal checks. The timestamp offsets are descriptive only. |
| v2x.csv, v2x_history.csv, v2x_blend.csv, v2x_joint.csv | Receiver-level scores in fractions. Weighted F1 divides each broadcast's weight among its receptions. Columns tp, fp, tn and fn are unweighted reception counts. Jitter is the maximum per-coordinate perturbation in metres. Channel_noise is the corresponding speed and acceleration perturbation in m/s and m/s². Negative speeds are clipped at zero. |

### Method key

* **wide** allows up to ±1 m/s auxiliary bias to change arbitrarily. **gradual** caps change at 0.05 m/s each second. **one_plus_fallback** uses the previous one-change family and allows unrestricted fallback. **two_budget** adds a conservative two-change feasibility check to wide. It does not jointly solve every state and mode constraint.
* **motion_wide** first calculates unrestricted speed bounds and then narrows them using simulated velocity changes and distance. **distance_increment** applies motion before the auxiliary projection and adds the two-change test. Its difference from motion_wide includes both ordering and assumptions. **forward_motion** omits reference packets and the reverse pass. Eligibility remains inherited.
* **distance_only** uses travel without measured increments. **distance_path** also uses intermediate speed limits. **increment_only** omits travel in the two-change variant. **larger_noise**, **underestimated_noise** and **wrong_vehicle** in speed.csv use the two-change variant unless prefixed with wide_. The repeat applies all motion stress cases to the unrestricted model.
* **five_seconds** is the original automatic cutoff. **review_cut** counts the previous review queue as alerts for a comparison only. **speed_memory** excludes coordinates. **motion_memory** adds short-term motion history. **spread** adds statistics of recently reported stopped positions and coordinate-noise training. **union** recalibrates the maximum normalized score. **joint_spread** trains on mixed speed, acceleration and position errors. All follow-up models are exploratory.
* The speed simulator uses ten samples per second. It generates the extra increments by perturbing differences of the intended vehicle’s simulated speeds. The detector only receives those noisy increments, distance and masks. The old auxiliary speed and distance share an availability mask. A physical experiment would need to establish the measurement source, clock, calibration and independence.
* A fault label indicates that the two primary readings refer to another simulated vehicle. An inconsistent pair of speed ranges alone cannot identify malicious intent or who caused the fault. The earlier decision is frozen and no fault is allowed to change a previously settled decision.

## Rebuild the report

Run `python -B studies/upgrade_lab/build_report.py new-report.html` at the repository root. The interactive results, V2X table and speed chart come from the saved CSV files. The written discussion and sensor and CAN comparison tables describe this specific snapshot. Review them manually if you supply different evidence.

## Audit scope

The summary verifier checks counts, score identities, validation limits and each exported interval gap. The repeat experiment and its audit records were regenerated from synthetic inputs. The five original public archives are verified by size and SHA-256 through the benchmark loader. The original benchmark.json and models.json matched the pinned repository files byte for byte. The repository gate, existing versions and signed records were not modified.
