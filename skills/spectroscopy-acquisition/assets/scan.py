"""Offline spectroscopy starter, Python 3.11+. All quantities and limits are illustrative."""
import argparse
import csv
import json
import math
import os
from dataclasses import asdict, dataclass
from itertools import product
from pathlib import Path
from threading import Event
from typing import Protocol
from uuid import uuid4


@dataclass(frozen=True)
class Plan:
    delay_ps: tuple[float, ...]
    gate_v: tuple[float, ...]
    outer: str = "gate"
    mode: str = "paired"
    pairs: int = 2

    def validate(self):
        if type(self.outer) is not str or type(self.mode) is not str:
            raise ValueError("invalid mode type")
        if self.outer not in ("gate", "delay") or self.mode not in ("cw", "paired"):
            raise ValueError("unknown order or mode")
        if type(self.pairs) is not int or not 1 <= self.pairs <= 100:
            raise ValueError("invalid repeat count")
        if len(self.delay_ps) * len(self.gate_v) * self.pairs not in range(1, 10001):
            raise ValueError("example supports 1..10000 point-repeats")
        for values in (self.delay_ps, self.gate_v):
            if type(values) is not tuple or any(type(v) not in (int, float) or not math.isfinite(v) for v in values):
                raise ValueError("supply finite numeric tuples")
        if self.mode == "cw" and self.delay_ps != (0.0,):
            raise ValueError("CW uses a single placeholder delay")

    def route(self):
        axes = (range(len(self.gate_v)), range(len(self.delay_ps)))
        for i, j in product(*(axes if self.outer == "gate" else axes[::-1])):
            yield (i, j) if self.outer == "gate" else (j, i)


@dataclass(frozen=True)
class Frame:
    ticket: str
    state: str
    wavelength_nm: tuple[float, ...]
    counts: tuple[float, ...]


class Bench(Protocol):
    """Single owner. A real adapter needs separate lab-specific authorization and acceptance."""
    source: str
    wavelength_nm: tuple[float, ...]
    def preflight(self, plan: Plan) -> None: ...
    def position(self, gate_v: float, delay_ps: float, stop: Event) -> tuple[float, float]: ...
    def capture(self, ticket: str, state: str, stop: Event) -> Frame: ...
    def finish(self) -> None: ...


class Cancelled(Exception):
    pass


def check(stop):
    if stop.is_set():
        raise Cancelled("stop requested")


class Simulated:
    source = "synthetic"
    wavelength_nm = tuple(700.0 + i for i in range(51))

    def preflight(self, plan):
        if any(abs(v) > 1 for v in plan.gate_v) or any(abs(t) > 100 for t in plan.delay_ps):
            raise ValueError("outside synthetic scan range")

    def position(self, gate_v, delay_ps, stop):
        check(stop)
        self.gate, self.delay = gate_v, delay_ps
        return self.gate, self.delay

    def capture(self, ticket, state, stop):
        check(stop)
        axis = self.wavelength_nm
        amplitude = 1000 * (1 + 0.2 * self.gate)
        change = 0.02 * math.exp(-abs(self.delay) / 5) if state == "on" else 0
        y = tuple((50 + amplitude * math.exp(-((w - 724) / 6)**2)) * (1 + change) for w in axis)
        return Frame(ticket, state, axis, y)

    def finish(self):
        self.finished = True


def verified_file(batch_dir, expected_leaf, reported):
    """For a file adapter, call only after the SDK confirms this fresh batch has closed."""
    path = Path(reported)
    expected = Path(batch_dir).resolve(strict=True) / expected_leaf
    if (not expected_leaf or Path(expected_leaf).name != expected_leaf or not path.is_absolute()
            or path.is_symlink() or not path.is_file() or path.resolve(strict=True) != expected):
        raise ValueError("unexpected spectrum path")
    return expected


def numeric_snapshot(values):
    if type(values) not in (tuple, list):
        raise ValueError("expected a numeric list or tuple")
    values = tuple(values)
    if any(type(v) not in (float, int) or not math.isfinite(v) for v in values):
        raise ValueError("expected finite Python numbers")
    return values


def validate_frame(frame, ticket, state, axis):
    if frame.ticket != ticket or frame.state != state:
        raise ValueError("wrong acquisition or phase")
    x, y = numeric_snapshot(frame.wavelength_nm), numeric_snapshot(frame.counts)
    if not x or len(x) != len(y):
        raise ValueError("invalid calibration or counts")
    if any(a >= b for a, b in zip(x, x[1:])) or (axis is not None and axis != x):
        raise ValueError("wavelength grid changed or unordered")
    return Frame(ticket, state, x, y)


