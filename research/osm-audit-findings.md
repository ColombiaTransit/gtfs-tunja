# Overpass geometry and stop inventory — 2026-12-10

Completed successfully: [run 48550478077](https://github.com/ColombiaTransit/gtfs-tunja/actions/runs/48550478077), artifact 16406133441 (expires 2026-12-17T12:54:25Z). Exact OSM SHA256 0cf3a1b812554971f43c48cede957121c1d4e185e54c4c35603cd5543822744b; timestamp 2026-12-09T21:19:51Z. Source Firebase SHA256 a3bfc32162f6402a9e421d643f96b8c0a4cb710747959c4414c9dde867c73571. Bbox 5.431954,-73.447651,5.609884,-73.316139, includes Puente de Boyacá. 5396 eligible road ways, 27 restriction relations (not audited as actual turns), 37 bus relations, 10 stop/station elements.

## Selected source checks
Use R4 and R16 reviewed KML folders (R4 reorder), other 24 Firebase parts (R7 user-approved; remaining sources provisional). 595807.16m across 52 parts. Sample every 20m, ordinary bus/PSV one-way overrides; ambiguous and nonaligned samples are not proof of an illegal movement. 29790 samples: 15976 forward, 11713 two-way or unknown, 1344 ambiguous, 682 no aligned match, 53 reverse, 22 off-network. All P95 nearest-road distances below 10m. 36 review zones (24 reverse, 12 off-network) across 19 routes. Seven routes with neither reverse nor off-network samples: R1, R4, R7, R11, R12, R13, R20. These are geometric screen results, not full legal routing or verified operation. Alternate geometry also screened individually (32 zones), no forced connections between alternate KML lines.

| Route | Selected source | km | P95 road distance m | Reverse samples | Off-network samples | Unique nearby OSM elements |
|---|---|---:|---:|---:|---:|---:|
| R1 | Firebase |24.87|5.43|0|0|7|
| R2 | Firebase |23.55|6.20|1|0|2|
| R3 | Firebase |21.34|4.94|1|0|3|
| R4 | KML |22.32|5.19|0|0|3|
| R5 | Firebase |21.93|5.50|3|0|1|
| R6 | Firebase |20.58|7.25|1|0|2|
| R7 | Firebase |20.02|6.76|0|0|4|
| R8 | Firebase |16.83|5.08|3|0|5|
| R9 | Firebase |18.39|5.49|1|3|3|
| R10 | Firebase |19.85|5.55|0|4|4|
| R11 | Firebase |20.24|4.98|0|0|2|
| R12 | Firebase |23.27|8.60|0|0|5|
| R13 | Firebase |30.80|6.44|0|0|3|
| R14 | Firebase |17.93|5.71|1|0|4|
| R15 | Firebase |19.26|4.69|2|4|5|
| R16 | KML |17.13|5.27|6|0|3|
| R17 | Firebase |15.54|5.54|0|4|3|
| R18 | Firebase |29.08|6.86|2|0|8|
| R19 | Firebase |45.69|8.12|7|0|4|
| R20 | Firebase |25.21|5.81|0|0|4|
| R21 | Firebase |24.23|6.28|2|0|4|
| R22 | Firebase |28.62|5.93|13|0|3|
| R23 | Firebase |18.79|6.42|0|3|3|
| R24 | Firebase |31.06|8.68|2|4|1|
| R25 | Firebase |17.53|9.79|2|0|1|
| R26 | Firebase |21.74|5.10|6|0|3|

## Targeted follow-up
Off-network observations concentrated in Calle 21A–24 (R9/R10/R15/R17/R23/R24); inspect shared corridor before modifying individual routes. R23 alternate KML has zero reverse/off-network samples, so use as a candidate for local comparison, not automatic whole-route replacement. Multi-sample reverse zones: R5 Carrera 14 (3), R16 Calle 25 (6), R19 Vía Bogotá–Tunja (6 plus separate single), R22 Transversal 20 (4), Av Paseo Quintana–Prados de San Luis (6), R26 Av Norte (5). Other shorter zones retained in conflict_zones.csv. R7 no reverse/off-network; internal invalid source entries were filtered with original order retained, max gap between valid neighbors across internal invalid spans 132.37m; no automatic insertions. R4 no reverse/off-network. R16 complete KML selected, six reverse samples remain. All selected inter-part joins and closures <=15.58m. No full route reconstruction.

## Stops and OSM relations
7 platform/bus-stop objects and 3 stations. 8 unique elements within 30m of selected paths; 152 route/part/pass candidate associations (80 left, 61 right, 11 indeterminate). Includes two Villa de Leyva bus-stop nodes (one with name:en), old and new transport terminals; do not treat these as confirmed urban boarding locations. 37 bus relations, 25 named predominantly regional/intercity and 12 unnamed. No explicit R1–R26 urban route refs; unnamed relations not assigned without evidence. The 56 operator markers remain a separate reference set, mostly dispatch/turnaround. OSM is insufficient as a complete stop inventory. Research local municipal stop inventory and boarding policy, then consider Flex/continuous pickup where supported. No stop assignments, GTFS, or geometry corrections made in this audit.

Artifact contains OSM snapshot, source and selected route parts GeoJSON, road_samples.csv, conflict_zones.csv, source_gaps.csv, operator_markers.csv, osm_stops.csv and route_stop_candidates.csv. Attribution OpenStreetMap contributors (ODbL). Source reuse rights and 2026 decree still unresolved.
