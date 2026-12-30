# What the observations can establish

These are elementary conditional arguments for the supplied simulation. They do not establish a general impossibility of vehicle diagnosis or a claim of mathematical priority.

## 1. Two explanations can generate identical receipts

Let $X$ be everything available to an analyst at the cutoff, including sample times, recorded arrival times, the two reported speeds, any visible history and an auxiliary speed. Let $Y$ identify the explanation. An identification rule may report one value or withhold the answer.

Consider speed streams from actors A and B, denoted by $v_A(t)$ and $v_B(t)$. The two primary streams follow A and the auxiliary measurement follows B. Fix the same measurement errors, transmission records and timing. Assume the analyst lacks an independently reliable mapping between the intended physical target and those streams.

- With intended target A the primary observations are correct. The auxiliary measurement belongs to the wrong actor.
- With intended target B the auxiliary measurement is correct. Both primary observations belong to the wrong actor.

The two assignments produce identical visible $X$ but different $Y$. A deterministic rule must have the same response in each. A unique response can be correct for at most one assignment. If both assignments receive equal probability, error among definite responses on such a pair is at least one half. A randomized rule whose randomness is independent of the hidden assignment has the same output distribution in both worlds and obeys the same bound. For unequal priors $p$ and $1-p$, the analogous lower bound on that fixed pair is $\min(p,1-p)$.

This is a construction. It does not assert equally likely causes in traffic. Revealing trusted physical vehicle identity changes $X$ and removes the premise. The normal-pair diagnostic holds the packet values fixed and reinterprets the target mapping. The two assignments are not independent simulator runs. At congested signal seed 602000, second 16, the two primary values are 8.555612 and 8.689558 m/s. The reference associated with B is 13.095019 m/s. With A as target the base review abstains. The erroneous B reference induces a false shared-error claim.

## 2. A bounded discrepancy can resolve a subset

For one synchronized tick let $L,R$ be reported primary speeds and $Z$ the independent reference. Suppose the primaries are within $a=0.12$ m/s of their source and the reference is within $b=0.20$ m/s of its source. Let $T=a+b=0.32$ m/s. The rule requires both primaries and the independent reference. It flags only if

$$\min(L-Z,R-Z)>T \quad\text{or}\quad \max(L-Z,R-Z)<-T.$$

**Soundness under the model.** If all describe the same physical speed $v$, the triangle inequality gives $|L-Z|\le |L-v|+|v-Z|\le T$ and the same result for $R$. A flag is impossible. In the simulation, the only labeled fault that can replace both speeds is the shared-source error. Rate drift affects acceleration alone. With a trusted reference, correct clocks and correct error bounds, this yields a conditional shared-error identification for unresolved cases.

**Sufficient separation.** If both primary streams observe $w$ while the reference observes $v$ and $|w-v|>2T=0.64$ m/s, each signed gap has the same sign as $w-v$ and magnitude at least $|w-v|-T>T$. A flag follows when all three readings are available. At equality the smallest gap is exactly $T$, so strict comparison need not flag. A smaller gap can also trigger a flag depending on the realized errors. No flag certifies normality. The code compares integer microunits to avoid rounding at the boundary.

**Failure modes.** The reference can share the primary source, can point to the other vehicle, or can violate the assumed bound. A sensor sampling at a different time introduces physical motion into the observed difference. These cases invalidate the cause inference. Statistical independence of measurement noise is unnecessary for the inequality. What matters is a trusted target and a valid bound on each reading.

## 3. Transmission and reception have different meanings

A complete sender record identifies an outage in this generator if the local signal is current and no radio emission is recorded for the latest three sampled ticks. The only non-outage mode that skips a radio transmission is reduced cadence. It transmits every second tick. At the one-second checkpoints used here, a non-outage block cannot generate three consecutive missing emissions. The checkpoint lies at least one second into its block. At a boundary, the checkpoint belongs to the block ending at that tick.

A missing sender journal must remain unknown. A receiver trace alone cannot distinguish source silence from loss or delay. In the congested channel at signal seed 602000, second 81, a transmission at 80.800 s was lost. The 80.900 s tick was skipped. The 81.000 s transmission arrived at 81.203 s, after the 81.100 s cutoff. A receiver gap mislabels reduced sampling as an outage. The sender record prevents that claim but cannot by itself name the true cause. The complete record is an extra retrospective input with no measured retrieval latency.

## 4. Post hoc sensitivity to incorrect vehicle association

Use the primary evaluation roads and one delivery profile at a time. Restrict counts to extra answers from a reference when the frozen two-stream review withheld a label. Do not include the sender log. In this experiment the correct reference adds $G$ correct answers and no errors. Always substituting B adds $B$ erroneous answers and no correct ones. Suppose a reference independently switches to B with probability $p$ at each checkpoint. The ratio of expected erroneous additions to expected total additions is

$$r(p)=\frac{pB}{(1-p)G+pB}.$$

For target error $q$ the crossover is $p=qG/((1-q)B+qG)$. This is a ratio of expected counts, not the exact expectation of a finite-sample ratio. At $q=0.01$ the expression simplifies to $G/(G+99B)$.

| Link | G | B | p at 1% error | 95% resampling interval for p | Error at p = 1% |
|---|---:|---:|---:|---:|---:|
| Clear | 2,430 | 7,317 | 0.334% | 0.319–0.350% | 2.95% |
| Congested | 1,930 | 5,853 | 0.332% | 0.315–0.349% | 2.97% |

The interval comes from 2,000 paired whole-seed resamples stratified by road and conditioned on the same fitted model. No real-world mismatch probability was estimated. Association errors correlated with speed, congestion, fault status or retained cases need a different model. The calculation cannot be applied to an arbitrary third vehicle. See sensitivity.py and mixture.json.
