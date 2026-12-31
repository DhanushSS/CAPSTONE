# What the preceding experiments established

These earlier simulation studies motivated the new test. They use different cohorts, evidence windows and error assumptions. This page summarizes their outcomes for context. The current regeneration script reproduces the two historical failure conditions in the last section and the new study. It does not retrain earlier learned graphs.

## Learning a graph

We investigated a score derived from [Pamfil et al., DYNOTEARS, AISTATS 2020](https://proceedings.mlr.press/v108/pamfil20a.html). On a 200-drive long-fault test the selected strict score caught 2,280 of 3,000 open shared faults. The local five-second block test caught 2,751. Combining the score with the block rule added no correct detections in that comparison and one in a later repeat. Explicit lag terms cancelled in this particular score. A current reference input still incorporated a five-second window.

We retain this comparison as supplementary evidence about the score construction. It does not establish a general limitation of temporal learning or a causal effect. No learned graph is required by the new detector.

## How often can the reference error change?

1. Assuming a fixed offset across five seconds recovered 2,730 of 3,000 open faults compared with 2,645 under arbitrary per-packet offsets. The 2.83 percentage point improvement had a paired 95% interval of 2.20 to 3.50. Changing the sign halfway through each block led to 588 new false flags for the fixed model.
2. Allowing one change anywhere in the block recovered 2,780 of 3,000 under a random single change versus 2,756 for arbitrary per-packet offsets. The gain was 0.80 points, paired 95% interval 0.50 to 1.10. Both added zero false flags. A second reference change exposed the restriction.
3. The present study allows the reference offset to vary at every report. It tests a distinct assumption about a separate auxiliary speed channel. Its follow-up permits one jump in that auxiliary channel over a full 120-second record.

## Historical failures regenerated here

These are the 200 historical drives in [rates.csv](results/rates.csv). Filter for cohort `historical`, traffic `main` and the two method names `earlier_one` and `bounded`. Both comparisons use 3,000 open shared and 10,771 other open checkpoints.

| Stress | Earlier reference rule, correct / false | New gradual rule, correct / false |
| --- | ---: | ---: |
| Reference changes twice within every block | 1,269 / 671 | 2,083 / 0 |
| Auxiliary bias of +1 m/s | 2,656 / 9,491 | 2,308 / 0 |

The new method trades some detections for fewer false flags in the second row. These exploratory comparisons change several assumptions, including the time horizon. The [main matched comparison](FINDINGS.md) holds them fixed while varying auxiliary drift.
