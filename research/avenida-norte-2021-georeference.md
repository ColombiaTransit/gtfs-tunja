# Avenida Norte stop-map calibration — 2026-12-10

Source: Blanca Isabel Rodríguez Galindo, Apoyo a la planeación y evaluación de proyectos de accesibilidad y movilidad incluyente en la Alcaldía Mayor de Tunja (UPTC, 2022), pp.31–32, figs.12–13. Field evaluation 2021; source p31 says 25 points designated by Secretaría de Tránsito y Transporte. Use/reproduction with attribution permitted in source p3. User-supplied PDF, original raster images xref248 (south→north, 909x603) and xref247 (north→south, 704x558), not republished here. Marker tips read manually approximately in native pixel coordinates; no original KML or GPS values in these maps.

Reference OSM run 48550478077 / artifact 16406133441, SHA256 0cf3a1b812554971f43c48cede957121c1d4e185e54c4c35603cd5543822744b. Geometry run 48561535207 / artifact 16412992031, corrected-route-parts.geojson. Source rows in avenida-norte-2021-map-candidates.csv, 12 SN and 13 NS. Coordinates are road-axis review estimates, NOT surveyed passenger boarding points or approved GTFS stops.

## Method
Transform NS pixel [x,y,1] to SN image coordinates with homography H and divide by third coordinate:
```
H = [[1.07496306,-0.141011108,110.540641],
     [0.160344636,1.10108667,-44.8848387],
     [-0.0000137293319,0.0000456112748,1]]
```
Initial projected coordinates in EPSG:32618: row vector ([x,y]-[400,300]) @ [[8.21962115,1.22667520],[0.142120111,-7.15277296]] + [1051.90921,-362.906009] + [682000,616000]. Initial affine fit against named major road traces was insufficient (median distance 38.03m, P95 111.57m; not absolute position accuracy). Local longitudinal corrections from seven landmark/address controls:
| SN source marker | Original northing | Reference northing | Reference |
|---|---:|---:|---|
| UPTC |613780.6045|613620.1762|footbridge way 82157649 |
| Santa Inés |614072.4512|613900.4226|footbridge way 82157723 / Calle 42 |
| Bavaria |615252.4855|615017.2487|2019 Calle 54–55 vicinity; midpoint Calle 54/55A OSM intersections |
| Calle 57–58 |615450.7243|615280.6642|midpoint OSM street intersections |
| Puente Villa Luz |615692.0871|615544.0524|footbridge way 1055105264 |
| Barrio Asís |616014.7910|615840.6854|2019 Calle 64B vicinity |
| Av Norte #67-27 |616383.0722|616143.3653|Calle 67 vicinity |
Interpolate reference minus original northing piecewise linearly, hold endpoint offset constant outside control range. These controls are stop-area landmarks, not measured curb positions. Interior leave-one-control-out residuals 3.2,64.9,25.9,23.8,16.7m (median 23.8m, max64.9m); this is a calibration sensitivity diagnostic, not independent GPS accuracy. Changes in road layout/stop locations and label reading are unquantified. Correction about 148–240m south. Intersect corrected northing with Avenida Norte primary ways; prefer matching tagged oneway direction, otherwise nearest undivided way, choose smallest easting difference from initial affine point. No fictional curb offset. Convert WGS84. 17 interpolated (including anchors), 8 extrapolated review candidates; 2 Jardines markers on undivided road require side confirmation. Source pixel selection and approximate matrices preserved for reproducibility.

For each candidate, project to each of 52 final route parts; accept proximity review if distance <=30m and northing change across ±10m along shape exceeds 5m with same direction. Uses nearest projection only, not all repeat passes. 284 part-level candidate associations, 22 distinct route IDs; each CSV row lists distinct nearby route IDs. Geometry proximity cannot prove actual service, and projected road-axis estimate cannot establish boarding side or position on undivided roads. No stop_times generated. No GTFS changes. Need independent location evidence (2024 detail plans, historical addresses, imagery/municipal inventory) and deduplication before adoption. Source 2022 p34 explicitly notes insufficient signage and possible relocations, notably Santa Inés SN. Do not equate different years or opposite directions merely by name. OSM attribution OpenStreetMap contributors (ODbL).
