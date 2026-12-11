#!/usr/bin/env python3
"""Compare private backup manifests without printing row contents."""
import argparse
import hashlib
import json
import tarfile
from pathlib import Path


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("files_archive", type=Path)
    parser.add_argument("--restored-manifest", type=Path)
    args = parser.parse_args()
    source = json.loads(args.manifest.read_text())
    stated = source.pop("manifest_sha256")
    manifest_ok = digest(canonical(source)) == stated
    source["manifest_sha256"] = stated
    expected = {x["path"]: (x["size"], x["sha256"]) for x in source["files"]["entries"]}
    actual = {}
    with tarfile.open(args.files_archive, "r:*") as archive:
        for member in archive.getmembers():
            name = member.name.removeprefix("./").rstrip("/")
            if not name or name == ".":
                continue
            if member.isdir():
                continue
            if not member.isfile():
                raise ValueError("Files archive contains a non-regular entry")
            if Path(name).name.startswith("._"):
                # macOS tar adds AppleDouble resource-fork sidecars; they are not source files.
                continue
            stream = archive.extractfile(member)
            data = stream.read() if stream else b""
            actual[name] = (len(data), digest(data))
    files_ok = actual == expected
    tables_ok = None
    table_differences = {}
    if args.restored_manifest:
        restored = json.loads(args.restored_manifest.read_text())
        restored_digest = restored.pop("manifest_sha256")
        restored_manifest_ok = digest(canonical(restored)) == restored_digest
        restored["manifest_sha256"] = restored_digest
        for table in sorted(set(source["tables"]) | set(restored["tables"])):
            before = {row["key"]: row["sha256"] for row in source["tables"].get(table, {}).get("rows", [])}
            after = {row["key"]: row["sha256"] for row in restored["tables"].get(table, {}).get("rows", [])}
            changed = sum(before.get(key) != after.get(key) for key in before.keys() | after.keys())
            if changed:
                table_differences[table] = {"manifest_count": len(before), "restored_count": len(after),
                                            "added_removed_or_changed_rows": changed}
        tables_ok = not table_differences
    else:
        restored_manifest_ok = None
    print(json.dumps({"source_manifest_valid": manifest_ok,
                      "files_match_manifest": files_ok,
                      "file_count_expected": len(expected), "file_count_archive": len(actual),
                      "restored_manifest_valid": restored_manifest_ok,
                      "restored_tables_match_prebackup_manifest": tables_ok,
                      "table_differences": table_differences}))
    return 0 if manifest_ok and files_ok and restored_manifest_ok is not False and tables_ok is not False else 1


if __name__ == "__main__":
    raise SystemExit(main())
