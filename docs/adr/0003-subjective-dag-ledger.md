# 0003. Subjective domain-specific DAGs over a global chain

- **Status:** Accepted
- **Date:** 2026-06-28
- **Deciders:** Trey Saddler

## Context and problem statement

UTP settles transactions across heterogeneous domains (finance, governance,
data trade, IoT). A single global consensus chain would force every node to
sync every domain's history and coordinate global ordering — untenable over a
low-bandwidth mesh, and unnecessary because most transactions are only
meaningful within their own domain.

## Considered options

- **Single global blockchain** with total ordering across all domains.
- **One independent DAG per `payload_type`**, each syncable on its own, with
  optional anchoring for cross-domain verifiability.
- **No ledger** — envelopes are point-to-point messages with no shared history.

## Decision

Each `payload_type` maintains its own **subjective, append-only DAG** of
settlement envelopes. Global ordering is not required; when cross-domain or
long-term verifiability is needed, a DAG periodically **anchors** its Merkle
root into a more permanent ledger.

### Rationale

Domain-scoped DAGs stay small enough to sync over a mesh and let unrelated
domains progress without coordination. This matches the envelope/payload split
(ADR-0004 keeps domains modular) and the Reticulum reality (ADR-0002): smaller,
independent ledgers fragment better and fail more gracefully. Anchoring
recovers the global-verifiability property selectively, only when it's worth
the cost.

## Consequences

### Positive

- Each ledger is independently syncable and prunable.
- A partition in one domain does not stall others.
- Anchoring is opt-in, paid for only where global proof matters.

### Negative / trade-offs

- No free global total order; cross-domain causal proofs require explicit
  anchoring.
- "Subjective" views mean two nodes may temporarily hold different frontiers of
  the same DAG until they gossip.

### Follow-ups

- ~~Specify the anchoring envelope.~~ **Done:** ADR-0007 — `payload_type:
  ANCHOR`; the ANCHOR envelope's `payload_hash` is the domain DAG Merkle root.
- ~~Define DAG conflict/merge semantics.~~ **Done:** ADR-0007 — causal
  dominance (cumulative valid-signature weight) with lexicographic `tx_id`
  tie-break. Deterministic and forgery-hard from data already on the wire.
- ~~Decide retention/pruning policy per domain.~~ **Done:** ADR-0007 —
  checkpoint-and-prune tiered model: light nodes prune before the last
  ANCHOR checkpoint; full nodes retain full history.
