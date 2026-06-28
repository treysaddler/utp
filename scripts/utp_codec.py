#!/usr/bin/env python3
"""Canonical CBOR codec for UTP.

Anything that is hashed or signed MUST be encoded deterministically, so that
two independent encoders produce *identical bytes* for the same logical object.
Without this, the same envelope can hash to different values purely because of
map key insertion order, and signatures/anchors become unverifiable.

We use CBOR canonical encoding (RFC 8949 §4.2 core deterministic rules), which
`cbor2` implements via ``canonical=True``: map keys are sorted by their encoded
bytes and the shortest integer/float encodings are used.

This module is the single chokepoint for on-the-wire bytes. See ADR-0005.
"""
from __future__ import annotations

import hashlib
from typing import Any

import cbor2


def canonical_cbor(obj: Any) -> bytes:
    """Serialize ``obj`` to deterministic (canonical) CBOR bytes.

    Two objects that are equal as data encode to identical bytes regardless of
    map key insertion order. This is the only encoder that may be used for
    bytes that will be hashed, signed, or anchored.
    """
    return cbor2.dumps(obj, canonical=True)


def payload_hash(obj: Any) -> str:
    """Return the SHA-256 hex digest of the canonical CBOR encoding of ``obj``.

    This is the value that rides in ``UTP_Envelope.payload_hash`` and the basis
    for any signature over a payload.
    """
    return hashlib.sha256(canonical_cbor(obj)).hexdigest()


def loads(data: bytes) -> Any:
    """Decode CBOR bytes back into a Python object (encoding-agnostic)."""
    return cbor2.loads(data)


__all__ = ["canonical_cbor", "payload_hash", "loads"]
