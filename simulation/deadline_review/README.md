# VerdictTrace | Publication review and equal-deadline evaluation

29 December 2026 · Local simulation · Experimental analysis

Open [the eight-page assessment](VerdictTrace_Publication_Review.pdf) for the scoring rubric and [the complete benchmark tables](VerdictTrace_Benchmarks_Complete.html) for individual comparisons. Use a browser for the offline topic selector and search. No network access is required to view the measurements. The source links are optional. The controls passed a Node document simulation. The live browser layout has not been verified.

## The central comparison

The original 40 ms advisory answers stay fixed. At 100 ms, a retrospective analyst may revisit only cases that were unanswered. For comparison, run a single 100 ms classification for every case. Neither suggestion controls the simulated gate. Use only observations sampled no later than the checkpoint and received by the indicated deadline.

The new test has 240 drives, with 120 checkpoints per drive. Under the two native delay models, all five configurations yielded the same final decisions under both procedures within each configuration. The guarded 79-feature forest gave 11,151 answers with 31 errors. Of its 3,042 additions above the original 40 ms run, six were wrong. The missing-input rule accounts for every addition here. An extended delay control repeated the drives with an extra 120 ms of delay independently applied to each available radio reading with probability 0.10. Two correct answers were preserved by the guarded forest that were absent on a single pass. This change does not support a general performance claim.

The strongest distinction is which warnings the model declines. The guarded forest refuses a top guess of normal or hidden shared error. Both current readings are required. This excludes outage cases. A true normal case may still be misclassified as a different cause. See the seven-class breakdown in topic 04. The model is an advisory classifier of simulated patterns. No field accuracy, source independence or human benefit is established.

## How to reproduce

Start inside the extracted **VerdictTrace_Simulation** directory. The first audit uses Python's standard library. The control test requires Node.js.

```sh
python3 deadline_review/audit.py
node deadline_review/ui_test.cjs
python3 extension/audit.py
python3 bias_study/run.py --audit
```

To regenerate the new study, use Linux with Python 3.12.16 and the versions in extension/requirements.txt. The initial package installation may require an internet connection. Leave assertions enabled. The output directory must be new.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r extension/requirements.txt
.venv/bin/python deadline_review/deadline.py reproduced
.venv/bin/python deadline_review/audit.py reproduced
.venv/bin/python deadline_review/compare.py reproduced
```

The script regenerates the development data from the earlier study, checks the fitted forest against the saved model, and tests all methods on fresh sessions. Two runs on the same Linux host produced matching files. Numerical libraries and other platforms can affect exact results. The table builder reads the saved study files and earlier HTML from the archive. To regenerate the HTML in an expendable copy of the extracted folder, run `python3 deadline_review/tables.py`.

## Find a number

- Topics 01–05 report the new equal-deadline trial, including matched coverage, tie sensitivity, by-label results and confusion matrices.
- Topic 06 reports the separate 240-drive timing experiment that gave 3,075 extra answers with seven wrong. It also covers the 288 previously signed examples.
- Topics 07–10 cover the witness ablations, indistinguishable pairs, retrospective replay, training comparisons and earlier transfer test.
- Topics 11–12 cover the urban broadcast checks and related research. Topics 13–26 retain the earlier model, observer, gate, recovery, vehicle message and recorded bus benchmarks. Some older tests use the same checkpoints repeatedly. Never add the denominators across studies.
- The [analysis plan](PLAN.md) gives the exact assumptions. [results/results.json](results/results.json) holds the complete metrics, uncertainty and forced confusion matrices. The four compressed CSVs contain one row per checkpoint per condition. Each model has a forced prediction, reliability and reason for each deadline. Count a prediction as definite only when the reason is `answered`. Review takes the definite 40 ms prediction first, then a definite 100 ms prediction, otherwise unknown. The tie column is for the ranking diagnostic only.
- Session IDs for the two fresh groups were checked against the prior 1,320 transfer and evidence study drives and the 200 mixed development drives. The tail condition intentionally repeats the same 240 test drives. No tuning used these predictions. Earlier studies were known when writing the new plan. The plan has no independent registration.
- External comparisons use earlier cached summaries. Raw VeReMi NextGen and GEM-CAN archives are excluded. See [the prior evidence guide](../bias_study/README.md) for optional source checks and [the earlier benchmark guide](../paper_review/README.md) for the older comparisons.
- The accompanying assessment is an internal critique. AI assisted with design, code, analysis and review. The authors must independently develop and verify the research contribution and check the target venue's authorship and disclosure rules before submission.
