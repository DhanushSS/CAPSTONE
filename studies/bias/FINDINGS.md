# Results and limits of the speed-bias study

**31 December 2026 · Software simulation · Retrospective review**

Two channels can give nearly identical speeds and still describe the wrong vehicle. We ask how often an independent reference and an auxiliary speed reading can rule out the intended vehicle. The central comparison holds the data, allowed error magnitude and timing fixed, changing only how quickly the auxiliary bias can vary. Both methods allow the reference offset to change with every packet.

## A drift bound helped when it held

The main 400 drives combine 200 SUMO and 200 stop-and-start runs. We changed the reference offset twice per five-second block and added an unknown constant offset to the auxiliary reading. The **gradual drift** rule permits the auxiliary bias to move by up to 0.05 m/s each second. The comparator permits arbitrary variation within ±1 m/s.

| Assumption | Correct / 5,999 open shared faults | Recovery | New false flags / 21,428 other open checks |
| --- | ---: | ---: | ---: |
| Reference alone | 3,820 | 63.68% | 0 |
| Treat the auxiliary reading as unbiased | 1,330 | 22.17% | 1,112 |
| Arbitrary auxiliary changes | 4,354 | 72.58% | 0 |
| Gradual drift, five-second blocks only | 4,431 | 73.86% | 0 |
| **Gradual drift, full record** | **4,640** | **77.35%** | **0** |
| Exactly constant bias | 5,106 | 85.11% | 0 |
| Subtract the true simulated bias, for reference only | 5,412 | 90.22% | 0 |

The 286 gains came from 116 drives. No checkpoint detected by the arbitrary-change rule was lost. The paired improvement was **4.77 percentage points** with a 95% whole-drive bootstrap interval of **3.85 to 5.73**. SUMO contributed 231 gains and stop-and-start contributed 55. Of the 1,359 remaining shared faults, 134 lacked a usable pair and 1,225 admitted an alternative target history. The original classifier made five errors. One was on a shared fault, leaving 5,999 of the 6,000 staged shared checkpoints open for this experiment.

A full record can require 119 seconds of future observations. Restricting the computation to the current five-second block cost 209 detections. At a stricter 100 ms radio cutoff with the full record, the gradual rule recovered 3,775. The results describe evidence for later review.

## A second cohort tested one sudden jump

On the same 400 drives, injecting a sudden change from +0.8 to −0.8 m/s produced 838 new false flags under gradual drift. Allowing one auxiliary jump anywhere in the record reduced that number to zero. This failure prompted a new design, recorded in [RESET_PLAN.md](RESET_PLAN.md) before generating 200 separate drives.

| Fresh confirmation, 200 drives | Correct / 3,000 | Recovery | New false flags / 10,655 |
| --- | ---: | ---: | ---: |
| One injected jump, arbitrary change model | 2,164 | 72.13% | 0 |
| One injected jump, gradual drift only | 1,426 | 47.53% | 408 |
| **One injected jump, one jump allowed** | **2,252** | **75.07%** | **0** |
| Two injected jumps, arbitrary change model | 2,184 | 72.80% | 0 |
| Two injected jumps, one jump allowed | 1,810 | 60.33% | 347 |

The one-jump gain was **88** over the arbitrary-change comparator, across 35 drives. The paired improvement was **2.93 percentage points** with a 95% interval of **1.87 to 4.17**. Four prior errors remained. A second jump on the same 200 drives caused 347 false flags across 66 drives and left 36 drives without a feasible explanation. Even one jump of flexibility costs sensitivity under stable conditions. On the initial 400 drives it found 4,446 shared faults compared with 4,640 for gradual drift.

## How far does this generalize?

* **Changing bias.** For the triangle waveform, gradual drift found 4,787 against 4,369 with arbitrary change, both with zero added errors. Assuming an exactly constant bias gave only 14 correct flags, 32 false flags and 399 inconsistent drives. It is too fragile to serve as the general comparison.
* **Similar speeds.** On a separate 100-drive challenge with vehicle speeds within about 1.5 m/s, recovery was 372 of 1,500 (24.80%) versus 297 (19.80%). Both added zero false flags in 5,252 other open checks. Similar speeds often make the two possible sources indistinguishable.
* **Excessive offsets.** With both reference and auxiliary channels shifted by +1.5 m/s, both main methods raised 19,581 false flags in 21,428 other checks. Agreement between biased sources cannot establish which vehicle they track.
* **Earlier failures.** We regenerated the same 200 historical drives used for the preceding reference-change study. For two reference changes, the earlier rule had 1,269 correct and 671 false flags. The gradual rule had 2,083 correct and zero false flags. With a +1 m/s auxiliary shift, the earlier rule had 2,656 correct and 9,491 false flags. The gradual rule had 2,308 correct and zero false flags. The comparison changes several assumptions and the evidence horizon.
* **Other simulated motion.** We constructed 125 highway and 373 urban pairs from previously used VeReMi NextGen simulations. The gradual rule found 1,110 of 1,250 highway faults and 3,032 of 3,730 urban faults, versus 1,088 and 2,910 for arbitrary change. Both added zero false flags. The pairings and fault labels were generated here. These results are separate from the 700 new drives and do not measure performance on native attack labels.

## Paper claim

A limit on auxiliary bias change can resolve additional ambiguous checkpoints while it holds. The one-jump extension recovers some of that gain when the drift assumption fails once. Use the arbitrary-change comparator when no rate assumption is justified but amplitude limits remain defensible. If those limits are uncertain, keep the diagnosis open. All three are experimental. The vehicle gate and previous releases remain unchanged.

The mathematical tools are established. The research contribution to assess is the matched comparison of assumptions, the auditable evidence for unresolved cases, and the observed cost of violating those assumptions. See [METHODS.md](METHODS.md), [SOURCES.md](SOURCES.md), [paired results](results/paired.csv), [jump results](results/reset.csv) and [transfer results](public_motion/transfer.csv). No hardware data, independent external replication or field-safety conclusion is claimed.
