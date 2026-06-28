# Universal Transaction Protocol (UTP)

**Verifiable, human-authorized agent transactions for low-bandwidth mesh networks.**

UTP is a LinkML ontology and serialization toolkit for a protocol in which an AI
agent may *propose* an action, but a human (or a quorum) must *authorize* it
before it can *settle* into an immutable, domain-specific ledger. It is designed
to run over [Reticulum](https://reticulum.network/), so payload size is a
first-class, *measured* constraint — not an assumption.

> Status: early MVP. The core schema validates, the serialization sizes are
> measured, and the key decisions are recorded as ADRs. Pre-1.0 — expect
> breaking changes (see [ADR-0006](docs/adr/0006-versioning-strategy.md)).

## Core idea: Envelope + Payload

A universal **`UTP_Envelope`** carries authorization and settlement metadata and
never changes shape. The domain-specific **payload** (a vote, a payment, a data
license) is referenced from the envelope *by SHA-256 hash*, so the heavy
document never has to travel with the lightweight authorization. New domains are
added as **modules** that import the core, never by editing it.

The lifecycle is three cryptographic stages: **Intent** (agent proposes) →
**Authorization** (human/quorum signs) → **Settlement** (appended to the
domain's DAG). See [the architecture docs](docs/quarto/architecture.qmd).

## Repository layout

| Path | What |
|------|------|
| `schema/utp_schema.yaml` | Core LinkML schema: envelope, actor, condition, signature, enums |
| `schema/utp_governance.yaml` | GOVERNANCE/LEGISLATION domain module (Bill, Clause, Vote) |
| `scripts/serialize_to_cbor.py` | Validation + CBOR size harness (measures the Reticulum budget) |
| `scripts/gen_schema_reference.py` | Generates the docs schema-reference from LinkML |
| `tests/` | pytest suite: schema load, cross-module imports, validation, CBOR |
| `docs/adr/` | Architecture Decision Records (canonical, tool-agnostic) |
| `docs/quarto/` | Quarto documentation site |
| `CHANGELOG.md` | Curated change history (Keep a Changelog; CI-enforced for breaking changes) |
| `build/` | Generated JSON Schema + Pydantic (regenerated, **not** source) |

## Quickstart

Requires Python ≥ 3.11 (the host system Python 3.9 is **not** sufficient) and
[`uv`](https://docs.astral.sh/uv/).

```bash
make install     # create .venv (Python 3.11) and install LinkML + cbor2
make validate    # load and validate all schemas
make build       # generate JSON Schema + Pydantic into build/
make serialize   # run the CBOR + Reticulum size harness (real numbers)
make test        # run the pytest suite
```

### What `make serialize` shows

A representative GOVERNANCE envelope with two ed25519 signatures measures
**662 bytes** of CBOR. That **exceeds** Reticulum's ~383-byte single-packet MDU
(so it rides as a multi-packet Resource) but fits a 1024-byte soft ceiling. The
rationale and follow-ups are in
[ADR-0002](docs/adr/0002-reticulum-packet-budget.md).

## Documentation

- **Quarto site:** `make docs-quarto` then open `docs/quarto/_site/index.html`.
- **Decisions:** [`docs/adr/`](docs/adr/index.md) — start with
  [ADR-0006 (versioning)](docs/adr/0006-versioning-strategy.md).
- **Changes:** [`CHANGELOG.md`](CHANGELOG.md) — curated per release; a CI check
  fails any breaking schema change that isn't documented as `**BREAKING:**`.

## Design decisions (ADRs)

| ADR | Decision |
|-----|----------|
| [0001](docs/adr/0001-record-architecture-decisions.md) | Record architecture decisions |
| [0002](docs/adr/0002-reticulum-packet-budget.md) | Treat the Reticulum packet budget as measured |
| [0003](docs/adr/0003-subjective-dag-ledger.md) | Subjective domain-specific DAGs over a global chain |
| [0004](docs/adr/0004-linkml-source-of-truth.md) | LinkML as the single source of truth |
| [0005](docs/adr/0005-cbor-wire-format.md) | CBOR as the canonical wire format |
| [0006](docs/adr/0006-versioning-strategy.md) | Versioning strategy (protocol / schema / docs) |

## License

Apache-2.0. See [LICENSE](LICENSE).
