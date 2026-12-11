import hashlib
import io
import json
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path


VERIFIER = Path(__file__).resolve().parents[1] / "verify_jarvis_backup.py"
SOURCE_ROW = b"synthetic source row"
RESTORED_ROW = b"synthetic changed row"
ROW_KEY = "synthetic-private-key"
FILE_CONTENT = b"synthetic file"


def write_manifest(path, row_content, *, valid_checksum=True):
    row = {"key": ROW_KEY, "sha256": hashlib.sha256(row_content).hexdigest()}
    entry = {"path": "fixture.txt", "size": len(FILE_CONTENT),
             "sha256": hashlib.sha256(FILE_CONTENT).hexdigest()}
    manifest = {
        "format": "jarvis-memory-manifest-v1",
        "tables": {"memories": {"count": 1, "rows": [row]}},
        "files": {"count": 1, "entries": [entry]},
    }
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    manifest["manifest_sha256"] = hashlib.sha256(canonical).hexdigest() if valid_checksum else "0" * 64
    path.write_text(json.dumps(manifest), encoding="utf-8")


class BackupVerifierCLI(unittest.TestCase):
    def verify(self, *, restored_row=SOURCE_ROW, valid_checksum=True, archived_file=FILE_CONTENT,
               compare_restore=True):
        with tempfile.TemporaryDirectory(prefix="jarvis-verifier-") as directory:
            root = Path(directory)
            source, restored, archive = root / "source.json", root / "restored.json", root / "files.tar"
            write_manifest(source, SOURCE_ROW)
            with tarfile.open(archive, "w") as tar:
                member = tarfile.TarInfo("fixture.txt")
                member.size = len(archived_file)
                tar.addfile(member, io.BytesIO(archived_file))
            command = [sys.executable, str(VERIFIER), str(source), str(archive)]
            if compare_restore:
                write_manifest(restored, restored_row, valid_checksum=valid_checksum)
                command.extend(["--restored-manifest", str(restored)])
            run = subprocess.run(command, cwd=root, capture_output=True, text=True, check=False)
        self.assertEqual(run.stderr, "")
        for private_value in (ROW_KEY, SOURCE_ROW.decode(), RESTORED_ROW.decode()):
            self.assertNotIn(private_value, run.stdout)
        return run.returncode, json.loads(run.stdout)

    def test_identical_manifests_and_archive(self):
        code, report = self.verify()
        self.assertEqual(code, 0)
        self.assertIs(report["restored_tables_match_prebackup_manifest"], True)
        self.assertEqual(report["table_differences"], {})

    def test_changed_restored_row(self):
        code, report = self.verify(restored_row=RESTORED_ROW)
        self.assertIs(report["source_manifest_valid"], True)
        self.assertIs(report["restored_manifest_valid"], True)
        self.assertIs(report["files_match_manifest"], True)
        self.assertIs(report["restored_tables_match_prebackup_manifest"], False)
        self.assertEqual(report["table_differences"], {
            "memories": {"manifest_count": 1, "restored_count": 1, "added_removed_or_changed_rows": 1},
        })
        self.assertEqual(code, 1)

    def test_invalid_restored_checksum(self):
        code, report = self.verify(valid_checksum=False)
        self.assertIs(report["restored_manifest_valid"], False)
        self.assertIs(report["restored_tables_match_prebackup_manifest"], True)
        self.assertEqual(code, 1)

    def test_changed_archive_content(self):
        code, report = self.verify(archived_file=b"synthetic edit")
        self.assertIs(report["files_match_manifest"], False)
        self.assertIs(report["restored_tables_match_prebackup_manifest"], True)
        self.assertEqual(code, 1)

    def test_archive_only(self):
        code, report = self.verify(compare_restore=False)
        self.assertEqual(code, 0)
        self.assertIsNone(report["restored_manifest_valid"])
        self.assertIsNone(report["restored_tables_match_prebackup_manifest"])
