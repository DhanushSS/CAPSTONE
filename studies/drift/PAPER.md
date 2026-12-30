# Speed attribution under common position drift

**VerdictTrace technical note · 30 December 2026 · Controlled simulation**

## Research question

Can a delayed reviewer detect when both primary speed channels follow the wrong car if absolute longitudinal positions are unreliable? We evaluated the trade-off between adding a simulated distance measurement, requiring a minimum separation between faults, and retaining only evidence for the current tick. The [previous checkpoint study](../checkpoint/PAPER.md) describes the observation ambiguity when both position records and the reference speed drift coherently.

## Design

The simulator draws 120 one-second checkpoints per two-minute drive at 10 Hz. Each drive contains one 15-second shared-source episode. A frozen classifier and sender journal retain their earlier definite decisions. A new diagnosis is possible only for a remaining open checkpoint. The denominator for recovery is the number of true shared-source faults among these open cases. Coverage is the fraction of **all** checkpoints with any answer, including a wrong answer. Neither measures overall accuracy.

The main comparison used 200 new SUMO drives and 100 new stop-and-start drives, with 500 earlier drives retained for paired checks. Only the trajectory generator changes between the two motion families. Both reuse the telemetry, drift injection, earlier decisions and scoring pipeline. Radio congestion is simulated with queue delays and loss. The primary deadline is 100 ms. Late variants accept the same sampled packet through 1,100 ms. The main reference has a 1% chance of an additional ±1 m/s error per five-second reporting block.

## Observable evidence

**Speed.** At tick t, intersect the local and radio speed intervals of radius 0.12 m/s with nonnegative speeds. Both readings must exist. For each correctly timed reference within three acquisition ticks, bound target speed by its reading plus or minus 1.20 + 0.450001 × |t − acquisition tick| m/s. The first term includes up to 1 m/s extra error. The second covers motion between samples. This ignores longitudinal position. Packet pairing, a known target lane and the lateral limit of 1.5 m are still required. Empty or conflicting support yields no point evidence. Disjoint nonempty primary and reference ranges imply a shared fault at t only under the specified simulation fault catalogue.

**Distance.** A separate simulated observation reports travel over a nonoverlapping one-second interval. The generator uses target displacement with a separate noise stream bounded by 0.20 m and 10% missingness. The reviewer receives only the scalar and the interval endpoint. It needs all ten local speed readings. The integrated speed error can contribute 0.12 m, and the discrete integration mismatch is bounded by another 0.12 m. A discrepancy strictly greater than 0.44 m therefore implies at least one faulty local source somewhere in the interval. This result depends on the model in which a healthy local speed stays within its error bound and the only simulated cause of a source mismatch is the shared fault. An unrelated local speed fault could invalidate the inference.

**Bracketing.** Let [a,b] and [c,d] be two intervals each known to contain a faulty tick. A speed contradiction is a singleton. If b ≤ t ≤ c and t is healthy, a faulty tick must occur before t and another after t. The healthy run containing t then has at most d − a − 1 ticks. With a guaranteed minimum of G healthy ticks, d − a ≤ G rules out that explanation. We limit both outer endpoints to 30 ticks from t. One interval spanning t cannot certify its interior. The implementation selects the largest possible left start and smallest possible right end. The main setting uses G = 50. With G = 0 only direct speed contradictions survive.

The latest speed evidence can be 30 ticks ahead, with up to three further ticks of acquisition distance and three of reporting lag. The nominal delay budget is therefore at most 3.6 seconds beyond the primary deadline. With late radio it is at most four. These are evidence availability budgets, independent of CPU time. The earlier two-sided method can use a longer window and assumes up to 99 ticks of healthy separation. Its information budget differs.

## Main results

| Rule | New SUMO correct / 3,000 | SUMO coverage | New stop-and-start correct / 1,500 |
| --- | ---: | ---: | ---: |
| Bounded checkpoint | 813 | 46.33% | 1,031 |
| Previous fixed-offset checkpoint | 1,559 | 49.44% | 1,092 |
| Previous fixed offset with late radio | 1,920 | 50.95% | 1,331 |
| Earlier two-sided comparison | 2,144 | 51.88% | 1,191 |
| Speed at the point only | 842 | 46.45% | 1,035 |
| Speed and five-second separation | 1,443 | 48.96% | 1,367 |
| Distance and five-second separation | 2,538 | 53.52% | 1,296 |
| Both sources and two-second separation | 2,265 | 52.38% | 1,355 |
| Both sources and five-second separation | **2,614** | **53.84%** | **1,397** |
| Both sources and five-second separation with late radio | 2,632 | 53.91% | 1,416 |

All rows added zero wrong diagnoses in these primary conditions. Three earlier errors remained in 24,000 SUMO checkpoints and one remained in 12,000 stop-and-start checkpoints. With the combined five-second rule, 11,079 SUMO checkpoints and 5,447 stop-and-start checkpoints still had no answer. The median extra waiting budget for combined additions was one second on SUMO and 0.6 seconds on stop-and-start drives.

