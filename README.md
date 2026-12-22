# GTFS Tunja

GTFS feed for the urban buses of Tunja, Boyacá, Colombia: the 26 routes of Mi Ruta.

**Download:** https://github.com/ColombiaTransit/gtfs-tunja/releases/latest/download/gtfs-tunja.zip

This feed is unofficial. Routes and weekday headways follow the municipal Decreto 0086 of April 2026. **Most bus stops and all passing times are estimates**, because the city publishes no full list of stops or timetable. The [release notes](https://github.com/ColombiaTransit/gtfs-tunja/releases/latest) list all assumptions.

## Building and releasing

```sh
pip install 'holidays>=0.60,<1'
python scripts/build_gtfs.py
```

This writes `build/gtfs-tunja.zip` from the tables in `data/`. The calendar covers three months from the build date; use `--start` for another date. [PROVENANCE.md](data/PROVENANCE.md) describes every table and how it was made.

*Build and validate GTFS* does the same with tests and the MobilityData validator. *Release GTFS* publishes the feed when the data or scripts change on `main`, and every month to extend the calendar. The download address stays the same.

## Research

- [Decreto 0086 as a table](research/decreto-0086-2026.csv): streets, length, round-trip time, headway and fleet per route
- [Review of the stop sources](research/consolidated-stop-review.md), with inventories of [2019](research/municipal-2019-stop-inventory.csv), [2021](research/avenida-norte-2021-map-candidates.csv) and 2024 ([plans](research/uptc-2024-stop-inventory.csv), [satisfaction study](research/uptc-2024-satisfaction-stop-inventory.csv))
- [Other leads for stops](research/stop-source-leads.md)

These notes describe workflows, scripts and data that are no longer in the repository. They are in the history, up to commit `233b66c`.

## Next steps

- Ask the Secretaría de Movilidad for the list of authorised stops.
- Check locally whether the changes in the decree run in practice, above all on routes 7, 12, 14 and 16.
- Find the result of the route 7 pilot of September 2026.
- Add the 2027 fares.
