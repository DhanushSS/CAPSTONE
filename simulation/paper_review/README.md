# VerdictTrace paper review and benchmarks

29 December 2026 | Private simulation study

Open **paper_review/VerdictTrace_Paper_Review.pdf** for the eight-page assessment. The subject of this assessment is **docs/VerdictTrace_Final_Report.pdf** and its supporting software. The earlier research review and engineering status are preserved in docs. No journal manuscript, human-review results or physical vehicle experiments are implied.

Open **paper_review/VerdictTrace_Benchmark_Tables.html** in a browser for the full comparison. It works offline. Only its optional literature links use the internet. The controls select a study or one of four classifier evaluation groups. Error means wrong answers divided by the number answered. Class F1 scores include forced guesses. A dash means the rate is undefined.

## Which result matters most?

A standard forest and logistic regression both make fewer errors under changed simulated conditions than the current five-second model. The gap depends heavily on which cases the models accept. The original five-second model and the forest both fail on the few shared-error cases they answer. Four identities can represent one underlying measurement. A source-aware vote can reduce mistakes but may also suppress answers to a large proportion of events. The receiver record is what allows an investigator to distinguish a requested hold from a confirmed stop.

These patterns support a focused study of evidence quality and abstention. The review scores are judgments for planning. They cannot predict a conference decision.

## Reproduce on a local computer

Extract the full archive. Start from the **VerdictTrace_Simulation** directory containing both the original README.md and the new paper_review directory. Use a fresh extraction for a full rerun, since the commands regenerate result files. The analysis ran under Python 3.12.16 on Linux. All new analysis is local. No network access is used by the experiments. The initial installation of the Python packages normally needs a connection.

### 1. Recount the stored predictions

Use Python with assertions enabled. These checks need only the standard library. On systems with the Python command named python or py, use that command in place of python3.

```sh
python3 paper_review/check_data.py
python3 paper_review/ties.py
python3 paper_review/tables.py .
```

The first script recounts 28,800 checkpoints, checks disjoint evaluation sessions and confusion matrices, and verifies the four cells of the forest comparison. The second checks how uniformly reordering ties at the 25% cutoff changes error counts. The third rebuilds the HTML from the saved results. The optional command `node paper_review/ui-test.cjs` exercises navigation with a document test double. It needs Node.js and no extra packages.

### 2. Rebuild the comparisons

On macOS or Linux use the following commands. On Windows create the environment with `py -3.12 -m venv .venv` and replace `.venv/bin/python` below with `.venv\Scripts\python.exe`.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r paper_review/requirements.txt
.venv/bin/python paper_review/compare.py .
.venv/bin/python paper_review/onset.py .
.venv/bin/python paper_review/check_data.py
.venv/bin/python paper_review/ties.py
.venv/bin/python paper_review/tables.py .
```

For the extended original test suite and signed example verification, install Node.js and run `.venv/bin/python check_release.py --all --require-node`. The recorded console output is in paper_review/verify.log. Absolute local paths have been shortened. The existing validation supplement has its own instructions in validation/START_HERE.md.

### 3. Inspect individual results

| File inside paper_review | What to inspect |
| --- | --- |
| protocol.md | Exploratory benchmark settings fixed before generating the 160 extra test sessions. Keep this file byte-for-byte unchanged for the protocol check. |
| compare.py | Two stored VerdictTrace trees, a class-frequency baseline, logistic regression, one decision tree and two random forests. The original 80 training and 40 calibration sessions are separate from evaluation. |
| additional.json | Four groups, model counts, forced confusion matrices, paired bootstrap differences and observer analysis. Rows in each matrix are true labels. Columns are predictions. Both axes use label_order. |
| predictions.jsonl.gz | One JSON row per checkpoint with split, pseudonymous drive, second, truth, eligibility, tie order and each model's prediction and estimated reliability. |
| diagnostic.md and recount.json | Post hoc disagreement analysis and class counts. The four disjoint cells show both models answering, each alone and neither answering. |
| ties.py and ties.json | Post hoc analysis of the 25% ranking. The hypergeometric interval measures only random ordering among equally ranked observations at the cutoff. |
| onset-plan.md, onset.py and onset.json | Matched timing experiment. The five history settings reuse 2,000 clips. Missing risk for a group with no answers is stored as null. |
| tables.py and ui-test.cjs | Offline HTML generator and control checks. |
| MANIFEST.sha256 | File checksums for the supplemental files except the manifest itself. No external signature is claimed for these new analyses. |

## Interpretation and limitations

- The 40+40 original evaluation sessions and 80+80 new sessions are from one simulator family. Each has 120 checkpoints. The original results were known before this audit. There was no independent preregistration. New seeds test repeatability in the same family.
- A 0.80 threshold applies to estimated class and score-bin reliability. A bin needs at least 20 calibration examples. Both channels must be present. The separate 25% diagnostic selects the most reliable eligible quarter of all cases per model, allowing the sets to differ.
- Paired percentile intervals use 2,000 resamples of entire drives. Each paired observer resample keeps both labels and axes together. The intervals condition on the estimated models and calibration, including the selected cases for the equal-coverage comparison. There is no multiple-comparison correction. This is exploratory evidence.
- The observer summary uses signed records for 360 pairs from 180 drive groups and excludes the 213 previously selected hard pairs. A balanced pair requires two correct answers to count as resolved. A shared final observation in opposite worlds can force a 50% error rate by design. This control estimates no road frequency.
- The seven-way classifier and observer votes are advisory. The original decision rule is unchanged. No real vehicle or connected infrastructure is involved.
- VeReMi NextGen and GEM-CAN numbers refer to earlier project results. Saved aggregates and replay files are included. The raw third-party archives are not redistributed. The same-vehicle comparison uses a covered subset and additional simulator state. It cannot validate the full seven-class task. The published comparisons are literature context only.
- AI contributed to code, analysis and review. Participating authors must independently check the evidence, develop their own argument and follow their venue's disclosure policy. The PDF is an internal assessment.
