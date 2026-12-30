# Recent local history during a warning gap

**Local study after VerdictTrace 6.1.1 · 29 December 2026**

This plan is recorded before scoring the fresh seed. It concerns software simulation only.

## Question

Does retaining a short, aligned local history let the receiver block more misleading warnings without blocking more genuine warnings, increasing unresolved delivery or shifting more work to review? A lower bound on classification errors and an observed delivery outcome answer different questions.

## Two tests

1. Revisit the frozen 1,680-case primary experiment. Verify its receipt and replay it. Among cases with a current radio report, recompute the forced binary error count with the original selector, all on-time inputs, and the original selector plus eligible historical local context. Compare within each group and axis. For each set of indistinguishable inputs count the smaller of its valid and invalid counts. Treat faults as invalid here only. Do not use votes, labels or delivery to select context. This is a descriptive diagnostic on known examples.
2. Generate 60 fresh drive groups at seed 612031. For each group use braking and turning, 15 alternatives, and 13 timing conditions. Use a complete on-time control plus local gaps of 100, 200, 300 and 500 ms crossed with local timestamp offsets of −40, 0 and +40 ms. Compare all policies within each of the 23,400 opportunities. Keep separate views of zero-offset gaps and nonzero offsets. Overlapping windows, controls and related alternatives are dependent.

## Fixed decisions

Reuse the wide cutoffs from the 6.1.1 cautious policy, calibrated on separate sessions using base seed 51. Only use reports for the 1,000 ms event available by 1,040 ms. Reuse the delivery schedule, reconciliation logic, nominal/stress blocks and 1,100 ms usefulness deadline. Ignore local observations seen after cutoff. Never assign an older observation the event timestamp.

- **Current only** reproduces the cautious policy without any history fallback.
- **Last value** is a deliberate stress control. When the current local view is absent, it can use a consistent earlier track for the same actor and lane to contradict a self-inconsistent current warning, regardless of age or position.
- **100, 200 and 300 ms** are maximum reported ages. The **200 ms rule** is the primary comparison. Require a consistent historical local track, matching actor and lane, and two exactly aligned local and radio observations 100 ms apart. At each aligned time require positions within 1.8 m. For a new hold, require both earlier local rates below the maneuver threshold, both radio rates at or above it, a gap above the calibrated limit at both instants and a self-inconsistent current radio warning above threshold. Only a current-only pass can change to a hold. Flag uncertain passes for review as before. A historical comparison never counts as a current join.

## Controls and schedule

Include nine valid controls (ordinary motion, abrupt motion with state lag, longer motion with state lag, combined local blindness and lag, changed lane, wrong actor, shifted position, missing local track, late radio), five misleading reports (brief inconsistency, sustained inconsistency, a twin of the blind valid case, plausible motion, common error) and one gradually biased sensor fault. The twin and blind valid case deliberately have identical observable histories. Keep shared drive noise across alternatives. Add a common measurement perturbation to both sensors in the stress profile. Keep motion histories and delivery schedules paired. Apply the same extra 40 ms transport lag to all surviving local samples in the gap sweep so a fast clock is representable. Remove negative timestamps. No interpolation or clock correction.

Report confirmed stops, hold requests, ignored requests, received, late, lost, unknown, absent input and review markers by label. Compare differences in stops with the baseline by entire groups, resampling 2,000 times with a fixed seed for descriptive 95% intervals. Present changes in counts alongside rates and retain unfavorable cases. Repeat the primary comparison at seeds 612032 and 612033 as sensitivity checks with no parameter changes. These are draws from the same generator. Do not pool them as independent validation.

## Decision rule

Advance the primary rule only if it increases confirmed misleading stops without increasing valid stops, valid hold requests, unresolved outcomes or review workload, and produces no extra valid stops under either sensitivity seed. Report faults separately. If these conditions fail, retain current only as the comparison baseline and explain the counterexample. No automatic change to the 6.1.1 gate is permitted by this study.
