# VerdictTrace transfer lab

29 December 2026 • Simulation-only advisory extension

Open [the interactive viewer](VerdictTrace_Transfer_Lab.html) locally in a browser with JavaScript enabled. The selections change the view of saved experiments. All data for this page are embedded. The [four-page note](VerdictTrace_Transfer_Study.pdf) is a printable alternative. For a quick demonstration select **Changed motion and timing**, then switch between **Independent measurements**, **Exact copies with a common bias** and **Common bias with separate noise**. Select **Window 32** to see why the recorded outcome matters.

## Results to preserve

| Experiment | Method | Answers | Wrong | Unanswered |
| --- | --- | ---: | ---: | ---: |
| First changed test | Original five-second model | 4,722 | 402 | 9,678 |
| First changed test | New conservative model | 4,435 | 0 | 9,965 |
| Follow-up changed test | Original five-second model | 4,680 | 404 | 9,720 |
| Follow-up changed test | Earlier forest | 4,471 | 47 | 9,929 |
| Follow-up changed test | New conservative model | 4,416 | 0 | 9,984 |
| Follow-up changed test | Four independent observers with check | 4,971 | 0 | 9,429 |
| Follow-up changed test | Hidden common bias with individual noise | 6,869 | 1,669 | 7,531 |

Both sets contain 14,400 decisions from 120 different drives. Each experiment also has separate smooth and car-following tests of the same size. Across both experiments the evaluation contains 720 unique sessions. The first experiment reduced error but missed the volume target. In the follow-up, independent observers supplied 555 additional correct answers on the changed test. The 555 represent 30.83% of 1,800 shared-error checkpoints. A plain quorum supplied 817 on these same drives. Its drawback was 2,447 false shared-error suggestions in a biased-copy control.

The checked rule requires an additional observation source. Its coverage gains depend on that source. The car-following test has a larger change in the motion and sensor model and was excluded from fitting. The checked rule with independent measurements still gave 16 wrong answers there and covered 28.04% of all cases. The original covered 36.43%. This local generator was implemented for this study. An outside team has yet to replicate it.

The 4,000-clip observation study is a separate diagnostic for two-class votes. All twelve conditions reuse the clips. With a common final offset and independent noise, the event check produced 1,980 wrong votes in 3,956 answers. With exact copies and the same offset, it withheld every vote. This is a loss of availability. No accuracy rate can be computed when there are no answers.

## Reproduction

Extract the entire archive. Run the commands below from the **VerdictTrace_Simulation** folder. The files in this extension are additional local work. No GitHub push, external service, physical vehicle or hardware interface is involved.

### Quick checks

The prediction recount uses standard Python and the UI control check uses Node.js. Neither needs model training.

```sh
python3 extension/audit.py
node extension/ui_test.cjs
```

The audit checks the manifest and recomputes selective counts, forced confusion matrices, macro F1 and the ranked comparison. It checks both experiments, all 48,000 matched clip-condition rows and the 288 recorded windows. Its checksums help detect accidental changes. The new supplemental scores have no independent signature. The original signed package retains its prior verification path.

### Run the models and replay evidence

