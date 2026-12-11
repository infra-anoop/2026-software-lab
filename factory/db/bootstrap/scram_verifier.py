"""Print the PostgreSQL SCRAM-SHA-256 verifier of a password read from stdin.

The password must be 48 lowercase hex characters (``openssl rand -hex 24``) with no
trailing newline. Only the verifier is printed. ``ALTER ROLE ... PASSWORD '<verifier>'``
stores it as given, so the password itself never reaches the server.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import sys

ITERATIONS = 4096  # PostgreSQL's default scram_iterations
PASSWORD_RE = re.compile(r"[0-9a-f]{48}")


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def verifier(password: str, *, salt: bytes | None = None, iterations: int = ITERATIONS) -> str:
    if not PASSWORD_RE.fullmatch(password):
        raise ValueError("password must be 48 lowercase hex characters, no newline")
    salt = os.urandom(16) if salt is None else salt
    salted = hashlib.pbkdf2_hmac("sha256", password.encode("ascii"), salt, iterations)
    client_key = hmac.new(salted, b"Client Key", hashlib.sha256).digest()
    stored_key = hashlib.sha256(client_key).digest()
    server_key = hmac.new(salted, b"Server Key", hashlib.sha256).digest()
    return f"SCRAM-SHA-256${iterations}:{_b64(salt)}${_b64(stored_key)}:{_b64(server_key)}"


def main() -> int:
    try:
        out = verifier(sys.stdin.read())
    except ValueError as e:
        print(f"scram_verifier: {e}", file=sys.stderr)
        return 1
    sys.stdout.write(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
