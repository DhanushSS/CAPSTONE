# VerdictTrace validation supplement

29 December 2026 · Local simulation only

This distribution includes the complete previous project and an additional validation folder. The original simulation, signed results and engineering estimate remain unchanged. No GitHub changes or participant outreach were made.

## What the new checks found

Two exploratory analyses used the previously examined urban Validation archives from [VeReMi NextGen v1](https://zenodo.org/records/19665762), by Hermann et al. The [per-receiver file structure](https://veremi-dataset.github.io/veremi-nextgen) and [field definitions](https://github.com/VeReMi-dataset/VeReMi-NextGen/blob/main/Documentation/README.md) let us look for the same simulated actor in different records. The preselected criteria are in PLAN.md, the code in pair_audit.py and all results in paired_results.json. The raw archives stay outside the package.

Each scenario contains 114,944 receptions of 29,521 broadcast keys. The scenarios share keys. Do not add their counts as independent observations.

| Evidence | Feigned braking | Sudden stop |
| --- | ---: | ---: |
| Broadcasts received by at least three loggers | 18,435 | 18,435 |
| Of those, copies with identical sender speed and acceleration | 18,435 | 18,233 |
| Excluded groups with conflicting sender states or labels | 0 | 235 |
| Eligible unique broadcasts | 29,521 | 29,286 |
| Same-vehicle self-state found within the preceding 100 ms | 13,441 | 13,301 |
| Coverage among eligible broadcasts | 45.53% | 45.42% |
| Labelled positives flagged among matched pairs | 628 / 927 | 1,460 / 1,524 |
| False flags among matched negatives | 0 / 12,514 | 1 / 11,777 |
| Unmatched positives | 1,044 | 1,492 |
| Unmatched negatives | 15,036 | 14,493 |

**Interpretation.** Three receivers logging the same message still share one broadcast origin. Matching uses the sender's own receiver-side state at or before its send time. It never pairs the two different actors in one received message. The diagnostic only checks whether speed differs by more than 2 m/s or acceleration by more than 2 m/s². With the wrong-vehicle control, false flags among matched negatives rose to 49.74% and 49.07%. That control also had fewer matches, so it is a diagnostic rather than a paired estimate of effect.

The matched positive rates apply only to the covered subset. They cannot be compared directly to the original detector's per-reception recall. The two tasks, required inputs and denominators differ. These are retrospective measurements. They provide no evidence that the gate had access to the other vehicle's internal state in real time.

**Remaining scientific limits.** The logs identify repeated messages, not independent measurement errors. The two views are from the same simulator and may share noise. The publisher supplies binary misbehavior labels, not all seven VerdictTrace causes or a synchronized local CAN measurement. To close these two research gaps, seek an independent simulated source with sensor provenance, same-actor local and remote measurements, synchronized clocks and externally defined cause labels. Preserve the existing model and test it without tuning on the new data.

## Reviewer exercise

Only the standalone VerdictTrace_Reviewer.html is intended for a volunteer. Keep the complete ZIP with the organizer. The reviewer form contains ten traces, no answer key and no connection to an external service. It compares raw events with a formatted timeline. The responses do not evaluate the complete cause investigator.

1. Invite independent volunteers who have not rehearsed these cases. Participation is optional. Explain how responses will be used before collecting them. Do not include names, contact details or account credentials.
2. Have each volunteer open a local copy in a browser, review the participation information, and complete one session without assistance. They can close the tab to stop. Only the volunteer can download and choose to return a JSON file.
3. Store approved response files in a separate private folder. From the extracted project root, run the following with actual response paths.

```sh
python3 validation/review.py --responses first.json second.json
```

Random assignment determines which of two complementary presentation orders a session receives. Each volunteer sees five traces per format with one example of each outcome per format. Check the number of people in each assignment group. The script refuses incomplete records, unexpected fields and repeated session identifiers. A repeated person can still start another session. Keep one response per volunteer. Count participants separately from individual trials.

Report correct classifications, correctly preserved unknowns and median response times by format. Timing measures time on screen, including any interruptions. This is a pilot. A few volunteers can identify usability problems but cannot establish general benefit. No human results are included in this package.

## Second computer

A Mac, Windows or Linux computer running Python can perform the second check without vehicle hardware. The machine running the initial experiment used Linux, Python 3.12.16 and cryptography 50.0.0. Its comparison receipt is original_machine.json. Run the following from the extracted project root on another computer.

**macOS or Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-signed.txt
.venv/bin/python validation/machine.py --out second-run.json
```

**Windows PowerShell**

```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-signed.txt
.venv\Scripts\python.exe validation\machine.py --out second-run.json
```

Installation can require internet access. The check itself is offline. It verifies the signed example, builds and verifies a new run, and compares the 9,600-prediction CSV with the original SHA-256 digest. A successful run writes a small JSON summary with OS family, architecture, Python version, fresh public key, elapsed compute time and UTC timestamp. It excludes usernames and computer names. Record separately who witnessed the separate-machine run and whether both replays passed. A different key or operating system alone is insufficient evidence of a second computer.

## Verification for the organizer

From the extracted project root, run these checks. The first two require only Python's standard library. The Node check uses a minimal simulated document and does not assess actual browser layout.

```sh
python3 validation/test_validation.py
python3 validation/review.py
node validation/test_form.cjs
```

For the optional data replay, place the original InTAS_urban_2_feignedBraking.zip and InTAS_urban_2_suddenStop.zip in data/raw. Run the following command to verify their digests and compare recomputed counts against both saved results.

```sh
python3 validation/pair_audit.py --data data/raw
```

The seven supplement unit tests, two reviewer presentation orders, archive rerun and first-machine verification passed. No actual user or second computer was simulated to claim completion.
