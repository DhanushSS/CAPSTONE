# Frozen repeat on 200 further drives

This plan was written after looking at the earlier 500 drives and before generating these further 200 drives. The generator family is unchanged. This is an internal repeat without external registration.

* Use the repository confirmation generator with 100 SUMO seeds from 930000 and 100 stop-start seeds from 932000. Hold the old open decisions and 400 ms receipt rule fixed. Include all open shared faults in each denominator, even if the pair is missing.
* Primary comparison for this repeat. Use two randomly placed changes in auxiliary bias. Compare unrestricted bias with the same unrestricted model plus simulated changes of speed and one-second distance. Use uniform independent error up to 0.02 m/s per 100 ms increment and 10% missing increment blocks. Compare recovery and new false flags on the same drives. Evidence of benefit requires a positive lower end of the paired 95% bootstrap interval and no additional false flags.
* Secondary comparisons. Test two fixed changes and three random changes. Include a two-change limit without the new motion measurement, a past-only check, correctly bounded errors up to 0.10 m/s and the same errors declared as 0.02 m/s. Report all cases. Do not change cutoffs or the rule after this repeat.
