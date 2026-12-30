# VerdictTrace · Independent observer results

**29 December 2026 — local simulation only**

Four separately measured observations helped distinguish the two stories behind identical local and radio histories. Repeating one bad measurement under four signatures produced wrong majorities. Keep the original cautious policy unchanged. Use the votes as evidence for review.

[Status dashboard](status.html) · [Recorded plan](observer-plan.md) · [Study data](../observer_reference/summary.json) · [Full comparison CSV](../observer_reference/observations.csv) · [Architecture](current-architecture.mmd)

## What changed

The [history study](history-study.md) found 213 disputed pairs. Each pair contains a genuine maneuver that a local tracker misses and a misleading report of the same maneuver. The original input streams are identical. Any fixed decision using only those inputs must agree across both worlds. Repeating the same observation adds no independent information.

This study gives each virtual observer a separate pair of noisy speed or heading readings at 800 and 1,000 ms. The observer infers deceleration or yaw rate from the change over 0.2 s. Thresholds are 2.25 m/s² and 3 degrees/s. Measurements come from simulated motion. No labels enter the vote counter. Matching noise draws are shared across paired worlds. Each identity signs its binary claim. The outer signed receipt covers the recorded readings, arrivals, decisions and answer record. A member signature alone does not prove its measurement was correct.

The [plan](observer-plan.md) was recorded in local commit `247dbcb`. The experiment implementation was committed as `8891049` before evaluating the study seeds. Each fresh seed uses 60 drive groups, two motion types, paired worlds, and gaps of 100 or 200 ms. Each group uses one gap per axis, reversing the axis assignment in alternating six-group blocks within each noise profile. The first seed is the main comparison. The two repeats use the same simulator. The earlier 213 pairs were reselected only after verifying and reconstructing the relevant signed history groups.

All 1,146 warning scenarios were evaluated under eight conditions, producing 9,168 comparisons and 33,234 signed observer claims. These are related observations. They are not separate road incidents.

## What counted as success

An observer deciding that the maneuver occurred supports the warning. A three-vote majority supporting a genuine warning or opposing a misleading warning is correct. A pair counts as resolved only if **both** answers are correct. Split votes or fewer than three eligible sources leave a warning unanswered. The vote counter accepts eligible arrivals through 1,040 ms. It checks signatures, event and time, rejects repeats and excludes a member with contradictory votes. A second rule counts each trusted source once and excludes contradictory claims assigned to one source.

The independent fresh run at seed 731041 resolved **113 of 120 pairs (94.2%)**. Resampling 60 drive groups with replacement 2,000 times gave a descriptive 95% interval of 89.2%–98.3%. Across 240 warnings it returned 234 decisions, with 233 correct, one incorrect and six unanswered. This is 97.5% coverage and one error among the 234 answers. None of these figures measures whole-system accuracy in traffic.

| Condition in the first run | Pairs resolved / 120 | Wrong answers / 240 | No answer / 240 | Hypothetical genuine stops | Hypothetical misleading stops |
| --- | ---: | ---: | ---: | ---: | ---: |
| Four independent readings | 113 | 1 | 6 | 0 | 79 |
| One missing | 101 | 0 | 20 | 0 | 77 |
| Two missing | 0 | 0 | 240 | 0 | 0 |
| Two late | 0 | 0 | 240 | 0 | 0 |
| Severe noise | 73 | 13 | 37 | 5 | 65 |
| One known source | 0 | 0 | 240 | 0 | 0 |
| Three copies and one independent | 0 | 0 | 240 | 0 | 0 |
| One hidden source | 0 | 120 | 0 | 6 | 6 |

The table counts distinct registered sources. The plain identity vote made 120 wrong decisions under each known shared-source condition. The origin check avoided those decisions by abstaining on **all** 240 warnings. When the source registry falsely reported four separate origins, the check could no longer detect dependence. The test establishes a limitation of the registry assumption.

## Did the result repeat?

