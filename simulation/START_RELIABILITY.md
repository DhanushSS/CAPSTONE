# VerdictTrace · Record reliability and analyst review

[Explore the interactive report](../reports/VerdictTrace_Reliability.html) · [Read the protocol](verdicttrace/paired/RELIABILITY_PROTOCOL.md) · [Download all results](verdicttrace/paired/results/reliability/overall.csv) · [Check the five targets](verdicttrace/paired/results/reliability/gates.csv)

**Keep the quality check as an advisory detector.** It recovered many missed events when the record was captured too late, but also raised extra false alarms. Grouping repeat requests for evidence reduced case openings. Each decision still has its own entry. The simulation measured no human handling time.

## What changed

The previous detector compared a delivered reading with a journal of the original noisy sensor sample. An early record could expose a later discrepancy. A late record could repeat the same error. The new study tests three additions.

1. **Sender cross-check.** A large difference from the sender can raise an alert if the speed change also disagrees with reported acceleration. An isolated extreme record sample gets a separate check. The original and corrected comparisons are kept apart.
2. **Sensitive motion check.** Strong motion inconsistencies can raise a flag even when the two measurements agree. This costs false positives on noisy signals.
3. **Quality check.** Rapid fluctuations limit how much confidence to put in a motion-only alert. A substantial motion discrepancy can preserve an alert that would otherwise be withdrawn after excluding an isolated sample. A partial CAN/V2X pair still yields an unresolved verdict. No previously reviewed event can become a new automatic clearance.

The detector receives one record at a time and never sees a profile label. The queue runs downstream. The [website](https://verdicttrace-lab.dhanush-0427.chatgpt.site/#study) lists the [replay kit](../reports/VerdictTrace_Reliability_Replay.zip) separately from the original signed review. The simulation defaults remain unchanged.

## Late records

In each experiment, one rule was applied across all eight scenarios. The following rows are the four F1 targets. Each comparison uses the same events on both sides. The repeat uses a different group of drives and a fresh model fit.

| F1 when capture was late | Previous | Quality check | Previous, repeat | Quality check, repeat |
|---|---:|---:|---:|---:|
| Separate readings | 75.91% | **95.14%** | 75.42% | **95.84%** |
| Copied readings | 73.49% | 76.72% | 73.38% | 77.11% |
| Shared bias | 73.32% | 75.86% | 73.54% | 76.78% |
| Extra radio loss | 63.11% | 81.22% | 65.01% | 82.84% |

On separate readings, the quality check recovered 373 and 393 positives with no previously detected positives lost. First-run F1 rose 19.23 percentage points, with a paired 95% bootstrap interval of +17.76 to +20.72 points. The absolute first-run interval was 94.25–95.93%, which crosses the 95% target. False flags increased from 13 to 29 and from 14 to 26. The simulated false holds would have risen from 12 to 28 and from 10 to 21. The experiment made no change to actual message delivery.

The conservative sender cross-check had 95.03% F1 with 14 false flags on the first late separate-reading run. It left copied-reading F1 at 73.49%. A fault and a suspicious change can produce indistinguishable observations when the sender, receiver and journal all share the error.

## Where the five targets hold

| Record supplied to the quality check | Confirmation | Repeat |
|---|---:|---:|
| Early | 5/5 | 5/5 |
| Random early or late placement | 3/5 | 4/5 |
| Late | 2/5 | 2/5 |
| Higher loss | 4/5 | 4/5 |
| No record | 2/5 | 3/5 |
| Isolated recording error | 3/5 | 3/5 |
| Random timing and isolated error | 1/5 | 1/5 |

Early-record F1 in the confirmation run was 98.51% for separate readings, 96.81% for copies, 96.98% for shared bias and 85.64% for extra radio loss. The quality check flagged 31 of 1,800 benign windows on copies. The repeat values were 98.80%, 97.08%, 97.58%, 86.95% and 32. The early radio-loss interval in the first group extends below the 85% threshold. Passes refer to point estimates.

The cost of retaining uncertain alerts is clearest with isolated recording errors. On copied readings, the first run reduced false alerts from 392 to 118, but the goal was fewer than 100. The quality check lost one previously detected positive and recovered three. With both random timing and isolated errors, it lost five and recovered 21. The report includes the individual changes even where the net score improved.

## What changed for the analyst

Every alert opens an individual case immediately. Repeated unresolved requests for the same actor and evidence issue can update an open case. Cases accept at most three events within 30 seconds of opening. An analyst can close the case sooner. Closure was not simulated. The report also includes a 12-second alternative.

| Late separate readings | Confirmation | Repeat |
|---|---:|---:|
| Previous rule, one case per review event | 2,049 | 2,041 |
| Quality check, one case per review event | 2,065 | 2,061 |
| Quality check, 12-second cases | 1,930 | 1,914 |
| Quality check, 30-second cases | **1,770** | **1,770** |
| Previous rule using the same 30-second grouping | 1,521 | 1,500 |
| Positive windows attached as unresolved updates | 26 | 18 |

In the confirmation run the queue attached 295 of 2,065 review events to an existing case. The combined change yielded 13.62% fewer openings than the previous ungrouped workflow, with a 95% interval of 12.56–14.66%. The repeat yielded 13.28% fewer. **The savings come from grouping.** Compared with the same grouping on the old detector, the new detector opened more cases because it raised more individual alerts. No previously reviewable events were removed.

## Study integrity

The initial three rules were fixed at `bc27817` before running seeds 901–905 and 911–915. On those groups, the sensitive rule missed the early dropout target on the second run. The quality rule was then fixed at `7d0dc42` before the confirmation and repeat on 921–925 and 931–935. The reported tables above use these last two groups. Seeds 801–805 reproduce the earlier controls. All 504 initial summary rows matched after adding the fourth rule.

Each group contains 6,000 distinct evaluation windows reused across conditions. Each condition contains 300 drives, with 1,200 suspicious and 1,800 benign windows. Each unresolved positive counts as a miss. The 2,000 bootstrap draws resample complete drives within seeds. Intervals apply individually. These simulations cannot demonstrate real-world accuracy, prove malicious intent or authenticate a source.

## Replay

From the `simulation` directory with Python 3.12, use a new destination for the run.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-followup.txt
.venv/bin/python -m unittest discover -s tests -p 'test_reliability.py'
.venv/bin/python -m verdicttrace.paired.reliability_study runs/reliability --jobs 4 --verify
.venv/bin/python -m verdicttrace.paired.reliability_audit runs/reliability/raw
.venv/bin/python -m verdicttrace.paired.reliability_report runs/reliability/raw runs/reliability/report.html
```

The audit independently reconstructs case links from saved decisions and checks every alert opens individually. It rejects a new benign clearance, an unreviewed unresolved event, an invalid link or an inconsistent answer key. The [manifest](verdicttrace/paired/results/reliability/manifest.json) records hashes of decompressed events, labels and results. The [per-seed table](verdicttrace/paired/results/reliability/by_seed.csv) and [per-cause table](verdicttrace/paired/results/reliability/by_cause.csv) support closer review.
