# VerdictTrace simulation lab

29 December 2026 · Local, offline investigation build after 6.1.1

## What the program does

A local track and a vehicle-to-everything warning describe braking or turning. The simulation compares their motion, requests an action, and records what the simulated gate, channel and receiver actually do. Separate models can propose an explanation or decline to answer. Four additional simulated observers can agree, disagree, or be excluded. These opinions are recorded after the decision and cannot override it.

Start with [the offline lab](../simulation_reference/lab.html). The original gate remains available unchanged. The simulation does not connect to vehicles, interfaces or online inference services.

## Five-minute demonstration

1. Open the Investigate tab. Window 32 has event ID bcb466475dce125a900ed1c0. This is a 40-second checkpoint in a turning drive. All displayed event times are relative to the start of its last second.
2. Read the hold at 1,040 ms, the forwarding event at 1,041 ms and the arrival at 1,071 ms. The 1,100 ms delivery deadline was met. This is the one received message among five holds. A programmed gate failure explains the contradiction.
3. Compare local and external rates. Select the observer question. The identities support the maneuver, but three originate from very similar simulated traces. The inferred groups cannot reach the required quorum.
4. Select the cause question. The model suggests external drift. The reported 99.3% is reliability estimated on a calibration group. Reveal the simulation label to check this particular suggestion.
5. Switch to Unresolved delivery. The investigator preserves unknown outcomes even when an action was requested. Switch to Experiments, compare one and five seconds, and change the threshold before returning it to 80%.
6. Try Review exercise. Ten traces ask for a receiver classification before feedback. Restart clears the answers. Export downloads one local CSV. There is no analytics service or participant tracking.

## Design boundaries

```mermaid
flowchart TD
    D["Simulated drive"] --> O["Time-bounded observations"]
    O --> G["Freeze gate decision"]
    G --> T["Gate and channel"]
    T --> R["Receiver log"]
    O --> F["Pattern estimates"]
    D --> V["Signed observer reports"]
    V --> Q["Identity and source votes"]
    G --> E["Evidence queue"]
    R --> E
    F --> E
    Q --> E
    E --> W["Separate signing process"]
    W --> A["Verify checkpoint and records"]
    A --> P["Selected fields"]
    P --> I["Read-only investigator"]
    D --> K["Separate answer key"]
    I --> S["Score and display"]
    K --> S
```

The graph shows information flow. The simulator also commits the answer key as the last record, and the investigator never receives it. A receiver is an instrumented simulation endpoint. A logged delay after 1,100 ms is late. Explicit channel loss is distinct from a verified stop. Absent or inconsistent evidence remains unknown. The lab uses perfect vehicle and lane association and a shared path coordinate. Its timing is simulated. The browser cannot control the gate.

## Study design and interpretation

The [recorded protocol](final-protocol.md) precedes the new results. The original reference files and decision rule stay fixed. This run includes three separate tasks.

**Pattern attribution.** Generate 200 two-minute drives at 10 Hz. Each drive begins and ends with 15 seconds of nominal behavior. The six internal phases are permuted. These are half-rate sampling, a gradually biased local rate, an external rate bias, simultaneous opposite biases, both streams missing a physical excursion, and external outage. Speed is in m/s, heading in degrees and time in milliseconds unless otherwise indicated. Braking uses negative speed change. The turn rate uses signed heading change.

Training uses 80 drives. Another 40 calibrate reliability. A holdout of 40 uses new motion seeds from the original smooth generator. A second 40 uses a piecewise process with greater measurement noise and a wider delay range. The changes are combined. The comparison cannot separate the individual causes of any performance loss. The simulator produces 24,000 one-second checkpoints across all four partitions. Only 9,600 are evaluation rows. Treat the drive as the resampling unit.

At each decision a stream is usable only if its current sample is present within 40 ms. A gap longer than two ticks ends the usable history. Each stream contributes an absolute and signed residual between integrated reported rate and observed state change, the available fraction of the window and the sampling density. Two presence indicators and the current rate gap bring the one-second model to 11 inputs. The five-second model adds eight history features. The class label, drive identity, time, channel settings and simulator state never enter those features.

Seven one-versus-rest trees use maximum depth six and a minimum node setting of 32 rows. The top normalized tree score determines the proposed answer. Calibration groups are defined by the winning class and one of five score intervals. A group with n examples and k correct answers estimates reliability as (k + 1) / (n + 2). A group below 20 cases has no usable estimate. Its stored confidence sentinel is zero. The primary rule requires complete current data and reliability at least 0.80. Exploratory cutoffs in the viewer change only the reliability threshold. Zero allows all complete pairs.

Macro F1 is the unweighted mean of seven class F1 scores when the top suggestion is forced. Coverage divides answers by all checkpoints. Selective error divides incorrect answers by answers, and is undefined for zero answers. Calibration error uses ten equal-width bins and includes the zero sentinel. Confidence intervals are the 2.5th and 97.5th percentiles of 2,000 resamples of whole sessions with replacement at seed 936. The estimates describe the simulator only.

