"""Tests for the changelog-honesty tooling (ADR-0006 follow-up).

These lock in the contract that keeps CHANGELOG.md honest:
  - the section parser finds the right version body,
  - the shared LinkML diff engine classifies narrowing/removals as BREAKING,
  - additive changes are not flagged breaking.

If any of these regress, the CI changelog gate would silently stop protecting
the changelog — so we assert them here, in the same "verified, not asserted"
spirit as the schema tests.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from check_changelog import has_unreleased, section_body  # noqa: E402
from utp_schema_diff import (  # noqa: E402
    SchemaSnapshot,
    SlotShape,
    diff_snapshots,
)


# --- changelog parsing ------------------------------------------------------

SAMPLE = """\
# Changelog

## [Unreleased]

_nothing yet_

## [0.2.0] - 2026-07-01

### Removed

**BREAKING:** dropped the COMPUTE payload type.

## [0.1.0] - 2026-06-28

### Added

- initial release

[0.1.0]: https://example/tag/v0.1.0
"""


def test_section_body_extracts_correct_version():
    body = section_body(SAMPLE, "0.2.0")
    assert body is not None
    assert "BREAKING" in body
    assert "dropped the COMPUTE" in body
    # must not bleed into the next section
    assert "initial release" not in body


def test_section_body_missing_version_returns_none():
    assert section_body(SAMPLE, "9.9.9") is None


def test_has_unreleased_detects_section():
    assert has_unreleased(SAMPLE) is True
    assert has_unreleased("# Changelog\n\n## [0.1.0]\n") is False


# --- breaking-change classification (shared engine) -------------------------

def _snap(version, slots=None, enum_vals=None):
    classes = {"UTP_Envelope": slots or {}}
    enums = {"UTP_PayloadType": set(enum_vals)} if enum_vals is not None else {}
    return SchemaSnapshot(version=version, classes=classes, enums=enums)


def test_enum_narrowing_is_breaking():
    base = _snap("0.1.0", enum_vals={"FINANCE", "GOVERNANCE", "COMPUTE"})
    head = _snap("0.2.0", enum_vals={"FINANCE", "GOVERNANCE"})  # removed COMPUTE
    d = diff_snapshots(base, head, "utp_schema.yaml")
    assert d.has_breaking
    assert any("COMPUTE" in line for line in d.breaking)


def test_enum_addition_is_additive_not_breaking():
    base = _snap("0.1.0", enum_vals={"FINANCE"})
    head = _snap("0.2.0", enum_vals={"FINANCE", "GOVERNANCE"})  # added value
    d = diff_snapshots(base, head, "utp_schema.yaml")
    assert not d.has_breaking
    assert d.additive


def test_slot_made_required_is_breaking():
    base = _snap("0.1.0", slots={"target": SlotShape(False, "string", False)})
    head = _snap("0.2.0", slots={"target": SlotShape(True, "string", False)})
    d = diff_snapshots(base, head, "utp_schema.yaml")
    assert d.has_breaking
    assert any("made required" in line for line in d.breaking)


def test_new_optional_slot_is_additive():
    base = _snap("0.1.0", slots={})
    head = _snap("0.2.0", slots={"note": SlotShape(False, "string", False)})
    d = diff_snapshots(base, head, "utp_schema.yaml")
    assert not d.has_breaking
    assert any("slot added" in line for line in d.additive)
