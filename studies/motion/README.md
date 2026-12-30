# VerdictTrace | Motion evidence

**30 December 2026 · Local simulation study · Independent of the public 6.1.1 release**

Open **VerdictTrace_Motion_Report.pdf** for the three-page summary or **VerdictTrace_Motion_Study.html** to explore the recorded results. For an example of why the guard matters, click **Position drift**, then compare **Motion alone** with **Two sides**. The viewer runs offline. Open it as a file in a browser with JavaScript enabled.

## What changed

The original speed rule looks for both channels reporting another car’s speed. A stricter guard protects against persistent error in the independent speed reference, but gives up many true cases. We tested whether the target’s independently recorded movement can recover those cases. The new step leaves all earlier answers intact and only revisits positive votes that the guard withheld.

On 300 new standard drives under radio congestion and occasional five-second reference offsets, review recovered 1,203 of 1,571 correct votes (76.6%). It increased total coverage from 48.24% to 51.58%. Two earlier errors persisted. In another 300 drives under stronger braking the review recovered 1,711 of 2,140 votes (80.0%) with three earlier errors. The review introduced no additional mistakes in these two conditions. Neither result is an estimate of performance on a real road.

**Important limitation.** A bad position track can cause false attribution. Nearby faults can also surround a healthy interval. More observations do not fix either problem by themselves. Require independent support for the target, error limits, timing and minimum interval between faults. The conservative interface in motion.py keeps the guarded result if the motion premises are unavailable. The caller must first validate the upstream guard itself. If that is unsupported, retain only justified earlier decisions. The benchmark intentionally forces the assumptions on during stress tests. The default interface is for retrospective analysis. The right-hand evidence may require up to five more seconds.

## Quick check

Use Python 3.12 with assertions enabled. The saved observations and scoring scripts need only the standard library. In a terminal opened inside the extracted folder run

```sh
python3 -B verify.py
python3 -B -m unittest test_motion test_boundaries
```

The package manifest detects changed or missing files. It is a reproducibility checksum, without an external signature. The 20 unit tests include direct searches, missing data, boundary times, a constructed 98-tick failure and a 99-tick control.

## Repeat all calculations from the supplied observations

Run each command in sequence. Use new output directory names for each replay. The first and fifth commands create folders. Reduce the job counts for smaller machines.

```sh
python3 -B experiment.py repeat --jobs 5
python3 -B summarize.py repeat
python3 -B independent_check.py repeat --jobs 4
python3 -B controls.py repeat --jobs 4
python3 -B gap_study.py score repeat_gaps --jobs 4
python3 -B verify.py --main repeat --gaps repeat_gaps
```

The shipped 18 main files and two timing files reproduced byte for byte on this host. Different gzip library versions may encode identical data differently. The comparison checks decompressed content in that case. The supplied HTML and all_results.csv can be rebuilt from the original result folders with `python3 -B export.py`. It rewrites these two files. The PDF is a separate summary.

## Optionally regenerate simulated vehicle motion

For this step only, use a clean Python 3.12 environment with the three pinned dependencies. Installing dependencies may need an internet connection. The generation scripts then run locally. The example is for Linux or macOS.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r simulator/sumo_study/requirements.txt
.venv/bin/python -B new_drives.py fresh --jobs 5
.venv/bin/python -B new_drives.py fresh --batch archive --jobs 5
.venv/bin/python -B gap_study.py build fresh_gaps --jobs 4
```

The first generation command creates standard and braking subfolders. The second adds the archived drives using their old seeds. The third writes the 100 separate timing trajectories. Each compares its generated observations with the bundled inputs. No training, hardware, remote model, repository connection or external data download is needed for replay. The simulator folder contains the selected upstream modules and frozen forest used here. The older modules in base and simulator are included as dependencies. Their original standalone entry points and historical plans may refer to other files in prior packages. Run the commands above from this folder.

## Study map

| Location | Purpose |
| --- | --- |
| PLAN.md, plan.sha256 | Local design and fingerprints of main decision code fixed before the new primary data |
| CONTROL_PLAN.md, controls.sha256 | Later exploratory motion-only and union comparisons |
| GAP_PLAN.md, gap.sha256 | Separate timing diagnostic fixed before the additional drives |
| PROTOCOL_NOTE.md | Endpoint convention and limits of the text-only Antigravity critique |
| PAPER.md | Draft methods, results, failure cases and limits for an eventual paper |
| motion.py | Linear search for inconsistent intervals and conservative decision function |
| experiment.py, summarize.py | Paired observation generation, voting, label scoring and drive-level resampling |
| independent_check.py | Direct search over endpoint pairs that does not import the motion detector |
| controls.py, gap_study.py | Additional rule comparisons and the isolated repeated-fault experiment |
| data, reference | 900 compressed drives and earlier saved votes, hashes and ambiguity witnesses |
| results | Decision logs, motion radii, drive summaries, direct checks and simpler controls for three batches |
| all_results.csv | 460 rows for 46 main comparisons and 10 methods, including two exploratory methods |
| gap_inputs, gap_results | 100 additional trajectories, paired case rows and a seven-gap summary |
| MANIFEST.sha256, verify.py | Full package integrity and replay comparison |

## Reading the logs

- Each main drive contains 1,200 post-warmup ticks at 10 Hz and 120 decisions, one per second. Each batch has 36,000 distinct checkpoints. The two radio links and different interventions reuse those checkpoints. The 1,656,000 paired records represent 108,000 underlying checkpoints. Do not pool them as independent samples.
- The standard and braking batches contain 11 conditions on each link. The archive has the primary condition on both links. The congested primary comparison is `block_glitch/busy`. Both intentional exit stresses add a reference offset only after the shared episode. Drift adds 0.2 m each tick to the motion track alone. The coupled stress changes the associated track as well as the reference. The other conditions are described in the viewer.
- In decisions.csv.gz, prior is the initial classifier and journal is the earlier decision after checking the sender log. The following columns are alternative decisions. Only an unresolved journal case may acquire a new shared label. Zero in left, right or need_ticks means missing evidence or an ineligible checkpoint. Positive left and right values are the smallest outer radii in 100 ms ticks. The extra wait for a recovered decision equals the right value. In radii.csv.gz the same search is extended to the simpler comparisons.
- In all_results.csv, journal covers the earlier stages, original is the nominal speed vote, guard is the stricter threshold, past adds a left-side mismatch, both10 through both50 are symmetric limits of one to five seconds, motion bypasses the original vote, and union accepts either motion or the guard. The counts correct_speed_additions and wrong_speed_additions exclude all earlier answers. The counts answers and all_errors include them. Coverage counts all answers divided by 36,000.
- In gap_results/gap_summary.csv, healthy rows count false positives between two faults. Continuous rows count true positives under a single uninterrupted fault. Each uses the same 1,000 checkpoint locations. The 99 columns assume 9.9 s even when false. The gap columns supply the minimum guaranteed for that batch. The continuous controls, all 7 gap lengths and the test signs are paired. These cases bypass the earlier classifier and journal. Do not combine them with the main results.

## Scope of the evidence

The benchmarks and review are local. The critique in PROTOCOL_NOTE.md was a text question about interval endpoints. It did not include the drives or private code. A second implementation on the same machine can catch coding errors but cannot establish independent replication. No outside roadway dataset, on-vehicle test or unmodelled fault validation is claimed. The public repository remains unchanged.
