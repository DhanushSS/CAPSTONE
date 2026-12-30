# VerdictTrace | Independent implementation check and persistent errors

30 December 2026 · Private simulation supplement · Python 3.12

Open **VerdictTrace_Speed_Study.html** in a browser for the offline comparison. Read **STUDY.md** for the assumptions, proof, uncertainty intervals, counterexamples and limitations. The HTML is self-contained and makes no external requests. No vehicle, API key, sign-in, cloud model or network access is needed for the saved-data replay.

## Scope

This local experiment preserves GitHub 6.1.1. It adds an optional rule to the simulation and tests it against synthetic conditions. It has no vehicle control interface. A separately generated Gemini implementation checks only the earlier decision rule on eligible windows. Do not treat agreement as an accuracy metric or human peer review.

## Check the delivered results

Extract the whole folder before running commands. Use Python 3.12 with assertions enabled from the extracted directory. These commands use the standard library.

~~~sh
python3 -B verify.py
python3 -B -m unittest -v test_guard test_witness
python3 -B audit.py
python3 -B ambiguity.py --verify-only
~~~

The 27 test methods include 405 constant-window boundary combinations, 10,000 deterministic random comparisons and 4,000 integer-interval comparisons against direct enumeration. The row audit checks the archived output fields, comparison calls and all score tables. The last command substitutes every reported alternative into its original measurements. To repeat the actual search, omit the final flag.

## Regenerate every decision from bundled observations

Use a fresh output path. The input archive contains 600 synthetic drives. This replay is self-contained.

~~~sh
python3 -B replay.py repeat --jobs 4
python3 -B audit.py repeat
python3 -B ambiguity.py repeat
python3 -B verify.py repeat
~~~

The last command compares the files with the saved versions, decompressing gzip streams before comparison. On the preparation host the second replay also matched every compressed output byte. Running build_report.py regenerates the standalone HTML locally from the saved tables. The optional interface check uses Playwright and Chromium. With those already installed, run python3 check_report.py. The CHROMIUM environment variable can point to a specific Chromium executable.

## Optional simulation rebuild

A compact copy of the upstream simulation modules and frozen advisory model is in simulator. The original subsystem manifests are included to check the source pins used by the generator. They list other upstream materials outside this extract. The package manifest covers exactly the files delivered here. The Linux environment used Python 3.12.16, Eclipse SUMO 1.26.0, SimPy 4.1.1 and NumPy 2.3.5. Installing these optional dependencies requires a package source.

~~~sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r simulator/sumo_study/requirements.txt
python regenerate.py simulator new_inputs --batch new --jobs 4
python regenerate.py simulator old_inputs --batch old --jobs 4
~~~

The commands use new output directories and check every decompressed drive against the bundled inputs. Numerical or compression differences can occur across platforms. All 300 new inputs were regenerated from the compact source copy and matched here. The earlier 300 inputs are also checked against their upstream input hashes in the full replay. A separate host has not been tested.

## Where to look

| Path | Purpose |
|---|---|
| PLAN.md, frozen.sha256 | In-workspace analysis plan, original rule and control files. Hashes check changes and do not prove chronology. |
| specification.txt, gemini_rule.py | Text-only task and separately generated implementation. No login material is included. |
| fixtures.json, key.json, probe_predictions.json | Eleven selected compatibility examples and their outputs. |
| original | Frozen shared-source logic and replay helpers. The observation helpers were extracted with their original function bodies and minimal imports. |
| guard.py | Stronger and uniformly widened speed checks. Use review for the conservative default. |
| archive | Original 576,000 paired rows and drive hashes. |
| data/old, data/new | Compressed generated inputs for seeds 630000–630299 and 638000–638299. Only the harness sees the labels. |
| results/counts.csv | Scores for every batch, condition and link. |
| results/summary.json | Scores, affected blocks, eligible comparison counts and drive-level intervals. |
| results/old.csv.gz, results/new.csv.gz | One record per second, link and condition with all decisions. Blank peer means the earlier stages already answered. |
| results/old_drives.csv, results/new_drives.csv | Motion and input fingerprints, selected blocks and signs of the block disturbances. |
| WITNESS_PLAN.md, witness.sha256 | Separate exploratory follow-up after scoring. |
| witness.py, ambiguity.py | Construct and verify a second physical explanation for a withheld answer. |
| results/ambiguity.json, results/examples.json | Breakdown and exact eight-tick examples. |
| results/witnesses.json.gz | Feasible trajectories keyed by seed, second and link. A null entry means this search found none. |

### Data conventions

Speeds are integer millionths of a metre per second. Positions are integer micrometres except the witness starting x in tenths of a micrometre. Every tick is 100 ms. An unavailable field is null in JSON. In the CSV files unknown means the method withheld a decision. The journal first preserves a definite earlier review and can then add an outage diagnosis. In the tables only new shared-source labels count as speed additions. The two links and multiple conditions reuse each drive. A paired row is not an independent trip.
