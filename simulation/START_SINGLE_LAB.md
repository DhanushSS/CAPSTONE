# VerdictTrace on one laptop

PES University · CSE · Batch 51 · Software validation study

**Keep the receiver-only rule as the reference.** In this simulation a second measurement helped when it observed the signal before the discrepancy. When the second measurement repeated the same error, the apparent agreement could mislead the detector. A new check caught many copies but performed poorly when the measurements shared a bias and had different noise.

## Demonstrate the result in three minutes

1. Open the offline dashboard. Start with **Copied reading**. Compare the three rules on the same 3,000 windows. Change the metric from F1 to false flag rate.
2. Click **Inspect a signed case** and reveal the label for receipt **#5**. A sensor fault generated a false alarm. Go to the next case, **#13**. Similar readings accompanied a suspicious change. Inspect the fleet decision and the delivery recorded by the simulated receiver.
3. Return to Benchmarks and select **Shared bias**. Inspect the sensor checks for **#83** and **#87**. One is a fault and the other is a suspicious shift. Both remain open to the analyst. These examples illustrate ambiguity and do not establish intent.
4. Open **AI review** and then **Inspect corrections**. Receipt **#18** illustrates why a missing receiver record takes priority. The agent can request approved fields and propose a question. The detector and evidence log accept no changes from it.

## Detector comparison

Each row has 1,200 suspicious and 1,800 benign six-second windows. A miss includes an unresolved suspicious window. F1 measures detection of the simulated pattern. It does not measure cause identification. The false flag columns compare the original sender rule and the rule with the added copy check.

| Condition | Receiver F1 | Sender F1 | With copy check F1 | Sender false flags | With copy check false flags |
| --- | ---: | ---: | ---: | ---: | ---: |
| Separate reading | 87.41% | 95.16% | 95.16% | 13 | 13 |
| Copied reading | 87.41% | 24.05% | 86.06% | 7 | 218 |
| Half copy | 87.41% | 85.65% | 85.94% | 7 | 155 |
| Changed driving | 82.89% | 92.89% | 92.31% | 66 | 81 |
| Copy and changed driving | 82.89% | 19.56% | 82.94% | 18 | 313 |
| Extra radio loss | 73.98% | 81.78% | 81.20% | 52 | 67 |
| Smooth onset | 83.14% | 93.03% | 92.40% | 66 | 82 |
| Shared bias with independent noise | 87.41% | 23.95% | 25.22% | 13 | 13 |

**Where the check helped.** In the copied condition the sender rule found 165 suspicious windows. The check recovered 906 more, reaching 1,071. Recall increased by 75.50 percentage points. The 95% paired drive bootstrap interval was 73.17 to 77.67 points. The false flag rate rose by 11.72 points, with an interval of 10.78 to 12.67. The fixed receiver found 1,128 with 253 false flags. None of these comparisons changes the deployed status of the project. Everything runs offline.

**Receiver cost.** The demo requests delivery for every message. A separate hypothetical hold experiment counts only observed outcomes. With copied readings, the sender rule would have withheld 148 suspicious and 6 benign messages. Adding the check raised those counts to 958 and 201. The fixed rule would have withheld 1,007 and 230. The copy check leaves 66.5% of these windows in review. A flag and a confirmed hold are different measurements.

**What the check sees.** On each eligible layer the detector matches timestamps and compares rapid fluctuations in the upstream and received readings. It clips the second differences to limit the effect of sharp motion. Correlation of at least 0.60 over eight or more eligible triples triggers a warning. A warning can add an alert only if the receiver score for that same layer exceeds 0.5 and both layers are available. A missing input leaves the result open. Correlation cannot prove duplication or independence.

**What the check misses.** When independent noise hides a shared bias, the check found 175 of 1,200 suspicious windows. The fixed receiver found 1,128. In the separate-reading condition the diagnostic rule suggested a sensor check in 208 cases. Of 300 actual sensor faults, 7 were flagged, 58 were cleared and 235 remained unresolved. The new explanation identified 199 of those 235 for sensor inspection, leaving 36 without that lead. All 235 still require review. In the shared-bias condition, 447 of 655 leads involved suspicious changes. The software never treats a sensor lead as authority to clear a window.

**Rare events.** At an assumed 1% prevalence and unchanged conditional rates, the separate-reading rule with the check would yield about 92 true and 72 false flags per 10,000 windows, or 56.20% precision. At 0.1% prevalence, projected precision falls to 11.28%. These are sensitivity calculations. The simulator does not establish real-world prevalence.

