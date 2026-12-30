# Reproduce the position and identity experiments

This local extension keeps the original simulation, classifier and earlier experiments unchanged. No hardware or network connection is required for the recorded-data checks. See [the results and conditional proof](NOTES.md) and [the interactive comparisons](VerdictTrace_Identity_Study.html). The review workspace is separate and optional.

## After external feedback

Read the [Gemini critique and additional vote comparison](REVIEW_RESULTS.md). This supplementary analysis uses the same 300 drives and two new noise conditions. The reviewer exercise in the separate review folder intentionally omits the findings.

## Inspect the results offline

Extract the ZIP and run these commands from VerdictTrace_Simulation with Python 3.12. Leave assertions enabled.

~~~sh
python3 association/audit.py
python3 association/check_parallel.py
python3 association/check_fresh.py
python3 association/test_position.py
python3 association/test_review.py
python3 association/review_check.py
python3 review/run_review.py --local
~~~

To inspect a recorded counterexample use either command below.

~~~sh
python3 association/audit.py persistent/avoided
python3 association/audit.py coupled/error
~~~

The same simulated drive at second 16 shows why changing which vehicle supplies the track changes the result. A true match is marked True, a measured mismatch False and an unavailable position None. The sign is +1 when both primary speeds exceed the reference by more than the margin, −1 in the opposite direction and zero otherwise. A rejected wrong explanation may leave the actual condition unresolved.

## Full simulation rebuild

The tested environment was Linux x86-64, Python 3.12.16, Eclipse SUMO 1.26.0, SimPy 4.1.1 and NumPy 2.3.5. Package installation uses a Python package index. The rebuild runs headlessly and writes only inside the new directory. Its raw inputs are generated from 1,500 fixed seeds. The original trained model is loaded without fitting.

~~~sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r sumo_study/requirements.txt
python association/rebuild.py repeat_position --jobs 4
~~~

Choose an unused target folder. The command generates motion, positions, channel observations, sender records and inherited reviews, recomputes all three experiments and compares all twelve output files against the archived bytes. A clean rerun in another Python environment on the same host matched all twelve. Different platforms can change floating-point results or compression. A separate-machine replication remains open.

The broader tests require the signed-evidence and model libraries in the older extension requirements.

~~~sh
python -m pip install -r extension/requirements.txt
for suite in tests validation extension bias_study sumo_study uncertainty association review
do
    python -m unittest discover -s "$suite" || exit 1
done
~~~

Run suites in separate processes because several earlier experiments use similarly named modules. The optional interface test uses Playwright and Chromium. Run python3 association/test_dashboard.py with CHROMIUM pointing to the executable. The offline viewer itself needs only a browser with JavaScript. The interface check covers 54 choices at each width and the boundary in the illustrative interval calculation.

## Study map

- PLAN.md describes the 1,000-drive single-lane experiment. Primary outputs are in results. The signals corridor uses synchronized lights. The adjacent variant removes the middle car while preserving the departure times.
- PARALLEL_PLAN.md describes the 200-drive follow-up. The parallel_results folder contains that separate experiment. The simulated track spacing is 3.6 m and each car stays on its road.
- EXCLUSION_PLAN.md fixes the 300-drive test of the conditional rule. Data are in fresh_results. The selected subset contains every checkpoint in a five-second block whose first longitudinal separation was at most 6 m. The subset definition remains fixed across conditions. The overstated condition changes the lateral readings only.
- All three batches reuse each underlying drive across link and observation conditions. They contain 1,680,000, 192,000 and 432,000 decision rows respectively. The independent motion unit is a drive. There are 180,000 unique checkpoints. Do not sum the repeated rows as independent observations.
- Every batch contains a compact decisions.csv.gz, an input and motion hash index in drives.csv, examples.json and a summary.json. Each method column contains one label or unknown. The truth field is for scoring only. The first summary uses condition/link/road/spacing. The latter two use condition/link/sample. The tables include correct or wrong inherited answers and separate wrong additions. Review and journal form the earlier controls. The prior column is the three-of-five speed rule with a 100 ms bound. Aligned uses longitudinal position. Two_axes adds lateral matching. One and three require that many supporting packets to independently exclude the other lane under the stated assumptions.
- generate.py and lanes.py build the SUMO runs and reuse the earlier link simulator. score_position.py, parallel.py and fresh.py generate paired conditions. position.py and exclude.py contain the rules. Their inputs exclude source IDs, true age, random switches and fault labels. The caller of exclude.for_review must explicitly supply a justified lower separation, fixed tracks, an independent target track and paired records. Without these premises, the default is the earlier journal decision. If the journal is unreliable as well, use only the original review.
- The small review folder prepares a separate implementation exercise. Its supplied fixtures were selected for inspection. The reviewer may use the local replay to test compatibility. It cannot measure accuracy independently. The experimental plans were local and are not public preregistrations. Review all AI-assisted material before any research submission.
