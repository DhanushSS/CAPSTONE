# VerdictTrace · Five detection targets

**An earlier record changed what the detector could distinguish.** One paired rule met all five targets in both new simulation cohorts when it could read a retained sample taken before the simulated change. With the original measurements alone, the revised paired rule met three targets in the first run and two in the repeat run.

[Interactive report](../reports/VerdictTrace_Targets.html) · [Study protocol](verdicttrace/paired/TARGET_PROTOCOL.md) · [All targets](verdicttrace/paired/results/targets/targets.csv) · [Full comparison](verdicttrace/paired/results/targets/overall.csv)

## Scorecard

Each column uses the same policy across all rows. The prior rule is the existing copy check. The motion rule uses only the same inputs. The early record is an additional, explicitly simulated observation. Both layers must qualify in all three comparisons. The repeat column uses fresh drives and a fresh fit of the same rules.

| Measure | Goal | Prior rule | Motion | Early record | Early record, repeat |
|---|---:|---:|---:|---:|---:|
| Separate readings F1 | ≥95% | 95.69% | 95.25% | **99.50%** | **99.25%** |
| Copied readings F1 | ≥90% | 86.48% | 79.90% | **98.23%** | **97.67%** |
| Shared bias F1 | ≥80% | 23.62% | 82.34% | **98.45%** | **97.81%** |
| Extra radio loss F1 | ≥85% | 81.73% | 80.87% | **86.98%** | **86.93%** |
| False flags on copies per 1,800 benign windows | <100 | 219 | 58 | **9** | **8** |

Every condition contains 300 drives with 1,200 suspicious and 1,800 benign windows. An unresolved positive counts as a miss. The fresh and repeat groups together use 12,000 unique evaluation windows. An additional 6,000 historical windows check the existing results. Repeated scenarios and alternative rules on one window are paired comparisons.

- **Uncertainty.** The individual 95% drive bootstrap intervals met each gate in both new groups. Radio loss came closest, at 85.36–88.48% and 85.44–88.39%. On the historical drives the point estimate passed at 85.23%, but the interval extended below the goal, to 83.58%.
- **Like-for-like check.** On historical seeds 71–75, the prior rule's copied-reading F1 was 86.06% with 218 false flags. The early record achieved 97.85% with 12. All 24 prior summary rows and 120 per-seed comparisons matched the archived benchmark.
- **Why the improvement is conditional.** The copied sender repeats the receiving signal. Under shared bias, the two original readings have separate noise but the same underlying error. In both cases the simulator can generate the same observed pattern from a benign fault or a suspicious change. An early journal can expose a later change because the original noisy sample is retained, including sensor faults. The simulator assumes a trustworthy capture point. It does not establish that a real source is authentic.
- **What remained unresolved.** In the first copied run, the early record found 1,167 of 1,200 positives. It cleared 8 in error and left 25 unresolved. False flags on benign sensor faults fell from 211 to 9. An additional 859 benign cases remained unresolved. The fraction routed to review rose from 66.73% to 68.67%. The hypothetical receiver would have withheld 8 benign notifications, down from 197. All outcomes are simulated.

## What breaks the result?

| First run | Copied F1 | Shared bias F1 | Radio loss F1 | Goals met |
|---|---:|---:|---:|---:|
| Earlier record | 98.23% | 98.45% | 86.98% | 5/5 |
| Higher loss of records | 92.70% | 93.54% | 84.76% | 4/5 |
| Early or late at random | 86.80% | 87.07% | 76.02% | 2/5 |
| Record taken after processing | 72.67% | 73.03% | 64.07% | 1/5 |

Moving capture past the change spoiled the contrast. The timing slider in the report projects the effect by mixing early and late counts. Under random timing, the estimated minimum early share was approximately 90% in both new groups. This is an exploratory sensitivity calculation. Its assumptions matter more than the decimal cutoff.

Allowing a single eligible channel to request review improved radio-loss F1 from 86.98% to 95.21% in the first run. False flags rose from 41 to 46. This advisory rule relaxes the pairing requirement, so its score is reported separately.

**Low prevalence changes precision.** In the first copied-reading condition, precision measured 99.23% at 40% suspicious windows. Holding the within-class mix fixed gives projected precision of 66.27% at 1% prevalence and 16.30% at 0.1%. These are illustrative projections. Monitoring workload and evidence timing remain open issues.

## Reproduce the numbers

The detector and protocol were fixed in commit `a72a08a` before evaluation. The reference is `e4841d1`. Pilot seeds 301–303 are excluded. From the `simulation` directory, use a clean destination for each run. The study was checked on Python 3.12.16.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-followup.txt
.venv/bin/python -m unittest discover -s tests -p 'test_target_study.py'
.venv/bin/python -m verdicttrace.paired.target_study runs/targets --jobs 3 --verify
.venv/bin/python audit_targets.py runs/targets/raw
.venv/bin/python -m verdicttrace.paired.target_report runs/targets/report.html --input runs/targets
```

The verification step checks all six tables and 45 model, prediction and label file hashes. The independent audit reads saved predictions with only the Python standard library. It checks the raw data against the manifest, recounts decisions and recomputes the scores, prevalence projections and target outcomes. Hashes check agreement with the distributed files. They do not establish who created a sample.

## Evidence files

The [results directory](verdicttrace/paired/results/targets/) contains the target decisions and overall metrics, [per-seed results](verdicttrace/paired/results/targets/by_seed.csv), [per-cause errors](verdicttrace/paired/results/targets/by_cause.csv), [record availability](verdicttrace/paired/results/targets/evidence.csv), [prevalence projections](verdicttrace/paired/results/targets/prevalence.csv) and a [replay manifest](verdicttrace/paired/results/targets/manifest.json).

This study concerns detection of simulated patterns. It makes no claims about attacker identity or road performance. The [website](https://verdicttrace-lab.dhanush-0427.chatgpt.site/#study) lists the [replay kit](../reports/VerdictTrace_Targets_Replay.zip) separately from the original signed review. The simulation defaults remain unchanged.
