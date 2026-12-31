# When does auxiliary speed help identify the wrong vehicle?

[Main results and failure cases](FINDINGS.md) · [Method and verification](METHODS.md) · [Why similar speeds matter](SEPARATION.md) · [Earlier comparisons](CONTEXT.md) · [Sources](SOURCES.md) · [Offline viewer](VerdictTrace_Benchmark_Explorer.html)

The gradual-drift assumption yielded 286 additional correct flags in 400 simulated drives. Allowing one sudden bias change yielded 88 additional correct flags on a separate set of 200 drives with one jump. **Two sudden changes produced 347 new false flags.** This is an offline study. It leaves the original vehicle gate unchanged.

Download the HTML file and open it locally. Select the traffic pattern and experiment to compare correct flags, missed checks and false flags. The slider replays a choice of nine assumed drift limits using the aggregate tables. It never sends observations to a server.

## Reproduce the study from simulation source

Start with a clean checkout of this repository on Linux. Use an empty location outside the checkout for the generated data. The study was tested with CPython 3.12.16 and pinned dependencies. Install packages in an isolated environment. The environment must be active so the simulator binary is available on PATH. Leave assertions enabled.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r studies/bias/requirements.txt
python -B studies/restore.py
(cd studies/bias && python -B -m unittest test_models)
python -B studies/bias/reproduce.py ../verdicttrace-run --jobs 4
```

The restoration step verifies and restores the earlier studies' inputs. The new runner generates 400 primary drives, 100 similar-speed drives, 200 fresh confirmation drives and 200 historical repeats. It rebuilds all outcomes including per-drive results, per-check decisions and graph certificates in the new directory. It compares the eight committed files in [results](results) byte for byte. A different simulator build or numerical environment may change exact output.

To include the additional motion diagnostic, add `--motion /path/to/archives` to the last command. Use a new output directory for each run. The two required archive names, digests and citation are in [SOURCES.md](SOURCES.md). That option checks two more tables in [public_motion](public_motion). The separate motion archives are unnecessary for the core study.

The public checkout supplies generators and aggregates. The comparison with the historical 1,100-drive seed and fingerprint ledger was performed in the original analysis. The public runner verifies uniqueness across the 700 fresh records it generates. Neither the earlier ledger nor the individual streams are required as downloads for this experiment.

After the main reconstruction, the [optional speed-gap analysis](SEPARATION.md) reweights the main results to match the similar-speed challenge. Run `python -B studies/bias/separation.py ../verdicttrace-run ../verdicttrace-gaps` to reproduce both supplementary tables.

## Where to check each claim

| Question | Files |
| --- | --- |
| Which comparisons were planned? | [Initial design](PLAN.md) and [follow-up after a failure](RESET_PLAN.md) |
| How are speeds, bias and paired decisions calculated? | [Intervals](drift.py), [controlled perturbations](series.py), [scoring](run.py) and [jump enumeration](reset.py) |
| How large were the gains? | [Paired differences](results/paired.csv), [full method scores](results/rates.csv) and [jump study](results/reset.csv) |
| Does the result depend on the rate assumption? | [Sensitivity sweep](results/rate_sensitivity.csv) |
| Can the speed bounds be checked another way? | [Difference graph](proofs.py), [linear programs](validate_lp.py), [evidence counts](results/certificate_counts.json) and [jump audit](results/reset_audit.json) |
| What changes on published simulated motion? | [Transfer procedure](transfer.py) and [outcomes](public_motion/transfer.csv) |

To build the offline viewer from the committed tables, run `python -B studies/bias/viewer.py ../verdicttrace-viewer.html` from the repository root. Use a new file path. To check the saved certificates after reconstruction, run `(cd ../verdicttrace-run && python -B proofs.py results --verify-only)` from the same root.
