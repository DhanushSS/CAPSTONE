# VerdictTrace benchmarks

## Record reliability and analyst review

[Compare recording conditions on the site](https://verdicttrace-lab.dhanush-0427.chatgpt.site/#benchmarks) · [Run the site locally](website/README.md#run-locally) · [Study guide](simulation/START_RELIABILITY.md) · [Full report](reports/VerdictTrace_Reliability.html) · [Replay kit](reports/VerdictTrace_Reliability_Replay.zip) · [All checks](simulation/verdicttrace/paired/results/reliability/gates.csv)

The quality check met **five of five** targets with an early sensor record and **two of five** with a late record in both confirmation runs. A record captured after processing can repeat the message error. Each row below uses one rule, recording condition and seed group.

| Capture | Seeds | Separate F1 | Copied F1 | Shared bias F1 | Radio loss F1 | Copied false flags | Targets met |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Early | 921–925 | 98.51% | 96.81% | 96.98% | 85.64% | 31 | 5/5 |
| Late | 921–925 | 95.14% | 76.72% | 75.86% | 81.22% | 31 | 2/5 |
| Early | 931–935 | 98.80% | 97.08% | 97.58% | 86.95% | 32 | 5/5 |
| Late | 931–935 | 95.84% | 77.11% | 76.78% | 82.84% | 32 | 2/5 |
| Target | | ≥95% | ≥90% | ≥80% | ≥85% | <100 | 5/5 |

Each simulated condition reuses 1,200 suspicious and 1,800 benign windows within its seed group. The targets apply to point estimates. An unresolved suspicious event counts as a miss. The [protocol](simulation/verdicttrace/paired/RELIABILITY_PROTOCOL.md) distinguishes the two confirmation runs from development and historical controls. The [complete scores](simulation/verdicttrace/paired/results/reliability/overall.csv) include uncertainty intervals.

**Detection and workload.** In the first late-record run with a separate sender reading, F1 rose from 75.91% to 95.14%. The quality check detected 373 additional suspicious events and raised 29 false flags, up from 13. These counts refer to the separate reading. The table’s false flags refer to the copied reading.

| First run with a late record and separate reading | Review events | Cases after grouping |
| --- | ---: | ---: |
| Original rule | 2,049 | 1,521 |
| Quality check | 2,065 | 1,770 |

Grouping attached 295 repeated requests to existing quality-check cases. The quality check still opened 249 more cases than the original rule under the same grouping policy. Each alert opens its own case. The study did not measure analyst time.

## Five detection targets

[Study guide](simulation/START_TARGETS.md) · [Scorecard](reports/VerdictTrace_Targets.html) · [Replay kit](reports/VerdictTrace_Targets_Replay.zip) · [Target decisions](simulation/verdicttrace/paired/results/targets/targets.csv)

In this earlier experiment, the paired rule had an extra sensor record captured before the change. It met all five targets on seeds 801–805 and 811–815. Copied-reading F1 reached 98.23% and 97.67%, with 9 and 8 false flags respectively. The later study above tests what happens when that record is unreliable.

Both studies use simulated signals and advisory decisions. Neither establishes real-world accuracy or identifies an attacker.

## One-laptop validation

[Interactive replay](reports/VerdictTrace_Single_Lab.html) · [Walkthrough](simulation/START_SINGLE_LAB.md) · [Frozen protocol](simulation/verdicttrace/paired/SINGLE_PROTOCOL.md) · [Results by cause](simulation/verdicttrace/paired/results/single/by_cause.csv) · [All scores](simulation/verdicttrace/paired/results/single/overall.csv) · [Rare-event projections](simulation/verdicttrace/paired/results/single/prevalence.csv)

Seeds 71–75 cover 6,000 underlying evaluation windows. Each of the eight conditions reuses 3,000 of them. The first two columns below are the existing policies evaluated on these same fresh drives. The last two columns show the cost of adding the copy check.

| Condition | Receiver F1 | Sender F1 | With check F1 | Extra detections | Extra false flags |
| --- | ---: | ---: | ---: | ---: | ---: |
| Separate reading | 87.41% | 95.16% | 95.16% | 0 | 0 |
| Copied reading | 87.41% | 24.05% | 86.06% | 906 | 211 |
| Half copy | 87.41% | 85.65% | 85.94% | 117 | 148 |
| Changed driving | 82.89% | 92.89% | 92.31% | 0 | 15 |
| Copy and changed driving | 82.89% | 19.56% | 82.94% | 940 | 295 |
| Extra radio loss | 73.98% | 81.78% | 81.20% | 0 | 15 |
| Smooth onset | 83.14% | 93.03% | 92.40% | 0 | 16 |
| Shared bias with independent noise | 87.41% | 23.95% | 25.22% | 10 | 0 |

In the separate-reading test, 199 of 235 unresolved sensor faults gained an inspection lead. They remain unresolved. In the shared-bias test, 447 of 655 sensor leads involved suspicious changes. An upstream measurement only helps under assumptions about where errors arise. Keep ambiguous cases open for human review.

## Paired CAN and V2X study

[Study design and limits](simulation/START_FOLLOWUP.md) · [Overall scores](simulation/verdicttrace/paired/results/followup/overall.csv) · [By cause](simulation/verdicttrace/paired/results/followup/by_cause.csv) · [By seed](simulation/verdicttrace/paired/results/followup/by_seed.csv) · [Replay kit](reports/VerdictTrace_Evidence_Lab.zip)

We compared five rules or measurement conditions on the same synthetic drives across seeds 56–60. Each evaluation split contains 1,200 suspicious and 1,800 benign windows. The shifted split changes the driving conditions. The radio dropout test in the CSV reuses the shifted drives. False flags count benign windows marked suspicious. The [receiver analysis](simulation/START_FOLLOWUP.md#results-on-fresh-drives) separately measures which messages a simulated hold would stop.

| Condition | Held-out F1 | Held-out false flags | Shifted F1 | Shifted false flags |
| --- | ---: | ---: | ---: | ---: |
| Fixed receiver threshold | 87.41% | 267 | 82.14% | 417 |
| Selective threshold | 77.15% | 34 | 75.02% | 106 |
| Sustained offset | 78.28% | 44 | 77.02% | 95 |
| Extra sender measurement | 95.64% | 10 | 92.01% | 77 |
| Shared measurement error | 24.11% | 4 | 19.32% | 16 |

**Measurement dependency.** The sender measurement observes the signal before a discrepancy occurs. When both channels shared the error, held-out recall fell to 13.75%. A receiver with no sender measurement should use the fixed rule as its baseline.

**Case review.** At [ten review slots per seed](simulation/verdicttrace/paired/results/followup/ranking.csv), all three ranking methods selected 50 suspicious windows in 50 slots. At [half the queue](simulation/verdicttrace/paired/results/followup/ranking_half.csv), DYNOTEARS found one extra positive across 2,085 slots. This exploratory difference was inconsistent between splits.

**GhostTrace.** Two local signers matched all 81 records in each of two batches after a simulated interruption. The read-only AI reviewer proposed the required lookup in 38 of 49 cases that needed a check in a separate run. The guard corrected 11 choices involving fleet evidence. Human review remains necessary.

### First paired study

[Methods](simulation/START_PAIRED_LAB.md) · [Detection scores](simulation/verdicttrace/paired/results/five_seeds.csv) · [Queue scores](simulation/verdicttrace/paired/results/five_seeds_queue.csv) · [Dashboard](reports/VerdictTrace_Paired_Lab.html) · [Public checkpoint](reports/VerdictTrace_Paired_Checkpoint.json) · [Replay kit](reports/VerdictTrace_Paired_Lab.zip)

Across seeds 51–55, score ranking surfaced 48 suspicious windows in 50 review slots. File order surfaced 30. The timing adjustment added no further positives. The dashboard shows the signed seed 51 sample.

## V2X receiver study · 1 January 2027

[Interactive results](studies/upgrade_lab/receiver/VerdictTrace_Receiver_Lab.html) · [Study protocol](studies/upgrade_lab/receiver/PLAN.md) · [All scores](studies/upgrade_lab/receiver/results/scores.csv) · [Receiver deliveries](studies/upgrade_lab/receiver/results/delivery.csv) · [Review cases](studies/upgrade_lab/receiver/results/queue.csv)

The table compares two rules on the same simulated [VeReMi NextGen](https://zenodo.org/records/19665762) receptions. The earlier rule used one high score in five seconds. The new rule remembers a continuous stop for 15 seconds and requires two prior high scores in five seconds during motion. We added uniform noise of up to 0.1 m per position coordinate, 0.1 m/s in speed and 0.1 m/s² in acceleration.

| Traffic | Scenario | Previous F1 | Two-window F1 | Previous false alerts | Two-window false alerts |
| --- | --- | ---: | ---: | ---: | ---: |
| 02:00 highway | Sudden stop | 73.66% | 76.06% | 51 | 70 |
| 02:00 highway | Feigned braking | 93.72% | 93.53% | 135 | 81 |
| 02:00 urban | Sudden stop | 72.24% | 78.72% | 170 | 173 |
| 02:00 urban | Feigned braking | 94.50% | 93.43% | 1,237 | 686 |
| 07:00 highway | Sudden stop | 64.90% | 73.29% | 1,838 | 2,415 |
| 07:00 highway | Feigned braking | 88.06% | 88.74% | 1,028 | 795 |
| 07:00 urban | Sudden stop | 62.39% | 68.48% | 2,806 | 3,538 |
| 07:00 urban | Feigned braking | 82.72% | 80.31% | 1,582 | 1,795 |

All counts are per reception. The 02:00 rows cover full Test splits. The 07:00 rows cover the first complete receiver files within a fixed 24 MiB sample of each Test archive, eight files per highway scenario and fourteen per urban scenario. Observers can receive the same broadcast. We fixed the rules before examining the 07:00 urban performance. The [coverage records](studies/upgrade_lab/receiver/results/coverage.json) document file counts, checksums and distinct broadcasts.

The two-window rule improved F1 in five of eight scenarios with combined noise, six of eight with position noise alone and one of eight with no added noise. That variation is why the receiver demo uses review-only mode. In the noisy 07:00 urban sudden-stop sample, holding all alerts would withhold 3,538 benign receptions. The strict policy withheld 44 benign receptions but passed 9,352 attacker-labelled receptions.

Across 34 conditions including validation, we checked 306 detector scores and 374 in-memory delivery replays. The [verifier](studies/upgrade_lab/receiver/verify.py) checks the saved tables and aggregate hash chain against a checkpoint. A separately trusted checkpoint is necessary to detect replacement of both the data and the local checkpoint. These tests cover simulated delivery only.

## Earlier benchmarks

**31 December 2026 · Simulation only** · [Bias study](studies/bias/README.md) · [Explorer](studies/bias/VerdictTrace_Benchmark_Explorer.html) · [All results and assumptions](studies/bias/FINDINGS.md)

## Shared speed faults under bias

All percentages measure recovery among previously unresolved shared-source faults. Both methods receive the same inputs within each row. The comparator allows arbitrary changes of auxiliary bias within ±1 m/s. The last column counts false flags by the tested rule. The comparator added zero in each row.

| Simulated condition | Comparator | Tested rule | Paired gain, percentage points (95% interval) | New false flags |
| --- | ---: | ---: | ---: | ---: |
| 400 main drives, gradual rule | 72.58% | 77.35% | +4.77 (3.85 to 5.73) | 0 / 21,428 |
| 100 similar-speed drives, gradual rule | 19.80% | 24.80% | +5.00 (3.60 to 6.47) | 0 / 5,252 |
| 200 confirmation drives, one jump allowed and injected | 72.13% | 75.07% | +2.93 (1.87 to 4.17) | 0 / 10,655 |
| Same 200 drives, one jump allowed and two injected | 72.80% | 60.33% | −12.47 (−17.33 to −7.93) | 347 / 10,655 |

The last two rows reuse the same drives. The main comparison had 5,999 open shared faults, the similar-speed study had 1,500 and confirmation had 3,000. Prior errors remain. Full-record analysis is retrospective. The [protocol](studies/bias/PLAN.md), [one-jump follow-up](studies/bias/RESET_PLAN.md) and [earlier comparisons including DYNOTEARS](studies/bias/CONTEXT.md) explain the scope.

**30 December 2026 · Simulation only** · [One-page report](reports/VerdictTrace_Drift_Benchmarks.pdf) · [Offline comparison](studies/drift/VerdictTrace_Drift_Lab.html) · [Technical note](studies/drift/PAPER.md) · [Full table](studies/drift/results/benchmarks.csv)

## Earlier speed and distance comparison

On 200 fresh SUMO drives, the combined method found 1,055 more shared-source faults than the previous checkpoint rule. The paired 95% interval was 976 to 1,137 more across 5,000 whole-drive resamples. Most of the gain came from a new simulated distance reading every second. These 300 fresh drives are separate from the earlier experiment below.

| Approach | SUMO correct / 3,000 open faults | SUMO coverage | Stop-and-start correct / 1,500 open faults |
| --- | ---: | ---: | ---: |
| Previous fixed-offset checkpoint | 1,559 | 49.44% | 1,092 |
| Earlier two-sided review | 2,144 | 51.88% | 1,191 |
| Speed alone with five-second gap | 1,443 | 48.96% | 1,367 |
| Extra distance alone with five-second gap | 2,538 | 53.52% | 1,296 |
| **Combined with five-second gap** | **2,614** | **53.84%** | **1,397** |

The combined rule recovered 87.13% of the open shared faults on SUMO. It answered 12,921 of 24,000 total checkpoints, leaving 11,079 unresolved. None of the five methods added errors in these two conditions. The SUMO set retained three earlier errors and the 100 stop-and-start drives retained one. Median extra waiting time for combined SUMO diagnoses was one second, with a 3.5-second maximum.

### What can go wrong?

| Controlled test | Comparison | Outcome |
| --- | --- | --- |
| Both position records and the reference speed drifted, with the new distance reading still reliable | Previous checkpoint vs combined on the new SUMO set | 5,035 vs 0 added errors |
| A one-second healthy interval separated two faults | Previous checkpoint vs combined, per 1,000 trials | 0 vs 954 false alarms |
| A fault lasted 100 ms | Previous checkpoint vs combined, per 1,000 trials | 894 vs 551 detections |
| Distance increased by an extra metre every second | Uncorrected vs corrected on 100 additional SUMO drives | 4,845 vs 0 added errors |
| Distance error lasted only ten seconds | Uncorrected vs corrected on those same 100 drives | 385 vs 377 added errors |

The combined approach needs at least five healthy seconds between faults and an independently reliable distance reading. Its correction assumes a constant bias and reads the entire two-minute recording. Keep these options off unless their assumptions are justified. [Timing data](studies/drift/results/timing.csv) · [Correction data](studies/drift/results/offset_summary.csv) · [Reproduction guide](studies/drift/README.md)

## Earlier checkpoint study

**30 December 2026 · Simulation only** · [One-page PDF](reports/VerdictTrace_Benchmarks_Updated.pdf) · [Technical study](studies/checkpoint/PAPER.md) · [Full table](studies/checkpoint/benchmarks.csv)

Two speed readings can agree even when both copy the wrong vehicle. The fixed-offset rule checks a single instant against a range of speeds supported by a separate reference. It was better at telling short faults apart from healthy gaps, but the earlier review resolved more cases on ordinary drives.

### Earlier main comparison

We tested 300 SUMO drives and 200 stop-and-start drives under radio congestion. Each drive supplied 120 checkpoints. The reference had a 1% chance per five-second block of an extra ±1 m/s offset. Earlier stages left 4,500 and 3,000 shared faults unresolved. Each row starts from the same unresolved cases within its drive set. Counts are additional correct and wrong diagnoses.

| Rule | SUMO correct | SUMO wrong | Stop and start correct | Stop and start wrong |
| --- | ---: | ---: | ---: | ---: |
| Original vote | 3,594 | 136 | 2,419 | 89 |
| Stricter guard | 1,918 | 0 | 2,267 | 0 |
| Earlier two-sided review | 3,209 | 0 | 2,390 | 0 |
| **New fixed-offset checkpoint rule** | **2,368** | **0** | **2,137** | **0** |
| New rule accepting late packets, exploratory | 2,915 | 0 | 2,615 | 0 |

The planned checkpoint rule answered 49.64% of all 36,000 SUMO checkpoints and 51.48% of all 24,000 stop-and-start checkpoints. Three earlier errors remained in **each** set. On SUMO it made 841 fewer correct additions than the two-sided review. The 95% paired interval was 755 to 927 fewer across 5,000 whole-drive resamples.

The main rule needs reliable sample times and a known lane. It allows 100 ms for the primary readings and waits for reference data. The median extra wait was two seconds among the new SUMO diagnoses, with a maximum of four. Allowing up to one more second for the **same** radio sample added 547 and 478 correct calls. This follow-up was exploratory.

[SUMO summary](studies/checkpoint/results/standard/summary.json) · [Stop-and-start summary](studies/checkpoint/results/stop_start/summary.json) · [Late-packet analysis](studies/checkpoint/results/standard/followup.json)

### Earlier timing tests

| Separate test | Earlier two-sided review | New checkpoint rule |
| --- | ---: | ---: |
| 100 ms faults detected, higher is better | 124 / 1,000 | 894 / 1,000 |
| False alarms in one-second healthy gaps, lower is better | 969 / 1,000 | 0 / 1,000 |

These [timing trials](studies/checkpoint/results/timing/timing.csv) reused 100 trajectories with complete inputs, a deliberately biased reference and no earlier stages. **89.4%** measures detection of those particular short faults. Overall performance depends on the test conditions.

### Where the earlier method fails

- When both position records and the speed reference drifted together, the fixed-offset rule with a second-track check made 7,557 wrong calls.
- A separate rule allowing one change in the offset detected 10,258 of 12,000 simulated faults and raised zero alarms on 12,000 paired healthy checks with one random change. With two changes it made 147 errors. See the [offset experiment](studies/checkpoint/results/switching/switching.json).
- These results describe delayed review of simulated records. They cannot establish on-road reliability or live control performance.

## Earlier experiments

The [speed study](studies/speed/STUDY.md) found that a stricter guard prevented 110 wrong diagnoses while giving up 1,645 correct ones. The [motion study](studies/motion/PAPER.md) used changes in position to recover withheld cases, but needed a minimum gap between faults. Those experiments used their own cohorts. Their counts should be read separately.

For offline comparisons, download the [speed viewer](studies/speed/VerdictTrace_Speed_Study.html), [motion viewer](studies/motion/VerdictTrace_Motion_Study.html) or [checkpoint viewer](studies/checkpoint/VerdictTrace_Checkpoint_Lab.html).
