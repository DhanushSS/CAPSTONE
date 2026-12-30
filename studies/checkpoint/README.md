# VerdictTrace | Checkpoint study

30 December 2026 · Local simulation supplement · Public GitHub 6.1.1 unchanged

## Start with the evidence

Open **VerdictTrace_Checkpoint_Report.pdf** for the three-page brief and **VerdictTrace_Checkpoint_Lab.html** for an offline comparison. Try “Wrong car”, “Offset changes” and “Shared drift”. The last case shows two wrong records agreeing with each other. The dashboard makes no network requests. **benchmarks.csv** gives every main comparison. **PAPER.md** is the technical write-up.

The new check compares the two speed channels at a single instant against the speed range supported by independently recorded reference packets. It removes the earlier minimum-gap assumption for shared faults. It requires reliable acquisition times and a known lane in the simulation coordinate frame. The fixed-offset variant also assumes a common reference bias within a five-second reporting block. The new rule can leave cases open even when a previous speed rule answered them.

On 300 fresh SUMO drives under congestion the planned check made 2,368 correct additions, compared with 3,209 from the older two-sided method and 1,918 from the stricter guard. All three added zero errors in this main condition. Three earlier errors persisted. The 100 ms limit applied to the primary readings. The independent reference record needed a median two additional seconds and at most four. A later exploratory comparison accepting delayed radio packets for the very same tick reached 2,915. No statement about deployment follows from these results.

## Run locally

Use Python 3.12 with assertions enabled. The supplied data, code and tests work offline with the standard library. Run commands from the extracted study directory. On Windows, substitute the Python launcher for python3.

```sh
python3 -B verify.py
python3 -B -m unittest test_checkpoint test_change test_review
python3 -B review_record.py
```

The example first leaves an answer open when its radio packet is late. It then reviews that same recorded packet with an explicitly larger time allowance. The interface defaults to declining unsupported claims. Inputs are integer micrometres and micrometres per second, with milliseconds for arrival relative to the checkpoint. A Packet uses a reporting slot from 1 to 50 and the acquisition tick relative to that block. The caller must supply only the intended original sample. The model never connects to a vehicle.

For the recorded review interface in **review_record.py**, leave all assumptions disabled until independently justified. A verified measuring contract must cover the simulated source model, packet pairing, target lane, measurement tolerances and sample timing. When these hold, the default speed bound tolerates a varying reference offset of up to ±1 m/s on top of the ±0.2 m/s measurement noise. A fixed offset, or at most one change, needs additional evidence. Supply a separate position track only as a veto. Contradictory track information may cause abstention. Agreement alone does not establish validity. The benchmark forces the assumptions on in selected adverse cases to expose what happens when they are false.

## Reproduce the results from the supplied records

Choose a new output folder for each run. The scripts create their own output subfolders. The timing and benchmark runs come first. Whole-drive resampling, the separate arithmetic check and the exploratory analyses follow. Use fewer workers on a small machine.

```sh
python3 -B benchmark.py repeat --jobs 5
python3 -B recurrence.py repeat --jobs 4
python3 -B summarize.py repeat
python3 -B audit.py repeat --jobs 4
python3 -B followup.py repeat --jobs 4
python3 -B step_test.py repeat --jobs 4
python3 -B verify.py --compare repeat
```

The two complete local runs matched on all 18 output files. Cross-platform gzip headers can differ. The comparison also checks uncompressed content if necessary. The top-level checksum file verifies package content. It is not an external signature. Running **export.py** rewrites the dashboard and benchmarks.csv from the included results.

## Regenerate the main trajectories if needed

The previous step uses the saved inputs directly. To generate the 500 main drives again, install the pinned simulator and telemetry dependencies inside a clean environment. Dependency installation may require a network connection. The generator compares each reconstructed input with the original uncompressed record.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r previous/simulator/sumo_study/requirements.txt
.venv/bin/python -B generate_drives.py rebuilt --jobs 5
```

The commands use macOS or Linux paths. The standard batch uses SUMO 1.26.0. The stop-and-start batch uses a separate piecewise acceleration model with discrete velocity integration. Both use the same packet simulation, noise model, label schedule and upstream classifier. The extra 100 switch-test trajectories are regenerated inside step_test.py with kinematics.py, checked against the corresponding source in generate_drives.py. The earlier timing diagnostic uses the 100 saved records under gap_inputs.

## File guide

| Location | What it contains |
| --- | --- |
| PLAN.md and design.sha256 | Main evaluation plan and fingerprints of the decision and generation code |
| checkpoint.py | Independent reference intervals, speed comparison and conservative entry point |
| benchmark.py and summarize.py | Paired observation transformations, scoring, crossovers, bootstrap intervals and uncertainty |
| audit.py | Separate implementation of the primary interval calculation with direct summation and raw pair enumeration |
| recurrence.py | Short gaps, uninterrupted faults and isolated single-tick faults |
| FOLLOWUP.md and followup.py | Late-packet and three-value offset checks, added after a partial result |
| STEP_PLAN.md, one_change.py and step_test.py | Later one-change method, recheck of the observed failure, and fresh paired trials |
| data, gap_inputs and previous | Main inputs, earlier timing inputs and selected earlier code needed by this study |
| results/standard and results/stop_start | Per-decision logs, drive metadata, summaries, separate checks and exploratory radio results |
| results/timing | 10 paired timing situations on the same 1,000 checkpoint locations |
| results/switching | Standard step replay and additional 100-drive trials, with reproducible seeds and per-case decisions |

The earlier modules in previous are included for their imported functions. Some original standalone entry points reference older experiments that are outside this package. Historical plans and nested checksums apply to those earlier projects. Run the top-level commands above.

## Counting rules

- Each fresh main drive supplies 120 checkpoints, one per second. A case has 36,000 standard checkpoints or 24,000 stop-and-start checkpoints. The 12 conditions and two links are paired. The 1,440,000 decision rows cover 60,000 distinct checkpoint locations. Never pool them as independent drives.
- In decisions.csv.gz, initial and journal are earlier labels. Every method column after prefix_high is a binary **addition**, with 1 meaning a new shared-source diagnosis. A zero means either a preserved earlier result or no new claim. Empty speed fields are missing. The low and high columns bound the full-block target speed, and bias_min and bias_max bound its common additional offset. Read the reference_state before interpreting those numbers.
- In the flat table, correct_speed and wrong_speed count only those additions. All answers and errors include earlier stages. Unanswered counts exclude every positive or negative definite answer. A method that abstains everywhere can make zero additional errors.
- Each earlier timing location has several interventions. The exact one-tick switch and the continuous-fault case have identical current readings. The fresh switch experiment pairs a healthy and a shared reading at each of 12,000 locations for each offset profile. These tests are isolated from the full classifier and use complete primary measurements.
- This study uses 600 fresh simulated trajectories and 100 earlier timing trajectories. All data are synthetic. The second motion generator and direct implementation are internal checks. No independent institution or external roadway dataset validated the findings.
