# What the Gemini critique changed

30 December 2026 • Follow-up to the fixed-lane simulation

**Recommendation.** Keep the requirement for three same-direction speed votes, with at least one vote that excludes the other vehicle. It withheld isolated glitches in the new stress test. Do not rely on repeated votes when the same incorrect measurement persists, the track identity is unknown, the speed and position may refer to different cars, or lane spacing is uncertain.

## What was actually reviewed

Gemini in a signed-out web session received a text-only statement of the assumptions and method. No code, files, data, counts, account credentials or project identifiers were attached. Its responses were checked with two follow-up questions. The model’s internal version was not shown. This was a critique, not an independent implementation, peer review or performance measurement. The separate Antigravity CLI required Google authentication and supplied no results. The portable review folder contains the original question and a separate blind implementation exercise.

The responses suggested a useful primary speed error example and a matched comparison without the exclusion step. That comparison is already in the main results as two-coordinate matching. The reviewer initially assumed the reference always tracked the intended car even when ordinary votes were evaluated. It also confused the direction of the exclusion inequality. A follow-up corrected the numerical interval endpoints. The final response still treated an isolated certified false vote as possible under intact bounds. We rejected that implication after checking the true-age argument.

## Independent checks of the reasoning

- Ordinary votes can all be wrong. Put the two vehicles at lateral coordinates 0 and 3.6 m. Target observations at 1.5 m and a B packet at 2.1 m are consistent with both error allowances. The admissible intervals are [0, 3] and [0.6, 3.6]. Their maximum separation equals 3.6 m. Even five apparent speed disagreements cannot pass strict exclusion.
- Two readings of the same car need not certify a match. Repeat a target observation of −1.5 m and a packet at +1.5 m for a car at zero. The largest compatible separation is 6 m. The rule should withhold.
- The original speed bound matters. With a true speed of 20.00 m/s, primary readings of 20.23 and 20.24 exceed the stipulated ±0.12 m/s allowance. A correctly paired reference at 19.85 m/s disagrees by 0.38 and 0.39 m/s. With repeated readings and consistent positions, this creates a false diagnosis. This is a broken-assumption example.
- Under the original bounds, one certified disagreement alone already excludes a non-shared explanation. Certification forces the packet to be from A. Its true sampling time remains possible because the maximum paired position error is 3 m on each axis and a missing position cannot reject an age. At that time a missing primary reading cancels the vote. Otherwise neither primary speed can differ from A’s reference by more than 0.12 + 0.20 = 0.32 m/s. The rule requires a strict excess. Additional votes protect against some violations of the premises.

## Test of one reading versus three

This is a post hoc comparison on the same 300 drives and 36,000 checks per link. Only a previously unresolved case can become a new explanation. Each cell reports incorrect additions on the congested link. All configurations preserve the same earlier classifier and journal. “One in three” requires three signed votes, at least one of which excludes the other vehicle. “All three” requires three certified votes.

| Condition | One certified reading alone | One in three | All three |
|---|---:|---:|---:|
| Correct vehicle association | 0 | 0 | 0 |
| 1% independent five-second switches | 0 | 0 | 0 |
| Wrong car during close blocks | 0 | 0 | 0 |
| Position track follows the same wrong car | 1,375 | 1,081 | 1,033 |
| Speed and position are mismatched | 1,376 | 1,078 | 1,030 |
| Separation assumption is too large | 412 | 249 | 24 |
| Independent speed glitches | 530 | 0 | 0 |
| Five-second speed glitches | 200 | 173 | 172 |

The two glitch conditions start with correctly associated reference packets, normal 0 or 100 ms sample ages and the earlier journal missingness. The added reference error is +1 or −1 m/s with 1% probability per slot or per five-second block. These test the consequence of breaking the speed bound. They are imposed stress rates.

The three-vote rule made 561 fewer correct diagnoses than one certified reading in the close-swap case. It gave up 662 correct answers in the isolated-glitch test while avoiding 530 mistakes. With five-second glitches it gave up 650 correct answers and avoided only 27 mistakes. The clear link showed the same limitation. Requiring one certificate in three votes reduced isolated-glitch mistakes from 517 to zero but reduced persistent-glitch mistakes from 176 to 175. Whether lost coverage is worthwhile depends on the cost of a wrong explanation. No real-world cost ratio was measured.

## Reproduce the comparison

From the extracted VerdictTrace_Simulation directory, the following commands replay the six boundary tests and recount 576,000 paired rows. The first six conditions in every drive are compared with the original 300-drive archive. The new check does not increase the independent sample size.

~~~sh
python3 association/test_review.py
python3 association/review_check.py
~~~

For full regeneration, activate the environment from association/README.md and finish its command that rebuilds the three studies in repeat_position. Then run the following using a fresh output path.

~~~sh
python association/review_check.py repeat_position/fresh_inputs repeat_votes
~~~

Compare repeat_votes/summary.json with association/review_results/summary.json. The 576,000-row replay uses all 300 original input hashes. See REVIEW_PLAN.md for the analysis decision recorded before this replay. Results from an actual second machine or separately implemented reviewer remain outstanding.
