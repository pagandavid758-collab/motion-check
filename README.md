# Motion Check

**Did your animation fix calm the far cheek while keeping the near cheek responsive?**

Motion Check compares named 3D points across two synchronized animation replays. Use it for character rigs, local deformation tests and motion regression checks. It reads JSON files on your machine and writes JSON or a compact table. Python 3.9+ with the standard library is enough.

[中文使用说明](README.zh-CN.md) · [Sample A](examples/a.json) · [Sample B](examples/b.json) · [MIT license](LICENSE)

## Run the example

Download and unpack the [latest release](https://github.com/pagandavid758-collab/motion-check/releases/latest). Open a terminal in the directory containing `motion_check.py`.

```sh
python3 motion_check.py examples/a.json examples/b.json 0 4 near far --strict --table
```

On Windows, replace `python3` with `py -3`. The five synthetic frames show two points during a press and release.

| Point | Baseline peak | Candidate peak | Change | Largest step A / B | End offset A / B |
|---|---:|---:|---:|---:|---:|
| near | 2 mm | 2 mm | 0 mm | 1 / 1 mm | 0 / 0 mm |
| far | 1 mm | 0.2 mm | −0.8 mm | 0.5 / 0.1 mm | 0 / 0 mm |

In this example, the remote point moves 80% less and the contact point still travels the same distance. Both return to their own starting positions. A decrease is useful only if it matches the intended behavior.

## Record your own data

Run the same interaction twice with a fixed time step, identical inputs and a shared random seed. For each point, choose the same landmark or vertex group in both rigs. Transform it into a stable local frame before exporting. For example, remove the rigid head transform to measure cheek motion during a head turn.

Each file contains one JSON object. This two-frame log is a minimal example.

```json
{
  "fps": 30,
  "space": "head-local",
  "unit": "mm",
  "input_id": "press-01",
  "frames": [
    {"n": 45, "name": "press", "pos": {"cheek": [4, 0, 1]}},
    {"n": 46, "name": "press", "pos": {"cheek": [4, 0, 2]}}
  ]
}
```

- Use the same frame rate, coordinate space, distance unit and input identifier. Motion Check compares these fields as declared. It cannot verify the underlying stimulus or perform alignment.
- Pass inclusive start and end indices. At least two consecutive, ordered frames are required. Each frame needs an integer index `n`. Event names must agree at each selected frame. Each requested point must have three finite numeric coordinates.
- With `--strict`, both logs need all four metadata fields. For older logs, the default mode allows fields missing from **both** logs and lists them under `metadata_unchecked`. One-sided omissions and differences are always errors.

## Read the result

Omit `--table` for a machine-readable report. Each point is measured independently in each log, relative to its own position at the first selected frame.

| Field | Definition |
|---|---|
| `peak` | Largest Euclidean distance from the initial position |
| `frame` | Earliest frame attaining that peak |
| `max_step` | Largest distance between adjacent samples |
| `end_offset` | Distance from first to last position in the window |
| `peak_change` | Candidate peak minus baseline peak |

A residual at the end can be intentional. A peak ignores direction, and matching peaks can hide timing differences. Check the peak frame and replay the original action before judging the motion. This tool does not estimate forces, extract landmarks from video or score realism.

## Use in a test suite

```sh
python3 motion_check.py examples/a.json examples/b.json 0 4 far --max-growth 0.1
python3 -m unittest
```

`--max-growth` enables strict metadata checks. The limit uses the input distance unit and applies to each named point separately. Run different point groups separately if they need different tolerances. Use a small tolerance when comparing floating-point output.

| Exit code | Meaning |
|---|---|
| 0 | Valid comparison, within the requested limit if any |
| 1 | At least one peak increased by more than the limit. The report is still written to stdout |
| 2 | Invalid arguments, unreadable logs or incompatible data |

You can also call the library directly.

```python
from pathlib import Path
from motion_check import compare, load

a, b = [load(Path("examples") / name) for name in ("a.json", "b.json")]
report = compare(a, b, 0, 4, ["near", "far"], strict=True)
print(report["points"]["far"]["peak_change"])  # -0.8
```

## Provenance and contributions

The question behind this project grew out of experiments with [Nobody](https://github.com/EddizEge/nobody) by Ediz Ege Mercan. This independent checker contains no engine code, model weights, character meshes or captured performances. Both examples use invented coordinates.

Issues and pull requests are welcome. Include a minimal synthetic input, expected output and the Python version. Keep private recordings and real biometric traces out of public reports. The test suite runs with `python3 -m unittest`.

Released under the [MIT license](LICENSE).
