# Radio-arrival and offset controls

These checks were added after inspecting a partial result from the first 100 SUMO drives. They are exploratory. Keep them separate from the primary comparison.

For the same unresolved checkpoint, accept a radio packet that was late for the original 100 ms deadline if it arrived no later than one second after that deadline. Use the original sample, never the next speed sample. Keep the five-second reference block and all earlier answers fixed. Charge the longer of the block wait and the extra radio wait. Count how many correct calls from the previous two-sided method are lost because the local measurement is missing, the radio measurement was missing at the original deadline, the reference was unusable, or the speed intervals overlap.

As a warning about tuning a rule to the simulator, contrast a rule restricted to offsets of exactly −1, 0 or +1 m/s. Keep all three candidate values inside the feasible interval and use the outer range, or abstain if none remain. Test the same rule on paired blocks with constant offsets drawn uniformly in [−1,+1] m/s in integer microunits, a change to the error distribution only. Compare with the unrestricted estimate on the same observations. The restricted result is a diagnostic. Do not choose this variant using its benchmark score.
