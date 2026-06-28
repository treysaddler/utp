# 0004. LinkML as the single source of truth

- **Status:** Accepted
- **Date:** 2026-06-28
- **Deciders:** Trey Saddler

## Context and problem statement

The ontology must serve several consumers at once: runtime validation, code
generation (Pydantic), JSON Schema for interop, OWL for semantic reasoning, and
human documentation. Maintaining these by hand guarantees drift. A prior
iteration hand-wrote pseudo-YAML that *looked* like a schema but did not load in
any tool, so none of these artifacts could be generated.

## Considered options

- **Hand-maintained JSON Schema** plus separate hand-written docs and models.
- **OWL/RDF authored directly** in Turtle.
- **LinkML** as the authoring layer, generating everything else.

## Decision

All ontology definitions are authored in **LinkML**. JSON Schema, Pydantic
models, OWL, and the documentation schema-reference are **generated** from the
LinkML source; none are hand-edited.

### Rationale

LinkML is purpose-built as a single source that compiles to JSON Schema,
Pydantic, OWL, SHACL, and more, and it ships a real validator. This eliminates
drift by construction and gives us a reproducible `make build`. Authoring OWL
directly would be expressive but hostile to the Pydantic/JSON-Schema consumers;
hand-maintained JSON Schema cannot produce OWL semantics.

## Consequences

### Positive

- One edit point; all downstream artifacts regenerate (`make build`).
- The validator is real — tests assert that bad enums and missing required
  fields are rejected.
- The docs schema-reference is generated from the same source, so it cannot
  drift (`scripts/gen_schema_reference.py`).

### Negative / trade-offs

- Contributors must learn LinkML's metamodel (`classes`, `slots`, `ranges`,
  `multivalued`) rather than raw YAML.
- LinkML and its toolchain require Python ≥ 3.11, which the host's system
  Python (3.9) does not satisfy — we provision a `.venv` via `uv`.

### Follow-ups

- Treat `build/` as generated output; never commit hand edits to it.
- Add OWL generation to CI once a reasoning use-case is concrete.
