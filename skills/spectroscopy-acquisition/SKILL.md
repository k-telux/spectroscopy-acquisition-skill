---
name: spectroscopy-acquisition
description: Design, implement, or audit spectroscopy acquisition software for lab experiments with spectrometers, cameras, shutters, DAQ triggers, stages, source meters, or power meters. Use for CW mapping, pump-probe, multi-axis scans, simulation, frame pairing and data integrity. For offline analysis alone use the project's analysis workflow.
---

# Spectroscopy acquisition

Build the smallest working acquisition slice around the experiment's **unit of valid data**. For CW it might be one calibrated frame at an independently verified coordinate. For a modulated experiment it may take a complete burst plus phase evidence. Write down that contract before changing a driver.

## Start from the lab's actual constraints

1. Inspect the existing application, tests, instrument models, units, wiring and sample data supplied by the lab. Identify the owner of each output, interlocks, state readbacks and the observation that authorizes the next step. Preserve tested behavior outside the request.
2. Separate **known**, **requested** and **measured** parameters. Ask for missing information when it changes a physical decision. Leave unresolved outputs unavailable and continue in simulation. Never infer a safe voltage, origin, output level or optical state from a software default. Do not operate equipment as part of software development without explicit lab authorization for that operation.
3. Choose one scan order, one valid sample and one failure to implement end to end first. Extend with the other scan orders, devices and UI when that slice passes. Retain the user's chosen language, SDK and application style.

## Assemble by responsibility

- **Plan.** Freeze validated configuration at Scan. Resolve physical aliases, check total work before materializing grids, transform all coordinates to device units, verify travel and quantized targets, preserve requested order and give each visit a stable index. Keep repeated values if intentional. See [scan and instrument contracts](references/controls.md).
- **Execution.** Use one owner for the session and serialize manual and scan commands. Send immutable observations to the UI. Check cancellation after blocking calls and immediately before each new output. Close or disarm each owned resource independently according to the lab policy. Surface unresolved states even when Stop was pressed. Never replay a queued command after failure.
- **Evidence.** Associate every reading with a run, point, repeat, attempt and frame. Authenticate its provenance from the actual SDK/file event. Reject mixed or ambiguous batches before averaging. See [frame validation and storage](references/data.md) for wavelength, phase, formulas and recovery.
- **Delivery.** Run a nominal scan, a repeat without restarting, targeted fault injections and a clean-environment test. Report exactly which paths passed. Keep simulation, GUI verification and physical commissioning separate. Use [acceptance checks](references/acceptance.md) to choose cases for the hardware in scope.

## Starting a new program

For a new Python project, copy [scan.py](assets/scan.py), [demo.py](assets/demo.py) and [test_scan.py](assets/test_scan.py) into an empty development directory. For other languages use the same behavioral tests. Run from that directory with Python 3.11+ using the standard library only.

```sh
python -B test_scan.py -v
python -B scan.py --mode cw --out sim-runs
python -B scan.py --mode paired --outer delay --out sim-runs
```

The starter models a synchronous synthetic bench. `pairs` counts repeated frames in CW and repeated OFF/ON pairs in paired mode. `delay_ps=(0.0,)` is a placeholder for CW, with no delay device implied. `Bench` is a port to adapt, `Simulated` is the only implementation. Adapters declare a stable ASCII source identifier and the calibrated wavelength grid before the first sample. Return plain lists or tuples of finite numbers. Preflight and cleanup return None on success and raise on failure. Keep dry runs unable to load real drivers. For a live application add bounded I/O, resource ownership, lab-specific readback and shutdown, validated calibration, and independent physical acceptance. Report unsupported operations explicitly.

Deliver the requested program or audit, the input and output conventions, runnable verification commands, and remaining lab decisions. Use the lab's preferred language for the explanation.

For a three-bias CW scan, delay-first pump-probe and interrupted-run recovery, run the demo in a scratch directory with assertions enabled, then run the recovery command it prints. The recovery example is limited to its own synthetic fixture. It never resumes hardware.