**Observer controls.** Four identities submit signed event-bound votes. The original registry and timing rules reject invalid, late or conflicting submissions. The new grouping diagnostic uses 12 state samples ending 300 ms before the event. It groups sensor traces whose pairwise root mean square difference, divided by nominal noise, is at most 0.645746. This lower-tail threshold is the sixth smallest group minimum from 600 independent calibration groups. Groups are transitive. A conflicting group contributes no vote. Three agreeing groups are required.

The 400 held-out clips are repeated under seven conditions. A total of 2,800 comparisons uses 400 underlying clips. The diagnostic groups every copied case and declines the vote. A new common disturbance affecting only the last measurements leaves the history uninformative. It produces 200 incorrect decisions. The diagnostic is unsuitable as a certificate of independence.

**Incident replay.** The first six evaluation sessions in each group contribute a checkpoint every five seconds. The resulting 288 windows are a subset of the evaluation data, including quiet periods. They are not 288 new independent warnings. The model output for each one is checked against its row in windows.csv. The original cautious decision, simulated delivery, 1,152 signed observer claims, votes and proposed causes are committed. The action counts are 225 passes, five holds and 58 absent inputs. Outcomes are 113 on time, 37 late, 36 lost, four confirmed stops and 98 unknown.

## Evidence and report verification

The parent writes canonical JSON to a single-writer outbox before contacting a separate local Python process over pipes. The witness stores receipts and optional payload copies in SQLite. A fresh run generates a new signing identity in a temporary directory. Process restarts reuse it during the run. At the end, the temporary service and private material are discarded. Only public keys, signed evidence and derived reports are exported. The reusable Witness and Outbox components also accept persistent local paths. Do not put runtime stores or private material in an archive.

Each receipt signs a schema, sequence, previous receipt digest, current payload digest and retention choice. An independently held key, tip and record count are necessary to detect substitution and rollback. The bundled checkpoint in verdicttrace_lab.py protects against changes confined to the evidence directory. Anyone able to replace both the running code and all pins falls outside that trust boundary. The simulation does not protect against a malicious host, loss of all copies, or a dishonest sensor.

The recovery experiment queues 12 unacknowledged items, including one that committed before its reply was lost. It kills and restarts the child, reconciles the queue twice and challenges a conflicting append. The same 24 records are then tested intact, modified and missing. A changed primary is never overwritten. A retained copy can restore an absent primary if its digest matches. A receipt alone supports verification of a candidate but cannot reconstruct missing content. A damaged copy and an old database prefix are also tested.

The investigator verifies the entire chain before sending a deliberately small field projection to a separate interpreter with isolated imports. It accepts a fixed vocabulary of questions and produces deterministic statements with data paths. It has no commands for writing evidence or calling the simulation. This is a bounded question-and-answer tool. Python isolation flags alone are not a security sandbox. All displayed suggestions and alternatives are hypotheses. The citation audit checks exact field values, event order and independent delivery reconciliation. It does not test user understanding or physical truth.

## Inside the reference folder

| File | Meaning |
| --- | --- |
| records.json | Array index 0 holds the configuration, public observer identities, model, results and measured profile. Indices 1–288 contain incidents. Index 289 contains answer labels. |
| receipts.json | Ed25519 receipt for each canonical payload. Receipt sequence numbers begin at one. |
| anchor.json | Convenience copy of the key, last receipt digest and count. Retain an independent copy of the original printed tuple. |
| windows.csv | All 9,600 five-second model predictions. Join on session and second. Contains labels for evaluation. |
| reports.json | Report at array index i − 1 refers to incident i. Paths in the viewer start at the incident index inside records.json. |
| summary.json | Confusion tables, risk curves, transfer metrics, recovery and investigator scores. |
| lab.html | Standalone saved review. Its bytes are compared with a newly constructed page during verification. |

Timings are observations from the original host. The computation profile includes model creation, scoring, recovery trials, origin controls and incident construction. It excludes final sealing, HTML generation and the separate external benchmark. CPU and peak memory refer only to the parent. Prediction timing measures model inference on already prepared features. The 24-record audit is separately timed. Core storage includes records, receipts, anchor and prediction CSV. It excludes the dashboard, derived JSON, third-party data and older studies.

## Two urban studies with different questions

