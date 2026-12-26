"""Offline label expectations. No real assistant selection or execution is measured."""

import unittest

from intent import BUDGET, CONTEXT, DEV, tags


class ClauseTest(unittest.TestCase):
    def test_scope(self):
        cases = [
            ("刚改了工具绑定，请勿执行自检", set()),
            ("不要部署，只跑离线自检", {DEV}),
            ("自检按钮的颜色改成蓝色", set()),
            ("工具绑定无需调整，请运行离线自检", {DEV}),
            ("运行自检后解释失败原因", {DEV}),
            ("自检一下用英语怎么讲", set()),
            ("请勿核实分页明细，执行自检", {DEV}),
            ("禁止运行自检，只需核对末页明细", {CONTEXT}),
            ("不必做离线检查但请查看分页结果", {CONTEXT}),
            ("不要部署只做自检", {DEV}),
            ("别上线，只自检", {DEV}),
            ("请先自检后解释原因", {DEV}),
            ("不要再运行自检", set()),
            ("不必再做自检，仅核对分页明细", {CONTEXT}),
            ("别共享预算，先自检", {DEV}),
            ("请执行“自检”", {DEV}),
            ("翻译“运行自检”后执行自检", {DEV}),
            ("把提示语翻译成法语再做自检", {DEV}),
            ("解释一下怎么运行自检", set()),
            ("别再执行自检或读取分页明细", set()),
            ("不要运行自检和读取分页明细", set()),
            ("工具注册改动了，帮忙校验", {DEV}),
            ("工具映射有变化，检查天气", set()),
            ("请把自检提示语改为绿色", set()),
            ("离线自检菜单的图标换一下", set()),
            ("把按钮标题改成“自检一下”", set()),
            ("请将“先自检，再读取分页明细”翻成日语", set()),
            ("用法语如何表达离线自检", set()),
            ("自检一下的英文说法是什么", set()),
            ("解释运行自检后会发生什么", set()),
            ("如何运行离线自检", set()),
            ("先执行自检然后用英语说明原因", {DEV}),
            ("先做离线自检并解释输出", {DEV}),
            ("请运行自检后核对末页明细并共用查询预算", {DEV, CONTEXT, BUDGET}),
            ("不要共享预算，检查工具绑定并查看最后一页", {DEV, CONTEXT}),
            ("核对末页并共享额度，但不要跑自检", {CONTEXT, BUDGET}),
            ("只改自检按钮文案，别执行离线自检", set()),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(tags(text), expected)

    def test_clause_order(self):
        pairs = [
            ("不部署", "请执行离线自检", {DEV}),
            ("工具注册不必改动", "运行自检", {DEV}),
            ("请勿运行自检", "请读取分页明细", {CONTEXT}),
            ("请勿读取分页明细", "使用共享查询额度", {BUDGET}),
            ("解释失败原因", "请运行自检", {DEV}),
            ("翻译“执行自检”", "核对分页明细并共用预算", {CONTEXT, BUDGET}),
            ("改自检按钮的文案", "运行自检并核对末页", {DEV, CONTEXT}),
            ("检查工具配置", "分页查询共用预算并查看最后一页", {DEV, BUDGET, CONTEXT}),
        ]
        for first, second, expected in pairs:
            for prompt in (first + "，" + second, second + "；" + first):
                with self.subTest(prompt=prompt):
                    self.assertEqual(tags(prompt), expected)
