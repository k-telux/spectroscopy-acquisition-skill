# Frame validation and storage

## Decide what one measurement means

| Mode | Evidence before reduction | Fail the point if |
|---|---|---|
| CW | Confirmed coordinate, one or more valid exposures, sensor geometry and axis | Truncated payload, inconsistent ROI or exposure, invalid calibration |
| Controlled shutter | Paired stable states, each with a matching accepted exposure | Extra frame before a trigger, ambiguous state or missing acknowledgment |
| External modulation | Frame-resolved phase evidence or a validated common clock with slip detection | Unmatched phase, missed edge, ambiguous level, extra frame or lost synchronization |

Distinguish what starts acquisition, what clocks each frame and what proves completion. A software “running” flag alone may not mean the camera can accept its first trigger. Use model-specific SDK documentation, frame identifiers, timestamps and validated feedback. An active level and an edge are different contracts. Verify re-arm, polarity, readout, trigger width, repetition, exposure and optical settling at the intended operating point. A modulation period or a frame count alone cannot establish correct pairing. If the hardware cannot observe phase slips, report the limitation and withhold a verified phase claim.

For callbacks, assign an acquisition generation, subscribe before arming and attach the generation to each handler. Ignore late events from other generations. Verify no unexpected frame accumulated immediately before issuing a trigger. Pair each accepted frame with event evidence. Detach on every exit, keep the handle if detach fails, and block re-arming until the old acquisition is idle and resources verified. Independently attempt trigger deassertion, shutter cleanup and camera stop. Retry a whole point only under an explicit bounded policy after successful recovery. Never silently reuse part of a rejected attempt.

## Validate provenance

Create a fresh run directory and point/attempt identifier before acquisition. For file-based SDKs require the actual full path returned by the completion event to match the expected path under the new directory. A substring such as point 1 can also match point 10. If the vendor adds suffixes, derive the exact name from its configuration or use an authoritative mapping. The example `verified_file` checks a reported path against a known leaf. It cannot establish freshness or completion. The adapter must obtain those independently. Never delete files on this evidence alone.

Validate format version, width, height, regions, binning, datatype, byte order, frame count, payload bounds and stride. Reject unsupported or ambiguous layouts. Keep native frame order. A missing wavelength calibration can support a clearly marked pixel-index view only when allowed. Do not invent nanometers. Require a finite monotonic axis and recheck it for every spectrum and repeat. Normalize reversed axes together with their samples or reject. Reject silent drift even when the lengths agree. If resampling is explicitly requested, store native data, grid, method and validity mask.

## Quantities

For paired acquisition, use float arithmetic before subtraction. In the example each pair gives `(ON − OFF) / OFF`, averaged over pairs. If a denominator is nonpositive the corresponding point wavelength is null. A difference in counts has different units. The average of ratios and the ratio of averages can differ. Record the chosen estimator and validity rule. Flag clipping using detector-specific evidence. Store native OFF/ON frames so downstream users can change the estimator. A four-state background correction requires independent optical justification and explicit dark handling.

## Recoverability

- Write a plan plus immutable point records with run identity, indices, requested and observed values, units, monotonic ordering and wall time, instrument and calibration identifiers, raw evidence and quality flags. For large frames use a native file or chunked store with verified references. Separate acquisition success from cleanup success in every summary. Remove local paths and other lab identifiers before sharing diagnostics. Retain raw data until successfully persisted and covered by an agreed retention policy.
- Commit one validated point before updating summaries. A temporary file, flush, sync and same-directory replacement can isolate partial writes on appropriate local filesystems. Validate durability and locking separately for network storage. A CSV row and raw file are separate writes. Rebuild summaries from committed points after a crash.
- Mark success only after all points, finalization and cleanup. Keep errors and cleanup failures together. Treat absence of a completion marker as incomplete even if the log could not be written. If success and failure markers coexist, quarantine the run. The example treats the final rename as the commit point. A late interruption can reach the caller even after the marker is committed. Quarantine rejected data separately. Preserve earlier completed points and never automatically resume motion.
- The starter stores only simulated raw values, plan, indices, readbacks and derived quantities. It uses ascending nm, JSON null and empty CSV fields for invalid ratios. In production add the additional metadata and native evidence above. The simulation's ticket and state are synthetic. A real adapter must independently verify provenance before constructing a frame.
