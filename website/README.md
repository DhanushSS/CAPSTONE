# VerdictTrace website

[Hosted comparison](https://verdicttrace-lab.dhanush-0427.chatgpt.site/#benchmarks) · [Record reliability](../simulation/START_RELIABILITY.md) · [Five detection targets](../simulation/START_TARGETS.md) · [Original signed study](../simulation/START_SINGLE_LAB.md)

The hosted site is private to the owner. This folder contains the full static site, including the interactive charts, downloadable experiments, recorded cases, evidence verifier and research library. You can run it locally without signing in.

## Run locally

From the root of your CAPSTONE checkout, run the following command with Python 3.

```sh
python3 -m http.server 48179 --bind 127.0.0.1 --directory website/dist
```

Open [http://127.0.0.1:48179/](http://127.0.0.1:48179/). Use Ctrl+C in the terminal to stop the server. The website loads JSON over HTTP. To skip the server, download the [standalone study dashboard](../reports/VerdictTrace_Single_Lab.html) and open that HTML file instead.

## Explore the experiment

- **Signals.** Switch between CAN and V2X, select a line and drag across the six-second window. The blue curves show smoothed trends for 52 copied-reading cases with at least 35 paired CAN samples and 18 paired V2X samples. The display orders them by shape, offsets them vertically and uses a Gaussian smoother with a 310 ms standard deviation. The orange trace uses the original sample times and values.
- **Recording time.** At [Benchmarks](http://127.0.0.1:48179/#benchmarks) select one of seven recording conditions and either confirmation run. Compare four F1 scores, copied-reading false flags, review events and case openings. The [reports and replay kits](http://127.0.0.1:48179/#study) include the development groups and full simulation data.
- **Original benchmarks.** Select a condition to compare all three rules. The eight conditions reuse 6,000 underlying simulated windows. The rare-event calculations are projections.
- **Cases.** Compare cases 5 and 13, then reveal the simulator labels. Use the GhostTrace section to check the selected event and both signed chains. The 500 case views cover 200 underlying windows. Both witnesses ran on one laptop, so the bundled checkpoints establish internal consistency only.
- **AI review.** Inspect the recorded lookup requests and all 14 corrections. The model was evaluated on which evidence it requested first. It cannot change the verdict.
- **Research.** Filter the 155 sources by topic or search by title, author and year. The site works locally. External paper links require internet access.

## Verify or refresh the snapshot

The browser needs only the files in [dist](dist/). Use Python 3.12 from the repository root. For the two record studies, the standard library is sufficient.

```sh
python3.12 website/tools/sync_validation.py --check
```

The [record study script](tools/sync_validation.py) checks 95 replay inputs and 10 source tables against the study manifests. It reconstructs the displayed F1 values from counts, checks the target decisions and compares all eight downloads and the chart data. The two replay kits contain the code and data for the respective reports. Their study guides link to the full replay commands.

For the original signed study, run the following checks.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r simulation/requirements-signed.txt
.venv/bin/python website/tools/sync.py --check
```

The [sync script](tools/sync.py) reads the [study release](../reports/), [results](../simulation/verdicttrace/paired/results/single/) and [research index](../simulation/docs/research/VerdictTrace_Evidence_Index.html). It verifies the release checksums, 1,002 receipt signatures and linked checkpoints before comparing the website data. Omit `--check` to regenerate changed data files. If the study changes, review the explanations and case references in `index.html`, `app.js` and `plots.js` as well.

Publishing this directory to GitHub does not change access to the hosted site. The [Inter](dist/media/inter-license.txt) and [Newsreader](dist/media/newsreader-license.txt) font licenses travel with the site. See [project rights](../RIGHTS.md) for the remaining materials.
