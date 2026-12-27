import csv
import json
import os
import tempfile
from contextlib import chdir, redirect_stdout
from io import StringIO
import unittest
from dataclasses import replace
from pathlib import Path
from threading import Event
from unittest.mock import patch

import demo
import scan


class TestScan(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.stop = Event()
        self.plan = scan.Plan((0., 3.), (-.2, .2))
        self.dev = scan.Simulated()

    def start(self, **changes):
        return scan.run(self.root, replace(self.plan, **changes), self.dev, self.stop)

    def test_order_and_identity(self):
        for outer, expected in [("gate", ["00","01","10","11"]), ("delay", ["00","10","01","11"])]:
            folder = self.start(outer=outer)
            self.assertEqual(json.loads((folder / "complete.json").read_text())["points"], 4)
            with (folder / "spectra.csv").open() as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual([r["gate_index"] + r["delay_index"] for r in rows], expected)
            self.assertAlmostEqual(float(rows[0]["724.0 nm"]), .02)
            self.assertEqual(rows[0]["source"], "synthetic")
            self.assertEqual(rows[0]["run"], folder.name)
            self.assertTrue(self.dev.finished)
        self.assertEqual(len(list(self.root.iterdir())), 2)

    def test_cw(self):
        folder = self.start(mode="cw", delay_ps=(0.,))
        pt = json.loads((folder / "point-0.json").read_text())
        self.assertEqual(pt["quantity"], "counts")
        self.assertEqual(pt["signal"][24], 1010)

    def test_plan_rejected_before_move(self):
        for values in [(), (float("nan"),), (True,), (0., 5.), tuple(range(10001))]:
            with self.assertRaises(ValueError):
                self.start(gate_v=values)
        self.assertFalse(hasattr(self.dev, "gate"))
        self.assertFalse(list(self.root.iterdir()))

    def test_point_one_is_not_point_ten(self):
        one = self.root / "one"
        one.mkdir()
        a = one / "p1.spe"
        for file in (a, one / "p10.spe", self.root / "p1.spe"):
            file.write_text("sample")
            if file == a:
                self.assertEqual(scan.verified_file(one, a.name, file), file)
            else:
                with self.assertRaises(ValueError):
                    scan.verified_file(one, a.name, file)
            self.assertTrue(file.exists())

    def test_bad_frame_never_committed(self):
        capture = self.dev.capture
        for change in [dict(ticket="old"), dict(state="off"), dict(wavelength_nm=()),
                       dict(wavelength_nm=tuple(float(i) for i in range(51))),
                       dict(counts=(float("nan"),)*51)]:
            def broken(ticket, state, stop):
                f = capture(ticket, state, stop)
                return replace(f, **change) if state == "on" else f
            self.dev.capture = broken
            with self.assertRaises(ExceptionGroup):
                self.start()
        self.assertFalse(list(self.root.rglob("point-*.json")))
        self.assertEqual(len(list(self.root.rglob("incomplete.json"))), 5)
        self.assertFalse(list(self.root.rglob("complete.json")))

    def test_reused_sdk_buffer(self):
        self.dev.wavelength_nm = (700.,)
        buffer = [0.]
        def capture(ticket, state, stop):
            buffer[0] = 100. if state == "off" else 110.
            return scan.Frame(ticket, state, (700.,), buffer)
        self.dev.capture = capture
        folder = self.start()
        pt = json.loads((folder / "point-0.json").read_text())
        self.assertEqual(pt["signal"], [.1])
        self.assertEqual(pt["frames"][0]["counts"], [100.])

    def test_boolean_is_not_numeric_evidence(self):
        with self.assertRaises(ValueError):
            scan.validate_frame(scan.Frame("id","cw",(False,), (True,)), "id","cw",None)
        with patch.object(self.dev, "position", return_value=(False, False)):
            with self.assertRaises(ExceptionGroup):
                self.start(gate_v=(0.,), delay_ps=(0.,))
        self.assertFalse(list(self.root.rglob("complete.json")))

    def test_bad_adapter_contract(self):
        for source in (None, "", "=1", "bad\nsource"):
            with patch.object(self.dev, "source", source), self.assertRaises(ValueError):
                self.start()
        with patch.object(self.dev, "preflight", return_value=False), self.assertRaises(ValueError):
            self.start()
        self.assertFalse(list(self.root.iterdir()))
        with patch.object(self.dev, "finish", return_value=False), self.assertRaises(ExceptionGroup):
            self.start()
        self.assertFalse(list(self.root.rglob("complete.json")))

    def test_first_grid_and_malformed_vectors(self):
        for payload in ({1: "bad", 2: "bad"}, bytes([1, 2]), {1, 2}):
            with self.assertRaises(ValueError):
                scan.numeric_snapshot(payload)
        with patch.object(self.dev, "position", return_value={-.2: "bad", 0.: "bad"}), self.assertRaises(ExceptionGroup):
            self.start()
        for axis in (self.dev.wavelength_nm[:-1], tuple(x+100 for x in self.dev.wavelength_nm)):
            def wrong(ticket, state, stop):
                return scan.Frame(ticket, state, axis, [100.]*len(axis))
            with patch.object(self.dev, "capture", wrong), self.assertRaises(ExceptionGroup):
                self.start()
        self.assertFalse(list(self.root.rglob("point-*.json")))

    def test_interrupt_after_commit(self):
        publish = os.replace
        def interrupt(temp, path):
            publish(temp, path)
            if path.name == "complete.json":
                raise KeyboardInterrupt()
        with patch("scan.os.replace", interrupt), self.assertRaises(KeyboardInterrupt):
            self.start()
        self.assertEqual(len(list(self.root.rglob("complete.json"))), 1)
        self.assertFalse(list(self.root.rglob("incomplete.json")))

    def test_unknown_commit_state_preserves_failure(self):
        write = scan.save
        def fail(path, data):
            if path.name == "complete.json":
                raise OSError("completion write")
            write(path, data)
        stat = Path.stat
        def offline(path, *args, **kwargs):
            if path.name == "complete.json":
                raise PermissionError("probe failed")
            return stat(path, *args, **kwargs)
        with patch("scan.save", fail), patch.object(Path, "stat", offline):
            with self.assertRaisesRegex(OSError, "completion write") as err:
                self.start()
        self.assertIn("status unknown", err.exception.__notes__[0])
        self.assertFalse(list(self.root.rglob("incomplete.json")))

    def test_source_change(self):
        original = self.dev.capture
        def switched(*args):
            self.dev.source = "other"
            return original(*args)
        with patch.object(self.dev, "capture", switched), self.assertRaises(ExceptionGroup):
            self.start()
        self.assertFalse(list(self.root.rglob("point-*.json")))
        self.assertTrue(self.dev.finished)

    def test_recovery_data_and_disk_failure(self):
        with chdir(self.root), redirect_stdout(StringIO()):
            demo.simulate()
            folder, = Path("lost").iterdir()
            output = Path("partial-" + folder.name + ".csv")
            raw = folder / "point-0.json"
            original = raw.read_bytes()
            for field in ("gate_index", "counts"):
                pt = json.loads(original)
                if field == "counts":
                    for f in pt["frames"]:
                        f["counts"] = [2*x for x in f["counts"]]
                else:
                    pt[field] = False
                raw.write_text(json.dumps(pt))
                with self.assertRaises(ValueError):
                    demo.recover(folder)
            raw.write_bytes(b'{"point":999,' + original[1:])
            with self.assertRaises(ValueError):
                demo.recover(folder)
            raw.write_bytes(original)
            status = folder / "incomplete.json"
            data = json.loads(status.read_bytes())
            status.write_text(json.dumps(dict(data, reason=[f"missing spectrum: {folder.name}-5-3 second ON"])))
            with self.assertRaises(ValueError):
                demo.recover(folder)
            status.write_text(json.dumps(data))
            with patch("demo.csv.writer") as writer, self.assertRaises(OSError):
                writer.return_value.writerows.side_effect = OSError("disk full")
                demo.recover(folder)
            self.assertFalse(output.exists())
            demo.recover(folder)
            with self.assertRaises(FileExistsError):
                demo.recover(folder)
            self.assertEqual(output.read_bytes(), (folder/"spectra.csv").read_bytes())

    def test_invalid_pair(self):
        a = scan.Frame("1", "off", (600.,), (0.,))
        b = replace(a, ticket="2", state="on", counts=(1.,))
        plan = replace(self.plan, pairs=1)
        self.assertEqual(list(scan.reduce_point([a, b], plan)), [None])
        frames = [replace(a if j % 2 == 0 else b, counts=(v,), ticket=str(j))
                  for j, v in enumerate((100., 120., 200., 180.))]
        # Equal weight for each pair. A ratio of sums would give zero.
        self.assertAlmostEqual(next(scan.reduce_point(frames, self.plan)), .05)
        self.assertEqual(list(scan.reduce_point(frames[:2] + [a, b], self.plan)), [None])
        with self.assertRaises(ValueError):
            list(scan.reduce_point([a], plan))

    def test_cancel_at_position_and_cleanup_failure(self):
        with patch.object(self.dev, "position", side_effect=lambda g,t,s: (s.set() or (g,t))), \
             patch.object(self.dev, "capture") as capture, \
             patch.object(self.dev, "finish", side_effect=OSError("output unknown")):
            with self.assertRaises(ExceptionGroup) as caught:
                self.start()
        capture.assert_not_called()
        self.assertEqual([type(e) for e in caught.exception.exceptions], [scan.Cancelled, OSError])
        self.assertFalse(list(self.root.rglob("complete.json")))

    def test_partial_data_survive(self):
        call = self.dev.capture
        def lost(ticket, state, stop):
            if ticket.endswith("-1-0"):
                raise TimeoutError("missing spectrum")
            return call(ticket, state, stop)
        self.dev.capture = lost
        with self.assertRaises(ExceptionGroup):
            self.start()
        self.assertEqual(len(list(self.root.rglob("point-*.json"))), 1)
        self.assertFalse(list(self.root.rglob("complete.json")))
        self.assertTrue(self.dev.finished)

    def test_table_failure_preserves_raw_point(self):
        with patch("scan.csv.writer") as writer:
            writer.return_value.writerow.side_effect = OSError("disk full")
            with self.assertRaises(ExceptionGroup):
                self.start()
        self.assertEqual(len(list(self.root.rglob("point-0.json"))), 1)
        self.assertFalse(list(self.root.rglob("complete.json")))
        self.assertTrue(self.dev.finished)


if __name__ == "__main__":
    unittest.main()
