# VerdictTrace | Simulation release 6.1.1

PES University · CSE · Batch 51 · Semester 6

A vehicle reports sudden braking. A local track appears to disagree. Should the receiver see the warning? VerdictTrace runs the same simulated incident through different decision rules and checks what the receiver actually saw. The simulator can leave a cause unresolved when the observations fit more than one explanation.

**Software only.** One computer generates the local observation, vehicle-to-everything (V2X) message, gate, channel, receiver and four optional witnesses. The local observation represents a decoded Controller Area Network (CAN) track. Earlier references to physical gateways and device profiling are historical. The simulator has no live control interface.

[Read the illustrated overview](docs/VerdictTrace_6.1.1_Overview.pdf) · [Version history and findings](RELEASE_6.1.1.md) · [Simulation methods](docs/simulation.md) · [Independent benchmarks](docs/benchmark.md)

## The result in one example

In follow-up drive 31 the simulated vehicle turns. The local track misses the maneuver. At 1,040 ms the cautious rule requests a hold on the genuine warning. The gate still forwards it and the receiver records arrival at 1,053 ms. The decision was wrong. Counting the request as a successful block would also misstate what happened.

[Inspect the recorded trace](sim_reference/followup/records/0032.json) and search for `04bcf8de37bfadb0667ba108`. The [corresponding label](sim_reference/followup/records/0062.json) is available only for scoring and teaching.

## How the simulation works

```mermaid
flowchart TD
    S["One simulated drive"] --> C["Local motion track"]
    S --> V["V2X warning"]
    C --> A["Compare histories and match the actor"]
    V --> A
    A --> D["Freeze gate decision"]
    D --> G["Virtual gate and channel"]
    G --> R["Independent receiver trace"]
    S --> W["Four simulated observers"]
    W --> Q["Check signatures and count votes"]
    D --> E["GhostTrace records"]
    R --> E
    Q --> E
    E --> H["Verify and replay"]
    H --> M["Score against hidden labels"]
    M --> UI["Offline dashboard"]
```

Witnesses provide an additional opinion for the primary experiment. They have no path back to the gate. The follow-up tests the gate without witnesses.

## What the experiments found

| Evidence | Result | Interpretation |
| --- | --- | --- |
| [96-case replay](reference/summary.json) | Time matching stopped 10 of 48 valid warnings. Event matching stopped 0. | This small designed test exposes an unrelated-vehicle failure. |
| [1,680 primary cases](sim_reference/summary.json) | Event matching stopped 183 valid and 184 misleading warnings. Time matching stopped 236 and 185. | Using actor, lane and position avoided 53 false holds while losing one confirmed misleading hold. |
| [1,920 follow-up cases](sim_reference/followup/summary.json) | The cautious rule stopped 0 of 1,080 valid and 77 of 720 misleading warnings. It marked 1,113 for review. | One valid hold was requested but ignored. 280 valid outcomes were unknown. No human reviews were measured. |
| [Witness check](verdicttrace/sim/fleet.py) | At least three observers agreed in 1,260 primary cases. They were wrong 90 times. | Every wrong majority shared the same faulty observation source. |

The primary and follow-up studies contain 3,600 cases in total. The original 96-case replay is separate. Controlled alternatives share base drives. No rate here estimates the frequency of errors on public roads.

## Start with the simulation

Download and extract the project, then open **sim_reference/simulation.html** in a browser. GitHub displays the source of HTML files. Select **Inspect two vehicles** to compare time and event matching on one warning. Select **Inspect the ignored hold** to trace a mistaken decision that the simulated receiver still observed. The [simulation notes](docs/simulation.md) explain the measurements, evidence and limitations.

Run from the extracted project folder with Python 3.10 or newer. Check the version, start a fresh run without signed observers and run the automated tests.

```sh
python3 simulate.py --version
python3 simulate.py --open
python3 -m unittest discover -s tests
```

