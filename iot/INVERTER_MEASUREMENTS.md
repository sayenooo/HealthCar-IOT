# M02 — Inverter archive-backed virtual sensor

No research package is added to the public repository. Use the original archive registered in components/research_packages.json. VerifiedArchive checks the entire ZIP hash, then individual member hashes before returning bytes. No extraction or model deserialization occurs in this layer.

With the subscriber running:

    python -m iot.sensors --source igbt --archive "C:/path/to/HealthCar_Inverter_Original.zip" --limit 30

The input comprises 622 pre-audited historical capture features from 4 laboratory IGBT devices, across 7 sessions. The source clock is elapsed seconds relative to the pinned first capture, not a Unix timestamp. Original epoch, setting epoch, capture index, device/session/member and input SHA-256 are preserved. No future labels or stored model outputs are used.

The subscriber validates source identity and clock consistency, rejects conflicting duplicate captures and uses the existing separate measurement table. The UI displays measurements by source. This is not EV inverter validation or waveform-level feature extraction.

Run the archive integration test with the original ZIP (PowerShell):

    $env:PYTHONPATH = "$PWD\\src;$PWD"
    $env:HEALTHCAR_INVERTER_ZIP = "C:/path/to/HealthCar_Inverter_Original.zip"
    python -m unittest discover -s iot/tests -v

Default hosted CI does not have the private original ZIP. Its archive rejection tests run, while the original archive test is explicitly skipped until the file is supplied. Real broker delivery of IGBT and frozen-model inference remain separate gates.
