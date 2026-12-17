"""Build a county SVG layer from pinned 2017 Census TopoJSON. See GEOGRAPHY.md."""
import argparse
import hashlib
import json
import math
from pathlib import Path


SOURCE_SHA256 = "145aaf5d1433352a6a1d8e86b5f149c7c653f9171baf14aaf75ee66575def1b0"
OUT = Path(__file__).with_name("data") / "counties.json"
WIDTH, HEIGHT, PAD = 500, 550, 6
# Fit computed from all 87 original outlines before rounding. The report
# locations and the map must use this same transform.
FIT = (5232.00486178179, 0.007742344951372805, 0.9579331708270487)


def project(lon, lat):
    x, y = albers(lon, lat)
    scale, x0, y0 = FIT
    return [round(WIDTH / 2 + scale * (x - x0), 4),
            round(HEIGHT / 2 + scale * (y - y0), 4)]


def albers(lon, lat):
    """Spherical Albers equal area, central meridian 94° W, north up in SVG."""
    s1, s2 = math.sin(math.radians(44)), math.sin(math.radians(48))
    n = (s1 + s2) / 2
    rho = math.sqrt(1 + s1 * s2 - 2 * n * math.sin(math.radians(lat))) / n
    theta = n * math.radians(lon + 94)
    return rho * math.sin(theta), rho * math.cos(theta)


def ring(topology, county):
    # Minnesota has 87 single polygons without interior rings in this edition.
    if county["type"] != "Polygon" or len(county["arcs"]) != 1:
        raise ValueError("Unexpected county geometry")
    sx, sy = topology["transform"]["scale"]
    tx, ty = topology["transform"]["translate"]
    points = []
    for i in county["arcs"][0]:
        x = y = 0
        part = []
        for dx, dy in topology["arcs"][i if i >= 0 else ~i]:
            x, y = x + dx, y + dy
            part.append(albers(tx + x * sx, ty + y * sy))
        if i < 0:
            part.reverse()
        if points and points[-1] != part[0]:
            raise ValueError("Disconnected boundary")
        points.extend(part[1:] if points else part)
    if points[0] != points[-1]:
        raise ValueError("Unclosed boundary")
    return points[:-1]


def clearance(point, edges):
    """Distance to the closest edge for interior points, negative outside."""
    x, y = point
    inside, shortest = False, math.inf
    for (ax, ay), (bx, by) in edges:
        dx, dy = bx - ax, by - ay
        if (ay > y) != (by > y) and x < ax + (y - ay) * dx / dy:
            inside = not inside
        u = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
        shortest = min(shortest, math.hypot(x - ax - u * dx, y - ay - u * dy))
    return shortest if inside else -1


def anchor(points):
    # A polygon centroid can lie outside a narrow, concave county. Search a
    # coarse grid first, then refine near the point farthest from a boundary.
    edges = list(zip(points, points[1:] + points[:1]))
    xs, ys = zip(*points)
    x, y = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    step = max(max(xs) - min(xs), max(ys) - min(ys)) / 12
    for limit in (6, 2, 2, 2, 2, 2):
        offsets = range(-limit, limit + 1)
        candidates = [(x + i * step, y + j * step) for i in offsets for j in offsets]
        x, y = max(candidates, key=lambda p: clearance(p, edges))
        step /= 2
    point = round(x, 1), round(y, 1)
    if clearance(point, edges) < 2:
        raise ValueError("No safe marker position")
    return point


def build(raw):
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError("Use counties-10m.json from us-atlas 3.0.1")
    atlas = json.loads(raw)
    counties = sorted((g["id"], g["properties"]["name"], ring(atlas, g))
                      for g in atlas["objects"]["counties"]["geometries"]
                      if g["id"].startswith("27"))
    if [fips for fips, _, _ in counties] != [str(i) for i in range(27001, 27174, 2)]:
        raise ValueError("Unexpected Minnesota FIPS coverage")
    xs, ys = zip(*(p for _, _, pts in counties for p in pts))
    scale = min((WIDTH - 2 * PAD) / (max(xs) - min(xs)),
                (HEIGHT - 2 * PAD) / (max(ys) - min(ys)))
    x0, y0 = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    if not all(math.isclose(a, b, abs_tol=1e-10) for a, b in zip(FIT, (scale, x0, y0))):
        raise ValueError("County fit changed. Recheck report marker projection.")
    features = []
    for fips, name, pts in counties:
        points = [(round(WIDTH / 2 + scale * (x - x0), 1),
                   round(HEIGHT / 2 + scale * (y - y0), 1)) for x, y in pts]
        points = [p for i, p in enumerate(points) if p != points[i - 1]]
        x, y = anchor(points)
        path = "M" + " ".join(f"{px:g},{py:g}" for px, py in points) + "Z"
        features.append(dict(fips=fips, name=name, path=path, x=x, y=y))
    return (json.dumps(features, separators=(",", ":")) + "\n").encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="path to counties-10m.json")
    parser.add_argument("--check", action="store_true", help="compare without writing")
    args = parser.parse_args()
    output = build(args.source.read_bytes())
    if args.check:
        if OUT.read_bytes() != output:
            raise SystemExit("Committed map differs from regenerated geometry")
    else:
        OUT.parent.mkdir(exist_ok=True)
        OUT.write_bytes(output)
    print("Verified 87 county boundaries and interior points")
