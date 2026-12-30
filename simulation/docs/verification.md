# Simulation verification record

29 December 2026 · Local validation on one Linux x86-64 host

The export includes a new simulation lab, its signed example, previous local studies and supporting research notes. The older public 6.1.1 snapshot was left unchanged.

## Executed checks

| Check | Evidence observed |
| --- | --- |
| Python 3.12.16, cryptography 50.0.0 | 169 tests passed with signature support enabled. |
| Python 3.13.5, cryptography 43.0.0 | 169 tests passed, with ResourceWarning treated as an error. The full example regenerated exactly. This was a compatibility check on the same machine. Use the pinned version for setup. |
| Clean extraction of the code and study files | check_release.py --all --fresh --require-node --raw with the external data directory supplied separately completed successfully. |
| Fresh run | New signing identity, successful independent replay, identical prediction CSV and matching experiment counts. |
| Original studies | Rehearsal, signed simulation, history and observer replay succeeded. Negative controls and unsuccessful experimental rules remained in the results. |
| Offline JavaScript | Five Node 24.24.0 scripts exercised the review controls with a document test double, including 288 current windows, 2,604 cited fields, 12 parameter combinations and a ten-trace exercise. |
| External summaries | Reprocessed the four local VeReMi archives. Both urban result files matched the saved canonical values. Original archives are excluded from this ZIP. |

These are software and data checks. The interaction checks did not inspect actual browser layout. No participants were recruited and no separate computer or vehicle was used.

## Run the checks

Use the setup in the root README.md and run `python3 check_release.py --all --fresh --require-node`. Omit --require-node if Node is unavailable. Add `--raw data/raw` when you have the original dataset archives. The saved simulation and the verification of its signed records need no third-party logs.

For a fast, narrow check, run `python3 verdicttrace_lab.py --ask report`. This validates the chain, projects only the investigator fields and displays the opening case. A full replay also recomputes model fitting, independent controls, derived reports and the viewer.

## Reference identifiers

The following are comparison values for the included example. They have evidentiary value only if preserved separately from a potentially changed package.

```text
count  290
key    27d643ea35dcdf263dc9d0d4fa0bd26596f99aa10e9b766fe07812247da80a1a
tip    59ad77692e708db313a80615d6349169f30c86c814e997dea896bfbe346f73b7
```

SHA-256 digests for the saved outputs follow.

```text
366ce350ca631fc04027c1b230ed82f05bfab12e5c71c21cd813ed9e9827b98f  simulation_reference/anchor.json
19d52ae697fd6428e27a8bcf3ee203ba32a4f165a7c2c8403886e47ed0f4da80  simulation_reference/lab.html
c8f864c35d7a86da2fe0fabcdfdd9531e1ff1e15438618ebe5552fba9cfeac76  simulation_reference/receipts.json
c6feff0d722ca1787223a62bb154d8025cbdb141d892508426c65a0e836bae6a  simulation_reference/records.json
d5fea2d4e3b524bcd524caa32fce03948d80accddeee1580720ae02f1a2b98df  simulation_reference/reports.json
7603c8614525f623d6582c473b096a5afefb35b8d386e6e72ed6423c5805b008  simulation_reference/summary.json
2d3787e01f59870422c4395fe7bc20f0296458cbb6b71c76e1571a861f8c1060  simulation_reference/windows.csv
174e5b9b19964cbfef9e8b4f16339e6f2f7d9978dbfed3737029003fb9a315d7  results/urban_holdout.json
6f7c74580f56db0270dabbbac9bb45fe1d53645c966947dc0a0268fbf77cecce  results/urban_pairs.json
12b57065a0e0ca6a604c6444100762fca9925359840470db6926dc5f6b844d69  docs/VerdictTrace_Final_Report.pdf
```
