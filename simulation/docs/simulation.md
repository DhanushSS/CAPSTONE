# VerdictTrace 0.3 · Software simulation notes

**The most useful result is a trade-off.** Matching the observed vehicle helped avoid false holds when different vehicles reported at the same time. When the local and external tracks really did refer to the same vehicle, they could still disagree for several reasons. Automatically holding those disagreements cost genuine warnings. A second experiment tested a more cautious option and exposed a large review workload.

The package contains two new software-only experiments. It uses no connected vehicles, embedded devices, vehicle-specific commands or radios. The simulated local track plays the role of a CAN-carried observation. It represents a decoded motion estimate. The external warning plays the role of a received V2X report. Yaw rate is a proxy for turning. No wheel angle, braking actuator or bus electrical behavior is modelled.

## Three cases to demonstrate

1. In **Results**, select **Inspect two vehicles**. Toggle **Time only** and **Event match**. For the default primary drive, the local observation belongs to a different actor. The time-only gate holds the valid warning. Event matching lets it through. Open the observations to see the actor numbers.
2. Select **Inspect the ignored hold**. In follow-up drive 31, turning, the local track misses a genuine maneuver. The cautious gate asks for a hold at 1,040 ms. The simulated gate forwards at 1,041 ms and the receiver records arrival at 1,053 ms. The evidence is in followup/records/0032.json under event 04bcf8de37bfadb0667ba108. The corresponding answer is in followup/records/0062.json. A zero confirmed-block count can hide a wrong decision.
3. Open **Witnesses**, then **See a mistaken vote**. Reveal the answer and compare the identical observations. The same software inputs appear in a genuine maneuver and a shared error. Signed agreement cannot resolve a bad common source.

The browser view is a static teaching tool. The case names and downloadable answer key make it unsuitable for a blinded human study. Queue navigation does not save reviewer decisions or measure human performance.

## What was implemented

| File | Function |
| --- | --- |
| simulate.py | Run both experiments, check reference signatures and compare summaries. |
| verdicttrace/sim/scenes.py | Generate matched motion histories with separate calibration and evaluation seeds. |
| verdicttrace/sim/motion.py | Filter late data, test temporal consistency and compare warning policies. |
| verdicttrace/endpoint.py | Carry out the simulated gate action and independently reconcile the observed trace. |
| verdicttrace/sim/fleet.py | Validate observer submissions and count eligible votes for a single event. |
| verdicttrace/sim/study.py | Freeze decisions, record observations, check reproducibility and measure outcomes. |
| verdicttrace/sim/followup.py | Evaluate two new controls, a wider threshold and a conservative review policy. |
| verdicttrace/sim/ambiguity.py | Count identical observations with different hidden labels. |
| verdicttrace/sim/dashboard.py and lab.template | Reconstruct verified traces, render comparisons and step through review markers. |
| can_review.py | Optional aggregate diagnostic of the two previously used recorded CAN files. No connection to the simulator. |

## Primary experiment

There are 60 drive groups at seed 51. Each contains 14 alternatives for braking and 14 for turning, for 1,680 warning opportunities. Motion type, drive and sensor determine the random noise. Alternatives reuse the draw. The drive group is the paired resampling unit. The observations within a group are intentionally dependent.

Each one-second trace integrates a longitudinal speed or heading at 50 ms intervals. It reports state and interval-mean rate every 100 ms, with a 50 ms local cadence in one control. The synthetic clock is shared. The stress profile scales measurement noise by 2.5. It is a designed distribution shift. Simulated onset, drift, shadowing, observation errors, local absence, late inputs, incomplete history and an unrelated simultaneous actor test different assumptions. The onset control is a valid maneuver and differs from the misbehavior labels in the earlier VeReMi study.

The decision uses samples transmitted by 1,000 ms and observed by 1,040 ms. A current sample is required. Conflicting duplicate timestamps prevent use of the track. The selector takes a continuous trailing window for the same actor and lane, with a maximum gap of 150 ms. A simulation-supplied association token identifies actors. This makes association easier than a perception system would experience.

For each eligible history, compare the integrated rate against the change in speed or heading over 200, 600 and 1,000 ms, when covered. Use the largest absolute disagreement divided by elapsed seconds. All three thresholds per axis use the 98th percentile of 160 separate benign calibration draws. This choice does not impose a guaranteed false positive rate. Predicates read observations alone. No answer, channel outcome or observer vote enters the local decision.

