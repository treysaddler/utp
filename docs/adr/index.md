# Architecture Decision Records

An Architecture Decision Record (ADR) captures a single significant decision,
its context, and its consequences. We use the
[MADR](https://adr.github.io/madr/) format, lightly adapted.

These files are the **canonical source** for the documentation site and are
kept tool-agnostic, so a second toolchain can be added without moving them.
Edit the `.md` files here; the doc build consumes them.

## Index

| ADR | Title | Status |
|-----|-------|--------|
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions | Accepted |
| [0002](0002-reticulum-packet-budget.md) | Treat the Reticulum packet budget as a measured constraint | Accepted |
| [0003](0003-subjective-dag-ledger.md) | Subjective domain-specific DAGs over a global chain | Accepted |
| [0004](0004-linkml-source-of-truth.md) | LinkML as the single source of truth | Accepted |
| [0005](0005-cbor-wire-format.md) | CBOR as the canonical wire format | Accepted |
| [0006](0006-versioning-strategy.md) | Versioning strategy for schema, protocol, and docs | Proposed |
| [0007](0007-dag-ledger-design.md) | DAG ledger design — conflict semantics, anchoring, and pruning | Accepted |

## Statuses

- **Proposed** — under discussion, not yet binding.
- **Accepted** — the decision is in force.
- **Superseded by ADR-NNNN** — replaced by a later decision.
- **Deprecated** — no longer relevant, not replaced.
