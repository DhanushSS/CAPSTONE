# Why recovery changes when the vehicles travel at similar speeds

**Exploratory analysis after scoring.** We inspected the speed gaps after seeing the low recovery on the similar-speed challenge. No labels or simulator speeds were fed back to either detector. The original comparisons and thresholds remain fixed.

## What was hard to distinguish?

These are open shared-source checks under the primary joint perturbation. The columns give gradual-drift detections divided by all open shared faults in each band, including checks with no usable pair. The gap is the absolute difference between the two true simulated speeds at the checkpoint. Each upper endpoint belongs to the preceding band.

| Speed gap in m/s | Main 400 drives | Similar-speed 100 drives |
| --- | ---: | ---: |
| 0 to 0.25 | 1 / 259 (0.39%) | 5 / 432 (1.16%) |
| Over 0.25 to 0.50 | 38 / 303 (12.54%) | 32 / 411 (7.79%) |
| Over 0.50 to 1.00 | 452 / 1,088 (41.54%) | 183 / 483 (37.89%) |
| Over 1.00 to 1.50 | 673 / 768 (87.63%) | 152 / 174 (87.36%) |
| Over 1.50 | 3,476 / 3,581 (97.07%) | No cases |
| All open shared faults | 4,640 / 5,999 (77.35%) | 372 / 1,500 (24.80%) |

The failure in the lowest band persists when measurements arrive on time. Of 432 close-speed checks in that band, 423 had a usable pair. Only five were flagged. The main cohort had 3,581 open faults above 1.5 m/s, nearly 60% of its total. The challenge had none.

## How much does the mix matter?

We used direct standardization. For each of the four bands present in the challenge, multiply the main cohort’s recovery rate by the fraction of challenge faults in that band. Sum those products. This estimates how the main rates would look under the challenge’s mix of speed gaps. It leaves all decisions unchanged.

* The raw recovery difference was **52.55 percentage points** (95% bootstrap interval 47.27 to 57.63).
* The standardized main estimate was **27.09%** (22.74% to 31.55%), compared with **24.80%** on the challenge.
* The remaining difference was **2.29 percentage points** (−1.29 to 6.05). This interval includes zero. It does not establish equivalence.

We used 10,000 whole-drive resamples, independently sampling 200 SUMO, 200 stop-and-start and 100 challenge drives within their own groups. We recalculated both band rates and challenge weights each time. The bands were chosen after the main analysis. These descriptive intervals exclude uncertainty from the choice of bands. Different generators, noise realizations and within-band motion remain potential explanations. A true speed gap is unavailable at decision time. It cannot be used as an operational cutoff.

## Reproduction

From the study directory, point the first argument at the completed simulation directory containing data and results. Choose an unused output directory.

```sh
python -B separation.py /path/to/verdicttrace-run /path/to/new-gap-output
```

The [script](separation.py) reads the already-scored decisions once and joins the simulated truth by seed and second. It checks all 60,000 eligible time positions before filtering and reconciles both sets of totals with the main experiment. Compare [band counts](diagnostic/gap_bands.csv) and [standardized results](diagnostic/gap_mix.json). A threshold learned from these data would need a new evaluation on independent simulations.
