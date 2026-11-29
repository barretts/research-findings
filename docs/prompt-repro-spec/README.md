# PRS 1:2026 (WD 1): Prompt Reproduction Specification

**Status: working draft, not an ISO/IEC standard.** It is written to ISO/IEC Directives Part 2 drafting conventions so it could be used as a contribution to a standards project.

PRS 1 defines what to publish alongside a generative AI output so that other people can audit, re-run, or byte-for-byte reproduce it. It applies to hosted models (where the date of the run matters) and to open-weight models (where you can pin a Hugging Face revision SHA and file digests and get the exact same model back).

## Files

| File | Status | What it is |
|---|---|---|
| `PRS-1-2026-WD1.pdf` | normative | The specification: 25 clauses plus Annexes A–H |
| `PRS-1-2026-WD1.html` | normative (source) | HTML source of the PDF |
| `prm-manifest.schema.json` | normative | JSON Schema (draft 2020-12) for the run manifest |
| `tools/prs_tools.py` | informative | Reference checker (Annex A levels) and bundle digest tool (Annex C) |
| `examples/saltline-third-party-assessment.json` | informative | Saltline assessed from public information: **R0**, 16 R1 requirements unmet |
| `examples/wquguru-04-fps-repro.json` | informative | Independent replication assessed: **R0**, 5 fields short of R1 |
| `examples/open-weight-hf-vllm-r4.json` | informative | Illustrative pinned open-weight run (placeholders): **R4** |
| `examples/test-bundle/` | informative | Annex C test vector: `sha256:87a5ba0c4b8e36b3ecc2d3ff7ff0638530a7a635f921908eb064d3278b49928b` |

## Conformance levels

| Level | Name | Meaning |
|---|---|---|
| R0 | Anecdotal | Output only; no reproduction claim allowed |
| R1 | Disclosed | Every human turn (including earlier turns in the session), model, harness and version, tools, instruction files, effort and fast mode, attempts, edits, costs and conflicts are disclosed |
| R2 | Replayable | Full transcript plus tool I/O plus pinned environment; the normal ceiling for hosted models |
| R3 | Re-executable | Pinned weights (revision and file digests), engine, hardware, all parameters and seeds |
| R4 | Deterministic | Byte-identical output demonstrated across at least 3 re-executions |

Clause 24 ties claim phrases to these levels. For example, "one-shot" requires exactly one human turn and zero prior turns in the session, at R1 or above.

## Usage

```sh
# structure (any JSON Schema 2020-12 validator), e.g. with ajv-cli:
npx ajv-cli validate --spec=draft2020 -c ajv-formats -s prm-manifest.schema.json -d examples/wquguru-04-fps-repro.json

# completeness / level (exit 2 on overclaim):
python3 -I tools/prs_tools.py check examples/*.json

# bundle digest (writes BUNDLE.sha256):
python3 -I tools/prs_tools.py digest examples/test-bundle
```

## Verification performed on 2026-11-16

- All three example manifests validate against the schema (Ajv, strict mode, draft 2020-12, with format checking).
- The schema rejects 7 deliberately broken manifests: a missing `disclosure_gaps`, a malformed digest, a short HF revision, a timestamp without an offset, an unknown level, a misspelled field, and zero attempts.
- The checker results match the levels claimed in all three examples. Before the R4 example was completed, the checker flagged it as an overclaim.
- The bundle digest gives the same result on reruns, changes when one byte changes, is unaffected by re-indenting the manifest or editing its signature member, and its file lines verify with `shasum -a 256 -c`.

## Known limitations

- `canonical_json` in the reference tool matches RFC 8785 except for unusual floating-point values. Use a full JCS library for production.
- Real digests in the Saltline and wquguru examples were computed by the assessor on 2026-11-16 over content fetched that day. The open-weight example uses placeholder identifiers throughout.
