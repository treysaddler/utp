# Contributing to UTP

Thanks for working on the Universal Transaction Protocol. This is an early-stage
schema project where **correctness is verified, not asserted**. Please read
[AGENTS.md](AGENTS.md) first — it applies to humans too.

## Setup

```bash
make install            # creates .venv (Python 3.11) via uv
source .venv/bin/activate
make test               # confirm a green baseline before you change anything
```

Python ≥ 3.11 is mandatory; the system Python 3.9 cannot run LinkML.

## The golden rule

**LinkML is the single source of truth.** Edit `schema/*.yaml`; never hand-edit
anything in `build/`. See [ADR-0004](docs/adr/0004-linkml-source-of-truth.md).

## Definition of done

A change is not done until:

1. `make validate` passes (schemas load against the LinkML metamodel).
2. `make test` is green — including the **negative** tests that assert the
   validator rejects bad enums and missing required slots. Do not weaken these
   to make a change pass.
3. If you touched anything affecting serialization, you ran `make serialize` and
   quoted the **measured** byte size in your PR — never an estimate.
4. If you touched the schema, `make docs-reference` was re-run so the docs
   reference matches the source, and `make docs-quarto` renders with zero
   warnings.
5. `CHANGELOG.md` has an entry under `## [Unreleased]` describing the change.
   If the change is **breaking** (see Versioning below), the entry includes a
   line starting `**BREAKING:**` with the migration path. `make changelog-check`
   passes. (On a release tag, CI fails a breaking change that isn't documented.)

## Commits

- Commit in **logical chunks**. Don't bundle schema + docs + tooling into one
  giant commit. (This repo's history follows that pattern.)
- Use conventional-ish messages: `feat(schema):`, `fix(schema):`,
  `docs(adr):`, `refactor(schema):`, `test:`, `chore:`.
- Reference relevant ADRs in the body when a change implements or changes a
  decision.

## Versioning

Follow [ADR-0006](docs/adr/0006-versioning-strategy.md). In short:

- **MAJOR** = breaking (remove/rename a slot or class, tighten a range/enum,
  make an optional slot required, change a field's meaning).
- **MINOR** = additive (new optional slot/class/enum value/module).
- **PATCH** = docs/comments/regeneration with no semantic change.

⚠️ **Pre-1.0 footgun:** we are in `0.y.z`, so under SemVer's 0.x clause a
**MINOR** bump is where breaking changes land. Bump deliberately.

If your change is breaking, say so explicitly in the PR and update the affected
schema `version:` field(s).

## Changelog

Every change gets an entry under `## [Unreleased]` in
[`CHANGELOG.md`](CHANGELOG.md) (Keep a Changelog format, adapted for UTP's
per-module versioning — read the file's header once). Name the module you
touched (`core:`, `governance:`, …).

A **breaking** change must carry a `**BREAKING:**` line in its version section
naming what broke and the migration path. This isn't honor-system:
`scripts/check_changelog.py` reuses the same LinkML diff engine as the release
check, and on a release tag CI **fails** if it detects a breaking schema change
whose changelog section has no `**BREAKING:**` marker. Run `make changelog-check`
locally before pushing.

When a `vX.Y.Z` tag is cut, the `[Unreleased]` notes graduate into a
`## [X.Y.Z] - <date>` section.

## Adding a domain module

See the step-by-step in [AGENTS.md](AGENTS.md#how-to-add-a-domain-module). The
short version: new file `schema/utp_<domain>.yaml`, `imports:` the core, reuse
core classes, add a cross-module test, regenerate the reference.

## Proposing a decision

Significant design changes get an ADR. Copy `docs/adr/template.md` to the next
number, fill it in, set status **Proposed**, and add it to
`docs/adr/index.md`. Discuss before flipping it to **Accepted**.
