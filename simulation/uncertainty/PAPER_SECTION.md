# When can additional evidence explain an unresolved warning?

Draft methods, results and discussion for the paper. All claims below concern a simulation. The section complements the existing report. The earlier study covers the literature and baseline models. The authors should review the text and code before integrating either into a manuscript.

## Research question

If the two original speed channels can agree about the wrong vehicle, will a separate reference still improve retrospective attribution when it sometimes names the wrong vehicle or reports an old speed? We compare the fraction of checkpoints receiving a definite explanation and the error frequency among newly explained checkpoints. A refused explanation leaves the original vehicle action unchanged.

## Methods

We used SUMO 1.26.0 to simulate 120 express-road drives and 120 drives on a corridor with synchronized signals. After 45 s of warm-up, each drive contributed 120 one-second checkpoints. Each vehicle supplied reports at nominal 100 ms intervals. Each 120 s sequence contained eight permuted 15 s blocks. Normal operation occupied two blocks. Local, external and dual acceleration drift, altered sample cadence, sender outage and a shared substitution of vehicle B for A each occupied one block. Windows ended on whole seconds. The last six sample slots always came from one block. Every motion trace was replayed under two transmission profiles implemented in SimPy 4.1.1. The profiles and corruption conditions share the same simulated motion.

We fixed the previously calibrated 79-feature forest and preserved definite answers at 40 ms, then accepted a definite result at 100 ms for cases unresolved at 40 ms. We refer to this as the base review. Further rules could only resolve a remaining unknown. They had access to received measurements up to 100 ms after the checkpoint, with sample indices at or before the checkpoint, plus a retrospective sender journal. No rule received actual sample age, the selected reference vehicle, injected labels or future measurements. The method assumes retrospective availability of sender records. We did not test timely network delivery of the journal.

Our earlier comparator used three explicit non-emission entries ending at the current tick or a disagreement with one simultaneous reference. For the revised outage check we required a current local report, two consecutive explicit non-emission entries among the most recent five slots, no recorded emission and no radio receipt anywhere in those slots. Missing records could not satisfy the consecutive-entry requirement. This exploits the specified cadence model, where a working sender never skips two consecutive slots.

For the speed check let L and R be the two reported speeds, Z the reference, and ε = 0.32 m/s. A positive vote requires min(L, R) − Z > ε at every allowed alignment. A negative vote requires Z − max(L, R) > ε at every alignment. An unavailable comparison or inconsistent sign contributes no vote. The main rule used same-tick and one-tick-earlier alignments and required at least three votes of the same sign among the five newest reference slots. Conflicting explanations were withheld. The inputs comprised six primary slots so the oldest vote had a preceding alignment.

The main perturbation replaced A with B independently in 1% of reference slots, used speeds one tick old in half of slots and hid 20% of sender entries. We varied these perturbations individually and in time-correlated blocks. Rates are simulated settings. In particular, a reference that switched vehicles once per five-second block with probability 1% can generate multiple errors in consecutive checkpoints. It does not behave like independent 1% slot errors.

We specified the principal comparison locally before generating these drives. The endpoint was coverage on the congested profile with the combined perturbations, constrained by a decrease in incorrect additions and at most 1% observed error among additions. Coverage was the proportion of all checkpoints assigned any definite explanation. We resampled whole drives with replacement within each road 2,000 times. Both methods used the same draw, preserving the dependence of observations within a drive. The intervals below are percentile ranges conditional on the fitted model, road selection and generators. We made no multiplicity adjustment for exploratory comparisons. Plans were local and were not publicly preregistered.

## Results

| Combined perturbations | Base review | Earlier method | Revised method | Gain over earlier method, percentage points (95% paired interval) |
|---|---:|---:|---:|---:|
| Congested | 8,874 / 28,800 | 12,822 / 28,800 | 14,740 / 28,800 | 6.66 (6.38–6.95) |
| Clear | 11,205 / 28,800 | 15,715 / 28,800 | 17,259 / 28,800 | 5.36 (5.11–5.64) |

The revised rule gave 2,069 more correct explanations than the earlier method on the congested link (paired interval 1,992–2,149). It preserved 3,651 correct additions common to both methods, added 2,215 correct explanations unique to it and dropped 297 earlier additions, 151 of which were incorrect. Its 5,866 additions comprised 3,388 sender outages and 2,478 shared substitutions. Two inherited errors remained among 14,740 answers. The remaining 14,060 included all 7,200 normal checkpoints. Abstention on normal data cannot be interpreted as correct identification of normal operation.

