"""Offline three-bias demo. Rebuild the failed run from JSON in a fresh process."""
import argparse
import csv
import json
import math
import os
import tempfile
from pathlib import Path
from threading import Event
from unittest.mock import patch

import scan

gates = (-0.1, 0.0, 0.1)
cw = scan.Plan((0.0,), gates, mode="cw")
paired = scan.Plan((-1.0, 0.0, 1.0, 5.0), gates, outer="delay")
axis = tuple(700.0 + k for k in range(51))


def read(path):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("duplicate field")
        return obj
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def verify(actual, expected):
    # JSON booleans compare equal to 0 and 1 in Python.
    def canonical(value):
        return json.dumps(value, sort_keys=True, allow_nan=False)
    if canonical(actual) != canonical(expected):
        raise ValueError("unexpected fixture data")


def audit(folder, plan, kept):
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    # ponytail: fixed synthetic fixture only. General recovery needs the lab's schema and provenance checks.
    meta = dict(source="synthetic", schema_version=1, run=folder.name)
    verify(read(folder / "plan.json"), meta | vars(plan))
    model = scan.Simulated()
    assert {p.name for p in folder.glob("point-*.json")} == {f"point-{p}.json" for p in range(kept)}
    rows = [["point", "gate_index", "delay_index", "gate_v", "delay_ps", "quantity",
             "source", "run", *[f"{x} nm" for x in axis]]]
    for p in range(kept):
        j, i = divmod(p, len(gates))
        v, t = gates[i], plan.delay_ps[j]
        pt = read(folder / f"point-{p}.json")
        verify({k: pt[k] for k in meta}, meta)
        verify([pt["point"], pt["gate_index"], pt["delay_index"]], [p, i, j])
        verify(pt["readback"], dict(gate_v=v, delay_ps=t))
        model.position(v, t, Event())
        states = ("cw", "cw") if plan.mode == "cw" else ("off", "on", "off", "on")
        frames = []
        for k, (raw, state) in enumerate(zip(pt["frames"], states, strict=True)):
            f = scan.validate_frame(scan.Frame(**raw), f"{folder.name}-{p}-{k}", state, axis)
            reference = model.capture(f.ticket, state, Event())
            if not all(math.isclose(x, y, rel_tol=1e-13) for x, y in zip(f.counts, reference.counts, strict=True)):
                raise ValueError("synthetic raw counts changed")
            frames.append(f)
        signal = list(scan.reduce_point(frames, plan))
        verify(pt["signal"], signal)
        if plan.mode == "cw":
            assert pt["quantity"] == "counts" and signal[24] == 1050 + 200 * v
        else:
            assert pt["quantity"] == "delta_R_over_R"
            assert all(math.isclose(y, 0.02 * math.exp(-abs(t)/5), abs_tol=1e-14) for y in signal)
        rows.append([p, i, j, v, t, pt["quantity"], "synthetic", folder.name, *signal])
    return rows


def simulate():
    bench = scan.Simulated()
    for name, plan, n in [("cw", cw, 3), ("paired", paired, 12)]:
        folder = scan.run(name, plan, bench, Event())
        assert bench.finished and read(folder / "complete.json") == dict(
            source="synthetic", schema_version=1, run=folder.name, points=n)
        assert not (folder / "incomplete.json").exists()
        rows = audit(folder, plan, n)
        with (folder / "spectra.csv").open(newline="") as stream:
            assert list(csv.reader(stream)) == [list(map(str, r)) for r in rows]
        print(folder, "complete", n, "724 nm", [round(r[32], 9) for r in rows[1:]])

    capture = bench.capture
    bench.finished = False
    folder = None

    def missing(ticket, state, stop):
        nonlocal folder
        if ticket.endswith("-5-3"):
            assert state == "on"
            folder = Path("lost") / ticket.split("-")[0]
            raise TimeoutError(f"missing spectrum: {ticket} second ON")
        return capture(ticket, state, stop)

    with patch.object(bench, "capture", side_effect=missing) as calls:
        try:
            scan.run("lost", paired, bench, Event())
        except ExceptionGroup as exc:
            error, = exc.exceptions
            assert isinstance(error, TimeoutError) and "second ON" in str(error)
        else:
            raise AssertionError("Missing ON was accepted")
        assert bench.finished and calls.call_count == 24
    assert folder is not None
    print(folder, "incomplete, recover with")
    print("python -E -B -S demo.py --recover", folder)


def recover(folder):
    if (folder / "complete.json").exists():
        raise ValueError("cannot recover a completed run")
    failure = read(folder / "incomplete.json")
    meta = dict(source="synthetic", schema_version=1, run=folder.name)
    verify({k: failure[k] for k in meta}, meta)
    reason = failure["reason"]
    if type(reason) is not str or f"missing spectrum: {folder.name}-5-3 second ON" not in reason:
        raise ValueError("expected a missing second ON at point six")
    rows = audit(folder, paired, 5)
    output = Path(f"partial-{folder.name}.csv")
    # Publish without overwriting another recovery. Requires a local volume with hard links.
    temp = tempfile.NamedTemporaryFile("w", newline="", encoding="utf-8", dir=output.parent, delete=False)
    try:
        with temp:
            csv.writer(temp).writerows(rows)
            temp.flush()
            os.fsync(temp.fileno())
        os.link(temp.name, output)
    finally:
        Path(temp.name).unlink(missing_ok=True)
    print(output, "5/12 committed, no acquisition attempted")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    parser = argparse.ArgumentParser()
    parser.add_argument("--recover", type=Path)
    args = parser.parse_args()
    if args.recover:
        recover(args.recover)
    else:
        simulate()
