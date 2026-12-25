import unittest
from pathlib import Path

from contract import immutable, parse, validate
from index import collect


class Packages(unittest.TestCase):
    def test_examples(self):
        for row in collect(Path("skills")):
            folder = Path("skills") / row["skill_id"]
            cases = parse((folder / row["evals"]).read_bytes())
            for case in cases:
                # Deterministic routing smoke test only. Host behavior is tested in the consumer.
                terms = {
                    "development/agno-selfcheck": "工具绑定",
                    "runtime/task-context": "分页结果",
                    "runtime/bounded-investigation": "共享三次调用",
                }
                self.assertEqual(
                    terms[row["skill_id"]] in case["input"], case["select"], row["skill_id"]
                )

    def test_rejections(self):
        old = collect(Path("skills"))
        with self.assertRaisesRegex(ValueError, "assistant dependencies"):
            validate(old[0]["skill_id"], {"agents/openai.yaml": "dependencies: {}"})
        with self.assertRaisesRegex(ValueError, "bump version"):
            immutable(old, [dict(old[0], artifact_sha256="changed")])
        for path in ("../oops", "script.py", "assets/tool.sh", "evals/other.json"):
            with self.assertRaisesRegex(ValueError, "invalid path"):
                validate(old[0]["skill_id"], {path: "bad"})
        with self.assertRaisesRegex(ValueError, "invalid link"):
            validate(old[0]["skill_id"], {"SKILL.md": "[bad](../other)"})
