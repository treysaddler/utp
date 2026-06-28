# AGENTS.md

Guidance for AI coding agents (and humans) working in this repository.

## The one rule that matters most

**LinkML is the single source of truth.** Never hand-edit generated artifacts in
`build/`. Change `schema/*.yaml`, then regenerate. If you find yourself editing
JSON Schema or Pydantic by hand, stop — you are editing output, not source.
(See [ADR-0004](docs/adr/0004-linkml-source-of-truth.md).)

## Environment

- **Python ≥ 3.11 is required.** The host's system Python is 3.9 and **cannot**
  run LinkML. Always work inside the project `.venv`:
  ```bash
  make install            # one-time: creates .venv via uv
  source .venv/bin/activate
  ```
- Schema/codegen tooling: `linkml` (1.11+), `linkml-runtime`, `cbor2`.
- Docs: Quarto (installed under `~/.local/bin/quarto` on this host).

## Before you claim something works

This repo was previously bitten by unverified claims (a "passing" test that
imported nonexistent modules). Do not repeat that. Concretely:

- **Schema changes** → `make validate` must pass, and `make test` must stay green.
- **Anything about size/serialization** → run `make serialize` and quote the
  *measured* number. Do not assert byte sizes you didn't measure.
- **Validator behavior** → the test suite asserts the validator *rejects* bad
  data (bad enums, missing required slots). Keep those negative tests passing;
  they are what make "validation: PASS" meaningful.
- **Docs** → `make docs-quarto` must render with zero warnings.

## How to add a domain module

1. Create `schema/utp_<domain>.yaml` with its own `id`, `name`, and `version`.
2. `imports:` the core (`utp_schema`) and reuse core classes (e.g.
   `UTP_Actor`) rather than redefining them.
3. Add the domain's value to the `UTP_PayloadType` enum in the core **only if**
   it is a genuinely new payload type (this is a MINOR change — see below).
4. Add a test in `tests/` that loads the module and asserts a cross-module
   reference resolves.
5. Regenerate docs: `make docs-reference`.

## Versioning (short version)

Full rule: [ADR-0006](docs/adr/0006-versioning-strategy.md). The essentials:

- **MAJOR** = breaking: removing/renaming a slot or class, making an optional
  slot required, narrowing a range/enum, changing a field's meaning.
- **MINOR** = additive: new optional slot, new class, new enum value, new module.
- **PATCH** = descriptions, comments, doc-only, no-semantic regeneration.
- Pre-1.0 we are in `0.y.z`, so **MINOR carries breaking changes** — be careful.
- On the wire, interop is decided on the **MAJOR** of `protocol_version` only,
  and parsers **must ignore unknown fields** within a major.

## Style

- Match existing LinkML conventions: `classes`/`slots`/`enums` maps, `range`
  (not `datatype`), `multivalued: true` (there is no `[]` syntax).
- Keep envelope fields minimal; every added required field costs wire bytes
  ([ADR-0002](docs/adr/0002-reticulum-packet-budget.md)).
- Commit in logical chunks with a clear message; don't bundle schema + docs +
  tooling into one giant commit.

## Don't

- Don't commit `.venv/`, `build/`, or `_site/` (they're git-ignored).
- Don't introduce a second schema language (Protobuf, raw OWL) as a source —
  generate from LinkML instead.
- Don't add a dependency without putting it in `pyproject.toml`.
