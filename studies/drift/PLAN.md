# Position drift and short intervals of healthy data

VerdictTrace · 30 December 2026 · simulation only

Local plan written before scoring this experiment. Previous results are known. This is an internal test, with no external preregistration.

## Questions

Can a position-free speed test avoid the previous common-drift failure and recover more cases than a pointwise bounded speed check? How much does a separate, simulated one-second distance observation add? Report gains and losses against the earlier fixed-offset method, even if the new methods lose. Do not infer a healthy-gap guarantee or independence of a distance source from the data.

## Test sets

Reuse all 300 standard and 200 stop-and-start checkpoint drives for paired comparisons. Hold out 200 new SUMO drives with seeds 654000–654199 and 100 new stop-and-start drives with seeds 656000–656099. Use the same simulator version, two-lane geometry, earlier classifier, journal and event generation as the checkpoint study. Score 120 checkpoints per drive. The primary sample is the 200 new SUMO drives with busy radio, nominal 100 ms primary deadline and occasional ±1 m/s block offsets. The other cohorts and conditions are secondary. Report results separately. Never add paired conditions to the drive count.

## Decision rules

Retain earlier definite decisions. For every tick with both primary speed samples available, compare their compatible range against paired, lane-filtered, time-stamped reference speeds within three acquisition ticks. Use the previous acceleration and error limits, including an arbitrary reference offset up to ±1 m/s. Ignore longitudinal positions. A contradiction at that instant is a direct witness. Also test two witnesses bracketing a checkpoint. Each must lie within 30 ticks, and the outermost possible witness ticks must be at most 50 ticks apart. The bridge assumes at least 50 consecutive healthy ticks between shared faults. Without that guarantee use direct evidence only.

In a separate arm, supply one extra *synthetic* scalar per second, the target's interval travel with up to 0.20 m measurement error and 10% independent dropout. A complete sequence of ten local speeds implies a range for displacement, allowing 0.12 m integration mismatch plus speed error. Disjoint ranges imply at least one wrong local source in that interval under the simulation catalogue. Use only intervals entirely on opposite sides of the checkpoint, allowing equality at the checkpoint. Compare speed alone, distance alone and combined evidence. Also measure a 1,100 ms allowance for the same radio packet, the earlier two-sided rule, the bounded and fixed-offset checkpoints, and the fixed-offset rule with late radio. Count correct and wrong additions, all errors, coverage, unresolved cases and the evidence waiting budget. Include a timing-matched comparison. No forward window may require more than four seconds beyond the 100 ms deadline for a new diagnosis.

## Stress and uncertainty

Measure coherent position and reference-speed drift, continuous bounded reference errors, switching offsets, mismatched vehicle speed and position, incorrect sample times and drift of the additional distance record itself. Include healthy gaps shorter than, at and above the assumed boundary in an isolated timing experiment. Preserve adverse results. Report the primary speed bridge minus the bounded checkpoint and the combined rule minus the fixed-offset checkpoint with percentile intervals from 5,000 paired whole-drive resamples, seed 654200. Use drive-level comparisons and verify the reused benchmark counts. Check boundaries, abstentions, unsupported premises, missing packets, ordering, and an independent implementation of the bridge calculation. Keep all scenarios simulated. This comparison supplies no on-road performance estimate.
