# VerdictTrace | Late evidence and witness bias

Local simulation supplement · 29 December 2026

Open [the five-page study](VerdictTrace_Evidence_Study.pdf) or [the interactive viewer](VerdictTrace_Evidence_Lab.html) offline. The viewer includes the witness comparisons, timing curves, earlier signed examples and the external log check. For a quick demonstration choose signed window 157. Its suggested explanation changes while delivery stays unknown.

## What changed

The 40 ms decision and all recorded actions stay intact. An analyst can revisit an unresolved case at 100 ms using only primary readings taken no later than the original checkpoint. The model and calibration stay fixed. The analyst still withholds a unique explanation for normal motion versus a hidden common error. The second pass cannot trigger the simulated gate.

On 240 fresh drives the second pass explained 3,075 additional checkpoints. It got 3,068 right and seven wrong. Changed motion gained 2,127 answers with no observed errors. Car following gained 948 answers with seven errors. Its error estimate among added answers was 0.74%, with a paired whole-drive 95% bootstrap interval of 0.22% to 1.29%. Both groups met the planning targets on observed values. The interval crosses the 1% target and zero observed errors cannot guarantee zero risk. The 2,000 resamples condition on this model and these generators.

A separate 360-drive experiment found a failure when four observers shared the same offset on the target. A known reference detected an offset that also affected the reference by rejecting all affected suggestions, including correct ones. With an unaffected reference, the new three-packet rule with that check made 2,371 mistakes on 14,400 changed-motion checkpoints, compared with 1,668 for the earlier four-packet rule. With three timely packets alone there were 2,386. Packet requirements therefore matter. Treat witness disagreement as a reason to investigate. The 1,669 mistakes in the retrospective replay came from an older set of drives. Table rows across conditions reuse the same checkpoints.

## Recount the released files

Use the extracted **VerdictTrace_Simulation** directory as the working directory for all commands. The first two commands use only the Python standard library. The third requires Node.js.

```sh
python3 bias_study/run.py
python3 bias_study/run.py --audit
node bias_study/ui_test.cjs
```

The audit checks the supplement manifest, 600 distinct session identifiers, 72,000 checkpoints, 231 comparison cells, ten timing rows and aggregate identities. It does not recompute the external logs. File hashes detect changes relative to the included manifest. They provide no independent provenance. The Node test exercises the viewer controls with a document test double. Its visual appearance has not been checked in a live browser.

## Replay and reproduce

Tested on Linux with Python 3.12.16 and the versions in `extension/requirements.txt`. Installing the dependencies may require internet access. Use the project environment if these packages are already installed. Keep Python assertions enabled.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r extension/requirements.txt
.venv/bin/python bias_study/test_bias.py
.venv/bin/python bias_study/run.py --window 157
.venv/bin/python bias_study/run.py --case changed 1 19
.venv/bin/python bias_study/run.py --case route 33 78
.venv/bin/python bias_study/run.py --rerun
```

The first case correctly identifies dual drift. The second calls normal movement a local problem. The window command verifies the earlier signed archive and reproduces all 288 suggestions before displaying one. The archive gained 17 explanations. All 98 previously unresolved deliveries remain unresolved.

The basic rerun recomputes ten outputs in a temporary directory. Add `--out my_new_run` to retain the files in a directory that does not already exist. The comparator checks uncompressed CSV content and exact JSON and table bytes. Results reproduced on the same host. Cross-platform numerical agreement remains untested.

## Optional external comparison

Use Hermann et al., [VeReMi NextGen v1](https://doi.org/10.5281/zenodo.19665762) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See the [field definitions](https://github.com/VeReMi-dataset/VeReMi-NextGen/blob/main/Documentation/README.md). Place the original, unopened files `InTAS_urban_2_feignedBraking.zip` and `InTAS_urban_2_suddenStop.zip` in `data/raw`. The code checks the size and digest against `verdicttrace/bench/data.py`. The download is optional. Only derived statistics are included here.

```sh
.venv/bin/python bias_study/run.py --rerun --data data/raw
```

This regenerates all eleven outputs. The external analysis groups receptions, excludes contradictory groups and compares broadcasts with earlier self-state records from the same actor. A receiver may lack those records. The two publisher Train scenarios share message keys, and the earlier project used trajectories from this partition. Compare them separately. Their binary labels cannot establish the seven VerdictTrace causes or validate four independent observers.

## Locate the evidence

- [PROTOCOL.md](PROTOCOL.md) records the initial design, including its exploratory witness-based second pass. [REVIEW_PLAN.md](REVIEW_PLAN.md) specifies the later primary-only analysis on new drives after seeing the first results. Both are local plans without independent registration.
- [results/comparison.csv](results/comparison.csv) and [results/summary.json](results/summary.json) cover the matched witness conditions. The three compressed CSVs store one row per checkpoint with bit masks. The mask key is in the summary. See `rules.py`, `bias_simulation.py` and `score.py`.
- [results/review.json](results/review.json) and the two compressed review CSVs report the separate timing study implemented in `later.py`. Each later cutoff starts from the same 40 ms result.
- [results/retrospective.json](results/retrospective.json), [results/archive.json](results/archive.json) and [results/external.json](results/external.json) come from `retrospective.py`, `archive_review.py` and `external.py`.
- `bias_audit.py` independently recounts saved predictions. `viewer.py` builds the offline HTML from `lab.template`, earlier viewer styles and saved JSON.

This AI-assisted research supplement contains simulated observations. It makes no field, hardware latency or deployment safety claim. No recorded action, repository release or original prediction was overwritten.