For signed witnesses and verification of the bundled example, install the optional package in an isolated environment. The commands below are for macOS and Linux.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-signed.txt
.venv/bin/python simulate.py --verify-example
.venv/bin/python simulate.py --signed --open
```

On Windows use `py` and `.venv\Scripts\python.exe`. A new run has two receipt pins. Keep the printed values outside the run folder. Neither the simulation nor the dashboard uses a vehicle, physical transceiver, cloud service or third-party dataset. The older independent benchmarks below are optional.

## Research and earlier experiments

The [research review](docs/research/VerdictTrace_Research_Review.pdf) and [searchable evidence index](docs/research/VerdictTrace_Evidence_Index.html) cover 155 sources and technical records. These predate the expanded experiments. The planning estimates and hardware discussion describe the earlier proposal.

### Independent benchmarks · 0.2

The benchmark milestone added independent public dataset evaluation to the original warning replay. It runs locally with Python 3.10 or newer and has no live vehicle interface. The optional signature demo uses a separate dependency.

#### Public benchmark explorer

Open **results/benchmark.html** to compare the four test scenarios. Choose **Urban stop** to see the limits of a braking detector and the size of the manual review queue. The [three-page brief](docs/VerdictTrace_Benchmark_Brief.pdf) summarizes the results for the review panel. The [research notes](docs/benchmark.md) explain the study design. The [original architecture handout](docs/VerdictTrace_Review1_HLD.pdf) and [planning checklist](docs/review-checklist.md) document the previous milestone.

Run `python3 benchmark.py` to see the saved counts. The full study uses five separately downloaded archives from Zenodo, roughly 347 MB in total. The ZIP contains model parameters, aggregate metrics and tests. It excludes all third-party vehicle logs.

```sh
python3 benchmark.py --fetch --quick --open
python3 benchmark.py --fetch --open
```

The first command uses about 43 MB and evaluates CAN and highway data. The second reuses those inputs and adds urban tests. Both verify the pinned archive checksums and write fresh outputs under runs. Once cached, use `python3 benchmark.py --run` for a full offline rebuild. The ordinary replay below requires no network.

The benchmarks are passive classifiers. They do not issue warning decisions in the replay. In particular, the public CAN and V2X studies have different origins and no shared ground truth.

## Original braking replay · 0.1

1. Extract the ZIP. Double-click **reference/replay.html** for the saved run. It works offline. The **Drive 01** view opens with two different vehicles reporting at the same time.
2. To run the software, open Terminal in the extracted directory containing **demo.py**. On macOS, type `cd ` with a trailing space, drag the extracted folder into Terminal, then press Return.
3. Run these commands with Python 3.10 or newer. On Windows replace `python3` with `py`.

```sh
python3 demo.py --open
python3 rehearse.py
python3 -m unittest discover -s tests -v
python3 challenges.py
```

The first command creates a fresh folder under `runs/`. If the browser does not open, use the printed path to open replay.html. Repeated runs use fresh folders. The ordinary run uses only the Python standard library. With no optional package installed, the signature-specific tests are skipped.

## What to show live

| Step | Choose in the replay | What to explain |
| --- | --- | --- |
| 1 | Drive 01 → Overlapping traffic | Switch between **Time only** and **Event match**. Open the observation log. The actors differ even though both samples are stamped 1,000 ms. |
| 2 | Drive 01 → Conflict A, then Conflict B | Reveal the truth for each. The streams are identical. Both get an unknown cause and the same simulated quarantine. |
| 3 | Drive 01 → Matching tracks, then Matching tracks B | The second case contains a shared false signal. The detector accepts it, an intentional test of its limitation. |
| 4 | Drives 03, 06 and 09 → Matching tracks | Compare confirmed channel loss, missing observation and late receipt. |
| 5 | Drive 11 → Extreme value | A receiver observes the message despite a requested rejection. A simulated control failure must receive no blocking credit. |
| 6 | Run the evidence challenge | It works in a new temporary folder. Observe a one-byte change, loss of a payload, verified recovery and an outage. |

The HTML switches between outputs already calculated by Python. It does not rerun the detector or re-verify files. Use the Python commands for a fresh computation. The visible answer key is available for teaching. The detector itself has no argument for it.

## Reproduce and verify

```sh
python3 demo.py --groups 12 --seed 51 --out runs/my-run
python3 demo.py --verify reference --pin 7a2a5a93cc3800414f2492a99577afc1aa87189197a2e4c86eb60faff2f54aa1
```

Save the receipt pin outside the run folder at creation. For the reference fixture its value is printed above for reproducibility. A pin copied only from an untrusted package does not establish independent authenticity. Verification returns exit code 1 for an unverifiable or incomplete primary batch. A recoverable record remains incomplete until its bytes are restored.

For the optional detached Ed25519 signature demonstration, use an isolated environment. The reference signature was produced with the pinned library in this package.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-signed.txt
.venv/bin/python demo.py --signed --out runs/signed
.venv/bin/python demo.py --verify reference --public-key 3b59fac7de69a89006fbb28ec02bdfcc2c3e97a5161d98f707c05a7a631b2d55
```

