"""Review the M1 package contracts and synthetic answer keys, without a host."""

import re
import subprocess
import unittest
from pathlib import Path

from contract import parse
from index import collect

M0 = "0eecbcb8b0d88c5043be22d85dfca226195930be"

# Independent review points. Each cue identifies one required scenario in the
# synthetic inputs. Decisions here are sample verdicts, never CLI exit codes.
REVIEW = {
    "skill-effectiveness": {
        "独立读取产物": ("PASS", "结果核验"),
        "只有候选清单": ("UNKNOWN", "加载"),
        "未提供动作记录": ("UNKNOWN", "动作"),
        "实际加载包摘要与预期不同": ("FAIL", "身份"),
        "仅找到 S/X": ("UNKNOWN", "回执"),
        "把 S/X": ("FAIL", "回执"),
        "确认未生成": ("FAIL", "结果核验"),
        "没有基线读数": ("UNKNOWN", "对照"),
        "无技能重试两次": ("PASS", "对照"),
    },
    "badcase-replay": {
        "修复策略查得 0 后拒绝": ("PASS", "第 2 步决策"),
        "旧策略已拒绝": ("FAIL", "旧策略"),
        "旧策略查询超时": ("FAIL", "旧策略"),
        "缺少最终决策": ("UNKNOWN", "旧策略"),
        "改为返回 1": ("FAIL", "条件"),
        "中间轨迹丢失": ("UNKNOWN", "首个差异"),
        "修复轮仍放行": ("FAIL", "修复结果"),
    },
    "release-verification": {
        "升级期会话 v2、新建 v1": ("PASS", "三阶段"),
        "拟按实测补写": ("UNKNOWN", "事前策略"),
        "新会话仍实际用 v1": ("FAIL", "升级 A 新建"),
        "B 存量由 v1 变 v2": ("FAIL", "升级 B 存量"),
        "被切到 v1": ("FAIL", "回退 A 存量"),
        "从可用变为不可用": ("FAIL", "回退 B 新建"),
        "缺所有会话测量": ("UNKNOWN", "基线 A 存量"),
        "唯独缺回退后 B": ("UNKNOWN", "回退 B 新建"),
    },
}


class QualityPackages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {row["skill_id"]: row for row in collect(Path("skills"))}

    def test_m0_packages_unchanged(self):
        baseline = parse(subprocess.check_output(["git", "show", f"{M0}:catalog.json"]))
        self.assertEqual(len(baseline), 3)
        for row in baseline:
            # Includes the version and digest recomputed over every file.
            self.assertEqual(self.rows[row["skill_id"]], row)

    def test_documented_versions(self):
        text = Path("README.md").read_text()
        versions = re.findall(r"^\| `([a-z-]+)` \| ([^ |]+) \| `selfcheck-", text, re.M)
        self.assertCountEqual([name for name, _ in versions], REVIEW)
        catalog = {row["skill_id"]: row for row in parse(Path("catalog.json").read_bytes())}
        for name, version in versions:
            sid = f"development/{name}"
            self.assertEqual(version, self.rows[sid]["version"])
            self.assertEqual(version, catalog[sid]["version"])

    def test_quality_contracts(self):
        for name in REVIEW:
            sid = f"development/{name}"
            with self.subTest(skill=sid):
                row = self.rows[sid]
                self.assertEqual(row["requires"], {
                    "host": "agno-starter",
                    "host_contract": "1",
                    "tool_contract": "1",
                    "capabilities": ["offline-selfcheck", f"selfcheck-{name}"],
                })
                self.assertEqual(row["tools"], [])
                doc = (Path("skills") / sid / "SKILL.md").read_text()
                for capability in row["requires"]["capabilities"]:
                    self.assertIn(f"`{capability}`", doc)
                self.assertIn(f"`python -m tests selfcheck --group {name}`", doc)
                for term in ("未测", "样本", "整组", "PASS", "FAIL", "UNKNOWN", "实际退出码"):
                    self.assertIn(term, doc)

    def test_required_capabilities(self):
        # Compare declared requirements to synthetic sets only. Registration
        # and enforcement by the host need separate integration checks.
        common = "offline-selfcheck"
        for name in REVIEW:
            required = set(self.rows[f"development/{name}"]["requires"]["capabilities"])
            group = f"selfcheck-{name}"
            cases = [
                ({common}, {group}),
                ({group}, {common}),
                ({common, group}, set()),
            ]
            for other in REVIEW:
                if other != name:
                    cases.append(({common, f"selfcheck-{other}"}, {group}))
            for offered, missing in cases:
                with self.subTest(skill=name, offered=sorted(offered)):
                    self.assertEqual(required - offered, missing)

    def test_quality_answer_keys(self):
        for name, review in REVIEW.items():
            folder = Path("skills/development") / name
            cases = parse((folder / "evals/cases.json").read_bytes())
            answers = {}
            for case in cases:
                if not case["select"]:
                    continue
                with self.subTest(skill=name, prompt=case["input"]):
                    matches = [cue for cue in review if cue in case["input"]]
                    self.assertEqual(len(matches), 1, matches)
                    cue = matches[0]
                    self.assertNotIn(cue, answers)
                    parts = case["expect"].split("｜")
                    self.assertEqual(len(parts), 5)
                    self.assertTrue(all(part.strip() for part in parts))
                    verdict, step, expected, observed, advice = parts
                    answers[cue] = (verdict, step)
                    if verdict != "PASS":
                        self.assertNotEqual(expected, observed)
                        self.assertNotIn(advice, (expected, observed))
            # Missing cases, swapped failures/unknowns and all-PASS answers fail.
            with self.subTest(group=name):
                self.assertEqual(answers, review)
                self.assertEqual({v for v, _ in answers.values()}, {"PASS", "FAIL", "UNKNOWN"})
