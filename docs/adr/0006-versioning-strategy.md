# 0006. Versioning strategy for schema, protocol, and docs

- **Status:** Accepted
- **Date:** 2026-06-28
- **Deciders:** Trey Saddler

## Context and problem statement

UTP has **three things that version at different rates**, and conflating them
causes confusion:

1. **The wire protocol** — the envelope shape and lifecycle rules that two
   nodes must agree on to interoperate. Carried in the envelope's
   `protocol_version` slot.
2. **The LinkML schema artifacts** — the ontology files and everything
   generated from them (JSON Schema, Pydantic, OWL).
3. **The documentation site** — the Quarto build (a second toolchain may be
   added later; the versioning rule below is tool-agnostic).

A node from 2027 must be able to look at an envelope and decide *"can I parse
and trust this?"* That is a protocol-compatibility question, not a "what release
is the repo on" question. We need a scheme that makes compatibility decidable on
the wire, keeps generated artifacts in lockstep with their source, and lets docs
track releases without inventing their own numbers.

Additional force: per ADR-0003 each domain module (e.g. governance) can evolve
on its own cadence, so a single global version number for "the schema" is too
coarse.

## Considered options

### For the wire protocol

- **A. Full SemVer string** (`0.1.0`) in `protocol_version`.
- **B. A single integer** `protocol_version` (1, 2, 3 …) — bump on any
  breaking change; non-breaking additions don't change it.
- **C. Major-only SemVer** (`v0`, `v1`) on the wire, full SemVer in metadata.

### For schema / repo artifacts

- **D. One SemVer for the whole repo.**
- **E. Per-module SemVer** — core and each domain module versioned
  independently, declared in each schema's `version:`.

### For docs

- **F. Independent doc versioning.**
- **G. Docs inherit the release tag; no separate number.**

## Decision

A **three-layer scheme**, with SemVer 2.0.0 as the backbone and a hard rule that
the wire stays decidable:

1. **Wire protocol — major integer is authoritative (option C, refined).**
   `protocol_version` carries a full SemVer string for humans/logs, but
   **interoperability is decided on the MAJOR component only**. Same major ⇒
   nodes MUST interoperate (unknown minor-version fields are ignored, never
   rejected). Different major ⇒ a node MAY refuse. This is the
   "must-ignore-unknowns" rule that makes forward compatibility real.

2. **Schema artifacts — per-module SemVer (option E).** Core
   (`utp_schema.yaml`) and each domain module (`utp_governance.yaml`, …) each
   carry their own `version:` and evolve independently. Breaking a module bumps
   that module's MAJOR; the core's MAJOR is what maps to the wire
   `protocol_version` MAJOR.

3. **Docs — inherit the release tag (option G).** The Quarto site displays the
   git release tag; it does not maintain a separate version line. A
   versioned-docs feature (in Quarto via profiles, or in a future toolchain) is
   reserved for when a *second* supported major exists.

**What counts as a breaking (MAJOR) change to the core schema / protocol:**

- Removing or renaming a slot or class.
- Making an optional slot required, or narrowing a range/enum.
- Changing the meaning of an existing field.

**Non-breaking (MINOR):** adding an optional slot, adding a class, adding an
enum value, adding a whole new domain module.

**PATCH:** descriptions, comments, doc fixes, generated-artifact regeneration
with no semantic change.

**Release mechanics:** annotated git tags `vX.Y.Z` on the repo. The schema
`version:` fields, the sample envelopes' `protocol_version`, and the tag are
reconciled by a release check in CI (see follow-ups). Pre-1.0, we are in `0.y.z`
and treat MINOR as the breaking lever, per SemVer's 0.x clause.

### Rationale

The wire needs the *cheapest possible* compatibility test, so we anchor
interop on a single MAJOR integer and mandate must-ignore-unknowns — that is
what lets a 2027 node safely read a 2026 envelope. Per-module schema SemVer
respects ADR-0003's independent domains: a churn-heavy governance module should
not force a version bump on stable core. Letting docs inherit the tag avoids a
fourth, redundant number that would inevitably drift.

## Consequences

### Positive

- Compatibility is decidable from one integer on the wire.
- Domain modules evolve independently without false "global" bumps.
- Exactly one human-facing release identifier: the git tag.
- "Must ignore unknown fields" gives real forward compatibility within a major.

### Negative / trade-offs

- Multiple `version:` fields (core + each module) must be kept honest; this is
  enforced by CI, not by hope.
- The "full SemVer string but only MAJOR is binding" rule must be clearly
  documented or implementers will over-reject on minor mismatches.
- Pre-1.0 SemVer semantics (MINOR = breaking) are a known footgun and must be
  called out in CONTRIBUTING.

### Follow-ups

- ~~Add a CI check that fails if `schema/utp_schema.yaml` `version:` MAJOR and
  the release tag MAJOR disagree, and that flags removed/renamed slots in a diff
  as requiring a MAJOR bump.~~ **Done:** `scripts/check_release.py`
  (`make release-check`), run in CI. It asserts tag↔core-version consistency and
  flags removed/renamed classes and slots, optional→required tightening,
  range/cardinality changes, and narrowed enums as breaking — requiring the
  pre-1.0 MINOR (or post-1.0 MAJOR) lever to move.
- Document the must-ignore-unknown-fields rule in the protocol spec and enforce
  it in the reference parser.
- ~~Add a `CHANGELOG.md` (Keep a Changelog format) generated/curated per
  release.~~ **Done:** `CHANGELOG.md` is curated by hand in Keep a Changelog
  format, adapted for per-module versioning and wire-breaking flags. It is kept
  *honest* by `scripts/check_changelog.py` (`make changelog-check`, run in CI):
  on a release tag it fails if the tag has no changelog section, or if the
  shared LinkML diff engine detects a breaking change whose section lacks a
  `**BREAKING:**` line. The diff engine is shared with `check_release.py` (in
  `scripts/utp_schema_diff.py`) so the two checks can never disagree about what
  counts as breaking.
- Revisit option B (bare integer) for the wire if SemVer strings prove to cost
  too many bytes in the envelope (ties back to ADR-0002).
