# CAPSTONE · VerdictTrace

PES University · CSE · Batch 51 · Guide **Prof. Saravanaraj S**

**[Open the VerdictTrace website](https://verdicttrace-lab.dhanush-0427.chatgpt.site/)** · [Compare the latest results](https://verdicttrace-lab.dhanush-0427.chatgpt.site/#benchmarks) · [Reports and replay kits](https://verdicttrace-lab.dhanush-0427.chatgpt.site/#study) · [Run locally](website/README.md#run-locally)

The hosted site is private to the owner. The complete [website source](website/) and replay files are public here. Download a report and open it locally for an interactive view without a server.

## Latest simulation results

**[Record reliability and analyst review](simulation/START_RELIABILITY.md)** · [Interactive report](reports/VerdictTrace_Reliability.html) · [All results](simulation/verdicttrace/paired/results/reliability/overall.csv) · [Replay kit](reports/VerdictTrace_Reliability_Replay.zip)

The quality check met **5 of 5 targets with early records** and **2 of 5 with late records** in both confirmation runs. In the first late-record run with a separate sender reading, F1 rose from 75.91% to 95.14%. False flags rose from 13 to 29. The [benchmark comparison](BENCHMARKS.md#record-reliability-and-analyst-review) shows the trade-off in missed events and analyst workload.

**[Five detection targets](simulation/START_TARGETS.md)** · [Offline scorecard](reports/VerdictTrace_Targets.html) · [Benchmark CSV](simulation/verdicttrace/paired/results/targets/overall.csv) · [Replay kit](reports/VerdictTrace_Targets_Replay.zip)

In this earlier study the paired detector met all five targets in two simulations with an extra record captured before the change. The reliability study tests that assumption under seven recording conditions.

**Software simulation · Single-laptop validation**

When a vehicle reports sudden braking or a turn, should a receiver see that warning? VerdictTrace compares the warning with a local motion track, records the gate’s decision and checks what reached the simulated receiver. A separate group of observers can corroborate the event. GhostTrace preserves the evidence for later review.

Everything runs on one computer. There is no hardware, live vehicle connection or road test. The [Phase 1 proposal](docs/proposal.md) describes the original research goals. This page describes the working prototype.

## Start with the one-laptop study

[Offline dashboard](reports/VerdictTrace_Single_Lab.html) · [Replay kit](reports/VerdictTrace_Single_Lab.zip) · [Walkthrough and results](simulation/START_SINGLE_LAB.md) · [All conditions](simulation/verdicttrace/paired/results/single/overall.csv) · [Public checkpoint](reports/VerdictTrace_Single_Checkpoint.json) · [Checksums](reports/VerdictTrace_Single_SHA256SUMS)

Download the HTML and open it locally, or extract the kit and open `experiment/index.html`. One laptop runs the full demonstration, including simulated fleet reports, two local GhostTrace witnesses, a receiver and the review dashboard. The recorded AI suggestions work offline. The default rebuild runs without a language model. No ESP32, Raspberry Pi or physical CAN bus is required.

**Can a second measurement be trusted?** We compared three policies on eight conditions with five fresh seeds. In the copied-reading test, a correlation check raised the sender rule's F1 from **24.05% to 86.06%**. False flags rose from 7 to 218. The receiver alone scored **87.41%**. When the two readings shared a bias with different noise, the check scored **25.22%**. Keep the receiver-only rule as the reference and treat the new check as experimental.

The [AI routing comparison](simulation/START_SINGLE_LAB.md#evidence-and-ai-investigation) covers 344 reviewed cases. The revised prompt matched the required lookup on 278 of 292 checks. Both prompts matched eight of twelve distinct input patterns. The mandatory evidence rules stay in place.

## Paired CAN and V2X evidence lab

[Download the evidence lab](https://github.com/DhanushSS/CAPSTONE/raw/refs/heads/main/reports/VerdictTrace_Evidence_Lab.zip) · [Offline dashboard](reports/VerdictTrace_Evidence_Lab.html) · [Methods and results](simulation/START_FOLLOWUP.md) · [Benchmark comparison](BENCHMARKS.md#paired-can-and-v2x-study) · [Source code](simulation/verdicttrace/paired)

Can an extra measurement from the sending vehicle help distinguish a suspicious warning from a normal change? Across **3,000 held-out simulated windows**, the fixed receiver rule raised 267 false flags and detected 1,139 suspicious windows. With a separate sender measurement, false flags fell to **10**, while detections fell to **1,109**. F1 rose from **87.41% to 95.64%**. When both measurements shared the same error, F1 fell to **24.11%**. The next bench test will check whether the two measurements can be kept independent.

To explore the results, extract the ZIP and open `index.html` locally. The dashboard includes the review queue, GhostTrace evidence and read-only AI suggestions. It works offline without model weights or an API key. The two witnesses ran on one computer. Physical capture and separate-machine custody remain untested.

For a full replay, run these commands from the extracted evidence lab folder.

```sh
cd simulation
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-followup.txt
.venv/bin/python -B next_lab.py verify .. --checkpoint ../release.checkpoint.json --replay
```

The verifier regenerates the simulated results and checks the recorded AI suggestions against the evidence. It does not rerun the language model. The [public checkpoint](reports/VerdictTrace_Evidence_Checkpoint.json) and [file checksums](reports/VerdictTrace_Lab_SHA256SUMS) let you check the published copies. For independent verification, retain a trusted checkpoint separately when the evidence is recorded.

The [first paired study](simulation/START_PAIRED_LAB.md) and its [replay kit](reports/VerdictTrace_Paired_Lab.zip) cover seeds 51–55. The follow-up uses fresh seeds 56–60.

## V2X receiver lab

[Download the receiver kit](reports/VerdictTrace_Receiver_Kit.zip) · [Interactive results](studies/upgrade_lab/receiver/VerdictTrace_Receiver_Lab.html) · [Source and setup](studies/upgrade_lab/receiver/README.md) · [Benchmark tables](BENCHMARKS.md) · [Evidence checkpoint](studies/upgrade_lab/receiver/results/checkpoint.json)

How long should a receiver remember a suspicious message? We tested a 15-second window for continuous stops and a five-second window that requires two earlier high scores during motion. In the 07:00 urban sample with added position, speed and acceleration noise, sudden-stop F1 rose from **62.39% to 68.48%**. Feigned-braking F1 fell from **82.72% to 80.31%**. The demo sends alerts for review and delivers every message.

The review queue grouped 10,569 alerts into 2,157 cases on that sudden-stop sample. Every flagged reception remained linked to one case. Grouping changes queue volume. It leaves the false-alert count unchanged.

Run the demo and check the saved results from the repository root with Python 3.12. These two commands work offline with the standard library.

```sh
python3 -B studies/upgrade_lab/receiver/receiver_demo.py
python3 -B studies/upgrade_lab/receiver/verify.py
```

For the interactive tables, download the HTML file and open it locally. The [research guide](studies/upgrade_lab/README.md) also covers the earlier fleet, CAN and motion studies.

## When two channels agree on the wrong speed

[Study and reproduction](studies/bias/README.md) · [Results and failure cases](studies/bias/FINDINGS.md) · [Offline benchmark explorer](studies/bias/VerdictTrace_Benchmark_Explorer.html) · [Verification](studies/bias/METHODS.md)

We tested **700 new simulated drives**. On 400 main drives, limiting how quickly a separate speed reading could drift recovered **4,640 of 5,999** unresolved shared faults. Permitting arbitrary bias changes recovered 4,354. Both rules added zero false flags on the other 21,428 open checks. On 100 similar-speed drives the gradual rule recovered only 24.80%.

In 200 additional drives with one sudden bias jump, allowing one such jump found **2,252 of 3,000** shared faults versus 2,164 for arbitrary changes. A second jump produced **347 false flags** for the one-jump method. Review can use up to 119 seconds of future observations. The live gate is unchanged.

## Earlier speed and distance benchmarks

[One-page PDF](reports/VerdictTrace_Drift_Benchmarks.pdf) · [Benchmark summary](BENCHMARKS.md) · [Offline comparison](studies/drift/VerdictTrace_Drift_Lab.html) · [Methods and limitations](studies/drift/PAPER.md)

What if two channels agree because both copied the wrong vehicle’s speed? In **200 fresh SUMO drives**, the previous checkpoint rule identified **1,559 of 3,000** unresolved shared faults. Combining speed evidence with a separate simulated distance reading identified **2,614 of 3,000**. Coverage rose from 49.44% to 53.84% across 24,000 checkpoints. Three earlier errors remained.

This improvement requires a reliable extra reading each second and at least five healthy seconds between faults. In isolated one-second gaps, the combined rule raised 954 false alarms in 1,000 trials. The [previous checkpoint](studies/checkpoint/PAPER.md) handled short faults better. The new interval rule is disabled by default. Review the [timing trials](studies/drift/results/timing.csv) and the [distance correction](studies/drift/results/offset_summary.csv) before choosing a method.

### Reproduce the results

[Code and data guide](studies/README.md) · [Drift experiment](studies/drift/README.md) · [Simulation lab](simulation/README.md) · [SUMO telemetry](simulation/sumo_study/results) · [Identity study](simulation/START_IDENTITY.md)

Run `python3 -B studies/drift/verify.py` to check the new files. The drift experiment reads compressed records directly. Run `python3 -B studies/restore.py` before verifying the earlier speed, motion and checkpoint studies. Download any of the HTML viewers and open them offline.

## Original 6.1.1 baseline

[Preserved branch](https://github.com/DhanushSS/CAPSTONE/tree/6.1.1) · [Four-page overview](simulation/docs/VerdictTrace_6.1.1_Overview.pdf) · [What we built and what remains](simulation/RELEASE_6.1.1.md) · [Architecture and code tour](simulation/README.md#how-the-simulation-works) · [Research review](simulation/docs/research/VerdictTrace_Research_Review.pdf)

## Run the 6.1.1 demo

Download and extract the repository. Open **simulation/sim_reference/simulation.html** in a browser. The saved example works offline. GitHub previews the source code of the HTML file.

1. Select **Inspect two vehicles**. Two observations share a timestamp but describe different vehicles. Compare the time-only and event-matching decisions.
2. Select **Inspect the ignored hold**. The rule mistakenly asks to stop a genuine turning warning at 1,040 ms. The gate forwards it anyway. The receiver logs the arrival at 1,053 ms.
3. Compare the recorded gate request with the receiver trace. Only an observed stop counts as a confirmed block.

For a fresh run, use Python 3.10 or newer from the repository root.

```sh
cd simulation
python3 simulate.py --version
python3 simulate.py --open
python3 -m unittest discover -s tests
```

The [setup instructions](simulation/README.md#start-with-the-simulation) explain how to enable signed observers and verify the two saved experiments.

## Original 6.1.1 results

| Study | What we measured | What we learned |
| --- | --- | --- |
| [96-case pilot](simulation/docs/measurement.md) | The time-only rule stopped 10 of 48 valid warnings. Event matching stopped none. | Checking the vehicle involved avoids a specific error in the pilot. |
| [Independent benchmarks](simulation/docs/benchmark.md) | Separate checks on 143,444 CAN frames and 902,120 V2X test receptions. | Strong overall detection scores hid missed categories. The datasets cannot establish delivery for a shared event. |
| [1,680 primary trials](simulation/sim_reference/summary.json) | Event matching blocked 183 genuine and 184 misleading warnings. Time alone blocked 236 and 185. | Matching the actor, lane and position blocked 53 fewer genuine warnings and one fewer misleading warning. |
| [Four simulated witnesses](simulation/verdicttrace/sim/fleet.py) | At least three agreed in 1,260 primary cases. They were wrong in 90. | Every wrong majority shared the same bad observation. Signatures authenticate statements without proving their accuracy. |
| [1,920 follow-up trials](simulation/sim_reference/followup/summary.json) | The cautious rule blocked 0 of 1,080 valid and 77 of 720 misleading warnings. It marked 1,113 cases for review. | A mistaken hold went unenforced and 280 valid outcomes remained unknown. Zero confirmed false blocks does not establish safety. |

The two main studies cover **3,600 cases**. Related alternatives share the same drive history. These counts describe controlled scenarios. They cannot estimate error rates on public roads. The newer speed studies use different test cases and scoring rules. Their counts are reported separately above.

## Research and project history

The [expanded review](simulation/docs/research/VerdictTrace_Research_Review.pdf) and [searchable evidence index](simulation/docs/research/VerdictTrace_Evidence_Index.html) map **155 sources and technical records** to supporting evidence, limitations and prior work. The earlier research scores refer to the proposal. See the [experiment notes](simulation/docs/simulation.md) for the subsequent tests.

The original project title was *VerdictTrace — Tamper-Evident, Byzantine-Robust Cross-Layer Drift Attribution for Connected Vehicle Fleets*. The archived architecture and team plan below record the initial objectives. The experiments demonstrate only the capabilities listed above.

## Team and planned responsibilities

| Team member | SRN | Phase 1 project plan |
|---|---|---|
| Dhanush Sai Suprapadha | PES2UG24CS154 | CAN and V2X datasets, independent baselines and synchronized scenarios with Eshwar |
| Gurubelli Yekambar Eshwar Rao | PES2UG24CS173 | Joint dataset and baseline work with Dhanush, policy evaluation and quorum fallback |
| Shreya R D | PES2UG24CS680 | GhostTrace evidence verification |
| Amruta Karoshi | PES2UG24CS675 | Read-only AI investigator and analyst dashboard |

All four members share responsibility for integration, held-out experiments, simulation measurements and manuscript preparation.

## Phase 1 research library

Browse [all 97 catalog records](research/phase1-esa/master-catalog.md#all-97-records) for linked titles, publication details, relevance and evidence status. The catalog contains 96 literature records and one standalone dataset. For a paper cited in the presentation or report, use the [ESA reference numbers](research/phase1-esa/README.md).

## Phase 1 documents

| Material | Contents |
|---|---|
| [Phase 1 ESA presentation](docs/phase1-esa/51_Phase1_ESA.pptx) | End-semester assessment |
| [ESA report](docs/phase1-esa/51_Phase_1_ESA%20REPORT.pdf) | Project report and numbered references |
| [Weekly report](docs/phase1-esa/51_Phase1_WeeklyReport_Signature.docx) | Phase 1 team record |
| [ESA literature index](research/phase1-esa/README.md) | 16 core studies, five supporting references and the broader search catalog |
| [Latest Review 1 presentation](docs/presentation/review1-2026-10-12/README.md) | 23 slides, updated 12 October 2026: editable Keynote, PowerPoint and PDF |
| [Earlier Review 1 presentation](docs/presentation/VerdictTrace_Phase1_Review1_Final.pptx) | Archived 12-slide proposal |
| [Research evidence guide](docs/research/VerdictTrace_Research_Gap_Evidence.pdf) | 13 papers, contextual summaries, highlighted short excerpts, gaps, proposed methods and source links |
| [Project proposal](docs/proposal.md) | Problem, scope, planned contributions and use cases |
| [Architecture](docs/architecture.md) | Independent detectors, shared attribution, fleet corroboration, GhostTrace and bounded AI |
| [CAN + V2X integration clarification](docs/can-v2x-integration.md) | Prior integration work and the difference between feature fusion and shared attribution |
| [Evaluation plan](docs/evaluation-plan.md) | Baselines, scenario labels, ablations and success measures |
| [Feasibility and roadmap](docs/feasibility-and-roadmap.md) | Historical cost estimates and roadmap, superseded by the simulation-only scope |
| [Literature index](research/README.md) | Original-paper links and evidence status, including one later comparison paper |
| [Earlier presentation text and notes](docs/presentation-notes.md) | Searchable snapshot of the archived 12-slide deck |

The ESA presentation follows the October Review 1 revision. Earlier presentation files and proposal documents remain available as historical material. The expanded research guide and integration clarification contain additional literature analysis. The 2026 dual-domain IDS reference appears in the latest presentation and is documented separately; it is not included in the 13-paper PDF.

## Proposed architecture

This diagram preserves the Phase 1 design. The [implemented architecture](simulation/README.md#how-the-simulation-works) shows which components run in 6.1.1.

```mermaid
flowchart TD
    CAN[CAN telemetry] --> CD[Independent CAN detector]
    V2X[V2X telemetry] --> VD[Independent V2X detector]
    CD --> ATTR[Shared attribution and confidence policy]
    VD --> ATTR
    ATTR --> LOCAL[Local verdict and evidence references]
    LOCAL --> VOTE[Signed event-matched fleet votes]
    VOTE --> QUORUM{Eligible quorum and agreement?}
    QUORUM -->|Yes| FLEET[Fleet-corroborated result]
    QUORUM -->|No| FALLBACK[Local-only result with fleet status]
    LOCAL --> GHOST[GhostTrace: chained records and witnessed evidence]
    FLEET --> GHOST
    FALLBACK --> GHOST
    GHOST --> VERIFY[Deterministic evidence verification]
    VERIFY --> AGENT[Read-only AI investigation]
    AGENT --> SOC[SOC dashboard and human review]
```

Cross-layer correlation modifies confidence; it does not independently establish an attack or clear a strong single-layer alert. The AI investigator is downstream of canonical verdicts and evidence verification. It has no authority to control a vehicle or rewrite those records.

## Planned evaluation

This is the original plan. The [6.1.1 report](simulation/RELEASE_6.1.1.md) separates completed experiments from open work.

The team plans to compare CAN-only, V2X-only and synchronized CAN/V2X observations from the same event. Cause-labelled scenarios will track attribution errors and cases where the available evidence supports no verdict. In the simulated message-delivery test, receiver logs will show which warnings arrived, including genuine warnings incorrectly withheld.

GhostTrace experiments will vary evidence modification, connectivity loss and witness availability separately. Investigators will check whether available records match signed commitments and whether missing payloads can be recovered. The team will also assess whether AI summaries cite the records supporting each claim.

## Research positioning

CAN and V2X integration already appears in published work. VerdictTrace does not claim to be the first combined system. Its proposed research contribution must be established through cause-labelled experiments, explicit insufficient-quorum behaviour, evidence preservation under outages and an evaluated, isolated investigation agent.

## Rebuild the research PDF

The editable PowerPoint can be opened directly. To regenerate the research PDF from its structured content:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r scripts/requirements.txt
python scripts/build_research_guide.py
```

The script overwrites the PDF under `docs/research/` and writes layout metadata under the ignored `build/` directory. Review the rendered PDF after changing content. The edition date is part of the document source.

## Reference materials and rights

[Original supplied files](references/README.md) are retained as background. They may contain earlier scope or terminology. Third-party research papers are linked rather than redistributed as full-text files. See [RIGHTS.md](RIGHTS.md).
