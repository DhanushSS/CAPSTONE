# VerdictTrace 6.1.1

**PES University · CSE · Batch 51 · 29 December 2026**

VerdictTrace tests when a vehicle warning should reach its simulated receiver and what evidence an investigator can trust afterwards. Release 6.1.1 collects the prototype, benchmark readers, controlled experiments, observer signatures and offline investigation view in one software-only package.

## What changed since the proposal

| Stage | What the team can demonstrate | Evidence |
| --- | --- | --- |
| Research and problem definition | Which parts of the idea overlap earlier research, which claims remain open and which sources support each argument. The expanded review contains 155 sources and technical records. | [Research review](docs/research/VerdictTrace_Research_Review.pdf) and [evidence index](docs/research/VerdictTrace_Evidence_Index.html) |
| First pilot | A 96-case braking replay compares a radio-only rule, timestamp matching and event matching. It records arrivals, holds, loss, late delivery and missing evidence. | [Pilot contract](docs/measurement.md), [replay](reference/replay.html) and [original HLD](docs/VerdictTrace_Review1_HLD.pdf) |
| Independent data checks | One recorded CAN study and four simulated V2X variants test the detectors separately. No unrelated events are paired by time. | [Benchmark methods](docs/benchmark.md), [brief](docs/VerdictTrace_Benchmark_Brief.pdf) and [metrics](results/benchmark.json) |
| Paired simulation | 60 groups × 2 motion types × 14 alternatives give 1,680 cases. They cover abrupt changes, gradual bias, conflicting views, missing data, timing and common errors. | [Primary summary](sim_reference/summary.json) and [scenario generator](verdicttrace/sim/scenes.py) |
| Witnesses and evidence | Four simulated identities sign their observations. Three eligible matching votes give a separate verdict. GhostTrace binds evidence to a receipt, verifies it and replays the decisions. | [Vote checks](verdicttrace/sim/fleet.py), [witness receipt](sim_reference/witness/receipt.json) and [verifier](verdicttrace/ghosttrace.py) |
| Follow-up experiment | A different seed and two new controls test the price of requiring local corroboration before holding a warning. 60 groups × 2 motions × 16 alternatives give 1,920 cases. | [Prior plan](docs/followup-plan.md) and [follow-up summary](sim_reference/followup/summary.json) |
| Investigation view | Switch decision rules on the same case, see motion histories and receiver timestamps, compare identical inputs and navigate all 1,113 cases marked for review. | [Offline simulation lab](sim_reference/simulation.html) and [experiment notes](docs/simulation.md) |

## Where the research stands

The 28 December [research review](docs/research/VerdictTrace_Research_Review.pdf) rated the proposal **7.0/10 for capstone value** and **5.2/10 for research novelty**. Those were provisional judgments before the expanded experiments. Pages 3–5 explain the scores, pages 6–10 compare prior work, and pages 20–39 identify the evidence behind individual claims. Use the [index](docs/research/VerdictTrace_Evidence_Index.html) to separate supporting studies, contrary evidence and prior overlap.

The most useful result so far is the gap between requesting a block and proving that a warning stopped. Combining CAN and V2X has precedents. Testing which extra observations help distinguish two identical-looking incidents is a narrower research question. The current experiments do not establish novelty, estimate deployment risk or demonstrate resilience to every fault.

## How to explain a warning to the panel

1. **Generate the scene.** The simulator integrates speed and heading. It produces a local track representing a decoded CAN observation and an external vehicle-to-everything message for the same scene. Turning uses heading change as a proxy. No physical equipment is used.
2. **Check what was knowable.** Only observations available by 1,040 ms for the 1,000 ms event qualify. Each stream compares its reported motion against its own history. The event rule also checks actor, lane and position.
3. **Separate the request from the outcome.** Freeze the policy action. A simulated gate and channel then produce a trace. The reconciler reads the trace alone. An observed stop earns credit. Loss, delay and missing input do not.
4. **Ask the witnesses separately.** Check identities, signatures, event, timing and repeats. Exclude contradictory submissions from the same member. The policy action is already fixed.
5. **Record, verify, then score.** Save observations, decisions and outcomes, with a separate final answer record. Check the receipt, rebuild the simulated inputs and compare outcomes before using the labels for evaluation.

## The central result

The timestamp rule sometimes associated two different vehicles. In the primary simulation, event matching blocked 53 fewer genuine warnings and one fewer misleading warning than the timestamp rule. Against V2X only, however, it stopped 85 more valid warnings and 62 more misleading ones. The baseline matters.

| Primary rule | Valid blocks / 960 | Misleading blocks / 600 | Fault blocks / 120 |
| --- | ---: | ---: | ---: |
| V2X only | 98 | 122 | 80 |
| Time only | 236 | 185 | 80 |
| Event match | 183 | 184 | 80 |

