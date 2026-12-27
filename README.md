# Spectroscopy Acquisition

[中文说明](README.zh-CN.md) · [Skill](skills/spectroscopy-acquisition/SKILL.md) · [Offline example](skills/spectroscopy-acquisition/assets/scan.py) · [MIT](LICENSE)

Use this Codex skill to build a spectroscopy acquisition program around your experiment. It separates the scan plan, instrument adapters, frame validation, reduction, storage and UI. The included Python example creates synthetic spectra on a laptop. It contains no vendor SDKs, hardware drivers, real wiring, lab settings or measured spectra.

## Install the skill

Ask Codex to install the subdirectory below using its skill installer. Use it on your next turn.

```text
Use $skill-installer to install https://github.com/k-telux/spectroscopy-acquisition-skill/tree/main/skills/spectroscopy-acquisition
```

Alternatively, download the repository and copy the whole `skills/spectroscopy-acquisition` directory into your own Codex skills directory (normally `~/.codex/skills/`). Keep the existing copy if you have local edits. The installed folder must contain `SKILL.md` directly.

Try a concrete request.

```text
Use $spectroscopy-acquisition to build a simulated CW mapping tool with
three gate biases. Keep the previous spectrum visible until a new point
is valid. Test a timeout, an out-of-range target and a failed shutter close.
Leave hardware disabled.
```

## Run without Codex

Python 3.11 or newer, standard library only. From the cloned repository run these commands in a fresh working copy.

```sh
cd skills/spectroscopy-acquisition/assets
python -B test_scan.py -v
python -B scan.py --mode cw --out sim-runs
python -B scan.py --mode paired --outer delay --out sim-runs
python -B demo.py
```

Prefer a disposable working copy. Failure logs may include absolute paths from the local machine. Review and redact diagnostics before sharing them.

The two CLI scans use two synthetic biases. [demo.py](skills/spectroscopy-acquisition/assets/demo.py) uses three, puts delay on the outer loop for paired acquisition, then injects a missing ON frame at point 6 of 12. Run the recovery command it prints. Expect five committed points and no automatic restart. This exercise verifies this particular synthetic dataset. Do not apply the fixture recovery script to experimental data.

Recovery requires a local filesystem supporting hard links. It publishes a complete CSV without replacing an existing one. A failed write can be retried. Quarantine contradictory completion and failure markers.

| In a run folder | Meaning |
| --- | --- |
| `plan.json` | Synthetic source, schema version, run ID, coordinates, ordering and repeat count |
| `point-N.json` | One accepted point with readbacks, frame tickets, wavelength axis, raw counts and signal |
| `spectra.csv` | Derived wide table. A missing ratio is empty. JSON uses null. |
| `complete.json` | Created after all points and successful cleanup |
| `incomplete.json` | Diagnostic when the failure can be recorded. Treat any run without a completion marker as incomplete. |

The starter averages CW counts or the individual pair ratios `(ON − OFF) / OFF`. It retains complete points only. The synthetic adapter returns one immutable frame per call, and sample positions are checked at each point. The sample uses exact readback equality and illustrative bounds. A real implementation needs calibrated tolerances, independent exposure and phase evidence, a tested stop policy, native raw data retention and hardware-specific acceptance.

## Adapt for a lab

- [Control flow and instrument contracts](skills/spectroscopy-acquisition/references/controls.md) cover motion, bias, power metering, DAQ line ownership and UI state.
- [Frame integrity and recovery](skills/spectroscopy-acquisition/references/data.md) covers external modulation, order, calibration and pairing.
- [Acceptance checks](skills/spectroscopy-acquisition/references/acceptance.md) turn realistic faults into test cases.

Separate simulation from commissioning. Before any real output, confirm device-specific settings, interlocks and shutdown behavior with the responsible operator. No physical timing or hardware compatibility is certified here.
