# Supplemental validation protocol

This local supplement leaves the signed 6.1.1 experiments and the 96-point assessment unchanged. It uses the previously examined VeReMi NextGen urban Validation partitions, separately. No tuning, model training or new holdout claim.

## Origin check

Group recipients by original simulated sender, message ID and nanosecond send time within one scenario. Count distinct receiver logs per unique broadcast. Report how many broadcasts reach at least three different recipients and how often the sender speed and acceleration agree exactly across copies. Duplicating a report does not create a new observation. These externally supplied identifiers establish duplicated origins in the simulation. Distinct keys cannot establish independence of errors.

## Pair check

Compare each unique transmitted state with the most recent receiver-side state for the SAME simulated vehicle in its own file, at or before transmission. Require a maximum age of 100 ms in the main analysis, and report 40 and 200 ms as sensitivity checks. Never pair two different vehicles merely because they appear in a single message. Never use a future sample. Drop inconsistent state or label duplicates, reporting any drops. Treat the filename stem as the vehicle ID in line with the per-receiver file layout. Show coverage for both labels to expose selection bias.

Define a preselected discrepancy as an absolute speed difference greater than 2 m/s or an absolute acceleration difference greater than 2 m/s². Score that simple diagnostic at broadcast level against the supplied binary label only after forming pairs. For a negative control rotate the eligible vehicle identifiers in lexical order and repeat the same age-bounded join. This is an exploratory data check. It does not establish independent instrument errors, synchronized CAN observations or the seven causal classes. No missing labels may be invented.

## Source and reuse

- [Original simulation dataset and version](https://zenodo.org/records/19665762) by Hermann et al., VeReMi NextGen v1, CC BY 4.0.
- [Per-receiver file layout](https://veremi-dataset.github.io/veremi-nextgen) under Dataset Structure.
- [Field definitions](https://github.com/VeReMi-dataset/VeReMi-NextGen/blob/main/Documentation/README.md) under Message Format and Field Descriptions.

Only aggregate statistics and scripts are distributed. The two Validation variants share broadcast keys. Do not pool their counts as independent trials. No hardware, account access or online service is required for this study.
