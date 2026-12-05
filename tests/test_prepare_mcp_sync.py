"""Verify the patch generator against an isolated MCP checkout."""

import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/prepare_mcp_sync.py"
spec = importlib.util.spec_from_file_location("prepare_mcp_sync", SCRIPT)
assert spec and spec.loader
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


def write(root, name, data):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


class SyncTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name).resolve()
        self.target = self.directory / "mcp"
        self.source = self.directory / "standalone"
        self.target.mkdir()
        self.source.mkdir()
        self.output = self.directory / "review.patch"
        self.new = {sync.SKILL: b"# New skill\n", sync.METADATA: b"interface: {}\n"}
        self.old = {name: b"# Previously reviewed\n" for name in sync.TARGETS}
        for root, files in ((self.source, self.new), (self.target, self.old)):
            for name, data in files.items():
                write(root, name, data)
        manifest = {
            "version": "0.0.1",
            "files": {name: sync.digest(data) for name, data in self.new.items()},
            "mcp_prior_sha256": {
                name: sync.digest(data) for name, data in self.old.items()
            },
        }
        (self.source / "release-manifest.json").write_text(
            json.dumps(manifest), encoding="utf-8"
        )
        self.git("init")
        self.git("config", "core.autocrlf", "false")
        self.git("config", "commit.gpgsign", "false")
        self.git("add", ".")
        self.commit()

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.target), *args])

    def commit(self):
        self.git(
            "-c",
            "user.name=Skill Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-m",
            "Fixture",
        )

    def prepare(self):
        with patch.object(sync, "ROOT", self.source):
            return sync.prepare_patch(self.target, self.output)

    def test_patch_applies_to_all_three_targets(self):
        self.assertEqual(self.prepare(), ("0.0.1", 3))
        self.assertEqual(self.git("status", "--porcelain"), b"")
        self.git("apply", "--index", str(self.output))
        for name, source in sync.TARGETS.items():
            self.assertEqual((self.target / name).read_bytes(), self.new[source])

    def test_rejects_uncommitted_changes(self):
        write(self.target, next(iter(sync.TARGETS)), b"# Local work\n")
        with self.assertRaisesRegex(ValueError, "uncommitted"):
            self.prepare()
        self.assertFalse(self.output.exists())

    def test_rejects_unreviewed_committed_changes(self):
        write(self.target, next(iter(sync.TARGETS)), b"# New upstream change\n")
        self.git("add", ".")
        self.commit()
        with self.assertRaisesRegex(ValueError, "prior hash mismatch"):
            self.prepare()

    def test_existing_patch_is_not_overwritten(self):
        self.output.write_bytes(b"keep this\n")
        with self.assertRaises(FileExistsError):
            self.prepare()
        self.assertEqual(self.output.read_bytes(), b"keep this\n")


if __name__ == "__main__":
    unittest.main()
