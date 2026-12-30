# VerdictTrace | SUMO evidence lab

30 December 2026. Local longitudinal simulation. Start with [the six-page study](VerdictTrace_SUMO_Study.pdf) and [the interactive results](VerdictTrace_SUMO_Lab.html). The [conditional arguments](IDENTIFIABILITY.md) cover the limits of inference, the numerical bounds and the sensitivity calculation.

## Main results

The primary test used 240 SUMO runs, each with 120 scored seconds. The two delivery profiles replay the same motion. The synchronized-light test repeats 120 of those seeds separately.

| Delivery | First pass at 40 ms | Once at 100 ms | Review at 100 ms | Review with sender log and speed reference | Wrong with both | Still unknown |
|---|---:|---:|---:|---:|---:|---:|
| Clear | 10,562 | 11,004 | 11,004 | 17,034 | 4 | 11,766 |
| Congested | 7,873 | 8,719 | 8,722 | 14,252 | 3 | 14,548 |

The additional sources are conditional retrospective evidence. The primary review failed its five-point coverage goal on both roads under both profiles. The complete sender log supplied 3,600 correct outage answers per profile. The added speed measurement supplied 2,430 correct shared errors on clear links and 1,930 under congestion. Replacing the target speed with the other vehicle's speed instead produced 7,317 and 5,853 incorrect additions. All 7,200 normal checkpoints on each profile remained unresolved with the trusted sources.

## Recount without installing a simulator

Open the extracted VerdictTrace_Simulation directory in a terminal. All commands below use that directory as the working directory. Keep Python assertions enabled.

```sh
python3 sumo_study/run.py
python3 sumo_study/run.py --audit
python3 sumo_study/run.py --case 602000 81 busy
python3 sumo_study/run.py --case 602000 16 busy
python3 sumo_study/run.py --case 602000 36 busy
python3 sumo_study/run.py --case 602009 86 busy
```

The audit uses the standard library. It reads the recorded motion, send times, queues, arrivals, reference values and suggestions. It verifies timing, the additional rules, denominator counts, class results and file hashes. The case command returns the raw journal including post-cutoff arrivals for inspection. The classifier cannot use those late records. The examples demonstrate false silence, a wrong vehicle match, a correct discrepancy and a retained early answer.

## Full independent rerun of the files

The tested environment was Linux x86-64, Python 3.12.16, Eclipse SUMO 1.26.0, SimPy 4.1.1 and NumPy 2.3.5. Installing the three pinned packages requires access to a Python package index. No hardware, server, credentials, raw traffic download or graphical SUMO session is needed. The Python package supplies SUMO and netconvert. Use a compatible Linux environment for the closest numerical reproduction.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r sumo_study/requirements.txt
.venv/bin/python sumo_study/test_study.py
.venv/bin/python sumo_study/run.py --rerun fresh_sumo --jobs 4
.venv/bin/python sumo_study/run.py --audit fresh_sumo
```

The rerun requires a new output directory. It regenerates 240 primary and 120 paired follow-up runs, then checks all eight outputs byte for byte and recalculates the reference mixture. Byte-level agreement was verified on one host. Other platform builds may differ. The frozen model is read from extension/results/model.json.gz. No model refitting occurs.

Open the HTML directly in a browser. Optional interface regression checks use Playwright with a Chromium binary specified in the CHROMIUM environment variable. The controls passed at desktop and mobile widths in Chromium 138. The dashboard is self-contained. Running viewer.py rebuilds it from the archived numbers.

## Reading the evidence

- [Primary plan](PLAN.md) and [exploratory stop plan](STOP_PLAN.md) distinguish the original experiment from the follow-up. The local plans are not externally registered. The separate vehicle-association mixture was added after seeing the results.
- traffic.py constructs the two corridors and native speed/acceleration traces. stops.py changes only the signal offsets and pairs outcomes by traffic seed.
- packets.py generates sensor reports, simulated queueing and losses. policies.py contains the timing and additional evidence rules. sumo_evaluate.py joins the predictions to labels after inference.
- count_results.py computes class counts and paired intervals. sensitivity.py combines two recorded counterfactuals. No measured matching-error prevalence is assumed. audit.py provides a separate recount.
- results/motion.csv.gz has 1,201 records per run. Speed is in m/s and acceleration in m/s². Time tick zero follows 45 seconds of warmup. Sample times in milliseconds are relative to that origin.
- results/telemetry.csv.gz stores all clock times as integer ms, speeds and deceleration as signed integer microunits. A timestamp of −2 means no emission or no sample. A receive time of −1 means loss after emission. Source emission is logged before queue service. Reference A, reference B and the same-source control use identical noise. The receipt times are shared across reference variants.
- results/decisions.csv.gz stores the five-second model’s advisory answers and evidence at 120 checkpoints per seed per link. An empty speed indicates an unavailable input. The words “first”, “single” and “review” correspond to 40 ms, a single late classification and preservation of earlier definite answers. The other methods only fill unknown cases. The independent reference, same-source reference and wrong-vehicle checks are distinct counterfactuals.
- results/results.json holds summaries, profile contrasts and 95% paired intervals from 2,000 whole-run resamples. results/stops contains the same files for the paired follow-up. The folder uses the original signals labels. Its results must be read separately. The 86,400 decision rows include repeated exposures on 28,800 primary checkpoints. Do not pool them as independent observations.
- The proposed sender evidence is an ideal complete emission journal. The test does not measure transport of that journal or simulate missing authority records. If source completeness or vehicle identity cannot be trusted, refrain from a unique cause assignment. Signing evidence cannot certify the truth of a recorded speed.

## Scope and sources

Eclipse SUMO generated realistic traffic interactions under artificial route designs. A second simulator engine improves external coverage of the motion inputs. The seven classes, bounded sensor errors, traffic schedules and SimPy channel assumptions remain project-defined. Radio messages here model telemetry. No receiver gate was modified or new physical safety action validated. No external team has independently replicated this study. AI assisted in design, implementation, testing and analysis. Authors need to verify the work and comply with applicable research and disclosure policies.

- [Eclipse SUMO floating car data](https://sumo.dlr.de/userdoc/Simulation/Output/FCDOutput.html)
- [SUMO random seeds and reproducibility](https://sumo.dlr.de/docs/Simulation/Randomness.html)
- [SUMO downloads](https://sumo.dlr.de/docs/Downloads.php)
- [SimPy shared resources](https://simpy.readthedocs.io/en/4.1.1/topical_guides/resources.html)

The previous project files are preserved. This supplement uses its own folder and no dependencies are bundled.
