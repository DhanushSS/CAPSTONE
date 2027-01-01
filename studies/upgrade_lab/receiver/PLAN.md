# Receiver study protocol

The earlier 02:00 VeReMi results motivated this experiment. They are development comparisons. A separate traffic period, if accessible, stays out of architecture selection, model fitting, and threshold selection. The protocol precedes evaluating this extension and is not an external preregistration.

Question: can the previous local-alert-memory improvement on sudden stops be retained with fewer false alarms on braking scenarios? Use only per-message confidence, temporary alias, observed send and receive times, and current speed. Do not select an operating point by test scenario, labels, or identity.

1. Reproduce the previous joint_spread detector and its five-second local carry rule. Keep the existing receiver cutoffs fixed. Compare no extra memory, unrestricted carry, current near-stop restriction, and a continuous stop episode with a clear expiry. The primary candidate remembers an earlier high-confidence stop for up to 5 s while speed remains below 0.2 m/s. Clear its state on broken send history, long receive gaps or motion. Only original high-confidence predictions can seed memory. Additional variants with 15 s memory and validation-only recalibration are diagnostic.
2. Compare noisy and original simulated braking and stop reports on highway and urban data using the previous seeds. Keep every reception in its denominator and report broadcast-weighted F1, sensitivity and false positives. Test missing traffic and timing discontinuities in unit tests. Score the original model and prior memory on the same samples. Check how often the extension adds true and false detections versus the baseline. Never add repeated conditions together as independent evidence.
3. Test allow, review/pass and quarantine on an in-memory simulated receiver. Compare review-only, full quarantine of alerts and a stricter quarantine policy calibrated to a separate 0.1% false-positive budget on every highway validation condition. Report actual observed outcomes including falsely withheld benign-labelled messages. Retain aggregate audit records and separate checkpoints. The policy is experimental. There are no CAN, radio or vehicle-control interfaces.

## Additional period

Before inspecting any 07:00 labels or performance, fix a resource-limited transfer sample for each available 07:00 highway Test archive. Use all complete receiver JSON files within its first 24 MiB in archive order. Process those files in sorted name order. Verify every included member CRC and pin each prefix digest. Do not choose receivers, scores, thresholds, or sample size by performance. Exclude any incomplete last member. This convenience sample is a change in time period within the same simulator. It cannot represent the entire period or establish real-world performance.

## Exploratory follow-up after seeing 02:00 results

The five-second episode traded away the earlier gains on braking. To test whether moving vehicles can recover some of those detections without propagating single outliers, evaluate a separate two-window rule. Freeze it before reading the 07:00 performance table. Use a 15-second continuous stop episode. During motion (at least 0.2 m/s) require two original high scores for the same receiver and alias in the previous five seconds, within a continuous moving segment using the same send and receive gap rules. Retain the same two score cutoffs. Only the current strict score can trigger quarantine. Report this as a follow-up, even if it wins. Do not select a rule per scenario.

## Exploratory motion check, after inspecting 07:00

For the longer two-window rule, test a fixed check on stop extensions only. Keep the original instant alerts and the moving logic. At the start of a continuous stop, look for an observed transition from motion with a drop of at least 1 m/s and average deceleration of at least 4 m/s² across that pair. The pair must obey both timestamp gap limits. Keep that evidence only for this uninterrupted stop. The two numerical cutoffs are exploratory modeling choices, with no physical safety interpretation. Suspect scores alone do not prove the cause of an event. Both the 02:00 and 07:00 comparisons for this revision are development results.

## Frozen 07:00 urban check

After inspecting the highway results, freeze every method, including the exploratory onset rule. If available, run the same first 24 MiB protocol on both 07:00 urban Test archives. Check shared broadcast keys against all previous sources. Do not change thresholds or policies in response to these results. Treat them as a convenience sample within one simulator. Compare the two-window rule to five-second carry across both scenarios and all three noise conditions. Report any deterioration.

## Review queue after the detector comparison

Group two-window review flags by receiver, temporary alias and continuous track. Open a case immediately, then attach later alerts from the same uninterrupted track up to 5 seconds after opening. A send interval outside 20 ms through 2.5 seconds, a nonpositive receive interval or a receive gap over 2.5 seconds breaks continuity. Use all receptions to check continuity. Preserve each flagged reference exactly once. Labels only classify cases after grouping. Report all-benign and mixed cases, any priority flag, total original alerts and number of cases. Count reductions represent queue entries, not fewer actual false detections or measured analyst time savings.
