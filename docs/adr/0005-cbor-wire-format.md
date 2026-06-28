# 0005. CBOR as the canonical wire format

- **Status:** Accepted
- **Date:** 2026-06-28
- **Deciders:** Trey Saddler

## Context and problem statement

Transmitted objects must be compact (Reticulum is bandwidth-constrained,
ADR-0002), deterministic enough to hash reliably, and supported across the
languages that will implement UTP nodes. JSON is human-friendly but verbose and
has no native binary type.

## Considered options

- **JSON** — ubiquitous, human-readable, but verbose and textual.
- **CBOR** (RFC 8949) — compact binary, JSON-compatible data model, native
  byte strings, broad library support.
- **Protocol Buffers** — very compact, but requires a separate IDL and codegen
  step that competes with LinkML as the source of truth.

## Decision

**CBOR** is the canonical on-the-wire serialization for all transmitted UTP
objects. JSON remains available for debugging, logs, and documentation
examples.

### Rationale

CBOR shares JSON's data model (so it maps cleanly from LinkML-generated
structures) while being binary-compact and carrying native byte strings for
hashes and signatures. Measured on our sample envelope, CBOR is smaller than
compact JSON (662 vs 739 bytes) without any schema-specific tuning. Protobuf
would be marginally smaller but introduces a second schema language, conflicting
with ADR-0004.

## Consequences

### Positive

- Smaller payloads than JSON with zero extra schema maintenance.
- Native binary fields suit hashes/signatures (no base64 inflation required on
  the wire).
- Hashing is performed over the CBOR bytes, giving a single canonical
  representation to sign.

### Negative / trade-offs

- CBOR is not human-readable; tooling must decode it for inspection.
- Canonical/deterministic encoding rules must be pinned so two encoders produce
  identical bytes for the same object (critical for hashing).

### Follow-ups

- ~~Specify and enforce **deterministic CBOR** (RFC 8949 §4.2) for any bytes
  that get hashed or signed.~~ **Done:** `scripts/utp_codec.py` is the single
  encoder chokepoint — `canonical_cbor()` (`cbor2` with `canonical=True`) and
  `payload_hash()` (SHA-256 over canonical bytes). The harness and `payload_hash`
  go through it.
- ~~Add a round-trip + determinism test to the suite (round-trip already
  covered; determinism pending).~~ **Done:** `tests/test_schema.py` now asserts
  key-order independence of `canonical_cbor`/`payload_hash`, demonstrates that
  naive `cbor2.dumps` is *not* order-independent (the reason the codec exists),
  and the size harness fails if re-encoding shuffled keys ever diverges.
