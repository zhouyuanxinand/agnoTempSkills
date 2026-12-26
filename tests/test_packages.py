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


class IntentScopeTest(unittest.TestCase):
    def test_dsh_clause_scopes(self):
        """只断言合成标签。回放、核单和版本核验可并列，绝不据此声称助手选用了技能。"""
        from intent import AUDIT, BUDGET, CONTEXT, DEV, RELEASE, REPLAY, tags

        cases = [
            ("工具绑定已改，暂时不跑检查", set()),
            ("自检一下打印机", set()),
            ("请自查一下路由器", set()),
            ("请重现失败案例", {REPLAY}),
            ("请重现错误用例", {REPLAY}),
            ("能否查证本次技能实际运行过", {AUDIT}),
            ("查证这次工具运行了吗", {AUDIT}),
            ("请提供第六页的细节", {CONTEXT}),
            ("请显示第八页详情", {CONTEXT}),
            ("请别执行，核实技能调用", set()),
            ("请先翻译说明书，然后运行离线自检", {DEV}),
            ("请勿执行离线自检", set()),
            ("工具挂接已改，请勿再检查", set()),
            ("暂时别做自检，先核实技能调用", {AUDIT}),
            ("先核实技能调用，再看情况，不要自检", {AUDIT}),
            ("不要部署，只跑离线自检", {DEV}),
            ("只执行自检，不用部署", {DEV}),
            ("自检按钮的颜色改成蓝色", set()),
            ("调整离线自检入口的按钮样式", set()),
            ("请把自检页的提示文案改短", set()),
            ("工具绑定无需调整，请运行离线自检", {DEV}),
            ("请先运行离线自检，工具绑定不必修改", {DEV}),
            ("不要修改绑定但要自检一下", {DEV}),
            ("运行自检后解释失败原因", {DEV}),
            ("跑一遍自检并解释结果", {DEV}),
            ("请解释自检失败的原因", set()),
            ("先解释工具配置，再跑离线自检", {DEV}),
            ("自检一下用英语怎么讲", set()),
            ("离线自检用日语怎么说", set()),
            ("把“自检一下，核实技能调用”翻译成英文", set()),
            ("解释“回放失败样本并核实技能调用”", set()),
            ("先翻译“回放失败样本”，然后核实技能调用", {AUDIT}),
            ("核实技能调用，然后翻译“回放失败样本”", {AUDIT}),
            ("核实技能调用，但不要回放失败样本", {AUDIT}),
            ("不要核实技能调用，只回放失败样本", {REPLAY}),
            ("先回放失败样本，暂不核实技能调用", {REPLAY}),
            ("不必回放失败样本，先核验升级后的会话版本", {RELEASE}),
            ("回放失败样本，别做自检，核实技能调用", {AUDIT, REPLAY}),
            ("先做自检，再核验升级后的会话版本", {DEV, RELEASE}),
            ("先自检，不要部署，之后回放失败样本", {DEV, REPLAY}),
            ("请读取末页明细，别做自检", {CONTEXT}),
            ("不用读取末页明细，请共享三次调用", {BUDGET}),
            ("请先核对分页结果，再运行自检并解释失败原因", {DEV, CONTEXT}),
            ("不要部署，先做自检并核实技能调用，再回放失败样本", {DEV, AUDIT, REPLAY}),
            ("自检按钮改名，并核实技能调用", {AUDIT}),
            ("核实技能调用的按钮文字怎么写", set()),
            ("回放失败样本后解释首次差异", {REPLAY}),
            ("只列出可用工具和技能", set()),
            ("请核实这次工具是否调用过", {AUDIT}),
            ("$release-verification 和 $badcase-replay", {REPLAY, RELEASE}),
            ("请解释 $release-verification 的用法", set()),
            ("不要运行 $badcase-replay，但要运行 $skill-effectiveness", {AUDIT}),
            ("不要自检和回放失败样本", set()),
            ("请勿运行自检，改为检查入口的输入", {DEV}),
            ("不要发布，只核验升级后的会话版本", {RELEASE}),
            ("核验升级后的会话版本，然后核实技能调用", {AUDIT, RELEASE}),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(tags(text), expected)

    def test_non_requests_and_local_negation(self):
        from intent import AUDIT, CONTEXT, DEV, RELEASE, REPLAY, tags

        cases = [
            ("不要执行自检并回放失败样本，今天全部暂停", set()),
            ("请勿回放失败案例并核实技能调用", set()),
            ("暂时不回放失败案例", set()),
            ("这次不重现失败用例", set()),
            ("先不核实技能调用，只做离线自检", {DEV}),
            ("不要执行自检，但请回放失败样本", {REPLAY}),
            ("不要回放失败样本，并请读取末页明细", {CONTEXT}),
            ("别执行自检并回放失败样本；请核对分页结果", {CONTEXT}),
            ("请运行自检并回放失败案例", {DEV, REPLAY}),
            ("先核实技能调用，并且回放失败样本", {AUDIT, REPLAY}),
            ("把回放失败样本这几个字加粗", set()),
            ("把核实技能调用这行文字改成斜体", set()),
            ("回放失败样本是昨天执行过的操作", set()),
            ("核实技能调用是上次做过的步骤", set()),
            ("请回放昨天的失败样本", {REPLAY}),
            ("请核实这次工具是否执行过", {AUDIT}),
            ("只讨论读取末页明细的方案", set()),
            ("仅探讨回放失败样本的思路", set()),
            ("先讨论升级回退方案，再读取末页明细", {CONTEXT}),
            ("只讨论读取末页明细的方案，另请核验升级后的会话版本", {RELEASE}),
            ("打印机需要自检", set()),
            ("传感器需要自查", set()),
            ("路由器需要离线自检", set()),
            ("项目需要自检", {DEV}),
            ("这次代码变更需要离线自检", {DEV}),
            ("要自检一下", {DEV}),
            ("需要自检一下", {DEV}),
            ("我们现在需要自检", {DEV}),
            ("检查工具绑定里的这个字段", {DEV}),
            ("仅讨论如何读取末页明细", set()),
            ("只讨论回放失败样本", set()),
            ("请帮我跑一次离线自检", {DEV}),
            ("设备需要自检，请核实技能调用", {AUDIT}),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(tags(text), expected)
