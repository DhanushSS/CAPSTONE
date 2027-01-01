# VerdictTrace · Fleet evidence follow-up

The experiments adapt an idea from [Bassi et al., IEEE VTC Spring 2026](https://hal.science/hal-05579032v1). The authors evaluated infrastructure-assisted trust for collective perception. We tested a different mechanism on cooperative awareness messages using the previously evaluated VerdictTrace joint-noise receiver model. This experiment has no interface to a vehicle or a message gate.

## Check the results offline

Download the [fleet results viewer](VerdictTrace_Fleet_Results.html) to inspect the comparisons offline. From the repository root, run the following commands with Python 3.12 and assertions enabled. The arithmetic cross-check uses the standard library. The six relay tests also need NumPy.

```sh
python3 -B studies/upgrade_lab/fleet/verify_fleet.py
python3 -B studies/upgrade_lab/fleet/test_relay.py
```

## Reproduce from the source archives

The fleet study uses the benchmark code from ec9cce16. The publisher archives are excluded. The script fetches the four needed [VeReMi NextGen archives](https://doi.org/10.5281/zenodo.19665762) from Zenodo and verifies their lengths and SHA-256 values before use. Skip the fetch command if the exact archives are already in the public-inputs directory. The earlier public benchmark kit uses the same four archives. The team retains its original rights.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r studies/upgrade_lab/requirements.txt
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
python -B studies/upgrade_lab/fleet/get_inputs.py public-inputs
mkdir new-run
python -B studies/upgrade_lab/fleet/run_fleet.py public-inputs new-run/fleet.csv
python -B studies/upgrade_lab/fleet/guarded.py public-inputs new-run/guarded.csv
python -B studies/upgrade_lab/fleet/verify_fleet.py new-run
diff studies/upgrade_lab/fleet/fleet.csv new-run/fleet.csv
diff studies/upgrade_lab/fleet/guarded.csv new-run/guarded.csv
```

## Data dictionary

Each row describes one scenario and input condition, relay delay, comparison rule and policy. The public data are simulated. One sender transmission may be observed at multiple receivers. Counts are for receptions, and weighted_f1 gives one unit of total weight to each broadcast. Never pool the same messages across methods, delays or perturbations. In each split, one receiver file represents a single observer. Receipt times are replayed in order within each temporary sender alias. Original sender IDs and labels are excluded from the model and relay. IDs support only data quality checks, weighting and common perturbations across receivers.

* **Errors.** Position_error_m is an added uniform error per coordinate. Channel_error sets the added speed and acceleration limits in m/s and m/s². We reused the established clean, position-only and joint cases, plus the five established validation profiles. All runs confirm the earlier local true and false positive counts exactly. Reusing these scenarios makes this exploratory.
* **Report.** Only original local scores at or above the saved cutoff can provide support. Each would carry observer token, temporary sender alias, source and observer times, and confidence. No re-broadcast of a new decision. Relay delivery is idealized with fixed delay and no packet loss. Support must be based on strictly earlier broadcasts with a received age no greater than five seconds, including relay time.
* **Rules.** Immediate uses the current score alone. Carry uses previous local alerts only. Naive accepts two other receivers even if both saw the same broadcast. Distinct requires two other receivers and two different send times. Combined accepts either local history or distinct peer support. Two timestamps do not establish two physically independent sources.
* **First experiment.** Matched uses the same cutoff for current and earlier scores. Calibrated optimizes the supporting score threshold with the immediate rule fixed. A cutoff above 1 disables extra alerts.
* **Follow-up.** Guard lowers the required current score only if support is present. Balanced can also raise the no-support threshold. It can lose existing detections. Supported is the count with context. Gained and lost counts refer to the original immediate decisions. Each rule has separate calibration, so its ranking measures the whole policy.
* **Calibration.** Use only the original highway train and validation sources. Maximize mean validation F1 subject to at most 1% false-positive receptions in every validation condition. The matched diagnostic is exempt. The lower cutoff is searched over all eligible current scores. Balanced also considers 49 quantiles of unsupported scores above the original cutoff. These are detector alerts, never confirmed attacks, blocked messages or proof of Byzantine tolerance.
