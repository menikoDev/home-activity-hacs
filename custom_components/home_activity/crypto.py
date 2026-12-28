"""Encrypts one photo with the public key. Nothing here can decrypt: the private key never reaches Home Assistant.

File, version 1: "HAP1" | key id (8) | one-time public key (65) | nonce (12) | AES-256-GCM(photo) with its tag.
The AES key comes from ECDH on P-256 and HKDF-SHA256. Event, time and camera are part of the
checked data, so one file cannot quietly take the place of another. It is no signature: whoever can write
to the disk and has the public key could add an invented photo.
"""
from __future__ import annotations

import base64
import hashlib
import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

MAGIC = b"HAP1"
INFO = b"home_activity photo v1"
HEADER = len(MAGIC) + 8 + 65 + 12


def key_id(public: bytes) -> bytes:
    return hashlib.sha256(public).digest()[:8]


def read_public(text: str) -> bytes:
    """The public key as the page sends it: base64 of the uncompressed point. ValueError when it is none."""
    raw = base64.b64decode(text, validate=True)
    if len(raw) != 65 or raw[0] != 4:
        raise ValueError("not a P-256 public key")
    ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), raw)
    return raw


def encrypt(public: bytes, photo: bytes, label: str) -> bytes:
    receiver = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), public)
    once = ec.generate_private_key(ec.SECP256R1())
    point = once.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    shared = once.exchange(ec.ECDH(), receiver)
    key = HKDF(algorithm=hashes.SHA256(), length=32, salt=point + public, info=INFO).derive(shared)
    head = MAGIC + key_id(public) + point
    nonce = os.urandom(12)
    return head + nonce + AESGCM(key).encrypt(nonce, photo, head + label.encode())
