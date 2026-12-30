# When a local observation is late

**VerdictTrace · Local study after 6.1.1 · 29 December 2026**

Keep the original cautious policy. Earlier observations helped separate two patterns in the old experiment. Giving them authority to request a new hold cost genuine warnings in every new run. The local viewer lets the team study those disagreements without changing the original policy.

[Recorded plan](history-plan.md) · [Four-page results](VerdictTrace_History_Study.pdf) · [Interactive inspector](../history_reference/history.html) · [CSV of all first-run decisions](../history_reference/primary.csv) · [Machine-readable results](../history_reference/summary.json)

## First, check what the original selector discarded

The original selector requires a sample at exactly 1,000 ms, received by 1,040 ms. A late last sample caused the selector to drop an otherwise usable local history. It then treated a late track just like a missing track.

In the [verified historical replay](../history_reference/historical.json), 1,560 of 1,680 cases had current external input. Within each drive group and motion type, group equal observed histories and count the minority label in every group. A forced deterministic valid-or-invalid answer must get at least that many cases wrong. Sensor faults count as invalid only for this calculation. No observer votes enter it.

| 6.1.1 evidence available | Minimum forced errors |
| --- | ---: |
| Original selector | 360 |
| Selector plus eligible earlier local observations | 240 |
| All on-time inputs | 240 |

Each tested age limit recovered the same 120 earlier tracks. Those trials all had a last usable local observation at 900 ms. This diagnostic shows that some inputs became distinguishable. It does not give the correct answer to a policy or demonstrate 120 additional correct predictions.

## How the new experiment works

The [plan](history-plan.md) was committed locally as `bd980a4` before evaluating the three study seeds. The measurement code was recorded in `4df0015`. The full run covers 60 drive groups × 2 motion types × 15 alternatives × 13 timing conditions per seed. Each seed gives 23,400 opportunities. The 70,200 opportunities across the three seeds share one design and are not independent traffic observations.

Control cases include no missing samples, local gaps of 100, 200, 300 and 500 ms, and local timestamp offsets of −40, 0 and +40 ms for each gap. For the gap conditions, truncate the local stream at the true gap, add the error to recorded timestamps and add 40 ms to receipt times. This allows a fast local clock without recording a sample before its timestamp. Drop negative timestamps. A shared error term affects both sensors in the stress profile, alongside the original higher independent noise. These effects vary together. This experiment cannot isolate the effect of correlation alone.

The simulator emits a local track representing a decoded CAN observation and an external V2X report. A braking warning uses deceleration. Turning uses yaw rate in degrees per second. The comparison uses the original stress calibration at base seed 51. It makes no live vehicle connection. For every case, policy inputs exclude the scenario name, true gap, clock offset, label and channel conditions.

| Rule | Evidence for an extra request |
| --- | --- |
| Current only | Reuse the original cautious rule. No past fallback. |
| Last value | Compare the current radio report with an older consistent track for the same actor and lane, regardless of age or position. This is a deliberately loose control. |
| 100, 200 or 300 ms | Limit the last local observation's reported age. Match two prior local and radio samples exactly 100 ms apart. Check actor, lane, consistent local history and positions within 1.8 m. Both earlier pairs must disagree beyond the calibrated limit, with the external rate above or at the maneuver threshold and the local rate below it. |

A current external warning must also be internally inconsistent and at or above the maneuver threshold for any additional hold. A past sample is never presented as a current observation. The control rules can turn a pass into a requested hold. None can undo an existing hold. This direction is a design constraint, so the useful comparison is how many additional harmful and beneficial stops occur together.

## First run at seed 612031

Counts below use the same inputs and channel schedules. Confirmed stops require a recorded stop at the simulated gate. A lost warning or an unobserved delivery earns no credit. The first three outcome columns count confirmed stops.

| Rule | Genuine / 14,040 | Misleading / 7,800 | Sensor fault / 1,560 | Unknown | Review flags |
| --- | ---: | ---: | ---: | ---: | ---: |
| Current only | 78 | 237 | 78 | 5,200 | 21,009 |
| 100 ms | 156 | 475 | 143 | 5,200 | 20,435 |
| **200 ms** | **220** | **617** | **175** | **5,200** | **20,084** |
| 300 ms | 270 | 749 | 175 | 5,200 | 19,821 |
| Last value | 2,997 | 3,105 | 1,020 | 5,200 | 10,962 |

The primary rule replaced 925 review flags with hold requests. These consisted of 213 genuine, 568 misleading and 144 sensor-fault cases. Among the 213 genuine requests, 142 produced confirmed blocks, 36 arrived despite the hold and 35 remained unobserved. Flag counts measure potential work. No human performance or time was measured.

### Receiver outcomes behind the differences

For each extra stop, inspect how the same case ended under the original policy.

| Label | Added stops | Previously on time | Previously late | Previously lost |
| --- | ---: | ---: | ---: | ---: |
| Genuine | 142 | 74 | 33 | 35 |
| Misleading | 380 | 195 | 89 | 96 |
| Sensor fault | 97 | 54 | 21 | 22 |

The original gate delivered 6,200 genuine warnings on time. The 200 ms alternative delivered 6,126. For misleading reports the corresponding counts were 3,779 and 3,584. The delivery penalty matters even though unknown outcomes stayed constant. This decomposition is a follow-up analysis of the prespecified comparison.

