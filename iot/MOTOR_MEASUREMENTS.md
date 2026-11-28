# Motor measurement transport
Paderborn and PRONOSTIA source feature tables already tracked in Git are decompressed and verified against original EVIDENCE_SHA256.json. Paderborn retains original local timestamps and record IDs (same-second records are allowed); PRONOSTIA uses elapsed seconds. Separate physical bearings and sources are never fused. Only the runtime input features are transmitted; labels and saved predictions are excluded.

    python -m iot.sensors --source paderborn --limit 30
    python -m iot.sensors --source pronostia --limit 30

The shared dashboard shows historical measurement channels with original source clocks in the table; charts use record order. These are original prepared features, not fresh raw waveform extraction or new inference. Frozen model loading remains a separate milestone. Existing Battery measurement databases remain readable.