## Evidence and AI investigation

The sample covers the first two drives per seed in five conditions, producing 500 case views of 200 underlying windows. Two local signing processes recorded the same 501 entries each, including the study manifest. The second process stopped after committing entry two but before acknowledging it, then resumed from persistent storage. The verifier checks both copies against their public checkpoints. This tests local recovery. Independent custody and failures of a second computer were outside this experiment.

The fleet uses scripted signed votes. A corroborated result needs three agreeing eligible source groups. A shared bad observation can still yield an incorrect majority. The control outcome cannot alter the original detector verdict. Separate signing processes and distinct keys on one laptop provide no guarantee against compromise of that laptop.

The pinned Qwen3 0.6B 4-bit model ran locally. Both prompts received the same case observations. The revised prompt summarizes observed issues, omitting missing votes when the detector already abstained. The rule that checks suggestions runs separately. The model can choose only an approved source and question. It receives neither the simulator label nor the required lookup.

| Required check | Cases | Original prompt correct | Revised prompt correct |
| --- | ---: | ---: | ---: |
| Receiver | 33 | 20 | 19 |
| Layer observations | 154 | 154 | 154 |
| Fleet reports | 105 | 27 | 105 |
| Total | 292 | 201 | 278 |

The reviewer handled 344 cases. The other 52 had no mandatory lookup. Case-weighted agreement rose from 68.84% to 95.21%. All 14 remaining errors involved receiver evidence. The deterministic guard corrected each before retrieval. The verifier checked 1,343 retrieved fields. The two prompt versions each succeeded on 8 of 12 distinct required input patterns. One repeated pattern accounted for 78 additional correct fleet checks. The model has not demonstrated better diagnosis or faster human investigation. Matching the routing rule is a limited measure, and the rule alone can perform that routing.

## Reproduction

Five fresh generator seeds, 71–75, each use 80 training, 40 calibration, 60 held-out and 60 shifted drives. Whole drives stay within their splits. The eight views reuse 6,000 underlying evaluation windows, so there are 24,000 condition rows across 600 drives. The smooth-onset control changes the transition shape. The dropout control removes radio observations from a random fifth of shifted windows in expectation. Bootstrap intervals resample paired drives within each seed, conditional on the simulation and fitted models.

Use [the protocol](verdicttrace/paired/SINGLE_PROTOCOL.md), [all scores](verdicttrace/paired/results/single/overall.csv), [per-cause counts](verdicttrace/paired/results/single/by_cause.csv), [per-seed counts](verdicttrace/paired/results/single/by_seed.csv), [intervals](verdicttrace/paired/results/single/intervals.json), [rare-event projections](verdicttrace/paired/results/single/prevalence.csv) and [routing results](verdicttrace/paired/results/single/routing.json) to check the claims.

Run the following commands from the simulation directory with Python 3.12. The default build uses deterministic checks only. It creates a fresh run, two local signing processes and an offline dashboard. It does not need an API key, GPU, additional laptop or automotive hardware.

~~~sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-followup.txt
.venv/bin/python -B single_lab.py run runs/local --open
.venv/bin/python -B single_lab.py verify runs/local --checkpoint runs/local.checkpoint.json --replay
.venv/bin/python -B -m unittest discover -s tests -p 'test_single_lab.py'
~~~

Use a new directory for each run. The published dashboard contains the recorded model suggestions. The verifier checks their constraints and sources without repeating model inference. A bundled checkpoint checks internal consistency. Keep a checkpoint in separately trusted storage at creation time for independent comparison. Exact numerical replay may depend on the platform and math libraries.

To run fresh local inference on Apple Silicon, install the optional environment and fetch the pinned model. This explicit fetch requires internet access and roughly 350 MB of model storage. No weights or private signing keys are bundled.

~~~sh
python3.12 -m venv .model
.model/bin/python -m pip install -r requirements-local-review.txt
.venv/bin/python -B -m verdicttrace.paired.local_review fetch runs/qwen
.venv/bin/python -B single_lab.py run runs/with-model --model runs/qwen --python .model/bin/python --open
~~~

## Scope decision

The research question is how much a second observation helps when the two sources might share an error. The single-computer study addresses that question with controlled assumptions. A physical CAN gateway, independent witness machine, Raspberry Pi timing measurements and live V2X radio belong to future validation. None is necessary to reproduce this study. The original Phase 1 materials remain historical records. Any change to assessed institutional deliverables still needs agreement with the guide.