### Timing and control cases

At zero clock offset, the 100 ms gap accounted for 78 extra genuine stops and 238 extra misleading stops. The 200 ms gap accounted for the other 64 and 142. For a 300 or 500 ms gap the primary rule rejected the older history. Under either 40 ms clock shift, exact timestamps no longer aligned. The bounded rules made no extra holds. That refusal to act does not show that the system can correct clock errors.

The loose last-value control stopped 861 genuine sudden maneuvers with lagging state and 942 genuine warnings with shifted position. The 200 ms rule stopped zero in both of those families. Neither rule added stops for different actors or the changed-lane control. All 142 extra genuine stops under the 200 ms rule were in the joint local-blindness and external-lag family.

## Show the pair to the review panel

Open the [saved inspector](../history_reference/history.html). Choose **Paired example**. Inspect the clock, local rate and external rate before revealing the answer. Choose **Compare identical input**. The chart and receiver traces stay unchanged. The hidden answer flips.

- Genuine case `35844639068594f4889aa606` models actual braking, a blind local tracker and lagging external speed.
- Misleading case `e99e84edd19fd41392c93dee` models no braking with exactly the same observations.

Both cases are on the first braking drive. The last local sample is at 900 ms. The current gate forwards both warnings at 1,041 ms and each arrives at 1,046 ms. The 200 ms comparison stops both at 1,041 ms. In 213 matched pairs of changed requests, identical reports support opposite labels. These deliberately paired scenarios cannot be resolved from those sensor streams alone. They do not establish how often joint errors occur outside this experiment.

## Replication and decision

| Seed | Additional genuine stops | Additional misleading stops | Additional fault stops |
| --- | ---: | ---: | ---: |
| 612031 | 142 | 380 | 97 |
| 612032 | 144 | 380 | 92 |
| 612033 | 142 | 384 | 88 |

The first seed's change in confirmed stop rates was +1.01 percentage points for genuine warnings, +4.87 for misleading warnings and +6.22 for faults. The descriptive 95% intervals were +0.90 to +1.13, +4.38 to +5.38 and +5.26 to +7.18 points. Each draw resamples whole drive groups with replacement. The code uses 2,000 draws with seed 93241. Dependence within groups and designed prevalence limit interpretation.

The primary candidate failed the requirements for genuine stops, genuine hold requests and absence of extra genuine stops under repeat seeds. It passed the misleading-stop, unknown-outcome and review-count checks. Keep all three history limits experimental. A logical next comparison is a simulated observer with a separately generated measurement during the missing interval, alongside a shared-source control and an unavailable-observer control. Freeze the rule before generating a new seed.

## Reproduction

Open the HTML directly for a saved local demonstration. It makes no external requests. The timing filter changes the comparison table. The detailed queue always covers all 925 changed requests in the first run. The plotted case labels are included for teaching. This is not a blinded reviewer study.

Use Python 3.10 or newer from the folder containing `gap_study.py`. Only the optional signed path needs an extra dependency. A small unsigned run can be made entirely offline.

```sh
python3 gap_study.py --show
python3 gap_study.py --groups 2 --seed 17 --open
python3 gap_study.py --inspect 35844639068594f4889aa606
python3 -m unittest discover -s tests
node tests/history-ui.cjs
```

The inspection command regenerates the selected first-seed case. It reveals both the inputs and answers. The optional Node check exercises every timing filter and all changed requests using a lightweight document model.

For the bundled signed study on macOS or Linux, use the following commands. On Windows use `py` to create the environment and `.venv\Scripts\python.exe` to run its interpreter.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-signed.txt
.venv/bin/python gap_study.py --verify-example
.venv/bin/python simulate.py --verify-example
.venv/bin/python gap_study.py --signed --out runs/local-study
```

Keep the printed pin and public key separately. Use `python3 gap_study.py --verify RUN_DIR --pin RECEIPT_DIGEST --key PUBLIC_KEY` in the configured environment. Omitting the key checks only the pin. A one-seed custom run cannot satisfy the two-repeat criterion.

The signed reference commits to a configuration, 180 drive-group records and an answer digest list. Group digests cover the input samples, actions, observer traces and scored rows. Verification regenerates the events from the seeds, checks the signature and compares every digest, the summary, the first-seed CSV, the earlier ambiguity analysis and the derived inspector. Raw per-case traces are reconstructed from the generator. The bundled pin and public key assume trust in the distributed code. The receipts do not establish physical truth or independent custody.

## File guide

| File | Purpose |
| --- | --- |
| [history.py](../verdicttrace/sim/history.py) | Use only observable track evidence and apply age, alignment and position checks. |
| [history_cases.py](../verdicttrace/sim/history_cases.py) | Draw the matched scenarios, missing observations, timestamp shifts and common errors. |
| [history_study.py](../verdicttrace/sim/history_study.py) | Compare and score policies, seal group records and replay results. |
| [history_view.py](../verdicttrace/sim/history_view.py) | Rebuild changed requests and link the matched pairs. |
| [primary.csv](../history_reference/primary.csv) | First-run rows. Group numbers are zero-based. Displayed drives start at one. Each rule has columns for action, current join, reason, review and delivery. |
| [summary.json](../history_reference/summary.json) | All three runs, paired intervals, adoption checks and main-run breakdowns. |