The source is Hermann et al., VeReMi NextGen, [Zenodo record 19665762](https://doi.org/10.5281/zenodo.19665762), CC BY 4.0. The package contains summaries and code. The original four archives stay outside the distribution. See [benchmark data sources and checksums](benchmark.md) and [source declarations](../verdicttrace/bench/data.py). The normal simulation uses no downloaded inputs. This lab adds two evaluations.

1. **External warning detection.** The original binary models were frozen. The two urban Validation partitions contributed 114,944 receptions each, with zero overlap against 158,880 previously used broadcast keys. The two variants share 29,521 keys with one another. For the five-second detector, feigned braking yielded 7,297 true positives, 629 misses and 5 false positives. Sudden stop yielded 775 true positives, 11,819 misses and 7 false positives. Recall weighting each broadcast equally was 90.82% and 6.14%. The labelled task is detection at reception. No inference about a blocked warning follows. Full tables are in [urban_holdout.json](../results/urban_holdout.json).
2. **Motion transfer for the seven patterns.** The [supplemental plan](urban-pairs-plan.md) was recorded before opening the separate urban feigned-braking Train split for this purpose. The publisher calls this split Train. The pattern model never trained on it. We started from 291,050 receptions, 102,782 distinct broadcasts and 1,165 senders. No keys overlapped the 188,401 checked earlier. Excluding marked, conflicting or overlapping senders removed 232. A total of 885 senders provided eligible motion. We used the first 200 in a fixed order. The original broadcasts supply speed only. The program interpolates at 10 Hz over the first eligible five seconds and generates paired channels, noise, delays, rate biases and hidden errors locally. Injected conditions imitate the internal generator. See [urban_pairs.py](../urban_pairs.py) and the [summary](../results/urban_pairs.json).

The matched 1,400-case check answered all 600 gradual bias examples and 198 of 200 cadence changes. The other 602 cases remained unanswered, including every stable, hidden-error and missing-stream case. No selected answer was wrong. Zero measured errors makes a nonparametric percentile interval collapse to zero here. It cannot establish zero future error. Decision coverage was 57%. Forced macro F1 was 0.810. The two labels in each stable and hidden-error pair have exactly the same model inputs. None of 200 pairs could be jointly resolved. The study tests a controlled change in motion only. Independent paired validation still needs another source of synchronized channels with cause labels.

To recalculate both studies from local archives, place the four pinned highway and urban ZIP files under data/raw, then run the following from the root with the verification dependency installed.

```sh
python3 check_release.py --raw data/raw
```

This compares newly derived results with both saved summaries. To save a separate result choose a new file with `python3 urban_pairs.py --out my-urban-result.json` or `python3 external_check.py --out my-urban-detectors.json`. The source readers verify file sizes and digests before loading messages. The hybrid experiment exports no original log lines or sender identifiers.

## Interpretation checklist

- A model error and an unsupported citation are different events. A perfectly cited hypothesis may be false. Of 127 offered hypotheses in the viewer, six were wrong.
- Coverage and risk must be reported together. On held-out drives the five-second model missed all hidden shared errors by abstaining. Under changed motion it offered 20 incorrect answers in this category and withheld the other 580.
- The four identity reports are advisory. A shared failure appearing at the event can evade the prior similarity diagnostic.
- No human participants were simulated. An independent evaluation could compare trace-only and cited-report conditions on disjoint counterbalanced sets, measuring correct delivery classification, unknown preservation, evidence-link accuracy and time. Exclude practice cases and repeat participants from naïve independent totals. The included exercise is for rehearsal.
- The same machine ran both Python interpreters. A second computer can run `python3 check_release.py --all --fresh --require-node` after dependency installation to check portability.

## Troubleshooting

| Symptom | What to do |
| --- | --- |
| Browser shows source code or no controls | Extract the ZIP first. Open lab.html in a JavaScript-enabled browser. File previews may disable scripts. |
| Module named cryptography is missing | Use the same virtual environment for installation and verification. A user-only package may be invisible to isolated workers. |
| Output folder already exists | Use another folder with --out. Existing runs are preserved. |
| Checkpoint differs | Use the printed tuple from the requested run. Never replace a trusted pin with one copied from the suspect folder. |
| A replay fails after a spreadsheet or editor saved an output | Preserve your changes separately and rerun against a clean extraction. Canonical JSON and line endings matter. |
| Node is unavailable | The browser demo runs without Node. Only the automated JavaScript checks need it. |

## Research value and limits

The strongest reusable contribution is the set of paired controls. The history study exposes identical inputs with opposite explanations. The observer study tests when fresh measurements separate them. The outage comparison distinguishes evidence integrity from availability. None of these results demonstrates a new general-purpose detector or establishes priority in the literature.

The earlier [research review](research/VerdictTrace_Research_Review.pdf), page 3, rated the proposal at 5.2 out of 10. My provisional reassessment of this implemented simulation is **5.8 out of 10** using the same subjective weights. The unrounded value is 5.75. This applies the existing evidence map and adds the measured experiments. It is not a fresh literature or patent search.

| Criterion | Weight | Proposal | Prototype | Reason for any change |
| --- | ---: | ---: | ---: | --- |
| Problem definition | 20% | 6 | 6 | The core question remains the same. |
| Algorithm | 25% | 3 | 3 | The classifier, voting rules and evidence primitives are established approaches. |
| Paired benchmark | 25% | 7 | 8 | The executable comparisons now include hidden-error twins, repeat seeds, shared-source controls and an urban motion replay. |
| Forensic evaluation | 20% | 6 | 7 | The implemented process restart, lost reply, corrupted copy and receipt-only comparison yield separately measurable outcomes. |
| System integration | 10% | 3 | 4 | The signed replay now links the gate, receiver, observer claims and field-level investigator in one reproducible example. |

This estimate is separate from engineering completion and from measured model performance. The short-term research claim is that additional measurements can help resolve some paired cases while a sudden shared error still defeats voting. A claim that this system reliably attributes faults in actual traffic is unsupported.
