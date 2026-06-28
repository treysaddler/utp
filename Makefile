.PHONY: help install validate build serialize test clean docs-reference docs-quarto release-check changelog-check

help:
	@echo "UTP ontology — make targets:"
	@echo "  install      Create .venv and install deps (uv)"
	@echo "  validate     Load + validate all LinkML schemas"
	@echo "  build        Generate JSON Schema + Pydantic models into build/"
	@echo "  serialize    Run the CBOR serialization + Reticulum size harness"
	@echo "  test         Run the test suite"
	@echo "  release-check Check version/tag consistency + breaking changes (ADR-0006)"
	@echo "  changelog-check Check CHANGELOG.md documents breaking changes (ADR-0006)"
	@echo "  clean        Remove build artifacts"

install:
	uv venv --python 3.11 .venv
	. .venv/bin/activate && uv pip install -e '.[dev]'

validate:
	. .venv/bin/activate && \
	  python -c "from linkml_runtime.utils.schemaview import SchemaView; \
	    SchemaView('schema/utp_schema.yaml'); \
	    SchemaView('schema/utp_governance.yaml'); \
	    print('All schemas load OK')"

build:
	. .venv/bin/activate && mkdir -p build && \
	  gen-json-schema schema/utp_schema.yaml > build/utp_schema.json && \
	  gen-pydantic   schema/utp_schema.yaml > build/utp_models.py && \
	  echo "Wrote build/utp_schema.json and build/utp_models.py"

serialize:
	. .venv/bin/activate && python scripts/serialize_to_cbor.py

test:
	. .venv/bin/activate && pytest -q

release-check:
	. .venv/bin/activate && python scripts/check_release.py

changelog-check:
	. .venv/bin/activate && python scripts/check_changelog.py

clean:
	rm -rf build

docs-reference:
	. .venv/bin/activate && python scripts/gen_schema_reference.py

docs-quarto: docs-reference
	PATH="$$HOME/.local/bin:$$PATH" quarto render docs/quarto
