# VerdictTrace | Evidence reliability

30 December 2026. Local, simulation-only research extension. The public 6.1.1 release and earlier study files are unchanged. Nothing here controls a vehicle.

- [Status, ratings and results](VerdictTrace_Progress_Review.pdf) gives a printable eight-page review. The original engineering checklist stays at 96/100.
- [Evidence explorer](VerdictTrace_Evidence_Explorer.html) runs offline with JavaScript. Select an experiment, perturbation, link and road. Two fixed failure cases at the bottom use the follow-up batch.
- [Draft paper section](PAPER_SECTION.md) provides the research question, comparison, assumptions, conditional argument, a counterexample, results and limitations. The older report remains intact.
- [Main plan](PLAN.md) and [timing plan](WIDE_PLAN.md) were recorded locally before their respective batches. These are exploratory experiments. Neither plan was registered with an external service. Author review of AI-assisted text, code and experiments is still required.
- [Test transcript](verification.txt) records six Python suites. Previous updates counted 227 tests. The full run includes seven additional pre-existing protocol tests plus 26 new tests for a total of 260.

## Read and check without installing SUMO

Extract the archive. Use the VerdictTrace_Simulation folder as the working directory. Commands use Python 3.12 on Linux. Do not disable assertions. These commands use only the standard library.

~~~sh
python3 uncertainty/check.py
python3 uncertainty/check.py --case 612000 2 mixed busy
python3 uncertainty/check.py --case 616002 1 persistent busy
python3 uncertainty/check.py --case 616001 27 age_300 busy
python3 uncertainty/check.py --case 616044 54 mixed clear
~~~

The recount checks file digests, row identifiers, untouched definite answers, the earlier clean comparator and the count summaries including 140 class entries. It uses the archived simulator labels only for scoring. The case viewer recomputes the rule inputs and decisions for one checkpoint. Its first example is a normal case misread by the earlier method. The second is a normal drive wrongly attributed even by the wide rule. The third shows an old reference on a dual-drift drive. The fourth shows the single new three-of-five error in the mixed clear follow-up. Signs are +1 for both primary speeds above the reference by more than the margin, −1 for both below and 0 for no vote. A dot marks an unavailable age or speed.

## Regenerate the 360 drives

The simulation uses Eclipse SUMO 1.26.0, SimPy 4.1.1 and NumPy 2.3.5. Python 3.12.16 on Linux x86-64 was used for the archived runs. The simulator wheel must supply both sumo and netconvert. If the binaries are outside the environment's path, activate the environment first. These instructions install pinned packages from a Python package index. No vehicle data, hardware, login or web server is required to run the experiments.

~~~sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r sumo_study/requirements.txt
python uncertainty/test_uncertainty.py
python uncertainty/rerun.py fresh_uncertainty --jobs 4
~~~

Choose a new output directory. The rerun uses the existing trained forest and original SUMO sources, generates the two new batches and compares all ten output files byte for byte. This same-host check passed with the archived versions. Platform and compression differences may change bytes on another machine. Review the numeric summaries and case records if that occurs. The original release build and study are separate. The earlier [SUMO guide](../sumo_study/README.md) explains the traffic engine, warm-up, clock budgets and radio simulation.

To exercise all six Python suites, also install the extension requirements. Use a separate invocation per folder so the older experiments retain their own modules.

~~~sh
python -m pip install -r extension/requirements.txt
for suite in tests validation extension bias_study sumo_study uncertainty
do
    python -m unittest discover -s "$suite" || exit 1
done
~~~

The optional offline viewer rebuild uses python3 uncertainty/viewer.py. To test the interface, run python3 uncertainty/test_viewer.py with Playwright installed and CHROMIUM set to the Chromium executable. The viewer test checks 84 combinations at each of two widths, both case buttons, reset, errors and external requests. It is separate from the Python test total.

## Design and counts

The main batch has 120 signal drives beginning at seed 612000 and 120 express drives at 614000. The timing follow-up uses 60 drives per road starting at 616000 and 618000. For each drive the signal offset is zero on the signal corridor. The original express geometry stays fixed. Each drive contributes 120 checkpoints after warm-up. Each checkpoint is replayed across the listed conditions and two simulated links. Main analysis has 28,800 checkpoints × 10 conditions × 2 profiles = 576,000 rows. Timing analysis has 14,400 × 4 × 2 = 115,200 rows. Do not use 691,200 as the number of independent samples.

- results and wide each contain trace_hashes.txt, slots.csv.gz, initial.csv.gz, predictions.csv.gz and summary.json. The hashes identify the source motion arrays. Full trajectories and the five-second model inputs are regenerated by new_drives.py.
- Each slots.csv.gz row records a 100 ms tick, times in ms, speed values in integer millionths of a metre per second, scheduled emission and two possible radio receipt times. Negative timestamps mean unavailable. The reference columns a0, b0, a1, b1, a3 and b3 are alternatives used to construct a test condition. Only one value reaches a rule. The log is available offline.
- initial.csv.gz contains the earlier model results per checkpoint and profile. predictions.csv.gz has one row per road, seed, second, condition and link. Scoring uses truth after a rule outputs one label or unknown. Labels include normal, local acceleration drift, external acceleration drift, dual drift, altered sample cadence, outage and shared substitution.
- experiment.py builds nested random corruption streams. rules.py uses visible samples only. timing.py tests the newest three references against two or four discrete alignments. The effective bound is one-sided sample age with no arbitrary clock offsets.
- summary.json tables have keys condition/link/road. Count answers, errors and withheld checkpoints separately. The added, outage and shared objects count only newly answered cases relative to review. Rates without a denominator are null. Overlap compares previous with proposed in results, and proposed with wide in wide. The field previous_wrong in the latter refers to proposed. Bootstrap intervals in results use a fixed seed and 2,000 resamples of whole drives, stratified by road.
- Both primary profiles and every noise condition reuse the same drives. The timing experiment has separate seeds. The main comparison was mixed/busy/pooled. Secondary results are exploratory. A zero-error observation provides no general bound.

## Limits

Under a justified 100 ms age bound and occasional identity errors the revised rule performed well in the combined test. A 300 ms old reference breaks that age assumption. A persistently misidentified stream can fool either timing rule. When identity evidence is unsupported, compare with the journal-only alternative and withhold a speed-based explanation. When the journal is unreliable as well, withhold conclusions based on it.

The next independent checks are origin evidence, a human investigation study, external paired simulated streams with independently produced labels and a second-computer replay. One-host determinism and an internal score cannot substitute for those checks.
