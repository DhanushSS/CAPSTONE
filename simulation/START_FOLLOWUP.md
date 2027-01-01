# VerdictTrace evidence lab

PES University · Batch 51 · Development study after the first paired benchmark

**Keep the fixed rule as the main receiver-only baseline. Test a sender-side readout on an isolated bench next.** The readout gave the best precision–recall balance under our simulated fault model. It depends on observing the signal before the discrepancy occurs. Copying the same changed value into both channels lost most of the gain.

## What changed

- Added an independent check of the difference between integrated acceleration and measured speed change for each layer. Thresholds come from training and calibration drives only.
- Added a simulated sender measurement, a shared-error control and a whole-radio dropout test. A receiver without this extra input cannot claim the sender results.
- Compared three ways to order human reviews, including a one-lag [DYNOTEARS](https://proceedings.mlr.press/v108/pamfil20a.html) fit. The review order cannot change what the simulated receiver sees.
- Added [capture timing checks](verdicttrace/paired/BENCH_INTAKE.md) for isolated ESP32 lab exports with simulated V2X. Added [second-signer replay](verdicttrace/paired/SECOND_WITNESS.md) with locally rehearsed interruption and recovery.
- Ran a local language model on verified projections from two evidence batches. A guard corrects unsupported lookup choices. The model has no verdict or response tool.

## Results on fresh drives

Five generator seeds, 56 through 60, each use 80 training, 40 calibration, 60 held-out and 60 shifted drives. Every drive contains ten non-overlapping six-second windows. The held-out and shifted groups each contain 1,200 suspicious and 1,800 benign windows. Rows pool counts across seeds. The separate dropout run replays shifted drives and contributes no new independent windows.

| Conditions | Rule | True alerts | False flags | Precision | Recall | F1 | Review load |
|---|---|---:|---:|---:|---:|---:|---:|
| Held out | Fixed threshold | 1,139 | 267 | 81.01% | 94.92% | 87.41% | 66.87% |
| Held out | Selective threshold | 775 | 34 | 95.80% | 64.58% | 77.15% | 66.87% |
| Held out | Sustained offset | 800 | 44 | 94.79% | 66.67% | 78.28% | 68.13% |
| Held out | Extra sender readout | 1,109 | 10 | 99.11% | 92.42% | 95.64% | 68.07% |
| Held out | Shared error | 165 | 4 | 97.63% | 13.75% | 24.11% | 67.03% |
| Shifted | Fixed threshold | 1,127 | 417 | 72.99% | 93.92% | 82.14% | 72.33% |
| Shifted | Selective threshold | 784 | 106 | 88.09% | 65.33% | 75.02% | 72.33% |
| Shifted | Sustained offset | 811 | 95 | 89.51% | 67.58% | 77.02% | 77.10% |
| Shifted | Extra sender readout | 1,088 | 77 | 93.39% | 90.67% | 92.01% | 76.00% |
| Shifted | Shared error | 130 | 16 | 89.04% | 10.83% | 19.32% | 74.17% |

A flag is a pattern classification. Intent remains unresolved. Unknown positives count as missed alerts. Both unknown and suspicious outcomes enter the review queue. Precision reflects the artificial 40% positive rate, and a high precision can coexist with very low coverage.

**Existing inputs.** The sustained offset check recovered 25 more true alerts than the selective rule on held-out drives and 27 more under shift. It cost ten more false flags in the first group and eleven fewer in the second. The recall difference was +2.08 percentage points (95% paired drive-bootstrap interval +0.75 to +3.42) and +2.25 points (+0.75 to +3.75), respectively. Neither interval for the change in false-flag rate excluded zero. The fixed rule retained higher recall. These intervals are conditional on this generator and its five fitted models.

**Extra evidence.** In the simulated independent-readout condition, sensor faults also affect the upstream reading. Post-sensor discrepancies occur later, so a new observation can expose the mismatch. The monitor has separate noise, delays and missing readings, with fallback to sustained offset. The shared-error control deliberately feeds the changed observation to the monitor. Its 13.75% held-out recall shows why an independent measurement matters. In a further stress test, radio removal affected 614 shifted windows, including 245 positives. The extra-readout rule then achieved 72.17% recall and 49.93% coverage. The earlier very high F1 is conditional on the measurement and fault assumptions.

**Receiver cost.** Held-out simulated holds stopped 994 suspicious and seven benign notifications with the sender readout, versus 1,019 suspicious and 231 benign with the fixed rule. Under shift the corresponding counts were 967 and 74 versus 1,007 and 383. Unobserved outcomes and channel loss receive no stopping credit. This is an in-memory policy comparison. There was no actuation, road trial or prevention guarantee.

**Ranking.** At ten slots per seed, all three methods found 50 labelled positives across 50 slots. DYNOTEARS changed four selections. An exploratory second budget used half the review queue per seed and split. Raw and timing scores each found 1,786 positives in 2,085 slots. DYNOTEARS found 1,787, with three fewer held-out and four more shifted positives. This small, inconsistent difference gives no reason to replace raw-score ranking. See the [method and limits](verdicttrace/paired/LAG_STUDY.md).

## Evidence and investigator

The two evidence demonstrations use seeds 56 and 61. Seed 61 is reserved for a separate investigator check. Each signer received the same manifest and 80 events from a single run. The rehearsal dropped the second acknowledgement after commit, restarted the worker and retried. Each batch matched all 81 payloads in order across distinct keys. Both processes ran on one Mac. This establishes retry behavior in this lab. It leaves independent machine custody untested.

The [Qwen3 0.6B 4-bit model](https://huggingface.co/mlx-community/Qwen3-0.6B-4bit/tree/73e3e38d981303bc594367cd910ea6eb48349da8) ran locally through MLX. The planner receives only categorical status, conflict and missing-data fields. It proposes a read-only lookup. Rules prioritize unavailable receiver evidence, then unresolved local inputs, then missing or conflicting corroboration. A constrained second generation selects one approved analyst question from the retrieved fields. Verified code constructs the factual summary and checks every citation. The separate worker uses a temporary directory, an offline model, no assigned credentials and no action tools. This is process separation, without an operating-system sandbox guarantee.

| Prompt and cases | Reviews | Required checks | Correct before guard | Overrides |
|---|---:|---:|---:|---:|
| Initial prompt, seed 56 | 55 | 48 | 1 | 47 |
| Revised prompt, seed 56 | 55 | 48 | 37 | 11 |
| Revised prompt, separate seed 61 | 55 | 49 | 38 | 11 |

All 11 overrides in the separate check involved fleet evidence. The model reached the required fleet lookup on just one of 12 such cases. Keep the guard and require human review. These results measure agreement with a routing policy. They cannot establish better diagnosis, faster analyst decisions or a guarantee about free-form model output. The revised reviews selected 432 cited fields across 110 cases. The original signed sample still contains its own ten-case summary per batch.

The timing importer paired 30 simulated radio samples to 60 simulated CAN samples with 4 ms p95 skew and a 7 ms combined empirical margin. This only checks the fixture. Hardware acceptance still needs a real capture and clock markers. See the [protocol](verdicttrace/paired/FOLLOWUP.md) for the experimental boundaries.

## Run from the simulation directory

Use Python 3.12. The main study needs the scientific and signing packages. It needs no language model or network once dependencies are installed.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-followup.txt
.venv/bin/python -B -m verdicttrace.paired.followup runs/my-study
.venv/bin/python -B -m verdicttrace.paired.bench_intake --self-test
.venv/bin/python -B -m unittest discover -s tests -p 'test_paired*.py'
```

The study writes the exact per-window observations used for scoring as derived features, verdicts and outcomes, along with separate answer keys, fitted structures, calibration cutoffs, coverage and comparative CSVs. A fresh folder is required. The old `paired_lab.py` interface continues to run without a sender readout.

For a fresh local model trial, the commands below use a separate MLX environment on Apple Silicon. The fetch command downloads a pinned public model of approximately 350 MB. Its files are checked against the local lock. Weights and signing keys are excluded from the kit.

```sh
python3.12 -m venv .model
.model/bin/python -m pip install -r requirements-local-review.txt
PY=.venv/bin/python
MOD=verdicttrace.paired
"$PY" -B -m "$MOD.local_review" fetch runs/qwen
"$PY" -B paired_lab.py run runs/case --seed 61
"$PY" -B -m "$MOD.second_witness" rehearse runs/case runs/copy --checkpoint runs/case.checkpoint.json --store "$HOME/.verdicttrace/isolated-demo"
"$PY" -B -m "$MOD.local_review" run runs/case runs/case.checkpoint.json runs/copy runs/copy.checkpoint.json runs/questions.json --model runs/qwen --python .model/bin/python
"$PY" -B -m "$MOD.local_review" verify runs/case runs/case.checkpoint.json runs/copy runs/copy.checkpoint.json runs/questions.json
```

Use new queue and signer paths for a new batch. Protect the private store. The verification command checks the evidence, wording, priority guard and citations. It does not prove which process generated a valid suggestion. Keep the checkpoints separate at capture time. The offline dashboard and evidence verifier do not require model weights.