| Primary policy | Valid blocked / 960 | Misleading blocked / 600 | Fault blocked / 120 | Valid unknown |
| --- | ---: | ---: | ---: | ---: |
| V2X only | 98 | 122 | 80 | 260 |
| Time only | 236 | 185 | 80 | 260 |
| Event match | 183 | 184 | 80 | 260 |

A hold quarantines a warning beyond its simulated useful lifetime. A recorded gate stop earns blocking credit. Arrival, late arrival, channel loss and unknown delivery are counted separately. The simulated transport can also ignore a requested hold. Arrival after 1,100 ms is late. No current input is reported as unknown and also counted separately. Unknown delivery leaves a range of possibilities, so confirmed counts alone cannot establish a guarantee.

Event matching avoided 53 valid blocks compared with time alone and lost one confirmed misleading block. Of the 53, 52 occurred in the unrelated-actor control. Against V2X only, it produced 85 additional valid blocks and 62 additional misleading blocks. The changes were +8.85 and +10.33 percentage points respectively. Resampling whole groups with replacement 2,000 times yielded descriptive 95% intervals of +6.46 to +11.56 and +8.17 to +12.67 points. The intervals reflect the constructed design and its fixed schedules.

False holds are sensitive to measurement quality. The matched policy stopped 51 of 480 valid warnings in the nominal profile and 132 of 480 in the stress profile. It named a suspect layer in 546 of 1,680 cases and was wrong on 196 of those 546. Its layer coverage is 32.5% and its conditional error is 35.9%. This is preliminary localization of an inconsistency. Intent is never inferred.

## Can the observations distinguish the correct answer?

The post hoc check groups identical software observations within each group and motion axis. It excludes 120 trials missing the current radio input. For each group of identical histories, count the smaller of its valid and invalid label counts. Summing those counts gives an empirical lower bound on errors for a deterministic forced valid/invalid answer using exactly that information. A fault and a misleading report are both invalid in this calculation. Each case has equal weight.

| Visible information | Eligible | Mixed-label sets | Minimum forced errors |
| --- | ---: | ---: | ---: |
| All on-time observations | 1,560 | 240 | 240 |
| Histories retained by the selector | 1,560 | 360 | 360 |
| All on-time observations and vote status | 1,560 | 150 | 150 |
| Retained histories and vote status | 1,560 | 180 | 180 |

There are 120 genuine versus shared-error pairs and 120 local-blindness versus misleading-report pairs in the full on-time view. The selector discards a late local stream and can therefore make it identical to an absent stream. That accounts for 120 additional ambiguous pairs. The votes distinguish 90 of the first 240 pairs. They remain outside the local policy. The difference in the lower bounds is not a measured reduction in policy errors. Abstention, extra evidence or different case frequencies change the problem.

## Four simulated observers

One separate, ephemeral Ed25519 key identifies each of four observers. A simulated registry associates keys with four slots. Signed data bind the member, run, event, axis, sample time and reported outcome. Receiver arrival is logged separately. Eligibility requires a matching event, axis and run, a registered key, a timestamp within the final 30 ms and arrival by the decision cutoff. The counter ignores repeats and excludes both sides of contradictory statements. Three matching eligible votes are needed.

The primary experiment checked 6,580 submitted envelopes. Of 1,680 trials, 810 supported a maneuver, 450 opposed it, 280 lacked sufficient votes and 140 split. Of 1,260 decisive answers, 90 were wrong. All 90 came from the shared-error control. The deliberate two-dissent case exceeds the one-fault assumption. The simulation uses one process, one clock and a trusted registry. It tests vote eligibility and failure behavior. It provides no proof of Byzantine consensus or observer independence.

## Follow-up experiment

The plan in docs/followup-plan.md was frozen before evaluating the new seed. The follow-up has 60 drive groups and 16 alternatives for each of two motion types at seed 75116. Two extra controls add a lagged state estimate during genuine motion and a misleading warning without a second view. The original policies reuse their original cutoffs. The wider rules use separate high-noise calibration draws at seed 41778. The decisive comparison is within this second experiment because the case mix changed.

