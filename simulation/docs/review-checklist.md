# Review 1 checklist

> This checklist records the original replay milestone on 28 December 2026. The [benchmark notes](benchmark.md) document the additional public data work in build 0.2. The team has yet to reassess its overall progress estimate.

The 24 December 2026 course email specifies the end of January, a system architecture diagram, 20–25% implementation, private GitHub only and a panel demonstration with code explanation. It does not specify an exact day or a points formula.

## Internal engineering estimate

The 28 December research plan assigned 25 of 100 planning points to the first demonstration. The numbers below are our provisional estimate of that slice, pending review by the team and guide. They carry no academic credit.

| Work item | Proposed weight | Demonstrated estimate | Basis |
| --- | ---: | ---: | --- |
| Two readers and common event schema | 6 | 4 | Synthetic round trip, field allowlist and rejection tests work. Two points reserved for public dataset adapters. |
| Independent detector baselines | 6 | 4 | Both streams receive speed and motion checks, and V2X-only decisions run. Two points reserved for independent benchmark runs and calibrated thresholds. |
| Shared-event replay | 5 | 5 | Eight counterfactuals in each of 12 drives including equivalence and unrelated-actor controls. |
| Receiver reconciliation | 4 | 4 | Tested outcomes for arrival, delay, loss, unknown, confirmed stop and an ignored stop request. |
| Minimal verifier and tests | 4 | 4 | Detached signed receipt, pin verification, tamper and availability cases, isolated recovery demonstration. |
| **Initial demonstration** | **25** | **21** | **Provisional 21 of 100 planning points overall. Panel acceptance remains open.** |

Reserve the other 75 points for attribution and calibration (15), fleet corroboration (12), evidence recovery and an independent service (12), broader policy trials (10), assistant and dashboard evaluation (8), held-out testing and profiling (13) and final reproducibility (5). No additional credit is claimed for the prototype replay screen, report or the diagram.

## Before the panel

- [x] System diagram in the four-page review PDF and editable Mermaid source.
- [x] Reproducible local build with 96 cases, 288 decisions, reference records, offline browser view and automated tests.
- [x] Demonstrations of ambiguous inputs, controller failure and unavailable evidence.
- [ ] Establish or verify the private team GitHub repository. The existing CAPSTONE page was public at the 28 December check. No upload has been made.
- [ ] Run the demo on the presentation computer. Confirm that each presenter can explain their own code path.
- [ ] Ask the guide to review the proposed scope and obtain the official review day when announced.

## Next engineering tasks

1. Dhanush and Eshwar should inventory an authorized CAN capture and a VeReMi NextGen sample separately. Record access terms, units, versions, checksums, file counts and disclosure restrictions. Never merge these datasets by coincident timestamps.
2. Add separate format-specific readers and calibration reports. Preserve capture groups, avoid identity and label leakage and keep test groups untouched.
3. Shreya can move the witness to separately operated storage and test disconnection, reconciliation and key persistence.
4. Amruta can use the verified deterministic timeline as the baseline for a later read-only assistant. Any generated claim must cite a specific verified observation and preserve unknowns.

Keep this checklist as a planning note. Use the diagram, running code and measured counts when presenting to the panel.
