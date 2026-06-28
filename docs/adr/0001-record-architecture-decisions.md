# 0001. Record architecture decisions

- **Status:** Accepted
- **Date:** 2026-06-28
- **Deciders:** Trey Saddler

## Context and problem statement

The UTP / BPA ontology is an early-stage protocol with several
non-obvious design choices (envelope/payload split, subjective DAGs,
Reticulum targeting). A prior iteration of the schema drifted because the
*reasons* behind decisions were never written down, so later work could not
tell which schema was authoritative or why CBOR/Reticulum constraints
mattered. We need a durable, reviewable record of significant decisions.

## Considered options

- **Lightweight ADRs in the repo** (Michael Nygard / MADR style).
- **A single growing DESIGN.md** narrative document.
- **Decisions captured only in commit messages and issues.**

## Decision

We will record significant architecture decisions as numbered MADR-format
Markdown files under `docs/adr/`.

### Rationale

ADRs are small, diff-friendly, and live next to the code they govern. The MADR
format gives us a consistent structure (context → options → decision →
consequences). A single DESIGN.md becomes a dumping ground and loses the
one-decision-per-record traceability; commit messages are too easy to lose.

## Consequences

### Positive

- Every significant choice has a stable, citable identifier (e.g. ADR-0003).
- New contributors can read the decision history in order.
- Both documentation toolchains (Quarto, Docusaurus) render the same ADR files.

### Negative / trade-offs

- Requires discipline to write an ADR *before* or *with* the change, not after.

### Follow-ups

- Keep `docs/adr/index.md` in sync when adding records.
- Reference ADR numbers from code comments and schema annotations where useful.