| Run | Resolved pairs | Wrong / answered | Additional genuine stops | Additional misleading stops |
| --- | ---: | ---: | ---: | ---: |
| Primary 731041 | 113/120 | 1/234 | 0 | 79 |
| Repeat 731042 | 113/120 | 1/234 | 1 | 80 |
| Repeat 731043 | 112/120 | 1/233 | 0 | 78 |
| Earlier selected cases 612031 | 200/213 | 2/415 | 2 | 139 |

This comparison uses independent readings only. The last row is retrospective. It evaluates selected hard cases and does not add another independent test population.

The original gate allowed these matched cases and marked them for review. A hypothetical alternative requested holds only for reviewed passes with opposing votes. In the first run it requested 117 misleading holds and the simulated receiver evidence confirmed 79 stops. The original policy delivered 60 misleading warnings on time and the alternative delivered 20. The difference between 79 confirmed stops and 40 prevented timely arrivals arises from cases otherwise late or lost. Both policies left 20 outcomes unknown per label. In repeat 731042, one genuine warning would also have been held. In the original path it would have arrived late.

The primary condition improved misleading stops in all three fresh runs. The experiment failed both the no-extra-genuine-requests check and the hidden-dependence check. The original gate remains unchanged. No vote can call a physical controller.

## Demonstrate a specific pair

Open the earlier history viewer to see the same input traces. In the new experiment, drive 1 of the historical set is recorded in [group 0182](../observer_reference/records/0182.json). The [answer record](../observer_reference/records/0242.json) is separate.

| Historical braking case | A | B | C | D | Independent verdict |
| --- | ---: | ---: | ---: | ---: | --- |
| Genuine | 5.73 | 5.13 | 6.13 | 5.70 | Support |
| Misleading | 0.25 | −0.35 | 0.65 | 0.22 | Oppose |

Rates are in m/s². Both originally arrived at 1,046 ms. In the hypothetical comparison the genuine warning still arrives, and the misleading one stops at 1,041 ms. Switching to the hidden-dependence condition shows why this example does not justify automatic intervention.

## Reproduce locally

Run inside the extracted folder with Python 3.10 or later. The status and saved-results commands need only the standard library.

```sh
python3 project_status.py
python3 observer_study.py
```

For signed comparisons use an isolated environment and the existing pinned library. On Windows the corresponding commands use `py` and `.venv\Scripts\python.exe`.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-signed.txt
.venv/bin/python observer_study.py --verify-example
.venv/bin/python observer_study.py --pair 35844639068594f4889aa606
.venv/bin/python observer_study.py --pair 35844639068594f4889aa606 --condition hidden
.venv/bin/python observer_study.py --run --groups 2 --seed 17 --out runs/observer-demo
.venv/bin/python -m unittest discover -s tests
node tests/status-ui.cjs
```

Keep the printed receipt pin and public key separately. To verify the small run use `observer_study.py --verify runs/observer-demo --pin PIN --key KEY` with that environment's interpreter. Running `--run` without a seed or group count repeats the full design with fresh signing keys. The case inspector verifies the outer receipt. Full verification also replays every simulated reading, member signature, vote, comparison, summary and CSV row. The pins packaged with the code assume trust in the distribution. Simulated observers and evidence copies still live on one computer.

## Estimate and remaining work

The [original project checklist](review-checklist.md) sets the weights. The [point breakdown](progress.json) is a manual engineering assessment. The status command checks the score arithmetic and presence of evidence, but it does not award credit automatically. The earlier 21 points covered only the original replay. The two public data adapters and independent calibrated baselines fill the remaining four demonstration points. Subsequent engineering results make up the rest. The observer comparison adds two fleet points to the pre-study estimate of 63.

The 35 open points are 7 for attribution and calibration, 3 for fleet corroboration, 8 for evidence storage, 2 for broader simulations, 5 for investigation and interface evaluation, 8 for independent testing and profiling, and 2 for reproducibility. No university grade or completion certificate is implied.

The next engineering milestone is a separate local evidence process with durable keys and a restart-and-recovery test. Keep the witness store distinct from the four simulated measurement sources. The first preserves evidence. The latter provide observations. A human rehearsal and compliance with the private repository requirement remain separate review tasks.
