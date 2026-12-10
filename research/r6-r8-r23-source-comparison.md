# R6, R8 and R23 source comparison — 2026-12-10

Sources: exact Firebase JSON and Mi Ruta KML exports from runs 48547292907 and 48548091173. UTM 18N distances; Firebase valid coordinates kept in original order; KML street segments measured separately without synthetic connections. Sample each Firebase leg at approximately 10m for geometric proximity to the entire KML line collection (not an orientation or traversal-order test).

| Route | Firebase salida / llegada m | KML folder 1 / 2 m (rounded) | Firebase leg coverage within 50m of KML | KML internal gap max m |
|---|---:|---:|---:|---:|
| R6 | 10294 / 10284 | 10636 / 10567 | 100.0% / 100.0% | 538 |
| R8 | 6142 / 10692 | 6827 / 12180 | 100.0% / 91.3% | 700 |
| R23 | 9382 / 9405 | 9586 / 9813 | 93.1% / 97.4% | 8.1 (raw maximum join including folders from first comparison) |

## R6
Both sources describe Estancia del Roble – Avenida Norte – UPTC – Retén Sur – Vía Moniquirá – Estancia del Roble. Firebase starts at (-73.355127,5.564044); KML dispatch marker is Urb Azul y Blanco (-73.3506128,5.5690921). Common Retén Sur turnaround: KML marker (-73.373813,5.508524), Firebase arrival (-73.37384,5.508539). KML first folder has 538m end-to-next-start gap after the first Vía Moniquirá-Tunja segment. Main divergent KML segments: Vía Moniquirá-Tunja (573m, P95 distance to Firebase 366m), Calle 55A (131m, P95 83m), Vía Moniquira-Tunja (727m, P95 84m), Carrera 11 – Calle 55A – Despacho (940m, P95 343m). Preserve Firebase reference; verify the dispatch and local streets using OSM. KML may have valid extra streets; its present ordering is not suitable for blind concatenation.

## R8
Firebase Cooservicios – La Fuente – Plaza de Bolívar – Terminal – ESE Santiago de Tunja – Cooservicios. Starts (-73.354063,5.515138); KML dispatch marker Despacho Brr. Santa Marta (-73.3537337,5.5157407); matching La Fuente turnaround marker (-73.36644,5.549771), Firebase arrival (-73.36643,5.549754). The KML outward folder has a 124m join at Diagonal 33A → Transversal 17. Return gaps: Calle 23–Calle 22 → Carrera 2 Este (527m), Carrera 2 Este → Diagonal 26A (150m), Carrera 2 → Calle 8 (272m), Carrera 4 → Calle 5 (700m). KML Avenida Oriental (1034m, P95 distance to Firebase 421m), Calle 23–Calle 22 (553m, P95 503m), Diagonal 26A (413m, P95 132m) and local streets differ. Preserve Firebase as continuous working reference; hold alternate segments separately for targeted correction. Need current itinerary confirmation for the terminal approach.

## R23
Firebase Arboleda – Uniboyacá – Ramal Florida – UPTC – San Francisco – Ramal Florida – Uniboyacá – Arboleda. Starts (-73.332258,5.573473); KML dispatch Lote Hunza (-73.3326808,5.5694326). Common San Francisco turnaround KML marker (-73.366992,5.508108), Firebase arrival (-73.366988,5.508099). KML Glorieta Green Hills (486m, P95 346m), CAMOL – Calle 25 (121m, P95 89m), Carrera 11 – Avenida Gonzalo Suárez (2550m, P95 76m), Avenida Universitaria (1674m, P95 417m), Green Hills – Despacho (467m, P95 351m) differ from Firebase. KML is also a plausible complete circuit; no independent source yet resolves the current departure location and street sequence. Keep Firebase as reference for audit only, not a final source decision.

## Audit policy
R7 approved Firebase choice remains unchanged; do not splice Pinos extension. R4 and R16 use the already reviewed two KML direction folders, including the deterministic R4 segment reorder. Other routes use Firebase parts as working references. Audit both sources, retaining alternate street segments separately; preserve raw geometries. Query the private Overpass instance using a bounding box derived from all source vertices including R19 Puente de Boyacá. Inventory stop candidates and sampled direction/proximity conflicts. No final stop assignments or GTFS generation.
