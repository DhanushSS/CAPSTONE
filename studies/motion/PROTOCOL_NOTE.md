# Timing convention and model review

A text-only question in the approved Antigravity Web workspace asked for a counterexample, a minimal separation and a warning about timing. No simulation records, labels, private source files, hardware or GitHub access were provided. The visible model selection was Gemini Neon High. Model feedback is a critique. It is not a human replication.

The reply flagged that two disjoint contradictions find a fault in each interval, which need not imply a fault at the middle tick. It distinguished 98 ticks if the first position allowed is t−49 from 99 when the left position at t−50 is allowed. It also warned that five seconds of future evidence could be mistaken for online performance.

Here the speed samples have indices t−49 through t and t+1 through t+50. The extra starting position t−50 is explicitly permitted. The longest possible clean run between fault ticks at t−49 and t+50 has 98 ticks. A gap promise of 99 or more clean ticks is sufficient. We keep the original plan and test this interpretation directly. The statement is sharp using interval membership alone. It is not a claim that the physical readings of every generator can exhibit every membership pattern.

If the nearest left and right contradictions use radii L and R, the furthest possible left fault tick is t−L+1 and the furthest right one t+R. The intervening clean run is therefore at most L+R−2. The necessary assumption for a sufficient certificate from these intervals is a guaranteed minimum clean gap of at least L+R−1. The default interface disallows this promotion if that guarantee or the motion bounds are missing.
