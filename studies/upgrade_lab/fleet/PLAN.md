# Fleet evidence follow-up

This plan follows inspection of the original local models. The publisher splits have been used before. No claim of an independent replication.

* Use the previous joint_spread model and exact highway fitting and validation protocol. Reconcile with the earlier stored reception-level scores.
* Compare immediate local alerts with the strongest earlier local score and with reports from at least two other receiver files. A naive vote permits the same broadcast twice. The primary fleet rule also requires two distinct older send times for one temporary alias. An augmented condition uses both the local history and the distinct-source peer score. The standalone baseline continues when a quorum is unavailable.
* No raw messages or model weights exchanged by the simulated voting rule. Use only the receiver token, temporary alias, time and confidence. Require strictly earlier broadcasts and evidence received within the prior five seconds. Model fixed relay delays of 200 ms and 1,000 ms with no feedback. No future votes.
* Retain the old threshold for immediate alerts. Calibrate each optional additional alert stream on highway validation only to maximize mean F1 while keeping each validation false-positive rate at most 1% and the new evidence cutoff at least the original. Report both same-cutoff diagnostics and calibrated outcomes.
* Use original, position-only and joint perturbations on both highway and urban Test scenarios. Report F1, false flags, misses and broadcast-weighted scores. Check the incremental value against local memory. All actions are in offline replay. No claim about Byzantine tolerance, physical independence, real delivery or field performance.

## Follow-up after seeing the validation cutoffs

The validation sweep disabled additional alerts when thresholding past evidence on its own. Keep the first run unchanged. Try requiring a local score as well. A high past score qualifies an observation for a lower local cutoff. First hold the default local cutoff constant, then allow the no-support cutoff to increase. Tune only on highway validation at the same 1% limit per condition. Include every policy and all four scenarios. This follow-up is exploratory.