| Policy | Valid blocks / 1,080 | Misleading blocks / 720 | Fault blocks / 120 | Review markers |
| --- | ---: | ---: | ---: | ---: |
| V2X only | 192 | 208 | 80 | 0 |
| Event match | 259 | 263 | 80 | 0 |
| Wider V2X threshold | 80 | 160 | 80 | 0 |
| Cautious | 0 | 77 | 77 | 1,113 |

The cautious gate requires a self-inconsistent external report plus a matched, consistent local track below the maneuver threshold with a sufficiently large rate gap. Otherwise, uncertainty is passed through and marked for review. A queue marker counts as neither a confirmed stop nor a human decision.

Against event matching, 259 fewer valid blocks came at a cost of 186 fewer misleading blocks. The cautious gate wrongly requested one valid hold, which the simulated gate ignored. It left 280 valid outcomes unknown, including 120 missing inputs. Only 480 valid warnings were confirmed on time. The review queue held 621 valid, 489 misleading and 3 sensor-fault cases. The workload is 58.0% of all 1,920 opportunities. No rule should be promoted as an overall winner.

## Independent check of the old CAN results

This optional diagnostic reuses the two previously inspected files from [Tavasoli et al., GEM-CAN v2](https://doi.org/10.5281/zenodo.18283067), licensed [CC BY-NC 3.0](https://creativecommons.org/licenses/by-nc/3.0/). The archive is excluded. The simulation does not depend on it. Results are exploratory and include no raw identifiers or payloads. Each labelled brake and steering category contains one distinct identifier-and-payload combination repeated many times. The 1,325 positive frame labels represent only two distinct combinations.

| Rule | Brake flags / 663 | Steering flags / 662 | Clean false alarms / 15,000 | Mixed false alarms / 1,039 |
| --- | ---: | ---: | ---: | ---: |
| Previous byte rarity | 0 | 0 | 60 | 210 |
| Previously unseen combination | 663 | 662 | 9,069 | 815 |
| Pooled recurrence | 0 | 0 | 0 | 0 |
| Per-channel recurrence | 0 | 653 | 73 | 425 |

All history windows use capture order, with no interpolation of unreliable time fields. The pooled normal calibration saturated at the window limit. The subsequent per-channel version flagged 40.9% of normal frames in the mixed capture. The apparent steering improvement is insufficient evidence of generalization. None of these diagnostics changes the simulated gate. Run `python3 can_review.py` for the saved counts.

## Reproduce the results

From the extracted folder, use Python 3.10 or newer. The bundled signed run was tested with Python 3.12 and the optional package listed in requirements-signed.txt.

- `python3 simulate.py --show` opens saved results without recalculation.
- `python3 simulate.py --groups 12 --seed 7 --open` runs a smaller standard-library trial without observer signatures.
- `python3 simulate.py --signed --open` runs the full trial with fresh signing keys after installing the optional dependency.
- `python3 simulate.py --verify-example` checks both signed receipts, recomputes the simulated outcomes and compares the summaries.
- `python3 simulate.py --verify RUN_DIR --pin PIN_A PIN_B --keys KEY_A KEY_B` verifies a fresh signed run with its own printed values. Omit the keys for pin-only verification.
- `python3 -m unittest discover -s tests` runs the Python tests. Without the optional dependency, signature-specific tests are skipped.
- `node tests/simulation-ui.cjs` exercises the saved dashboard logic in a lightweight DOM test. Browser layout is outside this test.

The example stores one receipt per experiment. The first record contains configuration, the middle records contain drive groups, and the last contains the answer key. Primary records include the histories and witness submissions. Follow-up histories are regenerated from the seed and checked against the recorded digest. A run's external pins and public keys must be retained separately for independent checks. The unchanged reference pins bundled in the source are useful for reproducibility only. A single local store cannot establish an independent chain of custody. The summary is regenerated for comparison. The HTML is a derived teaching view. Fresh signatures and public keys differ between runs.

## Recommended next experiment

Test whether retaining recent local observations during a short gap reduces the 120 extra ambiguous pairs without accepting stale evidence as current. Freeze candidate ages before evaluating fresh simulated drives. Include changed lanes, clock offsets, correlated noise and genuine abrupt maneuvers. Track valid blocks, misleading blocks, unknown outcomes and review workload together. Keep the two reference runs available as historical controls.
