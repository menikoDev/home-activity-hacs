import base64
import pytest
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from activity.crypto import HEADER, INFO, encrypt, key_id, read_public


def pair():
    key = ec.generate_private_key(ec.SECP256R1())
    return key, key.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)


def decrypt(key, public, data, label):
    point, nonce = data[12:77], data[77:HEADER]
    shared = key.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), point))
    aes = HKDF(algorithm=hashes.SHA256(), length=32, salt=point + public, info=INFO).derive(shared)
    return AESGCM(aes).decrypt(nonce, data[HEADER:], data[:77] + label.encode())


def test_round_trip():
    key, public = pair()
    data = encrypt(public, b"\xff\xd8photo", "e|1|entry")
    assert data[:4] == b"HAP1" and data[4:12] == key_id(public) and b"photo" not in data
    assert decrypt(key, public, data, "e|1|entry") == b"\xff\xd8photo"
    assert encrypt(public, b"photo", "x") != encrypt(public, b"photo", "x")


def test_changed_label_key_or_byte_is_noticed():
    key, public = pair()
    data = encrypt(public, b"photo", "e|1|entry")
    with pytest.raises(InvalidTag):
        decrypt(key, public, data, "e|2|entry")
    with pytest.raises(InvalidTag):
        decrypt(pair()[0], public, data, "e|1|entry")
    with pytest.raises(InvalidTag):
        decrypt(key, public, data[:-1] + bytes([data[-1] ^ 1]), "e|1|entry")


@pytest.mark.parametrize("text", ["", "abc", "####", base64.b64encode(b"\x04" + b"\x01" * 64).decode(), base64.b64encode(b"\x02" + b"\x01" * 32).decode()])
def test_only_a_real_public_key(text):
    with pytest.raises(ValueError):
        read_public(text)
