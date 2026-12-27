# Scan and instrument contracts

## Example of a control path

An application can keep a registry of experiment capabilities, build a fresh set of adapters for the selected experiment, then run one worker. Typical layers are a setup editor, a frozen plan, an experiment runner, typed device adapters, pure reduction functions, a run store and GUI event consumers. A simulated adapter obeys the same method contracts and can inject a fault on a selected call. For an existing program, map these responsibilities to current code before adding files.

Keep draft settings separate from the active snapshot. Import edits a draft. Save validates the entire draft. Apply only as a complete revision. Invalidate initialization and wiring confirmation after relevant changes. Never restore active outputs from a saved session. Bind a movement confirmation to device identity, reference and absolute target. Refuse motion if any of these change. An unknown motor position stays unknown across page changes and reconnects until an operator verifies the reference.

**State transitions**

| State | Evidence to leave | Prohibited shortcut |
|---|---|---|
| Disconnected | Required sessions opened, identity and capabilities checked | Assuming connection implies output enabled |
| Ready | Snapshot, route and all preflight checks pass | Motion to discover an invalid later point |
| Positioning | Actual settled coordinate inside tolerance with a timestamp | Treating a failed status query as arrival |
| Acquiring | Expected complete data plus identity and phase checks | Trusting a progress counter |
| Committing | Raw evidence and point record written | Counting a plotted trace as saved |
| Stopping | Outstanding actions resolved and all cleanup outcomes known | Clearing a fault because Stop was pressed |
| Fault | Dedicated recovery verifies uncertain outputs, sessions and positions | Retrying old commands automatically |

Recheck cancellation at every I/O boundary. If Stop arrives during a move, a separate decision determines whether the controller can safely abort motion. Serialize this with driver calls. A software cancellation flag alone cannot interrupt an arbitrary SDK call. Use bounded waits and the vendor's supported abort path. Treat an unreachable device as unknown. Ensure manual actions also invalidate stale success banners.

## Compile the route

Store stable integer indices for each experimental axis, repeat and traversal position. Choose axes from actual controls. For gates outside delays, hold each gate for the full delay sweep. For delays outside gates, move the stage once per delay and sweep the gates. For a two-dimensional gate grid, distinguish physical path order from display coordinates. Alternate row direction only if requested. Use the next actual route item across all loops for shutter decisions, including flyback, pause and repeat boundaries.

- Normalize approved Unicode signs before full-token numeric parsing. Reject stray units, missing fields, undefined log crossings, extra stages, nonfinite values and unsupported ranges. Check axis sizes, Cartesian products, raw storage and live array size before allocating. Prevent UI preview from allocating unbounded work.
- Apply calibration and reference offsets before checking device limits. Compare requested and representable positions. Report targets that collapse to one step. Count confirmed pulses only. If motion is uncertain invalidate the software position. A change in direction mapping invalidates the old origin unless independently recalibrated.
- Include initial positioning, returns, pause/resume and end actions in the plan. Check every target before the first side effect, then verify each arrival. Keep requested, measured and time-stamped readbacks separately.

## Device-specific branches

**DAQ and optics.** Canonicalize port names, line aliases and shared routes including multifunction pins. Reject incompatible ownership of a physical line across manual and automated actions. Model polarity, safe state, settling and feedback per line. A successful write is a command acknowledgment. Label it accordingly. For a scanning mirror, an optional park before scanning is appropriate only with a confirmed calibration and lab-approved position. Do not inject a park into a spatial map unless requested.

**Bias.** Keep enabling, reading, ramping and recovering distinct. Query channel identity, programmed level, output, current limit, actual reading and compliance. A request to read must not write. Validate both channels before enabling either. If the lab requires zero setpoints, verify that separately from noisy measured voltage. Ramp from fresh readings, compare every check with the frozen target, and verify the final command took effect. Recheck at each sample. On partial failure record which channel changed. Follow an explicit lab shutdown policy for bias. Do not assume automatic zeroing, disconnecting or holding is safe.

**Meter.** Record tap location relative to attenuation and modulation, sensor, wavelength, effective range, bandwidth, unit, averaging scheme and timestamps. Check after initialization and when measurement starts. Keep average power, peak power and pulse energy distinct. An averaging count is a sample count unless the instrument specifies otherwise. Do not infer a duty correction or integration interval from the count. Mark overloads and unstable readings and define whether the point is invalid or may carry missing power. Avoid changing meter settings on a read-only path.

**UI.** Queue commands to the worker. Include run identity in emitted events, ignore stale results and bind units to the dataset. Render shutter state, interlocks, status and progress from the same current state. Keep a visible unknown/fault state until independently resolved. Throttle plot snapshots without dropping stored data.