The [paired comparisons](results/comparisons.json) use 5,000 whole-drive bootstrap resamples with seed 654200. The new SUMO speed-only bridge gained 630 correct calls over the bounded checkpoint (95% interval 537 to 727) but lost 116 against the fixed-offset method (9 to 234 fewer). The combined rule gained 1,055 over fixed offset (976 to 1,137), finding 1,104 previously missed cases and losing 49. Relative to the earlier two-sided rule the gain was 470 (408 to 531). The distance arm alone accounted for most of the improvement. The speed evidence added only 76 correct cases beyond that arm on SUMO. This makes the extra observation and the gap assumption central to interpreting the result.

## Stress tests and failures

- **Common drift.** When the two position tracks drifted at +1 m/s and the speed reference had the same shift, fixed offset added 5,035 wrong diagnoses on the new SUMO set. Both the speed bridge and the combined rule added zero while the extra distance remained within bounds. Adding +1 m to that distance every second produced 9,785 wrong combined diagnoses in the joint stress. Changing the distance alone produced 9,796.
- **Pairing.** On new SUMO drives, pairing speed and position from different vehicles caused 322 wrong combined diagnoses. Replacing acquisition ticks with report ticks caused five. Contradictory measurements sharing an acquisition tick are excluded in their local window. This check cannot reliably establish identity.
- **Time between faults.** In [isolated paired tests](results/timing.csv) the combined method with G = 50 raised 954 false alarms in 1,000 one-second healthy gaps, 444 in 1,000 gaps of 4.9 seconds and none in 1,000 five-second gaps. On single-tick faults it detected 551 of 1,000. The previous fixed-offset rule detected 894 in its corresponding test. These deliberate violations expose a trade-off hidden by the single long fault episode in each main drive.
- **Implementation check.** A boundary test exposed contradictory same-time readings whose projected intervals could overlap at a nearby tick. The reviewer now withholds that evidence throughout its local window. We reran the study. Only 33 rows changed, all in the deliberately mismatched-vehicle condition on stop-and-start drives. All primary counts stayed unchanged.

## Follow-up on constant distance bias

The [second plan](OFFSET_PLAN.md) was written after the distance failure in the reused SUMO sample. It assumes a constant unknown distance bias in ±1.25 m for the whole drive and at most 24 one-second intervals containing any wrong local source. For every complete second, subtract integrated local speed from measured distance and place a 0.44 m interval around the residual. Under these assumptions, at most 24 such intervals can exclude the true offset. The 25th largest lower endpoint cannot exceed it, and the 25th smallest upper endpoint cannot fall below it. Intersect these limits with the prior bias range. A second whose interval is disjoint from that range supplies a distance contradiction. With too little support, inconsistent limits or too many exclusions, withhold distance evidence.

This correction is retrospective. It can wait up to 119 seconds beyond the first checkpoint deadline. It uses a model-informed upper bound on affected seconds. It cannot establish that the offset is constant.

| Separate 100-drive SUMO sample | Uncorrected correct / wrong | Corrected correct / wrong |
| --- | ---: | ---: |
| Original distance | 1,336 / 0 | 1,099 / 0 |
| Constant +1 m per second | 1,323 / 4,845 | 1,123 / 0 |
| Uniform constant bias per drive | 1,251 / 3,404 | 1,109 / 0 |
| Coherent drift with distance bias | 1,208 / 4,841 | 1,328 / 0 |
| Ten-second error burst | 1,340 / 385 | 1,116 / 377 |

With clean distance the corrected method gained 225 over fixed offset (95% paired interval 181 to 269), lost 237 against the uncorrected combined method (167 to 311 fewer), and differed by −13 from the earlier two-sided rule (−70 to +42). An additional 100 stop-and-start drives showed 4,868 wrong uncorrected diagnoses under constant +1 m bias, zero after correction and 354 after correction under the burst. See [the correction table](results/offset_summary.csv) and [paired intervals](results/offset_pairs.json).

## Interpretation

Use a bracketing rule only when an independent justification exists for the minimum healthy gap. Keep the distance branch disabled if the extra observation could share the same defect. Prefer point evidence or abstention under unknown timing. The next research test should vary the fault schedule independently from the sensor-error schedule, including short bursts with no reliable gap. The present evidence is conditional on the simulation and cannot establish general safety, novelty or publication readiness.

The [main plan](PLAN.md), [raw tables](results), [audit](audit.py) and [run guide](README.md) support reproduction. The separate audit reconstructs eight decisions per primary checkpoint for 96,000 checkpoints using the recorded eligibility and extra distance. All 768,000 flags matched. Earlier classifier correctness, real-world sensor behavior and independent external validation are outside that check.
