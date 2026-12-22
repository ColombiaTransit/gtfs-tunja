"""Check the built feed and print the release notes in Markdown."""
import csv
import io
import json
import sys
import zipfile
from collections import defaultdict
from pathlib import Path


def main(directory):
    notices = json.loads((directory / "validation/report.json").read_text())["notices"]
    count = lambda level: sum(n.get("totalNotices", 0) for n in notices if n.get("severity") == level)
    if count("ERROR"):
        raise SystemExit("Validator errors; refusing release")
    with zipfile.ZipFile(directory / "gtfs-tunja.zip") as z:
        rows = lambda name: list(csv.DictReader(io.StringIO(z.read(name + ".txt").decode())))
        routes, stops, info, trips, bands = rows("routes"), rows("stops"), rows("feed_info")[0], rows("trips"), rows("frequencies")
    known, total = sum(not s["stop_id"].startswith("e-") for s in stops), len(stops)
    day = lambda d: f"{d[:4]}-{d[4:6]}-{d[6:]}"
    trip = {t["trip_id"]: t for t in trips}
    minutes = defaultdict(set)
    for f in bands:
        t = trip[f["trip_id"]]
        minutes[t["route_id"], t["service_id"]].add(int(f["headway_secs"]) // 60)
    cell = lambda v: "/".join(map(str, sorted(v))) + " min" if v else "no service"
    print("""GTFS feed for the urban buses of Tunja, Boyacá: the 26 routes of Mi Ruta, including the routes to Cómbita and Puente de Boyacá. Unofficial: made by ColombiaTransit, not by the city or the operator.

**Bus stops and passing times are mostly estimates.** Tunja does not publish a full list of stops. Buses may also stop elsewhere.

**Download:** https://github.com/ColombiaTransit/gtfs-tunja/releases/latest/download/gtfs-tunja.zip

| Route | Course | Weekdays | Saturday | Sunday and public holidays |
|---|---|---|---|---|""")
    for r in routes:
        cells = " | ".join(cell(minutes[r["route_id"], s]) for s in ("weekday", "saturday", "sunday"))
        print(f"| {r['route_short_name']} | {r['route_long_name']} | {cells} |")
    print(f"""
Valid from {day(info['feed_start_date'])} to {day(info['feed_end_date'])}. {len(stops)} stops. MobilityData validator: errors 0, warnings {count('WARNING')}.

## From published sources

- **Routes, weekday headways, round-trip times and service hours:** [Decreto 0086 of 28 April 2026](https://www.tunja-boyaca.gov.co/normatividad/decreto-no0086-de-28-de-abril-de-2026-por-medio-del). The decree gives ranges, such as 8 to 10 minutes; the feed uses the middle.
- **Route lines:** the [route maps of Mi Ruta](https://www.utmiruta.com/rutasyramalaesutmiruta). They follow the streets in the decree on most routes.
- **Sunday headways:** the website of Mi Ruta.

## Assumptions

- **Decree before website:** where the two differ, the feed follows the decree. The website still shows older courses and shorter weekday headways. No confirmation was found that every change already runs in practice.
- **Changed lines:** routes 1, 7, 8, 12, 14, 16, 18 and 21 were partly redrawn along the streets named in the decree.
- **Route 16 is the most uncertain.** The decree lets it run from Parque Industrial de Oriente to Calle 64, but the map of Mi Ruta still shows the old course between Asís and La Florida. The position of the first stop is an estimate.
- **Carrera 10:** the maps of routes 9, 10, 15, 17 and 24 use Carrera 10 in the centre. The feed uses the streets in the decree: Carrera 9 for route 17 and Carrera 11 for the others.
- **Bus stops:** {known} of the {total} stops come from stop studies of 2021 and 2024 or OpenStreetMap. The others were placed near street crossings, about every 350 metres in the city and further apart on rural roads.
- **Saturday:** same headways as on weekdays, as Mi Ruta publishes. The decree says service can vary.
- **Sunday on routes 7, 12, 14 and 25:** Mi Ruta publishes service hours but no headway. The feed uses twice the weekday headway.
- **Sunday on routes 4, 9, 11, 15 and 26:** Mi Ruta publishes a shorter headway than the decree gives for weekdays. The feed uses the weekday value.
- **First and last bus:** the feed starts at 05:30 (05:50 on Sundays) at the first terminus. All trips end by 22:00.
- **Passing times:** the round-trip time in the decree, divided over the line. Buses are assumed to be faster on rural roads.

**Not included:**
- **Route 7 pilot.** In September 2026 a trial between Ciudad Jardín and San Rafael was announced. No result was found.
- **Later evening buses during the Christmas lights** on routes 12, 19 and 24. The dates could not be confirmed.
- **Fares:** COP 2,600, and COP 2,700 at night, on Sundays and on public holidays in 2026. The 2027 fares are not known yet.

Corrections are welcome as an [issue](https://github.com/ColombiaTransit/gtfs-tunja/issues), in Spanish or English. [PROVENANCE.md](https://github.com/ColombiaTransit/gtfs-tunja/blob/main/data/PROVENANCE.md) describes how the data was made.

Lines, stops and stop names contain data © OpenStreetMap contributors, available under the [ODbL](https://www.openstreetmap.org/copyright).

> **En español:** feed no oficial de las 26 rutas de Mi Ruta. Los recorridos y las frecuencias siguen el Decreto 0086 de 2026. La mayoría de los paraderos y las horas de paso son aproximados.""")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
