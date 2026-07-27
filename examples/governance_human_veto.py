#!/usr/bin/env python3
"""GOVERNANCE example: a Human veto blocks an Agent's settlement.

This is the protocol expression of Shapiro's "engineer the veto power": an
autonomous Agent may *propose* a transaction, but it cannot reach Settled until
a Human signature satisfies a multi_sig_threshold condition. The Human's
"credible threat" is structural, not aspirational — settlement is gated.

It does three real things (same contract as scripts/serialize_to_cbor.py):
  1. Builds an Agent-proposed GOVERNANCE envelope whose conditions require a
     human-signed quorum (n=2, must include the Human).
  2. Validates it against the LinkML schema via the official validator.
  3. Computes a real payload_hash and measures CBOR vs JSON bytes.

Run:  python examples/governance_human_veto.py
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

# Reuse the canonical-CBOR chokepoint (ADR-0005) instead of re-rolling it.
SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, os.path.abspath(SCRIPTS))
from utp_codec import canonical_cbor, payload_hash  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEMA_PATH = os.path.join(ROOT, "schema", "utp_schema.yaml")
RETICULUM_SINGLE_PACKET_MDU = 383


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_veto_envelope() -> dict:
    """Agent proposes; settlement requires a Human co-signature (the veto)."""
    vote_payload = {
        "voter": {"actor_id": "did:rns:agent-007", "actor_type": "Agent"},
        "bill_version_hash": sha256_hex(b"bill-v3-merkle-root"),
        "decision": "Aye",
        "timestamp": "2026-06-28T12:00:00Z",
    }
    return {
        "tx_id": sha256_hex(b"tx-veto-0001")[:32],
        "protocol_version": "0.1.0",
        "timestamp": datetime(2026, 6, 28, 12, 0, 0, tzinfo=timezone.utc).isoformat(),
        "proposer": {
            "actor_id": "did:rns:agent-007",
            "name": "Delegated Agent",
            "actor_type": "Agent",
        },
        "target": "bill:clean-water-act",
        "payload_type": "GOVERNANCE",
        "payload_hash": payload_hash(vote_payload),
        # The veto: 2-of-2 quorum that MUST include the human signer. Until the
        # human signs, the transaction stays unsettled — the agent cannot self-clear.
        "conditions": [
            {
                "condition_type": "multi_sig_threshold",
                "parameters": '{"n":2,"must_include":"did:rns:alice"}',
            }
        ],
        "signatures": [
            {
                "signer_id": "did:rns:agent-007",
                "signature_value": "ed25519:" + "cd" * 32,
                "signature_algorithm": "ed25519",
            },
            {
                "signer_id": "did:rns:alice",
                "signature_value": "ed25519:" + "ab" * 32,
                "signature_algorithm": "ed25519",
            },
        ],
    }


def main() -> int:
    print("=== UTP Human-Veto Example (GOVERNANCE) ===")
    SchemaView(SCHEMA_PATH)
    env = build_veto_envelope()

    report = validate(env, SCHEMA_PATH, "UTP_Envelope")
    results = list(report.results)
    if results:
        print("VALIDATION FAILED:")
        for r in results:
            print(f"  [{r.severity}] {r.message}")
        return 1
    print("Validation: PASS (agent-proposed, human-veto-gated envelope)")

    cbor = canonical_cbor(env)
    jsn = json.dumps(env, separators=(",", ":")).encode("utf-8")
    assert cbor2.loads(cbor) == env, "CBOR round-trip mismatch"
    print(f"JSON {len(jsn)} B / CBOR {len(cbor)} B")
    fits = "FITS" if len(cbor) <= RETICULUM_SINGLE_PACKET_MDU else "EXCEEDS single packet"
    print(f"Reticulum single-packet MDU ({RETICULUM_SINGLE_PACKET_MDU} B): {fits}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
