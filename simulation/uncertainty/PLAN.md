# Evidence uncertainty | 30 December 2026

Local plan set before running the new seeds. Earlier SUMO results, the 1% association sensitivity calculation and the full-stop follow-up were already known. This is exploratory and has no external preregistration.

## Design

Keep the 79-feature forest, calibration, historical actions and prior SUMO implementation unchanged. Run 120 new seeds on the original express road (614000–614119) and 120 on the synchronized signal corridor with full stops (612000–612119). Preserve the 45 s warmup, 120 checkpoints per drive, longitudinal motion, native acceleration, two actual simulated vehicles, seven 15-second fault categories with normal repeated, and both SimPy links. Use both profiles on each drive. Compare retrospective extra evidence only on unresolved cases after the original 40 ms plus 100 ms review. Sender records are offline evidence, so these are not real-time response claims.

At each checkpoint let k be its last sampled tick. Use only messages received by k + 100 ms and sampled by k. A reference reports a speed sampled either now or 100 ms earlier, in a packet scheduled at its original transmission time. Use the previous reference noise at the transmission slot, independent of the chosen source and age. No sample from the future, true vehicle identity, true age, hidden speed, injected label, random switch bit or source-validation oracle may be supplied to a decision rule. The timing uncertainty is one-sided sample age. Clock drift and arbitrary time offsets remain outside this test.

## Policies

1. Start with the frozen primary review and preserve all definite results.
2. Previous method requires all three recent log slots explicitly silent for an outage, and matches one current reference assuming exact timing. A deliberately weak variant counts missing records as silence but vetoes an outage if a receipt is visible in those slots.
3. In the new sender check, require the current local reading, no emission or receipt anywhere in five slots, and at least two adjacent explicit silence records in those five. Missing slots never count as silence. Compare with a three-slot run anywhere in five and with the two-slot rule alone, without a speed measurement.
4. A speed discrepancy requires both primary measurements to be strictly more than 0.32 m/s away from the reference on the same side. Test one current match, a three-of-five vote using nominal times, and the proposed three-of-five vote requiring the same direction at every permitted alignment (now and one tick back). Abstain on a vote if either alignment lacks a primary input. Never use the actual lag. Pair the new sender check with each speed rule to isolate the reason for any difference. Record conflicts as unresolved.
5. Compare a conservative fallback using only the new sender check on top of the primary review. A persistent wrong identity can defeat a temporal vote. Do not turn this simulation into a claim of safe real-time attribution.

## Matched conditions

All designs reuse the same recorded drives. One random stream per seed and mechanism supplies nested corruptions. Do not add the sample sizes across conditions.

- Clean data. Independent reference mismatches at 1% and 5% per slot. A 100 ms stale reference alone. A 20% missing journal alone.
- Main condition. Each available reference independently points to B with probability 1%. Half of all slots contain a speed from one tick earlier. Independently, 20% of sender log slots are marked missing. The classifier sees only reported measurements and the partially observed journal.
- Persistence. Replace the independent wrong-actor switch by a one-percent probability per five-second block. Another condition loses entire five-second blocks of sender records with probability 20% in place of isolated gaps, retaining the independent mismatch and age assumptions.
- Broken assumptions. Test a 300 ms stale reference despite a declared 100 ms bound. Separately replace sender records by false silence in 10% of five-second blocks with other evidence clean. The latter violates journal truthfulness. Leave every error visible.

## Analysis

The primary comparison uses the congested link in the main condition. At equal weight per road, require fewer wrong additions than the previous method, no lower overall coverage, and measured extra error at or below 1%. Also report the speed-only error and outage-only error, extra correct answers, errors inherited from the classifier, unanswerable cases and the common decisions. For the primary paired comparison use 2,000 stratified bootstrap draws of whole drives within each road, conditional on the frozen model. Report the other link and per-road outcomes separately. No adjustment for multiple exploratory comparisons. A zero event estimate does not establish a risk bound. Check that the new rules never change a definite primary answer. Prove the limited guarantee under the stated assumptions and record explicit counterexamples outside them.

The experiment changes only local study files. It makes no changes to the public release. AI-assisted study design and code require author review before publication.