The follow-up introduced a genuinely turning or braking vehicle with a lagging state estimate and a misleading report with no local observation. It uses a different seed and case mix. Compare rules within each experiment.

| Follow-up rule | Valid blocks / 1,080 | Misleading blocks / 720 | Fault blocks / 120 | Review markers |
| --- | ---: | ---: | ---: | ---: |
| V2X only | 192 | 208 | 80 | 0 |
| Event match | 259 | 263 | 80 | 0 |
| Wider V2X threshold | 80 | 160 | 80 | 0 |
| Cautious | 0 | 77 | 77 | 1,113 |

The cautious rule blocked 186 fewer misleading warnings than event matching. It requested one mistaken hold of a genuine warning. The simulated gate ignored the request. The receiver observed the warning at 1,053 ms. There were also 280 unknown valid outcomes. Use **Inspect the ignored hold** in the dashboard to see why zero observed false blocks cannot establish safety.

## What the system cannot distinguish

Of 1,560 primary cases with a current V2X report, 240 pairs had identical on-time histories but opposite validity labels. A deterministic rule restricted to those histories and forced to pick a binary answer must get at least one in each such pair wrong. Adding the vote status separated 90 pairs, leaving 150 ambiguous. This post hoc result describes these constructed examples only.

In 1,260 of 1,680 primary cases, three or more registered observers agreed. They were wrong in 90, all under a common observation error. A valid signature links a statement to a simulated key. All the signers can still inherit the same bad input.

## Why the benchmark results stay separate

The prior GEM-CAN evaluation read 143,444 frames from two published captures. A 98.41% identifier-rule F1 score hid misses on all 663 brake and 662 steering tampering frames. A later exploratory control flagged 653 steering frames but missed every brake frame and raised 425 false alarms among 1,039 normal frames. Each positive category repeated a single distinct message. This evidence was too narrow to justify changing the gate.

VeReMi NextGen supplied 902,120 test receptions across four simulated variants with shared broadcast keys. The braking-history model detected 95.51% of highway braking positives, yet only 4.39% of highway sudden-stop positives. The longer-context model detected 6.39% of urban sudden-stop positives. These reception-level results are distinct from warning delivery. The raw datasets remain outside the release.

## Running and verifying the build

From the folder containing `simulate.py`, run these commands with Python 3.10 or newer.

```sh
python3 simulate.py --version
python3 simulate.py --show
python3 simulate.py --groups 12 --seed 7 --open
python3 -m unittest discover -s tests
```

The saved lab opens without installing packages. A plain run omits signed observers. For the signed path on macOS or Linux, use an isolated environment.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-signed.txt
.venv/bin/python simulate.py --verify-example
.venv/bin/python simulate.py --signed --open
node tests/simulation-ui.cjs
```

Node is optional for the interface logic check. On Windows use `py` and `.venv\Scripts\python.exe`. Each fresh run produces new files. Save its two receipt pins and any public keys independently. The bundled values demonstrate reproducibility under trust in this distribution. They cannot authenticate a package acquired from an untrusted source.

**Versioning.** The software release is 6.1.1. The pilot format remains 0.1.0, the benchmark format remains 0.2.0 and the paired simulation records retain schema 0.3.0. Changing historical event bytes would break verification. The new release changes presentation and version reporting while preserving those measurements.

## Release checks

All 100 Python tests passed with the optional signature dependency installed. The original 96-case pilot reproduced its exported data and verified its signature. Both larger experiments passed the receipt, record, decision and summary checks. The Node scripts exercised 12,720 policy views, 1,440 comparisons, the queue of 1,113 review markers and 288 pilot selections. These scripts check interface logic. A presenter should still rehearse in the browser on the presentation computer.

The January review calls for a high-level design, a 20–25% implementation demonstration, a private GitHub repository and a live explanation. The original checklist estimated 21 planning points for the first replay. That estimate predates the expanded work. Only the panel can assess completion. Visibility was public at the 6.1.1 check and remains an open course requirement.

## Limits and next work

The simulator supplies a shared clock and an actor token. Case frequencies are engineered, and observations share drive histories. The current prototype runs in one process. It does not establish a road-safety guarantee, a distributed consensus proof or a rate of attacks in real traffic. The review viewer is deterministic. Human evaluation, a separately operated witness store and a read-only AI investigator remain open.

The next controlled comparison should test retaining recent local observations during short gaps. In the present study the history selector increased the minimum forced errors from 240 to 360 by discarding stale tracks. Vary clock offset, lane changes and the age of the last local observation. Keep valid blocks, misleading blocks, unknown outcomes and review workload together in the comparison.
