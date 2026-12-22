# Where the data comes from

Made on 22 December 2026 from:

- **Decreto 0086 of 28 April 2026** ([PDF](https://alcaldiatunja.micolombiadigital.gov.co/sites/alcaldiatunja/content/files/002497/124842_decreto_no_0086_de_28abr2026.pdf), SHA-256 `9128a188c198f0b4698ce7d57a0b0bca656638e5bf3728eeb7d52d0ebaa53ca6`): streets per direction, headways, round-trip times and service hours. The PDF is a scan and was read with OCR; the result is in [decreto-0086-2026.csv](../research/decreto-0086-2026.csv) and can contain small spelling errors.
- **Mi Ruta:** the lines of the route maps and the Sunday headways, as collected for prerelease `v0.1.0`. The lines of routes 6 and 23 (return) come from a newer copy of the same maps, in the city file of [open-routes](https://github.com/jdsalasca/open-routes).
- **Stop studies** of 2021 and 2024, see [consolidated-stop-review.md](../research/consolidated-stop-review.md).
- **OpenStreetMap:** streets, crossings and bus stops.

| File | Contents |
|---|---|
| `routes.csv` | Route names, and the headsign for direction 0 and 1 |
| `stops.csv` | Stops. `source` is `inventory` (stop studies), `osm` or `estimated`; estimated stops have an id starting with `e-` |
| `patterns.csv` | Stop order per route and direction, with the distance along the line in metres and the run time in seconds |
| `shapes.csv` | Route lines |
| `service.csv` | Service hours and headways per route, direction and day type |

## How it was made

- **Lines:** the maps of Mi Ruta were matched to the streets and compared with the decree, street by street. Direction 0 is *Sentido 1* of the decree. Where OpenStreetMap lacks a street east of Batallón Bolívar, the line of the map was kept.
- **Redrawn parts:**
  - Route 1: Calle 18 instead of Calle 17 in the centre.
  - Route 7: extended from La Florida to Pinos de Oriente. A newer map of Mi Ruta shows the same course.
  - Route 8: Carrera 2 and Calle 8, and the return via Avenida Oriental and Calle 22 to the terminal.
  - Route 12: return via Calle 59, Avenida Universitaria and the viaduct.
  - Route 14: both directions via Calle 59, starting at Azul y Blanco like route 6.
  - Route 16: a new course; the map of Mi Ruta still shows the old one between Asís and La Florida. The new line combines parts of other routes with streets from OpenStreetMap.
  - Route 18: from the terminal via Calle 18 and Avenida Oriental.
  - Route 21: via Carrera 11 and Calle 9.
  - Route 20 ends at Torres del Este. Routes 5, 23 and 26 start at Lote Hunza (Green Hills).
  - Routes 9, 10, 15, 17 and 24: Carrera 9 or 11 instead of Carrera 10 in the centre.
- **Lengths:** the decree also gives a length per route. It fits most lines within about 10 %. For routes 7, 16, 19 and 20 the line is much longer than the decree says, although the streets match.
- **Parque Industrial de Oriente:** placed on Avenida Circunvalar near Calle 6 Sur, based on the addresses of companies there.
- **Stops:** 38 positions from stop studies and one from OpenStreetMap, used in the direction they were recorded for. In between, stops were placed just before a street crossing: 230 to 520 metres apart in the city, 500 to 1,500 metres on rural roads. Routes on the same street share their stops.
- **Names:** estimated stops are named after the crossing, or after the nearest named street.
- **Run times:** the middle of the round-trip time in the decree, divided over both directions by length. Rural roads count as 2.2 times faster than city streets.
- **Service:** the middle of the headway range in the decree. Direction 1 starts one run time after direction 0. Sunday uses the headway of Mi Ruta, but never a shorter one than on weekdays.

Older scripts and notes are in the repository history up to commit `233b66c`.
