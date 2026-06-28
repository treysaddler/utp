"""Tests for UTP schema validity and serialization behavior.

These tests exercise the *real* LinkML toolchain — if the schema regresses
into invalid metamodel syntax, or the validator stops rejecting bad data,
these fail.
"""
import os
import sys

import cbor2
import pytest
from linkml.validator import validate
from linkml_runtime.utils.schemaview import SchemaView

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = os.path.join(ROOT, "schema", "utp_schema.yaml")
GOV = os.path.join(ROOT, "schema", "utp_governance.yaml")

sys.path.insert(0, os.path.join(ROOT, "scripts"))
from utp_codec import canonical_cbor, payload_hash  # noqa: E402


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
    assert "UTP_LifecycleStage" in sv.all_enums()


def test_lifecycle_stage_enum_values():
    sv = SchemaView(CORE)
    stages = set(sv.get_enum("UTP_LifecycleStage").permissible_values.keys())
    assert stages == {"Intent", "Authorized", "Settled", "Expired", "Rejected"}


def test_lifecycle_stage_optional():
    """lifecycle_stage is additive — envelope without it must still validate."""
    report = validate(_valid_envelope(), CORE, "UTP_Envelope")
    assert list(report.results) == []


def test_lifecycle_stage_valid_value_passes():
    env = {**_valid_envelope(), "lifecycle_stage": "Settled"}
    report = validate(env, CORE, "UTP_Envelope")
    assert list(report.results) == []


def test_lifecycle_stage_bad_value_fails():
    env = {**_valid_envelope(), "lifecycle_stage": "PENDING"}
    report = validate(env, CORE, "UTP_Envelope")
    assert any("PENDING" in r.message for r in report.results)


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


# --- ADR-0005: canonical-CBOR determinism ----------------------------------
# These tests are the teeth behind "CBOR is the canonical wire format". If the
# codec stops being deterministic, payload hashes and signatures silently break;
# these fail loudly instead.

def test_canonical_cbor_is_key_order_independent():
    a = {"b": 1, "a": 2, "nested": {"y": 1, "x": 2}}
    b = {"a": 2, "nested": {"x": 2, "y": 1}, "b": 1}  # same data, different order
    assert canonical_cbor(a) == canonical_cbor(b)


def test_naive_cbor_is_not_order_independent():
    # Documents *why* the canonical codec exists: plain dumps depends on order.
    a = {"b": 1, "a": 2}
    b = {"a": 2, "b": 1}
    assert cbor2.dumps(a) != cbor2.dumps(b)


def test_payload_hash_is_stable_across_key_order():
    a = {"voter": "alice", "decision": "Aye", "ts": 1}
    b = {"ts": 1, "decision": "Aye", "voter": "alice"}
    assert payload_hash(a) == payload_hash(b)
    # and it is a real sha256 hex digest
    assert len(payload_hash(a)) == 64


def test_canonical_cbor_round_trips():
    env = _valid_envelope()
    assert cbor2.loads(canonical_cbor(env)) == env
