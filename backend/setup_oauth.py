"""Generate a local signing certificate. Never prints or exports the private key."""
import argparse
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

SECRET_DIR = Path(__file__).parent / ".secrets"


def write_private(path: Path, content: bytes):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(content)


def generate(company_id: str, base_url: str, user_id: str):
    SECRET_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(SECRET_DIR, 0o700)
    if any((SECRET_DIR / name).exists() for name in ["private-key.pem", "certificate.pem", "sf-config.json"]):
        raise SystemExit("Existing OAuth files found. They will not be overwritten.")
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, "SuccessFactors Event Hub"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Private local integration"),
    ])
    now = datetime.now(timezone.utc)
    certificate = (
        x509.CertificateBuilder().subject_name(name).issuer_name(name)
        .public_key(key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=365))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    write_private(SECRET_DIR / "private-key.pem", key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ))
    write_private(SECRET_DIR / "certificate.pem", certificate.public_bytes(serialization.Encoding.PEM))
    write_private(SECRET_DIR / "sf-config.json", json.dumps({
        "company_id": company_id,
        "base_url": base_url.rstrip("/"),
        "user_id": user_id,
        "client_id": "",
        "key_file": str((SECRET_DIR / "private-key.pem").resolve()),
        "certificate_file": str((SECRET_DIR / "certificate.pem").resolve()),
    }, indent=2).encode())
    print("OAuth certificate generated. Private key and configuration are protected locally (0600).")
    print("Upload only backend/.secrets/certificate.pem to the new SuccessFactors OAuth client.")
    print("Certificate SHA-256 fingerprint:", certificate.fingerprint(hashes.SHA256()).hex())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--company", required=True)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--user", required=True)
    args = parser.parse_args()
    generate(args.company, args.base_url, args.user)
