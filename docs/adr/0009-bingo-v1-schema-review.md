# ADR-0009 — BINGO v1.0 schema review decisions

- **Status:** accepted
- **Date:** 2026-09-14
- **Deciders:** BINGO collaboration software group
- **Relates to:** [ADR-0003](0003-json-schema-single-source-of-truth.md) (schema as
  source of truth), [ADR-0004](0004-database-access-layer.md) (ALT/AZ, UTC_END),
  [BINGO schema](../bingo_schema.md) §6, [generator](../../tools/generate_bingo_schema.py)

## Context

`schemas/bingo_sdhdf_v1.0.json` is derived from SDHDF v4.0 by
`tools/generate_bingo_schema.py`. When it was first proposed, eight questions
about BINGO-specific values went out for review ([BINGO schema](../bingo_schema.md)
§6). The collaboration answered them on **2026-09-14**; this ADR records the
outcomes so the contract can be frozen and the answers are not re-litigated.

One answer collided with the SDHDF v4.0 contract and had to be interpreted:

> **"Channel count: default should be 4 for BINGO, it is the number of RF chains
> entering the digital backend."**

`band_parameters/NUMBER_OF_CHANNELS` is *"Number of channels in band"* in SDHDF
v4.0 — the **spectral** channel count — and the engine derives the data cube and
the `sdhdf_frequency` axis from it (`data` = `n_int × n_pol × n_chan × n_bins`).
Setting it to 4 would have silently redefined a standard field and produced a
4-point spectrum.

## Decision

**The SDHDF file stays SDHDF-compatible: RF chains are not recorded in it.**

1. **Bands — 1 by default.** `NUMBER_OF_BANDS = 1` (BINGO runs one receiver +
   backend). More bands remain valid when other receivers/backends are attached;
   the frequency values describe each signal chain (980–1260 MHz, centre
   1120 MHz).
2. **Channels — keep the SDHDF v4.0 meaning.** `NUMBER_OF_CHANNELS` stays the
   *spectral* channel count (`1500`) and keeps driving the cube. The **4 RF
   chains** entering the digital backend are a property of the **acquisition
   plan** (`observation.toml`, `[[observations.channels]]`), not of the file.
3. **One spectral-channel field.** The BINGO-added duplicate
   `NUMBER_OF_SPECTRAL_CHANNELS` was **removed**; the inherited **`FFT_LENGTH`**
   is the single carrier of the spectral channel count.
4. **Polarisation — `XRYR`.** Products are each feed's linear pols against a
   **reference chain**; `NUMBER_OF_POLARISATIONS` stays `2`. `|S4` fits `XRYR`
   exactly.
5. **Backend vocabulary — `USRP`** (an earlier draft said `USRB`; prose fixed).
6. **Calibration — no `calibrator_beam_parameters`.** The calibrator has no
   beam; `calibrator_band_parameters` covers it.
7. **`HEADER_DEFINITION_VERSION` stays `4.0`.** BINGO files are SDHDF v4.0
   files; `bingo-1.0` is the registry key of the variant.

All of it is applied in `tools/generate_bingo_schema.py`, regenerated into the
committed schema, and asserted by `tests/unit/test_bingo_schema.py`. The API
defaults follow (`bands=1` in the factory, the catalog CLI and
`bingo_sdhdf_files`).

## Alternatives considered

- **Reinterpret `NUMBER_OF_CHANNELS` as RF chains** (4) and derive the cube from
  a spectral field: rejected — it redefines a standard SDHDF v4.0 field, makes
  `CHANNEL_BANDWIDTH`/`sdhdf_frequency` meaningless and would confuse every
  other SDHDF tool.
- **Add a BINGO `NUMBER_OF_RF_CHAINS` field** to `instrument_configuration`:
  rejected for now — the collaboration asked to keep the file
  SDHDF-compatible and not register the chains; the plan already carries them.
- **Remove the inherited `NUMBER_OF_SPECTRAL_CHANNELS` node**: not applicable —
  it was a BINGO addition, so removing it *restores* the v4.0 contract instead
  of violating it. (The generator deliberately never removes **inherited**
  nodes: the BINGO variant remains a superset of v4.0.)

## Consequences

- **Positive:** the BINGO variant is closer to v4.0 than before (one less added
  field), the cube semantics are unambiguous, and the answer to "how many
  spectral channels?" has exactly one carrier (`FFT_LENGTH`).
- **Positive:** the review is closed and traceable; two questions stay
  explicitly open (§6 *Still open*: other-libraries JSON layout, project
  metadata location).
- **Negative / watch:** `FFT_LENGTH` is a correlator-oriented name carrying a
  format-level meaning — the schema description now says so explicitly, and
  `NUMBER_OF_POLARISATIONS` (per feed vs per band) deserves confirmation when
  the first real file is produced.
- **Note:** attribute strings in SDHDF are **ASCII-only** (the writer encodes
  `S…` dtypes as ASCII) — descriptions must avoid em dashes and other
  non-ASCII characters.
