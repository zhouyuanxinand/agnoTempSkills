import unittest
from pathlib import Path

from contract import immutable, parse, validate
from index import collect


class Packages(unittest.TestCase):
    def test_description_and_references(self):
        cases = parse(Path("tests/contract_cases.json").read_bytes())
        for sid in ("development/agno-selfcheck", "runtime/task-context"):
            folder = Path("skills") / sid
            files = {
                p.relative_to(folder).as_posix(): p.read_text()
                for p in folder.rglob("*")
                if p.is_file()
            }
            for raw, expected in cases["valid"]:
                with self.subTest(sid=sid, raw=raw):
                    files["SKILL.md"] = f"---\nname: {folder.name}\ndescription: {raw}\n---\n正文"
                    self.assertEqual(validate(sid, files)["description"], expected)
            for raw in cases["invalid"]:
                with self.subTest(sid=sid, raw=raw), self.assertRaisesRegex(
                    ValueError, "description"
                ):
                    files["SKILL.md"] = f"---\nname: {folder.name}\ndescription: {raw}\n---\n正文"
                    validate(sid, files)
            doc = (folder / "SKILL.md").read_text()
            for link in cases["bad_links"]:
                with self.subTest(sid=sid, link=link), self.assertRaisesRegex(
                    ValueError, "invalid link"
                ):
                    validate(sid, {**files, "SKILL.md": doc + f"[资料]({link})"})
            for path in ("references/guide.md", "assets/data.txt"):
                package = {**files, "SKILL.md": doc + f"[资料]({path})", path: "合成资料"}
                if sid.startswith("runtime/"):
                    with self.assertRaisesRegex(ValueError, "runtime"):
                        validate(sid, package)
                else:
                    self.assertEqual(validate(sid, package)["skill_id"], sid)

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
