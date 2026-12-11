#!/usr/bin/env python3
"""Create a private hash-only manifest from JSONL rows and local data files.

Database JSON must be piped to stdin. The script never writes row contents, only keys,
counts and SHA-256 digests. Output is restricted to backend/data (gitignored).
"""
import argparse
import hashlib
import json
import os
import stat
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "backend" / "data"


def canonical(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def file_digest(path: Path) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            size += len(block)
            digest.update(block)
    return size, digest.hexdigest()


def inside_data(path: Path) -> Path:
    resolved = path.resolve()
    if not resolved.is_relative_to(DATA.resolve()):
        raise ValueError("Manifest paths must remain inside backend/data")
    return resolved


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, help="New JSON manifest path under backend/data")
    parser.add_argument("--files-root", default=str(DATA), help="Directory tree to hash (defaults to backend/data)")
    args = parser.parse_args()

    output = inside_data(Path(args.output))
    files_root = inside_data(Path(args.files_root))
    if output.exists():
        print("Refusing to overwrite an existing manifest.", file=sys.stderr)
        return 2
    output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(output.parent, 0o700)

    rows: dict[str, list[dict[str, str]]] = {}
    for line_no, line in enumerate(sys.stdin, 1):
        try:
            item = json.loads(line)
            store, key, record = item["store"], str(item["key"]), item["record"]
            row_hash = hashlib.sha256(canonical(record)).hexdigest()
        except Exception as exc:
            # Never include the offending input line: it may contain private memory text.
            print(f"Invalid database manifest row {line_no} ({type(exc).__name__}).", file=sys.stderr)
            return 2
        rows.setdefault(store, []).append({"key": key, "sha256": row_hash})

    if not rows.get("memories"):
        print("No memory rows were received; manifest was not written.", file=sys.stderr)
        return 2

    files = []
    for path in sorted(files_root.rglob("*")):
        if not path.is_file() or path.is_symlink() or path.is_relative_to(output.parent):
            continue
        size, digest = file_digest(path)
        files.append({"path": path.relative_to(files_root).as_posix(), "size": size, "sha256": digest})

    payload = {
        "format": "jarvis-memory-manifest-v1",
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "database": "local NEXUS PostgreSQL database",
        "hash": "SHA-256 over canonical JSON row values; row contents are not included",
        "tables": {name: {"count": len(items), "rows": sorted(items, key=lambda row: row["key"])}
                   for name, items in sorted(rows.items())},
        "files": {"root": "backend/data", "count": len(files), "entries": files},
    }
    payload["manifest_sha256"] = hashlib.sha256(canonical(payload)).hexdigest()
    encoded = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8") + b"\n"

    fd, temp_name = tempfile.mkstemp(prefix=".jarvis-manifest-", dir=output.parent)
    try:
        os.fchmod(fd, stat.S_IRUSR | stat.S_IWUSR)
        with os.fdopen(fd, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, output)
        os.chmod(output, 0o600)
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise

    print(json.dumps({"output": str(output), "manifest_sha256": payload["manifest_sha256"],
                      "tables": {name: len(items) for name, items in sorted(rows.items())},
                      "files": len(files)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
