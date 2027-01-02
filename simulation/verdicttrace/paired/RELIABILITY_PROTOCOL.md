# Record reliability and analyst workload

This simulation extends the frozen paired study at `75fde4d`. The earlier benchmark remains available. No messages are blocked. Each hypothetical hold is evaluated on the same simulated receiver and counted separately. These decisions are advisory.

## What to test

Compare all three rules in every cell. Use the same input, deadlines and decision opportunity. The primary question is whether the resilient rule improves late-record F1 and reduces new case openings versus one case per previous reviewable event. Check for additional false alerts, missed positives, new clearances and the cost on early records. Report the intermediate rule and the cost relative to applying the same grouping to the prior rule. Never use the simulated record placement to select a rule.

Use seeds 901–905 for the new run and 911–915 for replication. Previous seeds 801–805 are a compatibility check. Only pilot seeds 301–303 informed choices. Refit the original detector for every seed using 80 training and 40 calibration drives. Preserve 60 held-out and 60 transfer drives with 10 six-second events per drive. The eight original conditions remain unchanged, including incomplete-pair abstention and extra radio dropout. Each cohort has 6,000 distinct evaluation windows. Each condition uses 1,200 positive and 1,800 benign windows. All rule and evidence variants of a window count as repeated measurements.

## Evidence profiles

Preserve the earlier record, mixed placement, late capture, higher record loss and entirely absent record of the [original experiment](TARGET_PROTOCOL.md). Match the original per-event random draws. Add two stress tests. For each layer with recent record samples, independently draw a 25% chance of a single ±3.5 m/s² recording error at a random recent sample. Apply this to either an early record (`spike`) or the same random early/late mix (`combined`). After deadline and coverage checks some errors will be ineligible. These artificial sizes and probabilities are sensitivity checks.

- `prior` is the original paired journal detector. It receives the record available in the selected experiment, with no knowledge of placement.
- `checked` applies one outlier check per layer. Remove a single discrepancy at least 0.80 m/s² away from the median if the next most extreme deviation is no larger than 0.55. Recompute the original support, alignment, span, recency and gap checks. Ambiguous outliers trigger individual review. A sender discrepancy also raises an alert when it exceeds 35% of the motion mismatch and both exceed their separate floors. CAN floors are 0.18 and 0.15 m/s² for sender and motion. V2X floors are 0.32 and 0.16 m/s². These observations can be dependent.
- `resilient` also flags a strong motion mismatch when the other readings agree. The CAN threshold is 0.88 m/s² or 0.82 with a copy warning. The V2X threshold is 0.33 m/s². This is a review alert, with a potential cost in false flags. Both new rules preserve all earlier review obligations. Neither can introduce a new benign clearance. A previous alert can become unresolved following the outlier check. Count that as a lost detection on a positive event.

## Queue

Open a case immediately for each alert. Never bundle a suspicious verdict. Open an individual review for a significant local signal on an incomplete pair, for isolated errors, and for conflicts that need attention. Only routine repeated missing-input requests for the same missing layer set, or repeated paired uncertainties, can update an open case for the same actor and issue. Preserve each event ID, its own evidence and its verdict. Each update is immediate. Every case has at most three events in a non-sliding 30-second period. An analyst can close it earlier. Compare a 12-second window and the ungrouped reference. Each drive starts with an empty queue and analyst closures are not simulated. An actor can change lane. No assessment borrows data from any other window.

Count case openings, review events, benign-only cases, positive events attached as updates, and additional reviews separately. Grouping changes the work queue only. Fewer cases do not establish reduced reading time. The audit reconstructs every queue link, requires each alert to open individually and rejects new clearances.

## Scoring

Retain unresolved positives in the F1 denominator. Report false flags, false holds in the counterfactual receiver, recovered and lost positives, review volumes and the five prior gates for each evidence profile. Use 2,000 paired bootstrap draws of full drives within seed for F1, its paired change, false-flag differences and changes in case counts. Each interval is marginal and conditional on this simulation. Check 40 historical control cells against the previous study. Report all conditions, including regressions. Cases never change the original detection scores.
