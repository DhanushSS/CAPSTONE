# Sources and scope

The results here come from VerdictTrace simulations. The citations below identify related methods and a source of simulated motion. They do not establish the accuracy of this implementation.

* Rina Dechter, Itay Meiri and Judea Pearl, [Temporal Constraint Networks](https://doi.org/10.1016/0004-3702(91)90006-6), Artificial Intelligence 49 (1991), 61–95. The simple temporal problem provides the mathematical precedent for feasibility and tight bounds under difference constraints. Our unknowns are speeds and negative sensor biases instead of event times.
* Léon Planken, Mathijs de Weerdt and Roman van der Krogt, [P³C, A New Algorithm for the Simple Temporal Problem](https://cdn.aaai.org/ICAPS/2008/ICAPS08-032.pdf), ICAPS 2008, abstract and discussion of partial path consistency. This motivates local elimination in sparse constraint networks. VerdictTrace uses a specialized chain of three-variable states. We make no new general shortest-path claim.
* Ari Ingimundarson and colleagues, [Robust fault detection using zonotope-based set-membership consistency test](https://doi.org/10.1002/acs.1038), sections 6.1–6.3. The distinction between fixed parameters and uncertain parameters that can change over time is established prior work.
* Artur Hermann, Jan-Niklas Remmers, Dennis Eisermann, Benjamin Erb and Frank Kargl, [VeReMi NextGen dataset](https://doi.org/10.5281/zenodo.19665762). See the [project overview](https://veremi-dataset.github.io/veremi-nextgen) and [message definitions](https://github.com/VeReMi-dataset/VeReMi-NextGen/blob/main/Documentation/README.md). We used the InTAS highway and urban 2 AM feigned-braking Test partitions. The two archives were already used in earlier VerdictTrace studies. This diagnostic removes repeated reports, excludes labelled attackers, interpolates speeds, forms artificial pairs and adds local measurements and labels. Only aggregate transfer outcomes are distributed. It does not test recovery of the dataset’s original attack labels.
* Simulation code builds on [the previous CAPSTONE snapshot](https://github.com/DhanushSS/CAPSTONE/tree/27f43f5bed8796ba16f6cf986643796d1017fc52/studies), with SUMO 1.26.0 and SimPy 4.1.1 for fresh generation. The public-motion test is optional. The core study uses only synthetic drives.

## Public-motion inputs

Place the original ZIPs in one folder. The code verifies the following SHA-256 values before parsing. It reads JSON in memory and runs no code from an archive.

| File | SHA-256 |
| --- | --- |
| InTAS_highway_2_feignedBraking.zip | 248e81a6ba14bbcbb7c6a7c39f4db8ddb619a627823d66b4d23e699bbce8f00e |
| InTAS_urban_2_feignedBraking.zip | 57771389d5e0c555be03c51e89a890c4bd3f01b5e2d68c00c3647565690a5993 |

The highway file contributed 44,259 receptions and 18,892 unique sender times. The urban file contributed 406,801 receptions and 113,779 unique sender times. The filters admitted 250 and 746 distinct sender clips, respectively. Within each traffic setting we shuffled the clips deterministically and used each at most once. No identifiers are exported.
