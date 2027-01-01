# VerdictTrace website

[Open the hosted website](https://verdicttrace-lab.dhanush-0427.chatgpt.site) · [Read the study](../simulation/START_SINGLE_LAB.md) · [Download the replay kit](../reports/VerdictTrace_Single_Lab.zip)

The hosted site is private to the owner. This folder contains the full static site, including the charts, recorded cases, evidence verifier and research library. A local copy needs no account, API key, model download or vehicle hardware.

## Run locally

From the root of your CAPSTONE checkout, run the following command with Python 3.

```sh
python3 -m http.server 48179 --bind 127.0.0.1 --directory website/dist
```

Open [http://127.0.0.1:48179/](http://127.0.0.1:48179/). Use Ctrl+C in the terminal to stop the server. The website loads JSON over HTTP. To skip the server, download the [standalone study dashboard](../reports/VerdictTrace_Single_Lab.html) and open that HTML file instead.

## Explore the experiment

- **Signals.** Switch between CAN and V2X, select a line and drag across the six-second window. The blue curves show smoothed trends for 52 copied-reading cases with at least 35 paired CAN samples and 18 paired V2X samples. The display orders them by shape, offsets them vertically and uses a Gaussian smoother with a 310 ms standard deviation. The orange trace uses the original sample times and values.
- **Benchmarks.** Select a condition to compare all three rules. The eight conditions reuse 6,000 underlying simulated windows. The rare-event calculations are projections.
- **Cases.** Compare cases 5 and 13, then reveal the simulator labels. Use the GhostTrace section to check the selected event and both signed chains. The 500 case views cover 200 underlying windows. Both witnesses ran on one laptop, so the bundled checkpoints establish internal consistency only.
- **AI review.** Inspect the recorded lookup requests and all 14 corrections. The model was evaluated on which evidence it requested first. It cannot change the verdict.
- **Research.** Filter the 155 sources by topic or search by title, author and year. The site works locally. External paper links require internet access.

## Verify or refresh the snapshot

The browser needs only the files in [dist](dist/). To check them against the archived run, use Python 3.12 from the repository root.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r simulation/requirements-signed.txt
.venv/bin/python website/tools/sync.py --check
```

The [sync script](tools/sync.py) reads the [study release](../reports/), [results](../simulation/verdicttrace/paired/results/single/) and [research index](../simulation/docs/research/VerdictTrace_Evidence_Index.html). It verifies the release checksums, 1,002 receipt signatures and linked checkpoints before comparing the website data. Omit `--check` to regenerate changed data files. If the study changes, review the explanations and case references in `index.html`, `app.js` and `plots.js` as well.

Publishing this directory to GitHub does not change access to the hosted site. The [Inter](dist/media/inter-license.txt) and [Newsreader](dist/media/newsreader-license.txt) font licenses travel with the site. See [project rights](../RIGHTS.md) for the remaining materials.
