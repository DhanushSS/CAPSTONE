# VerdictTrace benchmarks

**30 December 2026 · Simulation only** · [One-page PDF](reports/VerdictTrace_Benchmarks_Updated.pdf) · [Technical study](studies/checkpoint/PAPER.md) · [Full table](studies/checkpoint/benchmarks.csv)

Two speed readings can agree even when both copy the wrong vehicle. The new rule checks a single instant against a range of speeds supported by a separate reference. It was better at telling short faults apart from healthy gaps, but the earlier review resolved more cases on ordinary drives.

## Main comparison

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

## Timing tests

| Separate test | Earlier two-sided review | New checkpoint rule |
| --- | ---: | ---: |
| 100 ms faults detected, higher is better | 124 / 1,000 | 894 / 1,000 |
| False alarms in one-second healthy gaps, lower is better | 969 / 1,000 | 0 / 1,000 |

These [timing trials](studies/checkpoint/results/timing/timing.csv) reused 100 trajectories with complete inputs, a deliberately biased reference and no earlier stages. **89.4%** measures detection of those particular short faults. Overall performance depends on the test conditions.

## Where the method fails

- When both position records and the speed reference drifted together, the fixed-offset rule with a second-track check made 7,557 wrong calls.
- A separate rule allowing one change in the offset detected 10,258 of 12,000 simulated faults and raised zero alarms on 12,000 paired healthy checks with one random change. With two changes it made 147 errors. See the [offset experiment](studies/checkpoint/results/switching/switching.json).
- These results describe delayed review of simulated records. They cannot establish on-road reliability or live control performance.

## Earlier experiments

The [speed study](studies/speed/STUDY.md) found that a stricter guard prevented 110 wrong diagnoses while giving up 1,645 correct ones. The [motion study](studies/motion/PAPER.md) used changes in position to recover withheld cases, but needed a minimum gap between faults. Those experiments used their own cohorts. Their counts should be read separately.

For offline comparisons, download the [speed viewer](studies/speed/VerdictTrace_Speed_Study.html), [motion viewer](studies/motion/VerdictTrace_Motion_Study.html) or [checkpoint viewer](studies/checkpoint/VerdictTrace_Checkpoint_Lab.html).
