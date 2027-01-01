# Reproduce the VerdictTrace studies

[One-page benchmark report](../reports/VerdictTrace_Drift_Benchmarks.pdf) · [Interpret the results](../BENCHMARKS.md) · [Earlier simulation lab](../simulation/README.md)

## Receiver and benchmark experiments

The [receiver lab](upgrade_lab/receiver/README.md) provides an offline demo, trained model, observed delivery counts and evidence checks. Its [fleet comparison](upgrade_lab/fleet/README.md) supplies the earlier five-second rule. The [research guide](upgrade_lab/README.md) describes the supporting CAN, V2X and speed comparisons.

## Auxiliary speed bias

The [auxiliary bias study](bias/README.md) tests 700 new simulated drives. It includes [paired evidence](bias/FINDINGS.md), an [offline viewer](bias/VerdictTrace_Benchmark_Explorer.html) and a [fresh reconstruction from source](bias/reproduce.py). Its [setup instructions](bias/README.md#reproduce-the-study-from-simulation-source) include the simulator and numerical dependencies. This study distributes code and aggregate tables. Individual records are generated locally.

## Earlier snapshots

The four earlier studies use simulated driving. The reports, result tables and self-contained HTML viewers work without restoring any inputs. Download the HTML files and open them in a browser. Each study folder preserves the files and checksums from its original run. References to local or private copies describe the work at that time. This public snapshot includes the code, simulated observations and recorded results. The [6.1.1 branch](https://github.com/DhanushSS/CAPSTONE/tree/6.1.1) preserves the original prototype.

| Study | What changed | Read | Inspect |
| --- | --- | --- | --- |
| Speed | A stricter vote tolerates a biased reference but loses correct diagnoses. | [Study](speed/STUDY.md) · [Run instructions](speed/README.md) | [Viewer](speed/VerdictTrace_Speed_Study.html) · [Results](speed/results) |
| Motion | A check on both sides of a checkpoint uses displacement to recover missed cases. It can cross a healthy gap. | [Paper](motion/PAPER.md) · [Run instructions](motion/README.md) | [Viewer](motion/VerdictTrace_Motion_Study.html) · [Results](motion/all_results.csv) |
| Checkpoint | A single-instant test handles shorter faults under stricter timing and lane assumptions. | [Paper](checkpoint/PAPER.md) · [Run instructions](checkpoint/README.md) | [Viewer](checkpoint/VerdictTrace_Checkpoint_Lab.html) · [Results](checkpoint/benchmarks.csv) |
| Drift | A conditional gap test combines speed and an extra simulated distance reading. An offline correction tests constant distance bias. | [Paper](drift/PAPER.md) · [Run instructions](drift/README.md) | [Viewer](drift/VerdictTrace_Drift_Lab.html) · [Results](drift/results/benchmarks.csv) |

## Check the saved studies

Use a fresh download or clone of the repository. Run these commands from its top folder with Python 3.12. The checks below use the standard library and work offline.

```sh
(cd studies/drift && python3 -B verify.py && python3 -B -m unittest test_drift)
python3 -B studies/restore.py
(cd studies/speed && python3 -B verify.py && python3 -B -m unittest test_guard test_witness)
(cd studies/motion && python3 -B verify.py && python3 -B -m unittest test_motion test_boundaries)
(cd studies/checkpoint && python3 -B verify.py && python3 -B -m unittest test_checkpoint test_change test_review)
```

The drift study reads compressed inputs directly. It uses five additional archives with 500 new drives in [drift](drift/README.md), alongside earlier inputs. To restore a single earlier study, pass its name to the first command, for example `python3 -B studies/restore.py checkpoint`. The script checks the archives and input hashes. It leaves matching files in place and stops before overwriting any changed input. To recompute each analysis, follow that study’s run instructions after restoration. Regenerating the underlying traffic with SUMO is optional and needs its own dependencies.

## Find the original records

For the original three studies, the [archive index](records/index.json) maps 13 ZIP files to their original folders. They contain 1,800 distinct compressed JSON files. Two studies share 300 drives and two share 100 timing inputs. The script restores 2,200 file paths in total. Reused cases are paired observations and should be counted only once when counting distinct inputs.

| Input numbers | Use |
| --- | --- |
| 630000–630299 | Speed, earlier drives |
| 638000–638299 | Speed, new drives and motion, archived drives |
| 642000–642299 | Motion, standard drives |
| 644000–644299 | Motion, braking drives |
| 646000–646099 | Motion and checkpoint timing tests |
| 648000–648299 | Checkpoint, standard SUMO drives |
| 650000–650199 | Checkpoint, stop-and-start drives |

The separate one-change experiment generates its additional 100 trajectories at run time. See [its plan](checkpoint/STEP_PLAN.md), [implementation](checkpoint/step_test.py) and [results](checkpoint/results/switching). The simulation lab also includes [SUMO telemetry](../simulation/sumo_study/results), [uncertainty results](../simulation/uncertainty/results) and [identity experiments](../simulation/association).
