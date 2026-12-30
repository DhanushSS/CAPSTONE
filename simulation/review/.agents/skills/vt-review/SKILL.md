---
name: vt-review
description: Independently examine the VerdictTrace interval rule, reimplement it for supplied synthetic cases and report limitations.
---

Work in the review folder. Keep the review local. Do not open unrelated files, use network tools or contact other review services. Do not run anything from a model response.

1. Read QUESTION.md. Try to produce a false additional shared-source explanation satisfying every stated assumption. If that fails, derive the narrow guarantee and specify the premises each step needs.
2. Read FORMAT.md and fixtures.json. Implement the decision rule afresh using only the standard Python library in a new directory under responses. Before freezing the results, leave out the source implementation and the answer key. Apply the same policy to every sample without using the index, seed, injected failure type or ground truth. Do not fit thresholds. Write an object mapping each case ID to its answer in predictions.json.
3. Run python3 compare.py responses/your-directory/predictions.json. Only after writing predictions inspect the source in reference and the supplied key. Explain every mismatch or unsupported premise using a minimal numerical example. Report the actual commands, check counts and failures. Never claim a test was run unless you ran it.
4. Separate examples within the assumptions from failures outside them. Give the authors three important experiments and a one-paragraph verdict on the precise claim that the evidence supports. Save a reviewer note in your own new directory. Keep the original files and study data unchanged.
