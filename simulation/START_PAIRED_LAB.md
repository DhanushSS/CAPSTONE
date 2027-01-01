# VerdictTrace paired lab

PES University · Batch 51 · Offline development study

**Start with the fixed threshold and sort review cases by score.** On five synthetic runs, ranking brought 48 suspicious windows into 50 review slots. File order brought 30. The timing adjustment added no further positives. Using the more selective threshold reduced false flags, but the same number of cases still needed review.

The [study protocol](verdicttrace/paired/PROTOCOL.md) describes the generator and the evaluation rules. See the [detection CSV](verdicttrace/paired/results/five_seeds.csv) and [queue CSV](verdicttrace/paired/results/five_seeds_queue.csv) for every run.

## Run on a Mac

In the portable kit, open `sample/index.html` for the seed 51 dashboard. The browser works offline. Run the commands below from the `simulation` directory with Python 3.12. A fresh environment needs the pinned signing dependency. Use a new output name for each run.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-signed.txt
.venv/bin/python -B paired_lab.py run runs/demo
open runs/demo/index.html
.venv/bin/python -B paired_lab.py verify runs/demo --checkpoint runs/demo.checkpoint.json --replay
.venv/bin/python -B -m unittest discover -s tests -p 'test_paired*.py'
```

Keep the checkpoint in separate trusted storage when creating a run. Verification needs an independently retained checkpoint for a meaningful integrity check. A checkpoint bundled with a sample is useful for checking internal consistency. Anyone who can replace both the sample and checkpoint can substitute an entire run. The dashboard describes the checks performed at export and cannot authenticate itself.

For a smaller plumbing test, append `--quick` to the run command with a fresh name. For the five-seed study, execute the commands below from the same directory. These additional CSV files are separate from the single-run manifest. Exact replay can depend on the Python version and platform math library.

```sh
.venv/bin/python -B paired_stability.py repeat.csv
diff verdicttrace/paired/results/five_seeds.csv repeat.csv
diff verdicttrace/paired/results/five_seeds_queue.csv repeat_queue.csv
```

## Detection results

Each seed uses 80 training drives, 40 calibration drives and two evaluation groups of 60 drives each. Each group below contains 3,000 six-second windows across the five seeds, including 1,200 suspicious and 1,800 benign windows. The shifted drives change the motion model, observation noise, delay and loss. Rows pool the counts before computing rates.

| Drives | Detector | True alerts | False flags | Precision | Recall | F1 | Coverage | Review load |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Held out | CAN | 833 | 262 | 76.07% | 69.42% | 72.59% | 100.00% | 36.50% |
| Held out | V2X | 595 | 3 | 99.50% | 49.58% | 66.18% | 80.00% | 39.93% |
| Held out | Fixed | 1,142 | 265 | 81.17% | 95.17% | 87.61% | 80.00% | 66.90% |
| Held out | Selective | 775 | 26 | 96.75% | 64.58% | 77.46% | 59.80% | 66.90% |
| Shifted | CAN | 816 | 312 | 72.34% | 68.00% | 70.10% | 100.00% | 37.60% |
| Shifted | V2X | 628 | 92 | 87.22% | 52.33% | 65.42% | 78.80% | 45.20% |
| Shifted | Fixed | 1,119 | 377 | 74.80% | 93.25% | 83.01% | 78.80% | 71.07% |
| Shifted | Selective | 775 | 84 | 90.22% | 64.58% | 75.28% | 57.57% | 71.07% |

Recall counts unknown positives as misses. Coverage measures the fraction of windows receiving a definite verdict. Review load includes suspicious and unknown cases. On held-out drives the selective rule moved 367 true alerts and 239 false flags into the unresolved queue. Both policies sent 2,007 windows to review. Under shifted conditions both sent 2,132.

Outage and unrelated-vehicle scenarios are always benign in this generator. The paired rules abstain on those cases. The dashboard gives false-flag rates over all benign windows and over complete pairs. The simulator's 40% positive prevalence and repeated cause mix limit generalization. These numbers do not estimate road performance or human time savings.

## What the five modules do

1. **Synchronized benchmark.** A single simulated trajectory produces independent CAN and radio observations. The decoder checks timestamps, lane and actor. Training and calibration use separate drives. The evaluator opens held-out labels after predictions and queue orders are frozen. Identical observations can support either a fault or a suspicious shift, so intent stays unresolved.
2. **Confidence and abstention.** Two ensembles score motion consistency. The paired rules take the higher score on complete observations. The fixed rule uses 0.5. The selective rule learns two cutoffs on calibration drives. These scores rank observations without estimating the probability of malicious intent. No online adaptation runs on evaluation labels.
3. **GhostTrace.** A separate local signing process witnesses the manifest of 20 files plus 80 sampled event records. The verifier checks the chain against a checkpoint, recomputes investigator output and compares the dashboard. Optional replay regenerates data, models, scores, controls and sampled records. Tests cover lost acknowledgements, retries and altered evidence. [Second-machine instructions](verdicttrace/paired/WITNESS.md) describe the optional pinned SSH relay. Only the local worker and mock transport were exercised.
4. **Fleet corroboration.** Four simulated identities sign reports. Three registered sources must agree. In 12 scripted controls, grouping by source changed wrong outcomes from four to two and local fallbacks from two to six. The two unanimous shared-error cases still failed. Source grouping relies on a trusted registry. It offers no general guarantee of Byzantine agreement. Voting cannot change the detector or receiver outcome.
5. **Investigation and prioritization.** A deterministic worker receives selected fields over standard input after verification. It ranks review events, reports evidence gaps and conflicts, cites exact record paths and suggests a human check. The parent validates the entire response. The worker has no model API, assigned credentials, action tools or verdict write path. Process separation alone provides no operating-system sandbox. A generative investigation agent remains future work.

## How to read a case

In **Evidence**, choose a case and expand the cited fields. A pointer such as `/0/assessment/score` addresses record zero after the manifest, which is `evidence/outbox/000002.data`. The first record is the manifest. The signed sample covers the first four whole drives from each evaluation group. The ten-slot experiment scores this same subset across both groups. File order follows generation order. The timing bonus is capped at 0.04 and can affect ranking only.

In **Receiver**, review-only delivery forwards each notification. A second simulated policy requests a hold on suspicious decisions. The receiver separately observes confirmed stops, loss, delivery and unavailable evidence. For seed 51 on shifted drives, the simulated hold stopped 138 suspicious and 14 benign notifications. Another 86 suspicious notifications arrived, six were lost and ten remained unresolved. There is no connection to a vehicle, physical CAN gateway or live fleet.

## Next experiment

Freeze the fixed detector and ranking baseline. Compare it against new evidence from independently synchronized observations that can distinguish sensor faults from suspicious changes. Include outages during positive windows, keep the same review budget and report missed positives alongside false flags. Repeat the witness interruption test on two separately administered machines before making an independence claim.
