# Changelog

All notable changes to the Universal Transaction Protocol are recorded here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
**adapted for UTP's three-layer versioning model** ([ADR-0006](docs/adr/0006-versioning-strategy.md)).
Read this header once; it explains the conventions the rest of the file follows.

## Conventions

- **One human-facing version per release: the git tag `vX.Y.Z`.** There is no
  separate doc version; the Quarto site inherits the tag.
- **The version that gates a release is the core schema's `version:`**
  (`schema/utp_schema.yaml`). Its MAJOR is what maps to the wire
  `protocol_version` MAJOR — the only thing two nodes must agree on to interop.
- **Per-module changes are called out explicitly.** Because the core and each
  domain module (`utp_governance.yaml`, …) version independently, entries name
  the module they touch, e.g. `core:` or `governance:`.
- **Pre-1.0 footgun:** under SemVer's 0.x clause a **MINOR** bump is where
  breaking changes land (`0.1.x` → `0.2.0`). We are in `0.y.z`.

### Change groups

Standard Keep a Changelog groups — `Added`, `Changed`, `Deprecated`, `Removed`,
`Fixed`, `Security` — plus their meaning under [ADR-0006](docs/adr/0006-versioning-strategy.md):

- **Added** — new optional slot/class/enum value/module. Additive (MINOR).
- **Changed** — a semantic change to an existing field. May be breaking.
- **Removed** — a removed/renamed slot/class/enum value. Breaking.

### Marking breaking changes

If a release contains a change that is **breaking on the wire or to the schema
contract** — removing/renaming a slot or class, tightening a range/enum, making
an optional slot required, or changing a field's meaning — its version section
**must** contain a line beginning with the literal marker:

> `**BREAKING:**` followed by what broke and the migration path.

This marker is not decoration: `scripts/check_changelog.py` reuses the same
LinkML diff engine as the release check, and on a release tag it **fails CI** if
the schema diff detects a breaking change whose version section lacks a
`**BREAKING:**` line. The changelog is kept honest by the same machine that
gates the release, not by hope (ADR-0001, ADR-0004).

---

## [Unreleased]

_Nothing yet. Add entries here as you change the schema; they graduate into a
versioned section when a `vX.Y.Z` tag is cut._

## [0.2.0] - 2026-06-28

New optional `lifecycle_stage` slot on `UTP_Envelope` makes the protocol's
core concept machine-readable for the first time. Additive change — all
existing envelopes remain valid (parsers must ignore unknown fields, ADR-0006).

### Added

- **core:** `UTP_LifecycleStage` enum — five values (`Intent`, `Authorized`,
  `Settled`, `Expired`, `Rejected`) mapping to the three-act lifecycle
  described in the docs. Each value carries a normative description.
- **core:** `lifecycle_stage` slot on `UTP_Envelope` (optional, range
  `UTP_LifecycleStage`). Lets any node determine how far a transaction has
  progressed without re-evaluating signatures and conditions.
- **tests:** 4 new tests locking in enum membership, optionality, valid-value
  acceptance, and bad-value rejection for `lifecycle_stage`.

## [0.1.0] - 2026-06-28

Initial pre-1.0 release: the core envelope, the first domain module, and the
verification tooling that makes the project's claims checkable.

### Added

- **core:** `UTP_Envelope` — the universal, domain-agnostic transaction wrapper
  carrying the Intent → Authorization → Settlement lifecycle, with `UTP_Actor`,
  `UTP_Condition`, and `UTP_Signature`. Enums `UTP_PayloadType` and
  `UTP_ActorType`.
- **governance:** GOVERNANCE/LEGISLATION module (`utp_governance.yaml`) —
  `Bill`, `Clause`, `Vote`, and the `BillStatus` / `VoteDecision` enums, reusing
  the core `UTP_Actor`.
- **tooling:** CBOR serialization + Reticulum size harness (`make serialize`),
  release/breaking-change check (`make release-check`), and schema-reference doc
  generation (`make docs-reference`).
- **docs:** Quarto site (overview, architecture, lifecycle, generated schema
  reference) and the ADR series 0001–0006.

### Notes

- Wire `protocol_version`: **0** (from core schema MAJOR `0`).
- Measured size: a GOVERNANCE settlement envelope with two ed25519 signatures
  and one condition is **662 bytes** of CBOR
  ([ADR-0002](docs/adr/0002-reticulum-packet-budget.md)).

[Unreleased]: https://github.com/treysaddler/utp/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/treysaddler/utp/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/treysaddler/utp/releases/tag/v0.1.0