This experiment used Python 3.12.16 on Linux. Use a new virtual environment to install the pinned dependencies. The first installation normally needs a network connection. All analysis then runs locally.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r extension/requirements.txt
.venv/bin/python extension/test_extension.py
.venv/bin/python extension/replay.py --window 32
.venv/bin/python extension/case.py --second 62
.venv/bin/python extension/case.py --second 1
.venv/bin/python extension/rerun.py
```

On Windows, create the environment with `py -3.12 -m venv .venv` and substitute `.venv\Scripts\python.exe` for `.venv/bin/python`. Keep assertions enabled. The full rerun writes to temporary storage and compares all twelve archived results. To retain generated outputs, use `extension/rerun.py --out my-new-results` with an unused destination. Reproduction includes model training so numerical libraries, hardware and interpreter revisions can affect byte-level results. For the original project's own tests use `check_release.py --all --require-node` with the same environment and Node.js.

The case commands demonstrate the contribution and its limitation. At second 62, four independent measurements identify a hidden shared error. At second 1, a simultaneous common offset with separate noise produces a false suggestion. The input pair at that checkpoint is unchanged across conditions. The program checks all three vote rules against the archive. Use `--group smooth`, `--group changed` or `--group route`, `--drive 1` through `--drive 120` and `--second 1` through `--second 120` to inspect another case. Add `--json` for individual votes.

The additional model ships as data-only compressed JSON. Inference uses the Python standard library and the existing project code. Training and the fresh case demo need NumPy and scikit-learn. Signature verification needs cryptography.

### Source map

| File | Function |
| --- | --- |
| PLAN.md | Initial fixed design. Earlier benchmark results were known when this was drafted. |
| WITNESS_PLAN.md | Separate follow-up written after the initial coverage failure and before the new test drives. Neither document is an external preregistration. |
| inputs.py and road.py | Disjoint sessions, two earlier motion processes and a new follower and steering model integrated at 20 Hz. The latter has 10 Hz sensor outputs, correlated noise, timing variation and a different phase schedule. |
| features.py | Collects only sensor samples visible by 40 ms after the observation tick. Uses signed rate and displacement residuals across multiple windows. No session, true state or injected class is passed to the classifier. |
| train.py and evaluate.py | Fit reference models and baselines, calibrate reliability bins and compute the initial study. Only two timely inputs are eligible. The two guarded versions also decline normal and shared top guesses. |
| advisory.py | Standalone forest inference, explicit abstention reasons and the event scatter test on four observations. |
| observers.py | Calibration and 4,000 paired clip tests. The statistic is the minimum sum of squared deviations about the triple mean over all triples and both standardized event samples. The threshold is the 100th smallest statistic in 10,000 independent calibration groups. |
| witness.py and followup.py | Optional extra evidence and its separate new tests. Only the simulator generates measurements from the physical state. The inference rule sees the two primary pairs and the simulated time-stamped packets. |
| replay.py | Verifies the original archive, rechecks the 1,152 original observer envelopes, reconstructs each sensor window and confirms unchanged receiver outcomes. The 288 illustrative windows are excluded from the 720 new drives. |
| results/classification.json and results/witness.json | Scores, confusion matrices in the initial experiment, paired contrasts and intervals. Each group resamples whole drives 2,000 times. Intervals condition on fitted models and may collapse when no errors occur. |
| results/smooth.csv.gz, changed.csv.gz and route.csv.gz | One record per initial checkpoint. Labels, eligibility, tiebreak rank, forced predictions, reliability estimates and reasons. |
| results/witness_*.csv.gz | Follow-up per-checkpoint outputs. The one, quorum and checked columns encode extra shared-error suggestions as bit masks. A bitwise AND with the condition value in witness.json selects each condition. The core answer remains in place otherwise. A timely count of -1 indicates that no witness check was attempted. |
| results/observer.csv.gz and results/observers.json | Matched clip votes, flags, scatter statistic and summary. At full shared noise, the last two sampled values coincide across the four observers. |
| results/model.json.gz and results/replay.json | Exported forest and original-window advisory replay. No executable model serialization. |
| viewer.py and viewer.template | Generate the standalone browser page. Use ui_test.cjs for the control tests. The optional browser_test.py requires Playwright and a working Chromium installation. |

## Verification and limits

A second run on the same host reproduced all 12 research outputs. The original 169 Python tests, 17 additional tests, signed replay and control checks passed. The viewer was checked with a document test double. A local Chromium executable was missing, so a rendered desktop and phone browser test could not run here. The PDF was rendered and inspected separately.

The project needs independent validation before making claims about real driving, human investigators, dependable source independence or safety. The simulator assumes synchronized source times, correct actor association and known sensor scales. The follow-up's signal consists of aligned measurements of the same vehicle. A common systematic offset with individual noise defeats the additional check. All models are advisory. This package changes no receiver action. AI assisted with code, analysis and this research note. The authors should check the evidence and write their own research argument before submission.
