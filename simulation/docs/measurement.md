# Observation and evaluation contract

Version 0.1.0 · All times are integer milliseconds relative to one simulated drive clock.

## Data lineage

The supplied source generator produces eight counterfactuals per drive. Each shares the same base speed, position, clock, environment and channel schedule. The third observation is the candidate warning. The current simulation provides an oracle actor association token as an observable input. Acquiring reliable track-to-sender associations on a real platform remains an open problem. The case ID groups records into trial windows and is excluded from the decision API. The model has no access to drive numbers, modes or family names.

| File in inputs | Meaning | Access |
| --- | --- | --- |
| can.csv | The follower's local perception track of the lead vehicle. CSV metadata describes the simulated track. | Independent local detector |
| v2x.jsonl | The claimed state broadcast by a vehicle in the scene. | Independent external detector |
| channel.jsonl | One simulated channel condition per trial. | Transport after prediction |
| truth.jsonl | Hidden cause, physical acceleration, validity, expected pattern, drive and family. | Scoring and teaching after verification |
| manifest.json | Seed, count and schema. | Reproduction |

The local CAN format is an artificial lab protocol. The 0x451 identifier is a fixture constant. Its big-endian eight-byte payload contains signed 16-bit acceleration in cm/s², unsigned 16-bit speed in cm/s and signed 32-bit position in cm. Actor, lane and timing metadata belong to the capture. The radio JSON uses the same units. No manufacturer protocol or public benchmark is decoded by these readers.

## Fixed decision rules

1. Use observations with transmission by 1,000 ms and arrival by 1,040 ms. Require freshness within 30 ms. Reject conflicting latest samples or duplicate transmission times. Select up to three samples of the current actor and lane in the last 300 ms.
2. Each stream compares the last two speed values to the current acceleration. A residual exceeding 180 cm/s² yields a conflict. A period longer than 150 ms is insufficient. A magnitude above 1,300 cm/s² is outside the fixture envelope. The 50 ms recurring sample interval represents an alternative cadence.
3. V2X-only discards local observations. Time-only requires a difference of at most 30 ms. Event match adds equal actor and lane plus a position gap no larger than 180 cm. The two fusion policies use the same remaining rules.
4. No fresh radio sample yields NO_INPUT. An extreme report yields REJECT. Contradictory radio history yields QUARANTINE with unknown cause. Two apparently consistent but conflicting joined tracks also yield QUARANTINE. Unmatched plausible radio reports pass with an unknown cause. Local conflicts stay visible. No single rule establishes human intent.
5. The gate acts after the decision. Quarantine lasts beyond the warning's simulated useful lifetime. A confirmed stop counts as a policy block. The simulator also exercises loss, a missing observer, a late arrival and an actuator that forwards despite a stop request. The independent reconciliation function uses only the trace.

These numbers are deliberate test choices. They are not tuned thresholds, road specifications or measured hardware latency. A single altered cadence does not demonstrate long-term distribution drift.

## Scoring the 12 × 8 pilot

The denominator is one eligible warning opportunity per trial. A validity label of fault means an invalid sensor-induced warning. It is scored apart from malicious and valid groups. For each class, the lower confirmed block fraction is confirmed stops divided by the full class count. The upper bound includes all unknown outcomes as possible stops. The event-matched valid interval is 0/48 to 4/48. The range represents missing information, not a confidence interval.

Coverage is non-unknown pattern hypotheses divided by all trials. A pattern error means a mismatch against the hidden expected pattern on an answered trial. Under event matching, 12 of 60 answers are wrong because both streams can agree while both are misleading. This is pattern risk, not attacker identification accuracy. Measured blocked, delivered, late, lost and unknown counts are disjoint. A late receipt is not a confirmed block.

Cases from one drive must remain together when forming future splits. The pilot reuses the same case families and designed channel schedule. Expanding the random seed count alone cannot validate performance. Use separate data for threshold selection and held-out evaluation. Keep ROAD, CICIoV2024 and VeReMi NextGen independent until observations originate in a genuinely shared scenario.

## Evidence model

Each numbered payload is compact, sorted-key, ASCII JSON with a single trailing line feed. Payload bytes include decoded observations, code version, decisions and endpoint traces for all three methods. Every receipt entry stores the sequence number, previous entry digest and SHA-256 digest of that payload. Entry hashes use compact sorted-key JSON with no trailing line feed. The first previous value is 64 zeroes. The receipt seals the count, all entries and the last entry digest. The receipt pin covers the complete receipt file including its trailing line feed.

With the optional signing library, a temporary Ed25519 key signs the exact receipt bytes. Verification uses an independently supplied public key. The signer and primary store share a machine in this prototype. Keeping only a public key or digest beside writable records cannot establish independent trust. A receipt authenticates a commitment under its assumptions. It does not guarantee sensor truth, complete capture or successful delivery. Copies are optional. Their absence alone is not a mismatch. A primary record can be recoverable, unavailable, mismatched or verified. An outage can leave an unresolved receipt.

The original evidence does not cover the scoring key, raw input files, separately exported convenience copies of the logs, summary or HTML. Rerun from trusted inputs and code to reproduce the analysis.
