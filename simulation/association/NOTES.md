# Which vehicle supplied the reference?

Draft study note • 30 December 2026 • Synthetic data only

## Why a position check can help

Two primary channels can agree on a speed while a third channel reports something different. The observation permits two explanations. The two primary channels might share an incorrect source. The third channel might have followed a different vehicle. Repeating a measurement from the same wrong vehicle for five seconds does not settle the issue.

We added two simulated observations. The reference packet carries its measured position as well as its speed. A separate track reports the intended vehicle's position. We compare the packet against all possible sample times. A positive match establishes consistency at a possible time. A more demanding rule asks whether the observed positions exclude the other vehicle. We applied the latter only to the fixed parallel-lane experiment.

## Main study

We simulated 1,000 SUMO drives, 250 each on two road types with two following orders. Each included 120 whole-second checkpoints after warm-up. We reused the original two packet profiles and classifier without training. No rule could reverse an earlier definite answer. Independent position errors were uniform within ±1.5 m. We hid a random 10% of target positions. As before, we used a 100 ms receive cutoff and the sender journal was retrospective. The reference could have a speed sampled before its reported slot. The position and speed in a packet were paired unless stated otherwise.

In the main condition the reference follows the wrong vehicle with probability 1% per five-second interval, the reported speed is 100 ms old in half of slots and 20% of journal records are missing. We gave each rule the same simulated motion and missing records. The previous 3-of-5 speed rule considered 0 and 100 ms. The updated rule used eight primary ticks, five references, and four possible sample ages from 0 to 300 ms in 100 ms steps. Missing positions cannot rule an age out. A vote needs a visible position match within 3 m, two visible primary speeds at each feasible age, and the same strict disagreement beyond 0.32 m/s at every such age. An unresolved case can be newly labelled shared only when at least three votes point the same way.

| Busy link, 120,000 checks | Answered | All errors | Wrong additions | Added speed diagnoses |
|---|---:|---:|---:|---:|
| Base review | 36,821 | 8 | 0 | 0 |
| Journal alone | 50,921 | 8 | 0 | 0 |
| Earlier 100 ms rule | 60,663 | 257 | 249 | 9,742 |
| Four possible ages | 59,946 | 235 | 227 | 9,025 |
| Position match, retain all ages | 59,635 | 8 | 0 | 8,714 |
| Position narrows possible ages | 60,001 | 8 | 0 | 9,080 |

The last rule answered 662 fewer checks than the earlier 100 ms rule. It withheld 249 formerly wrong answers, at a net cost of 413 correct answers. Coverage fell 0.55 percentage points. Across 2,000 bootstraps resampling whole drives within the four strata, the 95% percentile interval was approximately 190 to 311 fewer wrong additions and 365 to 460 fewer correct answers. Both prespecified point criteria were met. The clear-link comparison yielded 246 fewer wrong additions and 100 fewer correct answers. These numbers describe one frozen model and synthetic generator.

The position rule alone is insufficient. With both reference and position track following the same wrong vehicle, it made 235 wrong additions. With the wrong speed attached to the intended vehicle's position it made 237. The mean simultaneous separation of the two vehicles was 175.37 m, which makes many matches simple. Only 184 of 1,000 drives ever fell below 10 m. This observation motivated a separate experiment.

## Two parallel lanes

A separate 200-drive study used parallel, straight, unconnected single-lane roads 3.6 m apart. We scheduled a faster and slower car to favour close encounters. We assigned the wrong vehicle in every five-second block starting within six metres longitudinally, affecting 466 of 4,800 blocks on 182 drives. These stress rates are imposed and are unrelated to real-world frequencies.

Under congestion the old speed rule added 729 incorrect shared-source diagnoses. Longitudinal matching reduced that to 530. Testing both coordinates reduced the count to 139. With a common wrong target the last rule failed 701 times. These 200 drives motivated the next rule. They were excluded from its test.

## Conditional exclusion argument

Let the lateral measurement bound be e = 1.5 m. The true lateral coordinate of the intended vehicle A is fixed in the eight-tick window. From its available observations yᵢ, intersect the intervals [yᵢ − e, yᵢ + e] to obtain [L, U]. A packet's lateral report z restricts its true coordinate to [z − e, z + e]. Missing and empty intervals cannot support exclusion.

The maximum separation compatible with these intervals is max(z + e − L, U − z + e). If this is strictly smaller than an independently justified minimum separation D of the two candidate tracks, the packet cannot have originated on the other track. Equality cannot exclude it. This test depends on an independent track that follows A and accurate position bounds. Supplying a road's nominal width alone would not establish D for free-moving vehicles.

Require this exclusion on at least one of the three or more votes of the same sign. Under a non-shared state, the two primary speed errors at the correct alignment are bounded by 0.12 m/s and the reference error by 0.20 m/s. The true time is retained if the paired position reports meet their bounds. A missing primary speed there prevents the vote. Otherwise neither primary speed could differ from a correctly associated reference at that time by more than 0.32 m/s. Thus a certified same-sign vote is incompatible with a non-shared state under these premises. This reasoning excludes only erroneous new speed-based shared diagnoses in the stated model. It provides no guarantee for the existing classifier or sender log.

## Fresh evaluation on 300 additional drives

We fixed the interval rule after the two-lane study and before drawing seeds 630000–630299. Of 7,200 blocks, 721 started close enough to trigger a swap. These covered 3,605 checkpoint seconds on 279 drives. The busy-link comparison below uses all 36,000 seconds.

| Method | Answered | Wrong additions | All errors | Withheld |
|---|---:|---:|---:|---:|
| Earlier 100 ms speed rule | 19,910 | 1,135 | 1,138 | 16,090 |
| Longitudinal match | 19,404 | 759 | 762 | 16,596 |
| Two-coordinate match | 18,861 | 216 | 219 | 17,139 |
| One supporting vote excludes B | 18,641 | 0 | 3 | 17,359 |
| Three supporting votes exclude B | 18,505 | 0 | 3 | 17,495 |

Relative to the two-coordinate check, one required exclusion removed 216 wrong additions and withheld four more correct answers. The other 3 errors were inherited. It supplied 3,311 speed claims and 4,226 outage claims in addition to 11,104 base answers. Of the 3,605 selected checks the method answered 1,634, including one inherited error. Its 498 new answers inside the forced-swap blocks were journal decisions. It could not recover the true identity of a swapped speed. Clear-link wrong additions fell from 217 to zero and the number of correct answers fell by five.

The new rule failed when information needed for exclusion was unreliable. It added 1,081 wrong answers when the track followed the same wrong vehicle, 1,078 when the position and speed were from different vehicles, and 249 when the actual lateral observation separation was 2.8 m while the algorithm assumed 3.6 m. The last stress reuses motion and changes lateral observations only.

## Scope for a manuscript

The contribution worth testing further is the change from matching one plausible vehicle to excluding alternatives under explicit error bounds. The premises are strong. In traffic with lane changes, other vehicles on the same lane, untrusted tracking, split records or uncertain error bounds, the exclusion proof does not apply. The code defaults to the journal-only answer if its caller lacks those premises. A trustworthy retrospective journal is itself an assumption. Future tests should use independently generated paired labels, more than two candidates, turning and merging. The studies are exploratory, use no hardware, and do not establish operational safety or a priority claim. Model review and a separate computer rerun remain distinct checks.
