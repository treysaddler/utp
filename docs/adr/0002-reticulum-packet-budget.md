# 0002. Treat the Reticulum packet budget as a measured constraint

- **Status:** Accepted
- **Date:** 2026-06-28
- **Deciders:** Trey Saddler

## Context and problem statement

UTP targets [Reticulum](https://reticulum.network/), a cryptography-based
networking stack for low-bandwidth, high-latency mesh links. The original
design asserted that transaction packets "fit in ~1024 bytes" but this was
never measured. If a real envelope exceeds the single-packet payload, it must
be delivered as a multi-packet **Resource**, which is materially more expensive
on a constrained mesh. We cannot design the protocol around an unverified size
assumption.

## Considered options

- **Assume 1024 bytes is fine** and move on (the prior approach).
- **Measure real serialized sizes** against Reticulum's actual MDU and design
  accordingly.
- **Mandate that every envelope fit a single packet**, forcing aggressive
  field minimization up front.

## Decision

We treat the Reticulum packet budget as a **measured** constraint. The
serialization harness (`scripts/serialize_to_cbor.py`) reports the CBOR size of
a representative envelope and flags it against two thresholds: the
single-packet MDU (~383 bytes) and a 1024-byte soft Resource ceiling.

### Rationale

Measuring beats asserting. Reticulum's link MTU is 500 bytes; after framing and
encryption the usable single-packet MDU is roughly 383 bytes. A representative
GOVERNANCE envelope with two ed25519 signatures and one condition measures
**662 bytes** of CBOR — it does *not* fit a single packet but does fit the
1024-byte soft ceiling. Knowing this now shapes the protocol honestly.

## Consequences

### Positive

- Size claims in the docs are reproducible (`make serialize`).
- We know envelopes generally ride as small multi-packet Resources, not single
  packets — a real input to transport and batching design.

### Negative / trade-offs

- Signature count dominates envelope size; multi-sig quorums push envelopes
  further past the single-packet budget. Field minimization and signature
  aggregation become real future concerns.

### Follow-ups

- Investigate signature aggregation (e.g. BLS) to shrink multi-sig envelopes.
- Consider a compact binary actor-id encoding instead of string DIDs on the wire.
- Re-measure whenever the envelope gains required fields.
