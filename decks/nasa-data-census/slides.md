---
theme: default
title: Two surveys of NASA's archive
info: A five-minute overview of EarthDataVirtualizabilityScore and virtual-zarr-coverage for a census of NASA data. The figures are drawn by scripts/figures.py; the speaker notes say where each number comes from.
colorSchema: light
transition: fade
mdc: true
routerMode: hash
fonts:
  sans: Inter
layout: cover
class: gradient text-center
---

# Two surveys of whether NASA's archive can be virtualized

<p class="opacity-90">EarthDataVirtualizabilityScore and virtual-zarr-coverage</p>

<p class="opacity-80">Max Jones · NASA ODSI</p>

<!--
Both projects open granules, because CMR does not record chunk shapes, codecs or fill values.
EarthDataVirtualizabilityScore (Alex Gardner): 86 collections in depth; grades the archives.
virtual-zarr-coverage (NASA IMPACT): every cloud-hosted collection in an array format; records what the readers need.
-->

---

# Eight of 86 major collections virtualize as they stand.

<Figure src="figures/grades.svg" alt="Collections by grade, of 86: A, virtualizable as is, 8. B, virtualizable but inefficient or partial, 34. C, risk of wrong values, 1. D, not without rewriting bytes, 27. F star, unreadable because of the readers, 8. F, unreadable because of the files, 7. U, not measured, 1." />

<p class="text-sm">EarthDataVirtualizabilityScore opens up to eight granules per collection, from both ends of the record and between. All eight A grades are gridded Level 3 or 4 products. 18 of the 27 D grades are below Level 3.</p>

<p class="credits">Data: Alex Gardner · <a href="https://github.com/alex-s-gardner/EarthDataVirtualizabilityScore">github.com/alex-s-gardner/EarthDataVirtualizabilityScore</a> · redrawn</p>

<!--
Counts: results/virtualizability.csv, column `grade`. Definitions: README, "Grades". 619 granules in all.
The eight A: AVHRR_OI-NCEI-L4-GLOB-v2.1, GLDAS_NOAH025_3H, GPM_3IMERGDF, GPM_3IMERGHH, TELLUS_GRAC_L3_JPL_RL06_LND_v04, TELLUS_GRFO_L3_JPL_RL06.3_LND_v04, NLDAS_FORA0125_H, OSTIA-UKMO-L4-GLOB-REP-v2.0.
D or F rests on a counterexample. A or B means no blocker appeared in at most eight granules.
D by level: L2 12, L2A 3, L2B 1, L1 1, L1B 1, L3 6, L4 3.
-->

---

# Chunk shapes that change, and HDF4, block most of the rest.

<Figure src="figures/blockers.svg" alt="Collections that fail each criterion, of 86. One grid 26, time dimension 25, chunk index in one place 22, chunk size 22, one chunk shape across granules 18, a parser reads the file 15, no interior partial chunk 8, attributes agree 3, one codec chain 2, one data type 1." />

<p class="text-sm">A changing chunk shape decides 18 of the 27 D grades. Of the 15 collections no parser reads, 8 are HDF4 files that need a fix to the reader and no change to the files.</p>

<p class="credits">Data: Alex Gardner · EarthDataVirtualizabilityScore, "Where the blockers fall" · redrawn</p>

<!--
README, "Where the blockers fall", column Failed. A collection is counted once for each criterion it fails.
D by deciding criterion (results/virtualizability.csv, column `blocker`): H2 18, H3 7, H5 2.
H0: 15 = 8 F* + 7 F. F* (reader gap): AIRS2RET, AIRS3STD, MYD04_L2, the two CERES products, MIL2TCST, MOD09GA, MOD35_L2. README, "The rows nothing could be read from".
The coral bars lower a grade to B or C but a store can still be built. S1 is the one that returns wrong values silently.
The repository's advice to producers: keep chunk shape, data type, codecs and attributes fixed for the life of a product; one grid; granule length a multiple of chunk length.
-->

---

# virtual-zarr-coverage* names the feature each collection is missing.

| Collection | Readiness | Features required |
|---|---|---|
| `GPM_3IMERGDF` | Ready as is | None |
| `M2TMNXAER` | Ready with released settings | Time units that are set in each granule |
| `SWOT_L2_LR_SSH_EXPERT_D` | Ready with released settings | A reader setting for this collection. A new dimension to join the granules along. |
| `Daymet_Daily_V4R1_2129` | Blocked on a feature | A codec chain that changes between granules. A chunk length that changes along the join axis. |
| `MOD09GA` | Blocked on a feature | An HDF4 file layout that the HDF4 parser cannot read |

<p class="text-sm">The survey parses a sample of granules, opens them in xarray and tries to combine them. For each feature it counts the collections that need it, and the collections for which it is the only thing missing.</p>

