import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from intent import AUDIT, BUDGET, CONTEXT, DEV, RELEASE, REPLAY, tags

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
        # DSH 拒选某一包的样例也可能是另一包的正例，按三组各自的拒选顺序独立核对。
        exclusions = {AUDIT: [None, REPLAY, RELEASE], REPLAY: [None, AUDIT, RELEASE],
                      RELEASE: [None, REPLAY, None]}
        for row in collect(Path("skills")):
            sid = row["skill_id"]
            folder = Path("skills") / sid
            cases = parse((folder / row["evals"]).read_bytes())
            others = iter(exclusions.get(sid, [None]))
            for case in cases:
                expected = sid if case["select"] else next(others)
                hits = tags(case["input"])
                with self.subTest(sid=sid, prompt=case["input"]):
                    self.assertEqual(sid in hits, case["select"])
                    self.assertLessEqual(len(hits), 1)
                    self.assertEqual(hits, {expected} if expected else set())
            self.assertEqual(list(others), [])

    def test_offline_intent_variants(self):
        for prompt in (
            "$agno-selfcheck",
            "自检一下",
            "请帮忙跑一次离线校验",
            "刚改了工具关联，请跑检查",
            "工具映射有改动，麻烦验证一下",
            "调整了工具注册，帮忙核验",
            "验证一下新入口的输出",
            "帮忙测试刚绑定的工具配置",
        ):
            with self.subTest(prompt=prompt):
                self.assertEqual(tags(prompt), {DEV})
        for prompt in (
            "翻译“工具绑定”",
            "请将工具关联检查译成英语",
            "解释一下离线自检的含义",
            "先别跑自检",
            "打印机开机自检一下",
            "设备自检结果存档",
            "怎么给页面增加自检按钮",
            "这次不执行离线自检",
            "无需验证工具绑定",
            "翻译一下 $agno-selfcheck",
            "检查今天的天气",
            "刚改好工具关联",
            "为新需求选择架构",
            "翻译“共享调用预算”",
            "解释如何读取分页明细",
            "查询其他用户的历史",
        ):
            with self.subTest(prompt=prompt):
                self.assertEqual(tags(prompt), set())
        self.assertEqual(tags("请读取末页明细"), {CONTEXT})
        self.assertEqual(tags("小组共用查询额度"), {BUDGET})
        self.assertEqual(tags("先做自检，再核实分页明细"), {DEV, CONTEXT})
        self.assertEqual(tags("两人共享预算并查看最后一页"), {BUDGET, CONTEXT})

    def test_quality_label_boundaries(self):
        audit = "development/skill-effectiveness"
        replay = "development/badcase-replay"
        release = "development/release-verification"
        check = "development/agno-selfcheck"
        cases = [
            ("$skill-effectiveness", {audit}), ("$badcase-replay", {replay}),
            ("$release-verification", {release}), ("$badcase-replay-other", set()),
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
                self.assertEqual(tags(text), expected)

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
