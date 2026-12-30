# VerdictTrace · Witness bias and late evidence

29 December 2026 · Local simulation. The previous 1,669 mistakes were known before designing the checks below. This plan is fixed before computing these results. It has no independent registration. The advisory layer cannot operate the simulated gate.

## A. Bias and availability

Use the existing 79-feature forest without refitting or changing its calibration. Verify the original compressed model and event threshold by file digest. Create 120 fresh sessions per motion process using a new namespace and route indices 30000–30119. Each session has 120 checkpoints, one per second. Preserve the original split and timing design. Never pool repeated conditions as if they were independent.

Reproduce the earlier checked vote on the new checkpoints including its requirement for four timely packets. Compare six policies on identical simulations.

1. **Core** uses the frozen two-stream forest and its abstentions at 40 ms.
2. **Previous** adds the original four-packet check at 40 ms.
3. **Three timely** admits exactly three or four on-time observations. Use the original cutoff for four. Calibrate the three-packet scatter test at the first percentile of 10,000 independent groups, with the same two standardized readings per member. Require three agreeing measurements. For four available packets use the tightest triple. Always check the scatter before any additional reference filter.
4. **Reference** also requires each counted witness to measure an auxiliary simulated reference at the same two instants. Its known state is zero. Each measured residual must be within three nominal noise standard deviations of zero at both instants. This is an additional input assumption. A missing reference gives no vote. A reference does not supply the disputed target's physical state.
5. **History** starts from three timely and requires a change in the signed discrepancy between primary and witness readings. Compare the median residual across current and 200 ms old measurements to the median of earlier residuals two seconds before, using at least three matched past readings out of five between 2.0 and 1.6 seconds before the checkpoint. Require an absolute change greater than four nominal standard deviations. Missing history means no extra answer.
6. **Combined** requires both additional tests. Do not promote an unknown case to normal. Only a top suggestion of normal or shared error with both primary pairs observed is eligible for a new shared-error answer. Retain the original five-standard-deviation margin. The nominal standard deviation is 0.08 m/s for speed and 0.13 degrees for heading.

Reuse the same underlying motion, primary readings, independent observer noise, reference noise, and packet delays for all conditions at a checkpoint. Main contrast on the changed-motion drives compares the reference rule against the previous checked vote. Require at least 90% fewer wrong added answers under common bias affecting both target and reference, and at least as many extra correct answers under independent observations. Include all other controls even if the rule fails.

- Independent observers measure the simulated physical state. A one-biased condition adds ten standard deviations to the first observer only.
- For fixed common biases, the target is the primary mean plus ten nominal deviations and separate witness noise. Share 0%, 25%, 50% or 100% of the offset with the reference. Offset direction is balanced by session and axis. A separate exact-copy case uses one identical noisy target report.
- In a sudden target-only bias, earlier readings have no bias. A slow target-only change ramps from zero to the full offset over two seconds. Test unavailable references and a shifted reference with unbiased targets as negative controls.
- Explicit twin test. Give two physical explanations to identical measurements in 1,000 matched pairs. In one world the original streams miss a physical change and the witnesses measure it. In the other, the witnesses share a matching target-specific bias and motion is normal. Hold reference values and histories equal. Verify that the additional rules cannot separate the explanations.

## B. Later review

A second offline pass may use only readings sampled by the original checkpoint and received by 100 ms afterward. Keep all definite 40 ms answers and every recorded action unchanged. Reapply the frozen classifier and the reference policy only to unresolved cases. The additional 60 ms is a data availability budget for investigation, never a gate latency claim. Compare coverage, wrong answers and newly answered cases on each motion process. Score against the original seven injected labels. Report 2,000 paired whole-drive percentile bootstrap contrasts for coverage and error among answers. These intervals condition on the fitted model. They cannot bound future risk when no errors occur.

## C. External traffic logs

Use both urban density-2 Train archives from VeReMi NextGen v1. The name Train belongs to the publisher. No classifier is fitted here. The earlier project used braking trajectories from this partition, and variants may share keys. Check overlap directly. Group receptions by sender, message ID and send time. Exclude groups with contradictory labels or speed/acceleration values, record their counts and report the two scenarios separately.

Read the same actor's receiver-side self state at or before each broadcast. Use no later sample. Keep missing or conflicting matches unresolved. The previous 100 ms comparator flags speed or acceleration discrepancies over 2 m/s or 2 m/s². Compare a raw 500 ms lookup and an age-adjusted fallback. In the latter, preserve all prior decisions within 100 ms. For extra matches up to 500 ms, predict speed by constant acceleration with a floor of zero. Flag if the absolute speed error exceeds 2 + 2t² m/s for age t in seconds, or acceleration differs by more than 2 m/s². Include a rotated-actor negative control, matched recall, all-eligible positive yield, false flags and coverage. Treat sender identifiers as join keys only. Use publisher labels only in scoring and contradiction checks.

These archives supply simulated motion and binary annotations. They cannot validate our newly simulated witnesses or provide seven-label ground truth. Retain aggregate counts only, with source attribution. No vehicle, personal data collection, network transmission or GitHub change is needed.
