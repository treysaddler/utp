"""Tests for UTP schema validity and serialization behavior.

These tests exercise the *real* LinkML toolchain — if the schema regresses
into invalid metamodel syntax, or the validator stops rejecting bad data,
these fail.
"""
import os

import cbor2
import pytest
from linkml.validator import validate
from linkml_runtime.utils.schemaview import SchemaView

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = os.path.join(ROOT, "schema", "utp_schema.yaml")
GOV = os.path.join(ROOT, "schema", "utp_governance.yaml")


def _valid_envelope():
    return {
        "tx_id": "abc123",
        "protocol_version": "0.1.0",
        "timestamp": "2026-06-28T12:00:00+00:00",
        "proposer": {"actor_id": "did:rns:alice", "actor_type": "Human"},
        "payload_type": "GOVERNANCE",
        "payload_hash": "deadbeef",
    }


def test_core_schema_loads():
    sv = SchemaView(CORE)
    assert "UTP_Envelope" in sv.all_classes()
    assert "UTP_PayloadType" in sv.all_enums()


def test_governance_imports_core():
    sv = SchemaView(GOV)
    classes = sv.all_classes(imports=True)
    assert "UTP_Actor" in classes  # imported from core
    assert "Bill" in classes
    assert sv.get_slot("voter").range == "UTP_Actor"


def test_valid_envelope_passes():
    report = validate(_valid_envelope(), CORE, "UTP_Envelope")
    assert list(report.results) == []


def test_missing_required_field_fails():
    bad = _valid_envelope()
    del bad["tx_id"]
    report = validate(bad, CORE, "UTP_Envelope")
    assert any("tx_id" in r.message for r in report.results)


def test_bad_enum_value_fails():
    bad = _valid_envelope()
    bad["payload_type"] = "NONSENSE"
    report = validate(bad, CORE, "UTP_Envelope")
    assert any("NONSENSE" in r.message for r in report.results)


def test_cbor_round_trip():
    env = _valid_envelope()
    assert cbor2.loads(cbor2.dumps(env)) == env