def reduce_point(frames, plan):
    states = ("cw",) if plan.mode == "cw" else ("off", "on")
    if tuple(f.state for f in frames) != states * plan.pairs:
        raise ValueError("incomplete or misordered batch")
    for values in zip(*(f.counts for f in frames), strict=True):
        if plan.mode == "cw":
            yield math.fsum(values) / plan.pairs
        else:
            off = values[::2]
            # One bad denominator invalidates this wavelength for the entire point.
            if min(off) <= 0:
                yield None
            else:
                yield math.fsum((b-a)/a for a,b in zip(off, values[1::2], strict=True)) / plan.pairs


def save(path, data):
    temp = path.with_name(path.name + ".part")
    with temp.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, allow_nan=False)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)


def acquire(folder, plan, bench, stop, metadata, axis):
    states = ("cw",) if plan.mode == "cw" else ("off", "on")
    quantity = "counts" if plan.mode == "cw" else "delta_R_over_R"
    with (folder / "spectra.csv").open("x", encoding="utf-8", newline="") as stream:
        out = csv.writer(stream)
        for p, (g, t) in enumerate(plan.route()):
            check(stop)
            target = (plan.gate_v[g], plan.delay_ps[t])
            measured = numeric_snapshot(bench.position(*target, stop))
            check(stop)
            if measured != target:  # Exact equality is for the simulator. Validate physical tolerances separately.
                raise ValueError("position not verified")
            frames = []
            for i, state in enumerate(states * plan.pairs):
                check(stop)
                ticket = f"{folder.name}-{p}-{i}"
                frame = bench.capture(ticket, state, stop)
                check(stop)
                if bench.source != metadata["source"]:
                    raise ValueError("source changed during acquisition")
                frame = validate_frame(frame, ticket, state, axis)
                frames.append(frame)
            signal = list(reduce_point(frames, plan))
            if any(v is not None and not math.isfinite(v) for v in signal):
                raise ValueError("invalid reduction")
            # Commit the raw point before adding it to the derived table.
            save(folder / f"point-{p}.json", dict(**metadata, point=p, gate_index=g, delay_index=t,
                 readback=dict(gate_v=measured[0], delay_ps=measured[1]),
                 frames=[asdict(f) for f in frames], quantity=quantity, signal=signal))
            check(stop)
            if p == 0:
                out.writerow(["point", "gate_index", "delay_index", "gate_v", "delay_ps", "quantity", "source", "run", *[f"{v} nm" for v in axis]])
            out.writerow([p, g, t, *target, quantity, metadata["source"], folder.name, *signal])
            stream.flush()
        os.fsync(stream.fileno())


def run(root, plan, bench, stop):
    plan.validate()
    check(stop)
    # Read-only. Adapters must release preflight handles and signal failure by raising.
    if bench.preflight(plan) is not None:
        raise ValueError("preflight must return None on success")
    source = bench.source
    if type(source) is not str or not source.isascii() or not source.isidentifier():
        raise ValueError("source must be an ASCII identifier")
    axis = numeric_snapshot(bench.wavelength_nm)
    if not axis or any(a >= b for a, b in zip(axis, axis[1:])):
        raise ValueError("invalid expected wavelength grid")
    check(stop)
    folder = Path(root) / uuid4().hex
    folder.mkdir(parents=True, exist_ok=False)
    metadata = dict(source=source, schema_version=1, run=folder.name)
    save(folder / "plan.json", {**metadata, **asdict(plan)})
    # Only a final marker authorizes downstream consumers to count a complete run.
    publishing = False
    try:
        errors = []
        try:
            acquire(folder, plan, bench, stop, metadata, axis)
        except BaseException as exc:
            errors.append(exc)
        finally:
            try:
                if bench.finish() is not None:
                    raise ValueError("finish must return None on success")
            except BaseException as exc:
                errors.append(exc)
        if errors:
            raise BaseExceptionGroup("acquisition or cleanup failed", errors)
        check(stop)
        publishing = True
        save(folder / "complete.json", {**metadata, "points": len(plan.delay_ps)*len(plan.gate_v)})
    except BaseException as exc:
        if publishing:
            try:
                (folder / "complete.json").stat()
            except FileNotFoundError:
                pass
            except OSError as error:
                exc.add_note(f"completion status unknown: {error}")
                raise exc
            else:
                raise  # Interrupt after the atomic commit. Preserve the original status.
        import traceback
        try:
            save(folder / "incomplete.json", {**metadata, "reason": "".join(traceback.format_exception(exc))})
        except Exception as log_error:
            exc.add_note(f"status write failed: {log_error}")
        raise
    return folder


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description="Generate synthetic spectra only")
    cli.add_argument("--out", type=Path, default=Path("sim-runs"))
    cli.add_argument("--mode", choices=["paired", "cw"], default="paired")
    cli.add_argument("--outer", choices=["gate", "delay"], default="gate")
    flags = cli.parse_args()
    delays = (0.,) if flags.mode == "cw" else (-1., 0., 1., 5.)
    print(run(flags.out, Plan(delays, (-.1, .1), flags.outer, flags.mode), Simulated(), Event()))
