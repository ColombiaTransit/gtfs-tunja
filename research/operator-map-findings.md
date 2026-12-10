# Mi Ruta operator-map review — 2026-12-10

Run [48548091173](https://github.com/ColombiaTransit/gtfs-tunja/actions/runs/48548091173), artifact 16407280756, expires 2026-12-17T12:40:51Z. Compared the downloaded original KML and parsed JSON to the exact Firebase artifact from run 48547292907. All 26 Mi Ruta exports succeeded; all 26 Hunza exports returned HTTP 403. No authentication bypass attempted. Mi Ruta KML: 968 LineStrings, 56 Point placemarks. Lines are named individual street segments, not 968 separate transit patterns. The original XML preserves named folders and travel direction, unlike the initial flattened JSON.

## Dispatch and turnaround markers
56 route-specific point records: 28 labels containing Despacho, 23 containing Retorno, 4 traffic signals, 1 street reference (R3 Calle 7A). Thus 51 dispatch/turnaround marker records (not 51 distinct physical stops); none is explicitly a complete intermediate passenger-stop inventory. Retain all markers for route-anchor review and deduplicate only with verified boarding location and direction. R3/R14/R16/R18 extra landmarks must not automatically become stops. R19 has a dispatch marker at Puente de Boyacá (-73.433792,5.4462969) and turnaround in northern Tunja (-73.338312,5.568983); the longer corridor is supported by both KML and Firebase, but legal urban/influence scope remains open.

## Geometric comparison
UTM 18N; lengths are sums of source LineStrings without artificial connectors between KML placemarks; Firebase valid flat coordinate arrays converted separately to lines, omitting invalid entries (comparison only, not a repair). Sample each line at roughly 20m and use bidirectional nearest distance to the other source's complete line collection. No orientation or traversal-order validation from this metric. KML order gaps measure end-to-next-start of flattened line list before any reordering. Close is final-to-first in that raw flattened order. P95 <=5m in both directions for 21/26 routes, suggesting strongly shared geometry/provenance, not independent observations.

| Route | KML km | Firebase km | P95 Firebase→KML m | P95 KML→Firebase m | Raw max join m | Raw closure m |
|---|---:|---:|---:|---:|---:|---:|
| R1 |24.71|24.87|3.9|4.3|1775.9|3.4|
| R2 |23.63|23.55|2.8|2.5|4.4|4.4|
| R3 |21.05|21.34|0.0|0.0|523.3|2.5|
| R4 |22.32|11.55|277.3|145.4|2902.2|1482.6|
| R5 |22.37|21.93|0.0|0.0|8155.3|282.5|
| R6 |21.20|20.58|1.3|88.4|538.2|528.2|
| R7 |12.34|20.02|598.3|1466.0|8.6|6717.5|
| R8 |19.01|16.83|81.3|166.1|700.1|4.1|
| R9 |18.39|18.39|0.0|0.0|7.1|5.7|
| R10 |19.85|19.85|0.0|0.0|2.9|5.7|
| R11 |20.24|20.24|0.0|0.0|2.6|4.6|
| R12 |23.26|23.27|0.0|0.0|15.6|12.6|
| R13 |31.73|30.80|0.0|0.0|932.9|6.9|
| R14 |17.92|17.93|0.0|0.0|8.1|6.3|
| R15 |19.26|19.26|0.0|0.0|8.8|2.9|
| R16 |17.11|17.55|0.0|0.0|9.1|0.0|
| R17 |15.54|15.54|0.0|0.0|8.5|0.0|
| R18 |29.99|29.08|0.0|0.0|932.9|6.9|
| R19 |45.69|45.69|0.0|0.0|7.9|0.0|
| R20 |25.21|25.21|0.0|0.0|7.8|11.5|
| R21 |24.22|24.23|0.0|0.0|12.6|11.5|
| R22 |28.26|28.62|0.0|0.0|0.0|3.1|
| R23 |19.40|18.79|35.2|337.0|8.1|6.1|
| R24 |31.05|31.06|0.0|0.0|6.2|6.1|
| R25 |17.52|17.53|0.0|0.0|3.6|6.9|
| R26 |21.74|21.74|0.0|0.0|6.3|9.3|

## Targeted exceptions

R4: two KML direction folders, 13 and 14 lines. The final segment of the second folder (zero-based index 13, named Carrera 11 - Avenida Gonzalo Suárez) exactly bridges the gap between Calle 17 and Avenida El Progreso; move it to index 9 before Avenida El Progreso. After this deterministic reorder, maximum joins within first/second folders 0.80/0.00m; between folders 10.89m and circuit closure 3.77m. Lengths 10895.62/11420.38m, total 22316.00m excluding tiny joins. Dispatch Pinos de Oriente, turnaround near Muiscas/Arboleda. Firebase missing salida; its llegada runs south-to-north with endpoints differing from the KML. Prefer complete KML candidate, not concatenating mismatched Firebase endpoints. No actual stop or trip model accepted yet.

R16: two complete KML folders (Asís–Florida and Florida–Asís), lengths 8904.48/8208.93m. Internal maximum gaps 2.04/9.13m, inter-folder joins 5.80/0m. Firebase salida extends beyond the operator return point, creating its 717.56m join. KML provides the complete connected candidate, prefer it for review.

R7: single KML line folder, 12.34km, not closed; start near Pinos de Oriente and end Estancia del Roble. Firebase 20.02km closed two-leg route starts near Estancia del Roble and turns at Florida, with major geometric differences. Firebase sitiosExtend includes anomalous explanatory text. Do not invent return or swap numbers; investigate official route description and decree. KML return marker label at Estancia and dispatch at Pinos contradict assumptions based on Firebase.

R6/R8/R23: material source differences; compare street segments, terminals and current descriptions. R23 dispatch Lote Hunza differs from Firebase Arboleda start. R1/R3/R5/R6/R8/R13/R18 also have KML segment order gaps >20m; R13/R18 share 933m ordering gap. Reordering candidates should use folder membership and named street sequence, preserve existing geometry and report unresolved connections; no global reconstruction. Other 17 routes have both folders and raw joins/closure <=16m. R7 has only one line folder.

Next: private Overpass audit of roads, one-way directions and bus-stop/platform/station inventory, including full R19 extent (derive bbox from actual geometry). Retain operator folder boundaries and dispatch markers; handle R4/R16 first and targeted exceptions. No GTFS generated, no new stop assignments, no licensing clearance or current legal route scope verified.
