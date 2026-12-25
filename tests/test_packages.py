import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from contract import encode, immutable, parse, validate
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
            # End any trailing list before adding standalone Markdown blocks.
            doc = (folder / "SKILL.md").read_text() + "\n\n正文。\n"
            for line in cases["bad_autolinks"]:
                with self.subTest(sid=sid, line=line), self.assertRaisesRegex(
                    ValueError, "URI autolink"
                ):
                    validate(sid, {**files, "SKILL.md": doc + "\n" + line + "\n"})
            for line in cases["literal_text"]:
                with self.subTest(sid=sid, literal=line):
                    validate(sid, {**files, "SKILL.md": doc + "\n" + line + "\n"})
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
                    if path.endswith(".md"):
                        package[path] = cases["bad_autolinks"][0]
                        with self.assertRaisesRegex(ValueError, "URI autolink"):
                            validate(sid, package)

    def test_autolink_blocks_index_write(self):
        original = Path("catalog.json").read_bytes()
        for sid in ("development/agno-selfcheck", "runtime/task-context"):
            with self.subTest(sid=sid), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                subprocess.run(["git", "init", "-q"], cwd=root, check=True)
                shutil.copytree("skills", root / "skills")
                index = root / "catalog.json"
                index.write_bytes(original)
                doc = root / "skills" / sid / "SKILL.md"
                doc.write_text(doc.read_text() + "\n<https://example.invalid/>\n")
                manifest = doc.with_name("manifest.yaml")
                manifest.write_bytes(encode(dict(parse(manifest.read_bytes()), version="2.0.0")))
                result = subprocess.run(
                    [sys.executable, str(Path("index.py").resolve()), "--write"],
                    cwd=root,
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=20,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(sid, result.stderr)
                self.assertIn("URI autolink", result.stderr)
                self.assertEqual(index.read_bytes(), original)

    def test_examples(self):
        # Routing smoke test across all packages, not a model selection test.
        terms = {
            "development/agno-selfcheck": ("工具绑定",),
            "development/skill-effectiveness": ("核实技能调用", "验证技能提升"),
            "development/badcase-replay": ("回放失败样本",),
            "development/release-verification": ("验收双项目升级回退",),
            "runtime/task-context": ("分页结果",),
            "runtime/bounded-investigation": ("共享三次调用",),
        }
        for row in collect(Path("skills")):
            sid = row["skill_id"]
            folder = Path("skills") / sid
            cases = parse((folder / row["evals"]).read_bytes())
            for case in cases:
                hits = {
                    key for key, phrases in terms.items()
                    if any(phrase in case["input"] for phrase in phrases)
                }
                with self.subTest(sid=sid, prompt=case["input"]):
                    self.assertEqual(sid in hits, case["select"])
                    self.assertLessEqual(len(hits), 1)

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
