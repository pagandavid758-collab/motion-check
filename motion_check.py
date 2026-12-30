"""Compare local 3D point motion across two synchronized replay logs."""
import argparse
import json
import math
import sys
from pathlib import Path

__version__ = "0.1.0"
FIELDS = ("fps", "space", "unit", "input_id")


def number(value):
    """Accept finite real coordinates, excluding JSON booleans."""
    try:
        return type(value) in (float, int) and math.isfinite(value)
    except OverflowError:
        return False


def metadata(a, b, strict):
    unknown = []
    for field in FIELDS:
        for row in (a, b):
            if field not in row:
                continue
            val = row[field]
            if field == "fps":
                ok = number(val) and val > 0
            else:
                ok = isinstance(val, str) and val.strip()
            if not ok:
                raise ValueError(f"Invalid metadata: {field}")
        if a.get(field) != b.get(field):
            raise ValueError(f"Metadata mismatch: {field}")
        if field not in a:
            unknown.append(field)
    if strict and unknown:
        raise ValueError("Missing metadata: " + ", ".join(unknown))
    return unknown


def samples(record, start, end, points):
    frames = record.get("frames")
    if not isinstance(frames, list):
        raise ValueError("Expected a frames array")
    rows = []
    for frame in frames:
        if not isinstance(frame, dict) or type(frame.get("n")) is not int:
            raise ValueError("Each frame needs an integer n")
        n = frame["n"]
        if not start <= n <= end:
            continue
        if n != start + len(rows):
            raise ValueError(f"Out of order, missing or duplicate frame near {n}")
        label = frame.get("name")
        if not isinstance(label, str) or not label.strip():
            raise ValueError(f"Missing event name at {n}")
        pos = frame.get("pos")
        if not isinstance(pos, dict):
            raise ValueError(f"Missing pos object at {n}")
        for point in points:
            xyz = pos.get(point)
            if (not isinstance(xyz, (list, tuple)) or len(xyz) != 3 or
                    not all(map(number, xyz))):
                raise ValueError(f"Expected three finite numbers for {point} at {n}")
        rows.append((label, pos))
    if len(rows) != end - start + 1:
        raise ValueError("Incomplete sample window")
    return rows


def measure(rows, point, start):
    coords = [row[point] for _, row in rows]
    distances = [math.dist(coords[0], xyz) for xyz in coords]
    step = [math.dist(x, y) for x, y in zip(coords, coords[1:])]
    if not all(map(math.isfinite, distances + step)):
        raise ValueError("Distances exceed numeric range")
    peak = max(distances)
    return {"peak": peak, "frame": start + distances.index(peak),
            "max_step": max(step), "end_offset": distances[-1]}


def compare(a, b, start, end, points, *, strict=False):
    """Measure each named point relative to its own first sample, inclusive."""
    if not isinstance(a, dict) or not isinstance(b, dict):
        raise ValueError("Top-level JSON objects required")
    if type(start) is not int or type(end) is not int or not 0 <= start < end:
        raise ValueError("Provide at least two samples, 0 <= start < end")
    if (not isinstance(points, (list, tuple)) or not points or
            not all(isinstance(p, str) and p.strip() for p in points) or
            len(set(points)) != len(points)):
        raise ValueError("Supply distinct nonempty point names")
    unknown = metadata(a, b, strict)
    first, second = (samples(r, start, end, points) for r in (a, b))
    for n, (x, y) in enumerate(zip(first, second), start):
        if x[0] != y[0]:
            raise ValueError(f"Unmatched event labels at {n}")
    metrics = {}
    for point in points:
        left, right = (measure(rows, point, start) for rows in (first, second))
        metrics[point] = {"a": left, "b": right,
                          "peak_change": right["peak"] - left["peak"]}
    return {"start": start, "end": end, "paired_frames": len(first),
            "metadata_unchecked": unknown, "points": metrics}


def unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON key: {key}")
        obj[key] = value
    return obj


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def print_table(result, unit):
    if result["metadata_unchecked"]:
        print("Unchecked: " + ", ".join(result["metadata_unchecked"]), file=sys.stderr)
    print(f"{result['paired_frames']} paired frames | {unit}")
    print("point\tpeak A\tpeak B\tchange\tpeak frame A/B\tmax step A/B\tend offset A/B")
    for name, row in result["points"].items():
        a, b = row["a"], row["b"]
        print(f"{json.dumps(name)}\t{a['peak']:.6g}\t{b['peak']:.6g}\t"
              f"{row['peak_change']:+.6g}\t{a['frame']}/{b['frame']}\t"
              f"{a['max_step']:.6g}/{b['max_step']:.6g}\t"
              f"{a['end_offset']:.6g}/{b['end_offset']:.6g}")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", action="version", version="Motion Check " + __version__)
    p.add_argument("a", type=Path, help="baseline JSON")
    p.add_argument("b", type=Path, help="candidate JSON")
    p.add_argument("start", type=int, help="first frame, inclusive")
    p.add_argument("end", type=int, help="last frame, inclusive")
    p.add_argument("points", nargs="+", help="names under each frame's pos")
    p.add_argument("--strict", action="store_true", help="require all four metadata fields")
    p.add_argument("--table", action="store_true", help="print a table instead of JSON")
    p.add_argument("--max-growth", type=float, metavar="LIMIT",
                   help="exit 1 if any peak increases by more than LIMIT (implies --strict)")
    opts = p.parse_args(argv)
    threshold = opts.max_growth
    if threshold is not None and (not math.isfinite(threshold) or threshold < 0):
        p.error("--max-growth requires a finite, nonnegative limit")
    try:
        a, b = load(opts.a), load(opts.b)
        result = compare(a, b, opts.start, opts.end, opts.points,
                         strict=opts.strict or threshold is not None)
    except (ValueError, OverflowError, RecursionError, OSError) as exc:
        p.error(str(exc))
    if opts.table:
        print_table(result, json.dumps(a.get("unit", "unit unspecified"), ensure_ascii=True))
    else:
        print(json.dumps(result, indent=2, allow_nan=False))
    if threshold is not None:
        failed = [key for key, v in result["points"].items() if v["peak_change"] > threshold]
        if failed:
            print("Peak growth exceeds limit: " + json.dumps(failed), file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
