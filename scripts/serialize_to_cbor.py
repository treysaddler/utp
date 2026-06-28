#!/usr/bin/env python3
"""UTP serialization + validation harness.

This script does three real things:

  1. Validates a sample UTP_Envelope against the LinkML schema using the
     official linkml validator (catches schema violations for real).
  2. Serializes the validated envelope to CBOR and to JSON and reports the
     byte sizes of each.
  3. Checks the CBOR payload against the Reticulum single-packet MDU budget
     so we can see, with measured numbers, whether an envelope fits.

Run:  python scripts/serialize_to_cbor.py
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone

import cbor2
from linkml.validator import validate
from linkml_runtime.utils.schemaview import SchemaView

# Canonical-CBOR codec: the single chokepoint for bytes that get hashed/signed.
# See ADR-0005. Imported relative to this script's directory.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from utp_codec import canonical_cbor, payload_hash  # noqa: E402

# --- paths -------------------------------------------------------------------
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCHEMA_PATH = os.path.join(ROOT, "schema", "utp_schema.yaml")

# Reticulum's single-packet Maximum Data Unit. Reticulum's MTU is 500 bytes;
# after framing/encryption overhead the usable single-packet payload (MDU) is
# ~383 bytes. Anything larger is delivered as a multi-packet Resource, which is
# heavier on a low-bandwidth mesh. We treat 383 as the "fits in one packet"
# budget and 1024 as a soft "small Resource" ceiling.
RETICULUM_SINGLE_PACKET_MDU = 383
RETICULUM_SOFT_RESOURCE_CEILING = 1024


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_sample_envelope() -> dict:
    """A representative GOVERNANCE settlement envelope with two signatures."""
    # The domain payload (e.g. a Vote) is hashed; only the hash rides in the
    # envelope. We compute a real hash of a real payload to be honest about size.
    vote_payload = {
        "voter": {"actor_id": "did:rns:alice", "actor_type": "Human"},
        "bill_version_hash": sha256_hex(b"bill-v3-merkle-root"),
        "decision": "Aye",
        "timestamp": "2026-06-28T12:00:00Z",
    }
    # Hash via the canonical codec so the digest is reproducible regardless of
    # map key order (ADR-0005).
    ph = payload_hash(vote_payload)

    return {
        "tx_id": sha256_hex(b"tx-0001")[:32],
        "protocol_version": "0.1.0",
        "timestamp": datetime(2026, 6, 28, 12, 0, 0, tzinfo=timezone.utc).isoformat(),
        "proposer": {
            "actor_id": "did:rns:alice",
            "name": "Alice",
            "actor_type": "Human",
        },
        "target": "bill:clean-water-act",
        "payload_type": "GOVERNANCE",
        "payload_hash": ph,
        "conditions": [
            {"condition_type": "multi_sig_threshold", "parameters": '{"n":2}'}
        ],
        "signatures": [
            {
                "signer_id": "did:rns:alice",
                "signature_value": "ed25519:" + "ab" * 32,
                "signature_algorithm": "ed25519",
            },
            {
                "signer_id": "did:rns:agent-007",
                "signature_value": "ed25519:" + "cd" * 32,
                "signature_algorithm": "ed25519",
            },
        ],
    }


def validate_envelope(envelope: dict) -> bool:
    report = validate(envelope, SCHEMA_PATH, "UTP_Envelope")
    results = list(report.results)
    if results:
        print("VALIDATION FAILED:")
        for r in results:
            print(f"  [{r.severity}] {r.message}")
        return False
    print("Validation: PASS (envelope conforms to UTP_Envelope)")
    return True


def report_sizes(envelope: dict) -> int:
    json_bytes = json.dumps(envelope, separators=(",", ":")).encode("utf-8")
    cbor_bytes = canonical_cbor(envelope)
    json_size = len(json_bytes)
    cbor_size = len(cbor_bytes)
    reduction = round((1 - cbor_size / json_size) * 100, 1)

    print()
    print("--- Serialization sizes (canonical CBOR) ---")
    print(f"JSON (compact) : {json_size} bytes")
    print(f"CBOR           : {cbor_size} bytes")
    print(f"CBOR reduction : {reduction}% vs JSON")

    # round-trip integrity
    assert cbor2.loads(cbor_bytes) == envelope, "CBOR round-trip mismatch"
    print("CBOR round-trip: OK")

    # determinism: re-encoding the same data with keys inserted in a different
    # order must yield byte-identical output (ADR-0005). This is what makes the
    # payload_hash reproducible across independent implementations.
    shuffled = {k: envelope[k] for k in reversed(list(envelope.keys()))}
    assert canonical_cbor(shuffled) == cbor_bytes, "canonical CBOR not deterministic"
    print("Determinism    : OK (key order independent)")

    print()
    print("--- Reticulum budget ---")
    single = "FITS" if cbor_size <= RETICULUM_SINGLE_PACKET_MDU else "EXCEEDS"
    soft = "FITS" if cbor_size <= RETICULUM_SOFT_RESOURCE_CEILING else "EXCEEDS"
    print(f"Single-packet MDU ({RETICULUM_SINGLE_PACKET_MDU} B): {single}")
    print(f"Soft Resource ceiling ({RETICULUM_SOFT_RESOURCE_CEILING} B): {soft}")
    if cbor_size > RETICULUM_SINGLE_PACKET_MDU:
        print(
            "NOTE: envelope exceeds a single packet; it will be delivered as a "
            "multi-packet Reticulum Resource. See ADR-0002."
        )
    return cbor_size


def main() -> int:
    print("=== UTP Serialization & Validation Harness ===")
    print(f"Schema: {SCHEMA_PATH}")
    # Fail fast if the schema itself does not load.
    SchemaView(SCHEMA_PATH)

    envelope = build_sample_envelope()
    if not validate_envelope(envelope):
        return 1
    report_sizes(envelope)
    return 0


if __name__ == "__main__":
    sys.exit(main())
