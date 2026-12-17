# Minnesota county boundaries

[The map layer](data/counties.json) uses all 87 Minnesota county polygons from the U.S. Census Bureau’s [2017 cartographic boundaries](https://www2.census.gov/geo/tiger/GENZ2017/shp/), redistributed as simplified TopoJSON in [us-atlas 3.0.1](https://www.npmjs.com/package/us-atlas/v/3.0.1). The map describes county geography at a statewide scale. It cannot locate individual flood sites or support parcel-level analysis.

The county FIPS code joins these outlines to **2024** counts. The active source appears above the map. Each source has its own grid for 80 represented counties. Zero means the selected group had no eligible events in that source. The other seven counties are hatched. The published shortlist alone cannot establish a zero.

[geography.py](geography.py) decodes shared arcs, applies a spherical Albers equal-area projection centered on 94° W with standard parallels at 44° and 48° N, and fits all counties uniformly to the SVG viewBox `0 0 500 550`. Each record includes its five-digit `fips`, county `name`, closed SVG `path` and interior marker coordinates `x` and `y`. The markers are label positions with clearance from the edges. They do not identify storm locations.

The **Investigation** view adds a separate layer of [NOAA event starts](EPISODE.md) to an enlarged St. Louis County outline. It projects the reported latitudes and longitudes with the same Albers transformation. The 32 reports occupy 30 distinct points. Use the report selector to reach both events at either shared location. These approximate coordinates cannot establish flood extent, storm tracks or parcel damage.

## Rebuild or verify

Run these commands from the repository root with npm, tar and Python 3. The dashboard uses the committed geometry offline. Only rebuilding the geometry requires the npm package.

```sh
workdir="$(mktemp -d)"
npm pack us-atlas@3.0.1 --ignore-scripts --pack-destination "$workdir"
tar -xzf "$workdir/us-atlas-3.0.1.tgz" -C "$workdir" package/counties-10m.json
python portfolio/geography.py "$workdir/package/counties-10m.json" --check
```

The script checks the source SHA-256 digest, the exact set of Minnesota FIPS codes, connected and closed rings, and an interior marker for each county. The `--check` option compares the regenerated file with the committed bytes. Omit that option to regenerate the file.

## us-atlas license

Retain this notice with copies of the map.

```text
Copyright 2013-2019 Michael Bostock

Permission to use, copy, modify, and/or distribute this software for any purpose
with or without fee is hereby granted, provided that the above copyright notice
and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH
REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY AND
FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT,
INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS
OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER
TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF
THIS SOFTWARE.
```
