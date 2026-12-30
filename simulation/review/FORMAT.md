# Frozen decision examples

The fixtures file has cases from the 300-drive parallel follow-up. It contains only the unresolved examples saved for inspection, selected to illustrate both failure and retention. These cases are unsuitable for estimating accuracy. Each opaque case ID maps to eight epochs in time order. Integer distance is in millionths of a metre. Speed uses millionths of a metre per second. A null is unavailable. No reference shifts, vehicle IDs or injected causes are supplied.

- local and radio are the two primary speed measurements.
- track_x and track_y are the independent target position. Both coordinates are present together or both absent.
- reference, packet_x and packet_y are the received reference speed and position, sampled together. These fields are present together or all missing.

Each base decision and journal-only answer is unknown here. Output shared if the new rule fires and unknown otherwise. Evaluate votes in slots 3 through 7 inclusive using zero-based indexing. The distance bound is 3000000 per coordinate and the strict speed margin is 320000. The lane bound supplied to the algorithm is always 3600000 including in broken-assumption cases. Some observations may violate assumptions. Do not supply hidden condition tags to the decision rule.

Write a single JSON object with one string per ID. The compare program checks agreement with the archived implementation. Agreement makes no claim of truth. Keep the saved result unchanged after first comparison.