On Windows use `.venv\Scripts\python.exe` in place of `.venv/bin/python`. A fresh signing run prints its own new public key. Do not substitute the example key for that run. A local pin check alone does not check a signature. Supply both the original pin and the original public key to require both checks. Signing keys are generated for one run and discarded. The witness is logically separated on a single computer. A separately operated witness with protected storage and persistent key management is future work.

## Code tour

| Module | Responsibility |
| --- | --- |
| benchmark.py and verdicttrace/bench/ | Verify public archives, train independent baselines, evaluate the test partitions and generate the comparison report. |
| verdicttrace/fixtures.py | Build eight related counterfactuals per drive and separate observable data, channel and hidden labels. |
| verdicttrace/io.py | Read a purpose-built 8-byte local tracking frame and V2X JSON. Reject stray labels, out-of-range values and malformed fields. |
| verdicttrace/policy.py | Apply independent motion rules and three policies using only observations visible by the deadline. |
| verdicttrace/endpoint.py | Simulate the gate and channel. Infer delivery from captures without reading the requested action in the reconciler. |
| verdicttrace/ghosttrace.py | Chain record digests, retain optional copies, sign the receipt when requested and check records before reporting. |
| verdicttrace/pipeline.py | Freeze decisions before reading the channel. Seal records before grading. |
| verdicttrace/metrics.py | Join hidden labels only at scoring time. Count confirmed blocks, missing observations and pattern errors. |
| verdicttrace/report.py and replay.html | Render a self-contained review file with case-level observations and outcomes. |
| tests/ | Standard-library tests plus an optional Node script to exercise UI selection logic. |
| docs/ | Project architecture, the review handout and the measurement contract. |

## Reference run

The package includes a frozen synthetic example in `reference/` with its inputs, receipts, original records, witness copies, derived logs, summary and replay. Its files are an example for the panel. Keep generated working data in the ignored runs folder. The optional interface test uses `node tests/ui-check.cjs reference/replay.html`.

| Policy | Confirmed valid blocks | Confirmed malicious blocks | Hypotheses issued | Unknown delivery |
| --- | ---: | ---: | ---: | ---: |
| V2X only | 0 / 48 | 20 / 36 | 12 / 96 | 8 / 96 |
| Time only | 10 / 48 | 20 / 36 | 60 / 96 | 8 / 96 |
| Event match | 0 / 48 | 20 / 36 | 60 / 96 | 8 / 96 |

The remaining 12 opportunities are fault-induced, with 10 confirmed blocks in each method. The three policies share the same observations and channel schedules. Time-only and event matching differ solely in their joining condition. V2X alone has the same observed blocking counts as event matching and makes fewer pattern hypotheses. These are designed fixtures, with 12 groups of eight related observations. They cannot establish generalization or a safe deployment threshold.

## Review boundaries

The December notice calls for a high-level design, 20–25% implementation, private GitHub and a live explanation at the end of January. The team should demonstrate executable work to the panel. No official completion score is assigned here.

This release includes public data readers, calibrated statistical models and an offline comparison across contexts. The original version 0.1 replay remains frozen for reproducibility. The current simulation also implements paired policy comparisons, gradual drift cases and signed four-observer voting. The outstanding work includes independent validation, longer drift histories, a separately operated evidence store and an evaluated read-only investigator.

The repository was still public at the 6.1.1 check. The course privacy requirement remains open. The original Phase 1 documents are historical material. The simulation package excludes private correspondence, signing keys and third-party logs. Only the optional dataset fetch and dependency installation require network access.
