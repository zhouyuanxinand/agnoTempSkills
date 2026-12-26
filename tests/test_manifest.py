import unittest
from pathlib import Path

from contract import encode, parse, validate


class ManifestTest(unittest.TestCase):
    def test_version_and_nested_types(self):
        sid = "runtime/task-context"
        root = Path("skills") / sid
        files = {str(p.relative_to(root)): p.read_text() for p in root.rglob("*") if p.is_file()}
        manifest = parse(files["manifest.yaml"])
        for change in (
            *({"version": v} for v in [None, True, 3, "01.2.3", "0.01.2", "1.0.00", "１.0.1"]),
            {"tags": [{}]},
            {"requires": manifest["requires"] | {"capabilities": [False]}},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate(sid, {**files, "manifest.yaml": encode(manifest | change).decode()})
