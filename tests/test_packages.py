import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from contract import encode, immutable, parse, validate
from index import collect


def sample_labels(text):
    """仅用于合成语料检查。多意图保留歧义，不代替客户端选择。"""
    if re.search(r"翻译|译成|改写|解释.{0,8}(术语|意思)|(?:别|不要|无需|不用|不必)(?:再|做|执行|运行|进行)?(?:自检|核实|检查|回放|验收)", text):
        return set()
    patterns = {
        "development/agno-selfcheck": r"自检|检查.{0,12}工具(?:绑定|关联)|工具(?:绑定|关联).{0,10}检查",
        "development/skill-effectiveness": (
            r"(?:核实|核对|确认|查证|验证).{0,8}(?:技能|工具).{0,8}(?:执行|调用|生效|提升|回执)"
            r"|(?:真的|实际|到底|确实|是否).{0,4}(?:调用|执行|生效|交付)"
        ),
        "development/badcase-replay": r"(?:回放|复现|重放).{0,6}(?:失败|错误|故障)(?:样本|策略|案例|用例)",
        "development/release-verification": r"(?:验收|核对|验证|核验).{0,8}(?:升级|回退).{0,8}(?:回退|会话|版本)",
        "runtime/task-context": r"分页(?:结果|数据)",
        "runtime/bounded-investigation": r"共享.{1,4}次调用",
    }
    return {sid for sid, pattern in patterns.items()
            if re.search(pattern, text) or "$" + sid.split("/")[1] in text}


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
        for row in collect(Path("skills")):
            sid = row["skill_id"]
            folder = Path("skills") / sid
            cases = parse((folder / row["evals"]).read_bytes())
            for case in cases:
                hits = sample_labels(case["input"])
                with self.subTest(sid=sid, prompt=case["input"]):
                    self.assertEqual(sid in hits, case["select"])
                    self.assertLessEqual(len(hits), 1)

    def test_quality_label_boundaries(self):
        audit = "development/skill-effectiveness"
        replay = "development/badcase-replay"
        release = "development/release-verification"
        check = "development/agno-selfcheck"
        cases = [
            ("自检一下", {check}), ("请做一次离线自检", {check}),
            ("刚改了工具关联，请跑检查", {check}), ("修改了工具绑定，请再检查", {check}),
            ("翻译“工具绑定”", set()), ("把工具关联翻译成英文", set()),
            ("不要执行自检", set()), ("只列出可用工具和技能", set()),
            ("核实技能调用", {audit}), ("它真的执行了吗", {audit}),
            ("请确认这次工具是否调用过", {audit}), ("它是否实际生效了", {audit}),
            ("翻译核实技能调用这句话", set()), ("请介绍工具绑定用法", set()),
            ("离线复现失败案例", {replay}), ("核验升级后的会话版本", {release}),
            ("核实技能调用并回放失败样本", {audit, replay}),
            ("复现失败案例，并核对这次工具的回执", {audit, replay}),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(sample_labels(text), expected)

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
