# Follow-up on a drifting distance channel

This separate exploratory analysis was planned after seeing the first 300 reused SUMO drives. An extra 1 m per second in the distance record led to 14,615 wrong combined additions there. The preceding plan and the original outputs remain unchanged. There is no external preregistration.

## Intervention

Assume a common unknown additive error in each one-second distance observation throughout a two-minute recording. Bound its magnitude at 1.25 m. Allow 24 of 120 seconds to contain at least one wrong local source, at arbitrary locations. This budget is explicit and informed by the existing simulation design. Keep the 50-tick minimum healthy separation for the main comparison, and repeat with only 20 ticks. Require full recorded context for the calibration. Never call this a four-second method.

For every complete recorded second, form an interval of compatible common errors using that second's distance measurement and the integral of the locally measured speeds. Trim the largest 24 lower endpoints and the smallest 24 upper endpoints. Intersect the remaining limits with the prior range. An interval disjoint from those limits proves a contradiction somewhere within its second under the premises. If all candidate offsets are inconsistent, disable the distance evidence. Use point and interval evidence in the same bridge calculation. No fitted values or fault labels enter a decision.

## Tests

Revisit the 500 original drives and both new batches. Add two unseen cohorts with seeds 658000–658099 for SUMO and 660000–660099 for stop-and-start. Focus on the new SUMO set. Test original observations, a +1 m distance bias alone, the same distance bias with coherent speed and position drift, a continuous uniform per-drive offset between −1.25 and +1.25 m, and an unmodelled ten-second burst of +1 m at seconds 56–65. In the latter case deliberately violate the constant-error assumption. Treat the clean and stress conditions as paired. Include raw and corrected correct/wrong counts, compare with speed alone, and report any loss vs fixed-offset and two-sided methods. Use the same paired whole-drive interval procedure on the new SUMO set. Demonstrate both successful calibration and a failure outside its assumptions. Retain the original negative results in the same report.
