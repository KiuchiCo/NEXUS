#!/usr/bin/env python3
"""Encrypt or decrypt a local J.A.R.V.I.S. migration archive with Fernet."""
import argparse
import os
import stat
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken


def private_key(path: Path, *, create: bool) -> bytes:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    if create and not path.exists():
        key = Fernet.generate_key()
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, stat.S_IRUSR | stat.S_IWUSR)
        with os.fdopen(fd, "wb") as stream:
            stream.write(key + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
    if not path.is_file() or path.stat().st_mode & 0o077:
        raise ValueError("Key file must be a regular file with owner-only permissions")
    return path.read_bytes().strip()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("encrypt", "decrypt"))
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--key", required=True)
    args = parser.parse_args()
    source, destination, key_path = Path(args.input), Path(args.output), Path(args.key)
    if not source.is_file() or destination.exists():
        raise ValueError("Input must exist and output must be a new file")
    key = private_key(key_path, create=args.action == "encrypt")
    fernet = Fernet(key)
    content = source.read_bytes()
    try:
        result = fernet.encrypt(content) if args.action == "encrypt" else fernet.decrypt(content)
    except InvalidToken as exc:
        raise ValueError("Archive authentication failed; no output was written") from exc
    destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(destination.parent, 0o700)
    fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, stat.S_IRUSR | stat.S_IWUSR)
    with os.fdopen(fd, "wb") as stream:
        stream.write(result)
        stream.flush()
        os.fsync(stream.fileno())
    print(f"{args.action} complete; {len(result)} bytes written with owner-only permissions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