<p class="credits">Example output from a small test, not a survey result · <a href="https://github.com/NASA-IMPACT/virtual-zarr-coverage">github.com/NASA-IMPACT/virtual-zarr-coverage</a> · * includes changes that are not merged yet</p>

<!--
Table and caveat: the virtual-zarr-coverage README. Published results are a pilot on a small number of collections.
Five phases: discover, sample, parsability, datasetability and datatreeability, cubability.
"Ready" means no problem was found in the sample. Values are read only with --read-check.
Agreement with the score on shared collections: GPM_3IMERGDF is an A, Daymet a D (codec chain), MOD09GA an F* (HDF4 reader).
-->

---

# Should the survey cover every collection, or only the most used?

<Figure src="figures/use-share.svg" alt="Share covered against collections surveyed, most accessed first. Accesses: 44% at 100 collections, 75% at 500, 90% at 1,000, 98% at 2,000, 100% at 6,022. Granules: 10%, 36%, 48%, 62%, 100%." />

<p class="text-sm">Use is the access count that CMR publishes for each collection. The 1,000 most-used collections have 90% of the accesses, but less than half of the granules. Covering all 6,022 takes about 26 hours on one machine in us-west-2 and costs about $3, so cost does not force the choice.</p>

<p class="credits">Data: virtual-zarr-coverage*, <code>docs/design/cost.md</code> · estimates of 4 December 2026 · redrawn · * includes changes that are not merged yet</p>

<!--
docs/design/cost.md, "Axis 1" and "The short version". 9,577 cloud-hosted collections; 6,022 in an array format with at least one granule. Accesses are the access counts in CMR's community-usage-metrics endpoint, by short name and version, summed over the 6,022 collections; collections without a count rank last. cost.md calls this "recorded use". 1,000 of 6,022 is 17%.
In us-west-2: executor about $2.65, data provider about $0.40. As Lambda functions: about 15 minutes, $3.50.
Outside AWS: about $740 in data transfer to the data provider, about three weeks.
-->

---

# If we prioritize by usage, how do we account for NASA's own processing?

<Figure src="figures/top-accessed.svg" alt="The 15 cloud-hosted array collections with the most accesses counted by CMR. Aqua_AIRS_MODIS1km_IND leads with 479,064, then two CrIS-VIIRS collocation indexes at 199,372 and 135,693. Eleven of the fifteen are Level 1 products or collocation index and matchup files. VIIRS geolocation and radiance pairs have nearly equal counts, such as VJ103IMG 76,223 and VJ102IMG 76,023." />

<p class="text-sm">Eleven of the fifteen most-used collections are Level 1 inputs or collocation indexes, the files that other processing reads. They have 24% of all accesses. The counts do not say who made an access. Options: rank within a processing level, or ask for counts of distinct users.</p>

<p class="credits">Data: CMR community usage metrics, 4 December 2026, cloud-hosted collections in an array format · this work</p>

<!--
The question for the room: if we prioritize on usage data, how do we factor in biases from internal NASA processing?
What the figure shows: the counts are from CMR's public community-usage-metrics endpoint, joined by short name and version to the 5,893 cloud-hosted collections in an array format with at least one granule (5,409 have a count). Total 5,544,178.
What it does not show: who accessed anything. That these are pipelines is an inference from the kind of product: index and matchup files exist to be read by other processing, and a geolocation file and its radiance file (VJ103IMG and VJ102IMG, VNP03IMG and VNP02IMG) are counted within 1% of each other, which is what a job that always reads both would produce.
The eleven sum to 1,330,868, which is 24.0% of the total.
By processing level, all collections: Level 1 16% of accesses and 19% of granules, Level 2 47% and 50%, Level 3 27% and 28%, Level 4 10% and 2%. Level 4 is the only level used well above its share of granules.
Three ways to correct for it, none decided: rank within a level; exclude accesses from a mission's own production system, which needs data CMR does not publish; or use distinct users in place of accesses, likewise.
-->

---

# A census needs both surveys, and a measured speed-up.

- **The score** says what to ask of producers: which archives are ready, and which property of the bytes stops each of the others.
- **The coverage survey** says what to build in the readers: which missing feature holds back the most collections, across the whole catalog.
- **Neither** measures how much faster a read becomes. That is the trade-study benchmark in this repository.

<p class="credits"><a href="https://github.com/alex-s-gardner/EarthDataVirtualizabilityScore">github.com/alex-s-gardner/EarthDataVirtualizabilityScore</a> · <a href="https://nasa-impact.github.io/virtual-zarr-coverage/">nasa-impact.github.io/virtual-zarr-coverage</a></p>

<!--
The score covers 86 collections; the survey's results for all 6,022 are not published yet.
The score already uses the survey's failure taxonomy to classify its reader failures (README, "Cross-referenced against the companion survey").
Trade-study benchmark: benchmarks/trade_study/ and decks/coda-presentation/.
-->
