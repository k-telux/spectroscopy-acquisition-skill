# Acceptance checks

Use a synthetic acquisition first. Inject faults at the boundary used by production code, including after a successful previous run. Examine commands, state transitions and persisted bytes. Distinguish simulator assumptions from physical evidence.

| Injection | Check |
|---|---|
| Conflicting resources, invalid sign, out-of-range final axis value or invalid imported config | No new output or motion. Active settings unchanged. |
| Two scan orders with repeated values | Compare route and complete index sets. Check first and last point, flyback, repetitions and cross-axis changes. |
| Off-target position, bias drift, overload or uncertainty in motor position | Point refused or explicitly invalid under the declared policy. Verify no silent relabeling. |
| Stop during positioning, callback, trigger wait or file commit | Inspect actual sequence. No new exposure after cancellation is observed. Earlier commits survive. |
| Failure of one shutdown action during Stop | Other independent recovery actions attempted. Cleanup error visible and new commands blocked. |
| Wrong directory, stale frame, phase slip, corrupt/truncated payload or shifted wavelength grid | No accepted point or successful summary from the bad batch. |
| Storage full on raw, table or final marker | Check raw retention and incomplete state. Simulate a restart and verify recovery without device actions. |
| Cancel during a manual read with an output already enabled | Verify the promised stop action occurs even if the command finishes later. Check each output independently. |
| Reference changed after confirmation or reconnection after lost motor counts | No command to a new absolute position. Require new confirmation after reference verification. |
| Missing samples between valid repeats | Compare the running result and recovered table with an independent calculation and a per-cell valid count. |
| Repeated initialization, manual command after completion, failed next scan | No stale listeners, duplicate sessions, stale banner or changed units on prior plots. |
| GUI | Trigger actions with clicks and keyboard. Capture rendered results and check axes, units, flags, current vs previous runs and error controls. |
| Package | Test clean install, upgrade and uninstall in a disposable environment. Bound deletion to owned paths and preserve unrelated files. |

For bench commissioning, agree on interlocks, permitted ranges and an operator-controlled stop procedure with the lab first. Verify connections and readbacks separately, then independently observe the trigger, exposure and phase across several complete periods. Test a small dataset against a reference before relying on automated sweeps. Document device/firmware/driver versions, settings, timestamps and what was physically measured. Keep unresolved items in the handoff.
