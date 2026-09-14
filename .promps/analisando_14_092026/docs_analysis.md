
## 6. Open questions for review

1. **Band split:** is 2 sub-bands correct, and what are the exact
   `LOW_FREQUENCY` / `HIGH_FREQUENCY` / `CENTRE_FREQUENCY` per sub-band?
    - **[LB]**: Default should be 1 band. It is possible to use the schema with more bands if other receivers and backends are attached. The numbers indicate the frequency range for each signal chain.

2. **Channel count:** confirm `NUMBER_OF_CHANNELS = 1500` per sub-band and the
   correlator `FFT_LENGTH` / `CHANNEL_BANDWIDTH`.
   - **[LB]**: Nunmer os channels default should be 4 for BINGO, it is the number of RF chains entering the digital backend. NUMBER_OF_SPECTRL_CHANNELS and FFT_LENGTH are the same and only one should be kept.

3. **Polarisation products:** `XXYY` vs a fuller product set
   (`XX, YY, XY, YX` / Stokes `IQUV`)? Does `NUMBER_OF_POLARISATIONS` stay `2`?
   Polarization products indicate which signal chains, typically XRYR for BINGO, where R is a reference colfet
4. **Backend/bitstream:** hashes are confirmed as **SHA256 hex (64 chars) in
   `|S64`**. `MODEL` is an enum (`Skarab`, `USRP`, `Callisto`, `SDR`, `Other`)
   and `CONNECTION_TYPE` is an enum (`1GbE`, `10GbE`, `40GbE`, `USB`, `SERIAL`,
   `PCIe`, `Other`) — confirm the vocabulary is complete. Note: an earlier
   draft used `USRB`; the current enum uses `USRP` — confirm which is intended.

   [LB] - USRP is the correct
5. **Other libraries:** defined in the builder constructor as a list of names
   and/or a JSON file; `application/libraries.py::LibraryResolver` fills the
   `OTHER_PYTHON_LIBRARIES` / `OTHER_C_LIBRARIES` `KEY=VALUE` pairs (Python
   via `importlib.metadata`, C from the config). Confirm the JSON layout.
6. **Project metadata:** should `REAL_USER`, `PROJECT_NAME`,
   `PROJECT_DESCRIPTION`, `PROJECT_PI` live in `primary_header` (as here) or in
   a dedicated project table?
7. **Calibration model:** does BINGO need `metadata/calibrator_beam_parameters`
   (mirroring `calibrator_band_parameters`)? Currently not in v1.0.
8. **`HEADER_DEFINITION_VERSION`:** BINGO files still declare `4.0` (they are
   SDHDF v4.0 files); the registry key for the BINGO variant is `bingo-1.0`.
   Confirm this is the intended mechanism rather than a distinct
   `HEADER_DEFINITION` value.
   Calibrator does not have beam.


1. Create docs/slides for a reveal.js presentation
- Why HDF5
- SDHDF structure
- BINGO SDHDF Schema
- Design of Application
- Create/read/validade/record in notebook
- Setting observation parameters
- Database
- bingo_sdhdf_files
