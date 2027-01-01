# VerdictTrace receiver lab

Team 51, PES University · Offline V2X research extension to CAPSTONE revision ec9cce16. The original release and its settings are unchanged.

## Start here

Download the [offline viewer](VerdictTrace_Receiver_Lab.html) or the [complete receiver kit](../../../reports/VerdictTrace_Receiver_Kit.zip). Open the HTML file in a browser. Choose a traffic condition to compare alert rules and delivery outcomes. The page uses only local data. For a lightweight demo, run the following from the repository root or the extracted kit root in Terminal with Python 3.12.

```sh
python3 -B studies/upgrade_lab/receiver/receiver_demo.py
python3 -B studies/upgrade_lab/receiver/verify.py
```

Neither command requires third-party packages, a network connection, a model download, an API key or hardware. The example is a synthetic 24-message trace excluded from the study. The demo passes all 24 messages to an in-memory receiver, flags seven and opens two review cases. Each output line contains an input receipt number, a model score, an action, a reason and an optional case number. The final counts go to standard error. The model score is a ranking signal. It is not an estimate of a driver's intent.

To use a local log, give receiver_demo.py a path to a JSON array from **one receiver** in receive order. Follow example.json. Each row needs integer nanosecond sendTime and rcvTime, a temporary integer sender_alias, and sender fields spd (m/s), acl (m/s²) and pos (three coordinates in metres). The classifier ignores ground truth and stable sender IDs. Each invocation starts fresh. The program runs in review-only mode and cannot send messages to a vehicle.

## What the comparison means

The existing detector learns from 26 motion, timing and spatial features. Its training data include five noise profiles for each of two 02:00 highway scenarios. The classifier uses 100 histogram-boosted trees. A broadcast carries a total weight of one across its receiving observers before averaging the repeated profiles. Stable sender IDs support weighting and split checks only. A score of at least 0.934006 triggers an alert by itself.

- The previous local rule uses an earlier high score to admit scores down to 0.370926 for five seconds. Both the send and receive timestamps must be earlier than those of the current message.
- The primary experiment carries support for five seconds within one continuous stop. The report also compares a current near-stop check, an extended window and a recalibrated threshold.
- The exploratory two-window rule remembers a continuous stop for 15 seconds. For moving vehicles it requires two earlier high scores on the same track within five seconds. Lower scores never renew support. We also tested requiring an observed speed drop at the beginning of a stop.
- The threshold for strict holds was 0.984256. We selected it on the ten highway validation conditions with a 0.1% false-positive budget per condition. The original alert threshold used a 1% budget. A validation budget provides no guarantee on a new traffic sample.
- The same messages appear under multiple rules and perturbations. Count each condition separately. We froze the two-window rule after the 02:00 comparison and added the slowdown check after inspecting 07:00 highway results. All rules were fixed before inspecting 07:00 urban performance. See PLAN.md for the sequence.

With joint noise on 07:00 urban stops, the two-window rule raised F1 from 62.39% to 68.48%. It flagged 1,241 additional attacker-labelled receptions and 732 additional benign ones. On urban braking at the same hour, F1 fell from 82.72% to 80.31%. A cautious use is to prioritize human review. A policy that withheld all two-window alerts would have discarded 3,538 benign receptions in the urban stop condition alone.

## Data and limitations

Artur Hermann et al., [VeReMi NextGen v1](https://zenodo.org/records/19665762), 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See the [publisher documentation](https://github.com/VeReMi-dataset/VeReMi-NextGen/blob/main/Documentation/README.md). Team 51 added controlled measurement noise, model predictions and simulated receiver outcomes. The kit includes numeric model parameters and aggregate tables. It excludes the publisher archives and message logs.

The full 02:00 highway and urban Test splits have 44,259 and 406,801 receptions per scenario. For 07:00 we selected all complete receiver logs in the first 24 MiB of each inner Test ZIP in archive order, then processed the selected files in sorted name order. The 07:00 highway and urban samples contain 8 and 14 receiver files per scenario, respectively. Sample selection did not depend on a label. The two periods have no matching broadcast keys in these samples. Different observers may hear one broadcast and the scenarios may reuse trajectories. The sample does not represent the full period, a real fleet, or independent traffic incidents. Sensitivity to removing receiver pairs is descriptive.

We simulated additional independent uniform errors of ±0.1 m in each position coordinate, and in the combined condition also ±0.1 m/s in speed and ±0.1 m/s² in acceleration. Speed is clipped at zero. All receivers of a given original broadcast share its perturbation. Tests use seed 25711. An attacker label is the simulator's annotation. The experiment does not measure real-world attribution, CAN/V2X fusion, human workload or accident prevention.

## Evidence and results

In studies/upgrade_lab/receiver/results, scores.csv reports per-reception confusion counts, precision, recall, F1, false-positive rate and F1 weighted by inverse broadcast multiplicity. The cut column records the original model threshold. cuts.json stores the two additional validation thresholds. per_receiver.csv records counts by observer index within each condition. coverage.json gives the exact 07:00 sample sizes and hashes.

delivery.csv records pass, review and quarantine counts for eleven policies. Reviewed messages pass through. Every hold suppresses the corresponding delivery only in the in-memory test. An audit checks individual receipt IDs and order. queue.csv groups two-window reviews by receiver and temporary alias for a maximum of five seconds from the opening alert. Cases never merge across a broken track. The membership digest covers ordered lists of zero-based indices into that condition. A priority case has at least one alert accepted by the observed slowdown check. Labels classify cases only after grouping.

evidence.jsonl holds seven aggregate delivery counts per record, chained in delivery.csv order. checkpoint.json binds the head and the aggregate files by SHA-256. Keep a trusted copy separate from the working folder, then run verify.py with --checkpoint followed by its path. Local checks cannot establish independent authorship or identify the reason for missing data. Replacing both records and the checkpoint can evade this local check. This is one part of the GhostTrace design. A remote witness and per-message forensic preservation remain outside this benchmark.

## Full reproduction

Run from the repository root with Python 3.12 and assertions enabled. In the standalone ZIP, replace the requirements path below with `requirements.txt`. Download access to Zenodo is required only for missing inputs. Changes to numerical libraries can affect a fitted classifier. Exact baseline checks stop the run if the fitted cutoff or comparison counts change.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r studies/upgrade_lab/requirements.txt
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
lab=studies/upgrade_lab/receiver
python -B -m unittest discover -s "$lab"
python -B studies/upgrade_lab/fleet/get_inputs.py public-inputs
python -B "$lab/prepare.py" public-inputs new-cache
python -B "$lab/period.py" public-inputs new-cache
python -B "$lab/evaluate.py" new-cache new-results
python -B "$lab/replay.py" new-cache new-results
python -B "$lab/queue_review.py" new-cache new-results
python -B "$lab/verify.py" new-results
python -B "$lab/report.py" new-report.html new-results
python -B "$lab/export_model.py" public-inputs new-model.json
python -B "$lab/check_portable.py" public-inputs new-cache
```

Use a fresh new-cache directory name. The fetcher validates four full ZIPs. period.py checks HTTPS byte ranges and pinned sample hashes, then verifies the CRC of every complete selected JSON file. If the repository temporarily limits requests, retry that step later with existing files in place. Each public input is read locally. No dataset upload is necessary. The code in neighbouring folders supplies the original feature definitions, training operations and earlier comparison tables. Only the commands above are part of this kit's workflow.
