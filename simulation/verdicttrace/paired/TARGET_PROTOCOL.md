# Five detection targets in the paired simulator

This is an offline development study. Lock the policy and scoring before the two new cohorts are run. The reference commit is e4841d1. Pilot seeds 301–303 informed heuristic cutoffs. They have no place in the reported evaluation. The original signed review, guard and archived results remain unchanged.

## Decision and comparison

Test the following gates separately on the same cohort and the same rule. Do not take the best score from different rows.

| Condition | Gate |
| --- | --- |
| Separate sender reading | F1 ≥ 95% |
| Copied reading | F1 ≥ 90% |
| Shared bias with independent noise | F1 ≥ 80% |
| Extra radio loss | F1 ≥ 85% |
| Copied reading | Fewer than 100 false flags per 1,800 benign windows |

- Keep the original receiver (`fixed`), sender and copy-check (`guard`) policies. Compare the new `motion` rule on identical inputs and with the same paired eligibility requirements. Compare `journal` separately because it receives additional information. These are the two primary comparisons.
- Report `motion_local` and `journal_local` as advisory alternatives. These permit a flag on the available layer when its partner is ineligible. Missing evidence never authorizes a benign verdict. Do not substitute these scores for paired ones. Every policy is observational. Receiver holds are simulated counterfactuals only.
- Preserve ordinary, copy, half copy, shifted, shifted copy, dropout, smooth and shared-bias conditions. All use the same rule without condition, seed, ID, case order or label features. Incomplete or disputed samples, foreign actors, wrong lanes and late observations are excluded. A masked layer supplies no record.
- Refit the baseline for each seed on 80 training and 40 calibration drives. Use 60 held-out and 60 transfer drives per seed. The fresh cohort is 801–805 and the independent seed replication is 811–815. Reproduce seeds 71–75 only to check compatibility with the archived results. Each cohort has 6,000 unique evaluation windows, reused in 24,000 condition rows. Each condition has 300 drives, 1,200 positives and 1,800 negatives. Never pool conditions as independent data.

## Information available to each rule

`motion` averages the absolute recent speed/acceleration mismatch and sustained mismatch with weights 0.3 and 0.7. With unavailable sustained evidence use the recent value alone. Units are m/s². CAN flags above 0.68, adjusted to 0.77 when the earlier copy screen warns, or 0.55 without a usable sender reading. It also flags a sender gap above 0.15 with motion mismatch above 0.12. V2X flags above 0.27 or a sender gap above 0.30 with motion mismatch above 0.14. The original guard must already have cleared an event for any new rule to clear it.

The journal is a proposed software record of the already noisy, quantized sample at the sensor interface. It contains drift, sensor faults and the same sensor noise. A later processing change can occur between capture and transmission. In the shared-bias condition the bias reaches both original readings, but the early record precedes it. This is a **different observation assumption**. The simulation assumes a trustworthy record and synchronized timestamps. It provides no independent proof of provenance, vehicle safety or intent.

The simulation withholds an entire record with probability 12% per event and layer. It loses 10% of remaining samples, adds Gaussian recording error with standard deviation 0.11 m/s² and delays the record by 8–300 ms. Match actor, lane and sample time. Require at least six recent pairs spanning 1.5 seconds within the last 3.12 seconds and a final sample within 650 ms. Flag the absolute signed mean difference above max(0.13, 0.38/√n). Retain a severe motion check above 1.0 on CAN or 0.38 on V2X. If a side lacks a usable record, that side falls back to `motion`. No new label is inferred.

### Failure controls

- `lossy` uses the same samples and errors with 40% event loss and 25% sample loss.
- `late` takes the record after the discrepancy. Selection, delay and perturbation remain paired. This tests simultaneous contamination of both original readings and the new record in the bias condition.
- `mixed` draws early or late placement with equal probability once per event using a separate random stream shared across views. The detector never sees the placement. With all records absent the decision must equal `motion`.

## Scoring

Count every unresolved positive as a miss. F1 = 2TP / (positives + TP + FP). Use integer comparisons before rounding. Record alert counts, false flags, unresolved and cleared positives, coverage, review load, shadow receiver outcomes, per-cause errors and per-seed results. Project prevalence at 1% and 0.1% only with unchanged within-class mixes.

Resample complete drives within each seed 2,000 times using identical draws for all rules. Report the central 95% percentile intervals for F1, false flags and paired changes from the guard. Flag whether each full interval meets the gate separately from the point result. Intervals condition on this simulator, fitted models and seed set. They do not measure external validity or provide simultaneous coverage of all five gates.

A sensor fault and the lookalike change have the same CAN offset distribution. In the copied and shared-bias views their original observations have identical conditional distributions. An event-only detector with those inputs has the same expected flag probability for both. Even with perfect classification of every other case the limiting F1 is 2(900 + x)/(2,100 + 2x) for 0 ≤ x ≤ 300 expected flags in each ambiguous class. This reaches 88.89% at x = 300. With fewer than 100 expected false flags it stays below 86.96%. These are population limits under the generator and equal class counts. Finite runs can fluctuate. An earlier record changes this argument only if the change occurs after capture.
