# GTFS Tunja

Research towards a GTFS feed for urban public transport in Tunja, Boyacá, Colombia.

## Scope

Prioritize the current Mi Ruta urban network, not historical routes or intermunicipal influence services. A report dated May 5, 2026 describes Decreto 0086 of April 28, 2026 and a reorganization into 26 routes. The full decree and any subsequent amendments have not yet been obtained; 26 is a research target, not a validated feed count.

## Sources

- InfoBusetas Firebase: `https://rutas-busetas-yopal-default-rtdb.firebaseio.com/features/tunja/rutas.json`. Availability, age, route identifiers and actual service values to be checked.
- [Municipal open data: gcrn-dac6](https://www.datos.gov.co/dataset/gcrn-dac6): inspect metadata, actual records and update dates independently.
- [Mi Ruta route and branch information](https://www.utmiruta.com/rutasyramalaesutmiruta).
- [Transportes Hunza](https://www.transporteshunza.com/rutasyramales).
- [Tunja en Bus](https://www.tunjaenbus.com.co/): secondary route information. [R22](https://www.tunjaenbus.com.co/routes/r22) identifies the former R2T as its predecessor and gives estimated frequencies. Do not equate older and newer IDs without checking the itinerary.
- [Report about Decreto 0086](https://diariodelcauca.com.co/nuevas-rutas-de-colectivo-presentan-vacios-en-cobertura/), May 5, 2026.
- [Municipal Mis Rutas Tunja application lead](https://revistaelcongreso.com/app-mis-rutas-tunja-ya-esta-al-servicio-de-todos-los-tunjanos/): verify original release date and current app availability; article dating alone is insufficient.

## First research workflow

Retrieve public route records and the municipal dataset; inventory geometry, service fields, source timestamps, route labels, possible stop fields and source website links. Preserve raw responses as short-lived workflow artifacts, not public repository data. Reconcile legal, operator and app evidence before GTFS generation. No current GTFS, confirmed stop inventory, validated schedule or source reuse clearance yet.
