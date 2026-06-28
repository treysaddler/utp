# 0007. DAG ledger design — conflict semantics, anchoring, and pruning

- **Status:** Accepted
- **Date:** 2026-06-28
- **Deciders:** Trey Saddler
- **Closes:** ADR-0003 follow-ups (anchoring envelope, DAG conflict/merge
  semantics, retention/pruning policy)

## Context and problem statement

ADR-0003 established that each `payload_type` maintains its own
subjective, append-only DAG of settlement envelopes and left three questions
open:

1. **Anchoring** — how does a domain DAG anchor its Merkle root into a more
   permanent ledger, and what envelope carries that event?
2. **Conflict/merge semantics** — a DAG (not a linear chain) means two nodes
   may hold different frontiers after a partition. How does the network decide
   which tips survive and in what order they are linearised?
3. **Retention/pruning** — domain DAGs that accumulate indefinitely will
   eventually exceed the memory and bandwidth of a constrained mesh node. What
   is the policy?

## Considered options (per question)

### 1. Anchoring

- **Reuse `payload_type: OTHER`** — cheapest, zero schema change, but `OTHER`
  is a catch-all with no defined semantics; any consumer must special-case it.
- **Dedicated `ANCHOR` payload type** — explicit, self-documenting, lets a
  verifier pattern-match without reading the payload.
- **Out-of-band, no UTP envelope** — anchor at the ledger level only (e.g.
  post a Merkle root directly to a blockchain); UTP never sees it. Simpler but
  breaks the invariant that every domain event is a UTP envelope.

### 2. Conflict/merge semantics

- **Last-writer-wins on timestamp** — simple, but timestamps are
  network-supplied and untrustworthy over a mesh.
- **Causal dominance (heaviest-chain / GHOST-style)** — prefer the branch with
  the most cumulative valid signatures; ties broken by lexicographic tx_id.
  Objective, forgery-hard, deterministic.
- **Application-level merge** — let each domain module define its own
  conflict resolution. Flexible but pushes protocol complexity into every
  module.

### 3. Retention/pruning

- **Keep all history forever** — simplest rule, untenable on constrained nodes.
- **Sliding window (N most-recent settled envelopes)** — easy to implement but
  loses causal context for cross-domain proofs.
- **Checkpoint + prune** — periodically nominate a settled envelope as a
  checkpoint; prune anything older, retaining only the checkpoint hash as a
  root-of-trust. Full nodes may retain the full history; light nodes prune to
  the last checkpoint.

## Decision

### 1. Anchoring — `payload_type: ANCHOR`

Add `ANCHOR` as a new value in `UTP_PayloadType`. An ANCHOR envelope's
`payload_hash` is the SHA-256 Merkle root of the domain DAG being anchored.
The `target` field names the destination ledger (a URI or Reticulum address).
The envelope is otherwise a normal UTP envelope — it is itself appended to the
domain DAG, so the anchor event is part of the domain's own history.

Rationale: keeps every domain event as a first-class UTP envelope (uniform
tooling); `ANCHOR` as an explicit type is self-documenting and needs no
special-case parsing. The schema change is additive (MINOR).

### 2. Conflict/merge semantics — causal dominance, lexicographic tie-break

When two nodes gossip and discover divergent DAG tips, the preferred tip is the
one with **greater cumulative valid-signature weight** across its ancestor path.
Ties (same weight) are broken by **lexicographic ordering of `tx_id`** — the
tip with the lower `tx_id` string wins. Both values are computed solely from
data already in the signed envelopes, so the rule is forgery-hard and
deterministic without a coordinator.

Rationale: timestamp-based rules are untrustworthy over an async mesh.
Application-level merges push too much complexity into each domain module.
Causal dominance is the established approach in leaderless DAG systems
(e.g. GHOST in Ethereum, Narwhal/Bullshark in DAG-based BFT), and the
lexicographic fallback makes ties fully deterministic.

The losing branch is not discarded: its envelopes are retained and may be
re-proposed with updated `tx_id` values if the intent is still valid.

### 3. Retention/pruning — checkpoint-and-prune, tiered nodes

A **checkpoint** is a settled ANCHOR envelope that captures the Merkle root of
all settled envelopes at a particular DAG height. Once a checkpoint is
committed:

- **Light nodes** MAY prune all envelopes before the checkpoint, retaining only
  the checkpoint envelope itself as a root-of-trust. This bounds storage to
  O(envelopes since last checkpoint).
- **Full nodes** SHOULD retain the full history to serve historical proofs and
  re-sync requests.
- The **checkpoint interval** is domain-defined and declared in the domain
  module (a recommended default is every 100 settled envelopes or every 24
  hours, whichever comes first).

A light node receiving a cross-domain proof whose causal ancestors predate its
oldest checkpoint MUST fetch the missing segment from a full node before
accepting the proof as verified.

## Consequences

### Positive

- Anchoring is a first-class UTP event; no special-case tooling.
- Conflict resolution is deterministic and forgery-hard from data already on
  the wire.
- Pruning is bounded and tiered — constrained nodes stay viable without
  sacrificing protocol-level verifiability.
- The three decisions are independent and can be implemented incrementally:
  anchoring first (schema add), then gossip/merge logic, then pruning policy.

### Negative / trade-offs

- `ANCHOR` is a schema addition (MINOR bump, additive — not yet done here).
- Causal dominance requires nodes to track cumulative signature weight per DAG
  path; this is O(depth) but adds bookkeeping that a naive append-only log
  would not need.
- Light nodes lose the ability to independently verify pre-checkpoint causal
  chains without fetching from a full node. This is a conscious trade-off for
  memory-constrained mesh operation.

### Follow-ups

- Add `ANCHOR` to `UTP_PayloadType` in `schema/utp_schema.yaml` (MINOR schema
  change; CHANGELOG entry required).
- Define the `AnchorPayload` domain class (a new module or an addition to core)
  carrying `domain`, `dag_height`, `merkle_root`, and `target_ledger`.
- Specify the gossip protocol that drives DAG sync and tip comparison between
  peers (a future ADR — transport / gossip layer is out of scope here).
- Specify checkpoint scheduling in the governance module as the first concrete
  domain that needs it.
