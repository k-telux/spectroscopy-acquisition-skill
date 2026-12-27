"""Offline three-bias demo. Rebuild the failed run from JSON in a fresh process."""
import argparse
import csv
import json
import math
from pathlib import Path
from threading import Event
from unittest.mock import patch

import scan

gates = (-0.1, 0.0, 0.1)
cw = scan.Plan((0.0,), gates, mode="cw")
paired = scan.Plan((-1.0, 0.0, 1.0, 5.0), gates, outer="delay")
axis = tuple(700.0 + k for k in range(51))


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def audit(folder, plan, kept):
    # ponytail: fixed synthetic fixture only. General recovery needs the lab's schema and provenance checks.
    meta = dict(source="synthetic", schema_version=1, run=folder.name)
    assert read(folder / "plan.json") == meta | json.loads(json.dumps(vars(plan)))
    assert {p.name for p in folder.glob("point-*.json")} == {f"point-{p}.json" for p in range(kept)}
    rows = [["point", "gate_index", "delay_index", "gate_v", "delay_ps", "quantity",
             "source", "run", *[f"{x} nm" for x in axis]]]
    for p in range(kept):
        j, i = divmod(p, len(gates))
        v, t = gates[i], plan.delay_ps[j]
        pt = read(folder / f"point-{p}.json")
        assert meta.items() <= pt.items()
        assert (pt["point"], pt["gate_index"], pt["delay_index"]) == (p, i, j)
        assert pt["readback"] == dict(gate_v=v, delay_ps=t)
        states = ("cw", "cw") if plan.mode == "cw" else ("off", "on", "off", "on")
        frames = []
        for k, (raw, state) in enumerate(zip(pt["frames"], states, strict=True)):
            f = scan.Frame(raw["ticket"], raw["state"], tuple(raw["wavelength_nm"]), tuple(raw["counts"]))
            scan.validate_frame(f, f"{folder.name}-{p}-{k}", state, axis)
            frames.append(f)
        signal = list(scan.reduce_point(frames, plan))
        assert signal == pt["signal"]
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
    def missing(ticket, state, stop):
        if ticket.endswith("-5-3"):
            assert state == "on"
            raise TimeoutError(f"missing spectrum: {ticket} second ON")
        return capture(ticket, state, stop)

    before = set(Path("lost").glob("*"))
    with patch.object(bench, "capture", side_effect=missing) as calls:
        try:
            scan.run("lost", paired, bench, Event())
        except ExceptionGroup as exc:
            error, = exc.exceptions
            assert isinstance(error, TimeoutError) and "second ON" in str(error)
        else:
            raise AssertionError("Missing ON was accepted")
        assert bench.finished and calls.call_count == 24
    folder, = set(Path("lost").glob("*")) - before
    print(folder, "incomplete, recover with")
    print("python -E -B -S demo.py --recover", folder)


def recover(folder):
    assert not (folder / "complete.json").exists()
    failure = read(folder / "incomplete.json")
    assert dict(source="synthetic", schema_version=1, run=folder.name).items() <= failure.items()
    assert f"missing spectrum: {folder.name}-5-3 second ON" in failure["reason"]
    rows = audit(folder, paired, 5)
    output = Path(f"partial-{folder.name}.csv")
    with output.open("x", newline="", encoding="utf-8") as stream:
        csv.writer(stream).writerows(rows)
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