The sender check alone increased coverage from 30.81% to 42.58%. With that journal check fixed, a single reference produced 151 incorrect additions, checking both alignments on a single reference produced 61, voting at nominal times produced 19, and requiring two aligned votes produced six. The three-of-five aligned vote produced zero in this primary comparison. On the clear profile, the earlier rule added 199 wrong answers and the revised rule added zero. Both retained two inherited errors. The primary point criteria were met. Observing zero errors in a finite sample supplies no universal guarantee.

With five-second wrong-vehicle intervals on the congested link, 65 of 2,530 new shared-substitution claims were wrong (2.57%). With 300 ms old speeds and the 100 ms rule, 586 of 3,072 such claims were wrong (19.08%). The decision set also contains correctly inferred outages. Reporting errors against all additions alone would conceal the higher risk among speed-based claims.

### Exploratory timing follow-up

After seeing these failures we fixed a separate test on 60 new drives per road. With six available slots, we required the newest three references to agree in direction across lags of 0, 100, 200 and 300 ms. A matched control used these same three references with lags of 0 and 100 ms only. All methods used identical sender checks. No new model was fitted.

| Congested profile, 300 ms old reference | Total answers / 14,400 | Correct additions | Wrong additions |
|---|---:|---:|---:|
| Three of five, 0–100 ms | 7,770 | 2,990 | 282 |
| Newest three, 0–100 ms | 7,021 | 2,434 | 89 |
| Newest three, 0–300 ms | 6,901 | 2,403 | 0 |

Of the 587 correct additions lost between the first and last methods, 556 were lost by requiring the newest three and another 31 by extending the alignment range. The comparable error reductions were 193 and 89. Under mixed perturbations on the congested link, the extended rule gave up 610 correct additions and both rules added zero errors. Under the clear link with mixed perturbations, the original three-of-five rule added one wrong explanation in the new sample. Under persistent identity mistakes, the extended rule still produced 20 wrong additions on the congested link and 34 on the clear link.

## Why the result is conditional

Bounded noise gives a short argument for the threshold. Under any non-shared cause in this generator, both reported speeds measure A whenever available. At the correct alignment the absolute deviation between either primary reading and a correctly associated reference is at most 0.12 + 0.20 = 0.32 m/s. The inequality is strict, so a correct reference with its true alignment included cannot vote for a discrepancy. If at most two of the five candidate references are misassociated, three agreeing votes therefore exclude a non-shared cause under these assumptions. The argument applies equally to a unanimous set of three if one is correctly associated. Neither a 1% assignment probability nor a repeated measurement certifies that deterministic premise.

A pair of observations shows why identity matters. Suppose the primary channels both read 12 m/s and the reference reads 8 m/s in all six slots, with zero measurement noise. In a normal world A travels at 12 m/s and the reference is mistakenly bound to B at 8 m/s. In a shared-substitution world A travels at 8 m/s, both primary channels report B at 12 m/s and the reference is correctly bound to A. Both worlds have the same visible observations and can have the same journal and unresolved base review. Any rule limited to that evidence must give the same output in both worlds. A definite choice of either explanation is wrong in one world. A longer vote alone cannot remove a persistent label swap. This construction concerns the observable inputs to the additional rule.

The sender argument also depends on an assumption. Within one block of this generator, the only working state with non-emissions is alternating cadence. Two consecutive truthful entries indicating non-emission exclude that state. A false journal and missing radio receipts together could reproduce a true outage. A signature on a record protects its origin and recorded content under the assumed key model. It cannot establish the physical truth of that content. The experiment does not quantify failures in key custody.

## Implications and limits

For this simulation the most useful comparison separates what a journal can explain, what an additional measurement can explain and when the evidence cannot distinguish two causes. If reference identity cannot be justified, the journal-only control preserves 3,388 outage explanations on the primary congested comparison. If even the journal is unreliable, those claims also lack support. Treat speed disagreement as a prompt for investigation under unresolved identity. The figures describe retrospective simulated explanations and cannot establish road safety, real incident prevalence or the reliability of independent sensors. A new evaluation should supply independently produced matched streams, provenance and hidden cause labels, including conditions that change within a six-slot window.

### Evidence in this package

- Primary and exploratory protocols appear in PLAN.md and WIDE_PLAN.md.
- Read results/summary.json at comparisons.busy, tables.mixed/busy/pooled, overlap.mixed/busy/pooled and classes.busy.proposed.
- Read wide/summary.json at tables.age_300/busy/pooled and tables.persistent/busy/pooled.
- See tests test_persistent_vehicle_ambiguity, test_two_bad_readings_exhaustive and test_three_ticks_stale in test_uncertainty.py. The case viewer exposes the false identification at 616002, second 1.
