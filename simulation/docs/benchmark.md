# Independent public benchmarks • 29 December 2026

## Evidence and scope

The question for this build is whether either stream can reliably identify labelled anomalies on its own. The CAN and V2X captures come from different environments. No model sees both. The 96-case synthetic trial remains a separate check of message delivery and evidence handling. A detection flag on a public dataset is not evidence that a policy blocked a warning.

| Source | Version and selection | Use |
| --- | --- | --- |
| [GEM-CAN](https://doi.org/10.5281/zenodo.18283067) | Tavasoli et al., v2. GEM e6 vehicle, closed-track experiments. [CC BY-NC 3.0](https://creativecommons.org/licenses/by-nc/3.0/) | Recorded CAN. Only the two labelled CSVs and a capture time check were read by the benchmark. |
| [VeReMi NextGen](https://doi.org/10.5281/zenodo.19665762) | Hermann et al., v1. Highway and urban scenarios, density 2, feigned braking and sudden stop. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Simulated received cooperative awareness messages. Four ZIPs, original splits. |
| [Message schema](https://github.com/VeReMi-dataset/VeReMi-NextGen/blob/main/Documentation/README.md) | Message Format and Train/Validation/Test-Sets | Clock units, labels, sender measurements and partition interpretation. |

All five archives were checked against the sizes and MD5 digests listed by Zenodo, then pinned by SHA-256 for future runs. Source names, sizes and SHA-256 digests appear in the report and machine-readable summary. The public archives are not redistributed. No software supplied inside a dataset is executed. For authorized educational use, retain the source attribution and review the provider terms before any reuse.

## Running the study

From the project root, use Python 3.10+ with its standard library. Tested here with Python 3.12.

| Command | Action |
| --- | --- |
| `python3 benchmark.py --open` | Read the saved report and display the offline comparison. |
| `python3 benchmark.py --fetch --quick` | Retrieve missing source archives for the CAN and two highway variants, verify them and recompute. |
| `python3 benchmark.py --fetch` | Add both urban archives and perform the full run. |
| `python3 benchmark.py --run --data data/raw` | Recompute from an existing local cache with no network access. |
| `python3 -m unittest discover -s tests -v` | Exercise both the original prototype and the new benchmark logic. No archive required. |

For restricted networks, obtain the exact named files from the two DOI records and place them in data/raw. The archives remain compressed. The program checks all inputs before parsing and leaves mismatched archives unchanged. A local rerun produces a new folder. Open benchmark.html, inspect benchmark.json and compare models.json with the bundled reference. Floating point differences across Python versions or platforms can affect the final digits.

## Recorded CAN methodology

GEM-CAN was selected for the first implementation because the full normal and labelled scenario captures are available in a compact open release. The planned ROAD and CICIoV2024 studies remain separate future runs.

- Fit using the first 70,000 normal frames. Calibrate on the following 15,000 normal frames and test on the last 15,000. Keep all 43,444 rows of the mixed scenario capture outside training and calibration.
- Count rows as parsed. The scenario CSV and original PCAN trace both have 43,444 rows. The README's approximate count differs by one. The CSV documentation names seconds but the raw trace identifies milliseconds. The 43,444 offsets match numerically with no conversion. There are 79 decreasing adjacent offsets and 21,363 equal pairs. No timing predictors were used.
- An unseen-identifier comparator flags channels absent from normal training. The byte model learns eight independent byte histograms per observed identifier with add-one smoothing. Its score is the sum of negative base-2 log frequencies. New channels receive a score above every known channel. The normal calibration tail defines a conservative cutoff with a 1% false positive budget. Tied scores remain together.
- The tail belongs to the same normal recording. The mixed capture has a very different label mixture. This is one vehicle with two recordings, not an independent fleet test.
- The unseen-identifier comparator scores 98.41% F1 on the mixed capture. The byte model scores 98.17%. Both catch 41,080 flood frames and miss 663 brake and 662 steering tampering frames. The byte model also flags 210 of the 1,039 normal frames in that capture. Do not treat aggregate F1 as coverage of distinct hazards.

## V2X methodology

Each condition is evaluated on a separate copy of the publisher's Test partition. Training and validation come from the highway variants only. Each highway variant has 37,701 training receptions, 17,977 validation receptions and 44,259 test receptions. Each urban Test contains 406,801 receptions. Each file represents one receiver.

1. Decode the archives in memory. Handle sender positions stored as a comma-separated string or as a vector. Work in seconds only after subtracting integer nanosecond timestamps. Reject malformed fields and reversed receive order.
2. Read sender speed and acceleration. Look up past observations with the same receiver file and temporary alias only. The history model uses a prior report 20 ms to 2.5 s earlier, a speed derivative, disagreement between that derivative and reported acceleration, and disagreement between displacement speed and mean speed. Missing history has an explicit indicator. The longer variant adds the rolling peak acceleration residual over the most recent five receive seconds and resets across broken histories.
3. Exclude the ground-truth annotation, permanent ID, pseudonym value, message number, scenario name, absolute position and clock as learned features. Use the permanent sender identifier, message ID and send time together for split checks and evaluation weighting only. Check that no such key crosses training, validation and test.
4. Within each training pool, weight all receptions of a broadcast key to sum to one. Two variants of the same simulation share keys by construction. Keeping them in the same partition prevents evaluation leakage. The 902,120 test receptions across four variants do not represent 902,120 independent events. Highway variants share 18,892 test keys. Urban variants share 113,779. The urban and highway test keys do not overlap.
5. Train a deterministic binary tree with weighted Gini loss and up to 31 per-feature quantile cuts fitted to the training pool. Current message uses two features. Braking + history uses six. Each uses only the braking training subset. Mixed training uses all six features on both families. These three trees allow depth four with at least 100 observations per leaf. The last model adds the five-second feature and allows depth six and 40 observations per leaf. The deeper configuration was chosen after validation checks. Its differences combine several changes.
6. Select cutoffs on validation only. Use maximum F1 subject to a validation false positive rate at most 1%. Mixed models maximize mean F1 across both variants under separate 1% limits. The secondary analyst queue uses the five-second model with a wider 2% validation limit. These are lab choices, not safety guarantees or measured workload limits. Leaf scores are empirical fractions, not calibrated probabilities.
7. The braking-only model was trained and frozen first. Its poor transfer on the highway sudden-stop variant motivated the mixed models. Highway and urban braking and the highway stop results consequently serve as development comparisons for that extension. The urban sudden-stop test archive was obtained only after all four models and cutoffs were fixed. Its motion traces overlap the urban braking variant. It is a reserved variant, not a new independent population.
8. Primary metrics count test receptions. The JSON also provides results normalized for the number of receivers per broadcast. FPR divides false positives by negative labels. Precision divides correct alerts by total alerts. Recall divides correct alerts by positives. F1 is twice the true-positive count divided by twice that count plus false positives and false negatives. Undefined rates are null.

## What manual review means

Only receptions between the automatic and exploratory cutoffs are queued. The count of positive labels in that interval measures potential review yield. No human has confirmed those cases. Group consecutive queued receptions from one receiver and alias. End a group at a non-queued observation for that pair, a gap over two seconds or a total span over ten seconds. The algorithm preserves the reception indices within each group in memory. It scores the groups only after membership is fixed. The distributed report stores aggregate counts only.

On urban sudden stops, 2,722 of 42,566 positive labels triggered automatic alerts. A further 38,913 positive and 413 negative receptions went to the queue. The 39,326 queued receptions became 5,151 groups, including 32 mixed-label groups. There were 931 positives outside both paths. Reducing the number of displayed groups does not measure human time saved or validate their accuracy.

## Where to look in code

- verdicttrace/bench/data.py holds archive pins and the two format-specific decoders.
- verdicttrace/bench/models.py extracts causal features and fits the byte and tree baselines.
- verdicttrace/bench/metrics.py handles ties, validation-only cutoff selection and denominators.
- verdicttrace/bench/evaluate.py checks split isolation, evaluates the models and bundles the review queue.
- verdicttrace/bench/page.py and benchmark.template generate the interactive comparison without remote scripts or services.

The next research priority is a separate, untouched CAN dataset with more than one driving session. Compare normal traffic shifts and each anomaly category before changing the warning policy. A second priority is independent review of ambiguous groups and measuring actual analyst effort.
