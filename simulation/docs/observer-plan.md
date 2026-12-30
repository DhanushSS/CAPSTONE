# Independent-observer experiment plan

**29 December 2026 · Local extension of the history study.** Record this comparison before scoring the new seeds. Preserve the original gate and recordings. No hardware, live messages, cloud services or change to GitHub.

## Question and cases

When a genuine maneuver with a blind local tracker and a misleading report give the same two input histories, can extra simulated observations distinguish them? Separate independent measurement errors from common inputs, and separate agreeing identities from agreeing sources.

- Reconstruct the 213 pairs of changed requests in the first history run at seed 612031. Require the previously signed group digests to match and reselect by the recorded change in policy, with no delivery-based selection. Report this retrospective set separately.
- Use three new seeds 731041, 731042 and 731043. Each contains 60 groups × braking and turning × two latent worlds. Use 100 and 200 ms local gaps with zero clock offset. Alternate gap by six-group blocks and axis to avoid charging one gap for a single channel condition. Use each group's original nominal or stress noise. Retain every pair, even when the history rule would pass it. The first seed is primary. The remaining two check sensitivity to draws.
- Check equality of the two original visible streams in each pair. In the first world a vehicle actually moves as reported, and in the second it stays calm. The simulator generates observer measurements from the latent speed or heading at 800 and 1,000 ms. Hold the measurement noise draw fixed between paired worlds. The voting rules may see only authenticated claims, arrival metadata and a preassigned source registry.

## Rules frozen before scoring

Each observer estimates deceleration or yaw rate from the two noisy state readings over 0.2 s. Reuse the thresholds of 2.25 m/s² and 3 degrees/s. Use independent zero-mean Gaussian state noise with standard deviation 0.08 m/s or 0.13 degrees under nominal conditions and 2.5 times that in the stress blocks. The severe-noise control triples the applicable standard deviation. Use the same draws across variants. Measurements are stamped at 1,000 ms. On-time receipt falls at 1,008–1,038 ms, with a 1,040 ms deadline.

Compare three authenticated identities out of four with a second rule requiring three distinct registered sources to agree. Discard a source with contradictory eligible reports. A shared source counts once. Validate membership, signatures, context and timing before counting. Both decisions are advisory. The simulator assumes the registry is known and trusted except in the explicit hidden-dependence control.

| Condition | What changes |
| --- | --- |
| Independent | Four noisy observations of actual motion. |
| One missing | D sends nothing. |
| Two missing | C and D send nothing. |
| Two late | C and D arrive at 1,041 ms. |
| Severe noise | Four sources with three times the ordinary measurement noise. |
| Shared | Four members repeat one active-motion estimate in both worlds. Registry reports one source. |
| Three copies | A, B and C repeat that estimate. D measures independently. Registry reports two sources. |
| Hidden dependence | The shared observations remain identical. The registry incorrectly lists four sources. |

## Measures and decision

A resolved pair requires support for the genuine warning **and** opposition to its misleading twin. Count incorrect decisions and insufficient or split votes separately. Report coverage, conditional error among answered cases, pair resolution and label-specific results. Describe uncertainty by resampling complete drive groups 2,000 times with seed 54106. No seed pooling for the main claim.

For a separate hypothetical comparison only, allow an opposing quorum to request a hold of a warning that the original cautious policy would pass to review. Retain its other actions. Use the original channel and receiver reconciler. Report requested and confirmed stops, arrivals, unknowns and review counts. No automatic change to the real code path. Require more confirmed misleading stops in all three independent runs and zero additional genuine hold requests across all conditions for any recommendation to let observers influence the gate. Treat a wrong quorum under hidden dependence as a separate veto. All results concern these constructed pairs alone.
