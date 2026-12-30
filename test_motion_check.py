"""Regression tests with synthetic coordinates only."""
import contextlib
import io
import json
import math
from pathlib import Path
import unittest

import motion_check as mc

DATA = Path(__file__).resolve().parent / "examples"


class TestPairs(unittest.TestCase):
    def setUp(self):
        self.a, self.b = [mc.load(DATA / name) for name in ("a.json", "b.json")]

    def pair(self, start=0, end=4, strict=False):
        return mc.compare(self.a, self.b, start, end, ["near", "far"], strict=strict)

    def test_demo(self):
        report = self.pair(strict=True)
        self.assertEqual(report["paired_frames"], 5)
        self.assertEqual(report["metadata_unchecked"], [])
        near, far = (report["points"][k] for k in ("near", "far"))
        self.assertEqual(near["a"], near["b"])
        self.assertEqual(near["b"], dict(peak=2, frame=2, max_step=1, end_offset=0))
        self.assertAlmostEqual(far["peak_change"], -0.8)
        self.assertAlmostEqual(far["b"]["max_step"], 0.1)

    def test_inclusive_subwindow_earliest_tie(self):
        self.assertEqual(self.pair(1, 4)["points"]["near"]["b"],
                         dict(peak=1, frame=2, max_step=1, end_offset=1))

    def test_independent_origins_and_euclidean_distance(self):
        p = self.b["frames"]
        p[0]["pos"]["far"] = [9, 10, 11]
        p[1]["pos"]["far"] = [12, 14, 23]
        self.assertEqual(self.pair(0, 1)["points"]["far"]["b"]["peak"], 13)

    def test_zero_motion(self):
        for f in self.b["frames"]:
            f["pos"]["near"] = [0, 0, 0]
        self.assertEqual(self.pair()["points"]["near"]["b"]["frame"], 0)

    def test_metadata_presence(self):
        self.a.pop("fps")
        with self.assertRaisesRegex(ValueError, "mismatch"):
            self.pair()
        self.b.pop("fps")
        self.assertEqual(self.pair()["metadata_unchecked"], ["fps"])
        with self.assertRaisesRegex(ValueError, "Missing metadata"):
            self.pair(strict=True)

    def test_metadata_values(self):
        for field, value in (("fps", 24), ("space", "world"), ("unit", "m"),
                             ("input_id", "other"), ("fps", True), ("fps", 0),
                             ("fps", math.inf), ("unit", None), ("space", " ")):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                mc.compare(self.a, dict(self.b, **{field: value}), 0, 4, ["near"])

    def test_bad_coordinates(self):
        for xyz in ([0, 1], None, [True, 0, 1], [1, 0, math.nan], [0, 0, float("inf")],
                    [10 ** 500, 0, 0], {"x": 1}, ["1", 0, 1]):
            self.b["frames"][1]["pos"]["near"] = xyz
            with self.subTest(xyz=xyz), self.assertRaises(ValueError):
                self.pair()

    def test_distance_overflow(self):
        for f, value in zip(self.b["frames"], (1e308, -1e308)):
            f["pos"]["near"] = [value, 0, 0]
        with self.assertRaisesRegex(ValueError, "numeric range"):
            self.pair()

    def test_missing_duplicate_reordered_or_bad_frames(self):
        f = self.b["frames"]
        for sequence in (f[:1] + f[2:], f + f[-1:], f[::-1], f[:-1], [], None,
                         [dict(f[0], n=False)], [None], [dict(f[0], pos={})],
                         [dict(f[0], pos=5)]):
            with self.assertRaises(ValueError):
                mc.compare(self.a, dict(self.b, frames=sequence), 0, 4, ["near"])

    def test_event(self):
        self.a["frames"][1]["name"] = "another"
        with self.assertRaisesRegex(ValueError, "labels at 1"):
            self.pair()

    def test_duplicate_json_keys(self):
        with self.assertRaisesRegex(ValueError, "Duplicate JSON"):
            json.loads('{"pos":{"near":1,"near":2}}', object_pairs_hook=mc.unique)

    def test_invalid_selection(self):
        for args in ((0, 0, ["far"]), (3, 2, ["far"]), (0, 4, ["far", "far"]),
                     (0, 4, []), (-1, 4, ["near"]), (0, 5, ["near"]), (0, 4, ["absent"])):
            with self.assertRaises(ValueError):
                mc.compare(self.a, self.b, *args)


class TestCli(unittest.TestCase):
    def invoke(self, left="a", right="b", *extra):
        out, err = io.StringIO(), io.StringIO()
        args = [str(DATA / (k + ".json")) for k in (left, right)]
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                status = mc.main(args + ["0", "4", "near", "far", *extra])
            except SystemExit as exc:
                status = exc.code
        return status, out.getvalue(), err.getvalue()

    def test_machine_readable(self):
        status, out, err = self.invoke()
        self.assertEqual((status, err), (0, ""))
        self.assertEqual(json.loads(out)["paired_frames"], 5)

    def test_thresholds(self):
        self.assertEqual(self.invoke("a", "b", "--max-growth", "0")[0], 0)
        self.assertEqual(self.invoke("b", "a", "--max-growth", "0.8")[0], 0)
        status, out, err = self.invoke("b", "a", "--max-growth", "0.5")
        self.assertEqual(status, 1)
        self.assertEqual(json.loads(out)["points"]["far"]["peak_change"], 0.8)
        self.assertIn("far", err)

    def test_input_errors(self):
        self.assertEqual(self.invoke("absent")[0], 2)
        for invalid in ("NaN", "-1", "inf"):
            self.assertEqual(self.invoke("a", "b", "--max-growth", invalid)[0], 2)

    def test_table(self):
        self.assertIn("peak frame A/B", self.invoke("a", "b", "--table")[1])


if __name__ == "__main__":
    unittest.main()
