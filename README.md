# SkillHub M1 · Agno 工程技能库

这里维护六个工程技能、[技能索引](catalog.json)和校验工具。M1 保留 M0 三包，新增三个开发期验证技能。**本仓可以独立检查包和样例。实际运行需要配套宿主，新增技能还须逐个确认宿主已支持同名自检组。**

| 你的目标 | 从这里开始 | 在哪里操作 |
| --- | --- | --- |
| 查看现有技能、验证仓库 | [快速上手](#快速上手) · [目录导航](#目录导航) | 本仓根目录 |
| 判断什么任务适合用哪个技能 | [技能选择](#技能选择) · [验证三组](#验证三组) | 先看说明和正反例 |
| 让项目使用指定版本 | [接入宿主](#接入宿主) · [升级与回退](#升级与回退) | 配套脚手架根目录 |
| 新增或维护技能 | [贡献技能](#贡献技能) · [持续集成](#持续集成) | 本仓根目录 |
| 排查发现、版本或安装问题 | [常见问题](#常见问题) | 按故障所在仓库检查 |

## 快速上手

准备 Git 和 Python 3.13，确认 `python` 指向该版本。检查器使用与 Agno 2.5.5 宿主一致的 [YAML 和 Markdown 解析依赖](requirements.txt)，无需安装 Agno、配置模型或提供 API 密钥。在含 M1 候选提交的完整本地副本根目录运行。技能仓 `feat/skillhub-m0` 基线为 `0eecbcb8b0d88c5043be22d85dfca226195930be`，仅取该提交会得到旧三包。

```sh
git rev-parse HEAD
python --version
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python index.py
python -m unittest discover -s tests
python -m json.tool catalog.json
```

本候选应输出 `catalog OK 6`，单元测试显示 `Ran 8 tests` 和 `OK`，最后一条命令展开六个包的元数据。普通检查不会改写索引。历史比较需要完整 Git 对象，源码 ZIP 或浅克隆不足以复验。

## 目录导航

| 路径 | 用途 |
| --- | --- |
| [skills/development/](skills/development/) | 开发助手使用的技能，随项目开发环境提供 |
| [skills/runtime/](skills/runtime/) | 业务 Agent 可显式选用的只读指令 |
| [catalog.json](catalog.json) | 从包生成的索引，列出用途、版本、标签、负责人、依赖、示例和包摘要 |
| [contract.py](contract.py) | 包结构、内容、重名、摘要和版本冲突校验 |
| [index.py](index.py) | 遍历技能目录，核对历史并检查或更新索引 |
| [tests/test_packages.py](tests/test_packages.py) | 样例选择和异常输入测试 |
| [tests/test_quality.py](tests/test_quality.py) | M0 原包对比、M1 契约与样例判定核对 |
| [.github/workflows/check.yml](.github/workflows/check.yml) | GitHub Actions 的运行环境和命令 |

## 技能选择

### 验证三组

三个新增的 `development` 包沿用契约 1、空工具列表和合成数据。每个包的 `requires.capabilities` 必须同时满足通用能力 `offline-selfcheck` 和下表对应的专属能力。一般输入或工具绑定改动继续用 `agno-selfcheck`。

| 技能 | 版本 | 另需的专属能力 |
| --- | --- | --- |
| `skill-effectiveness` | 1.0.3 | `selfcheck-skill-effectiveness` |
| `badcase-replay` | 1.0.1 | `selfcheck-badcase-replay` |
| `release-verification` | 1.0.2 | `selfcheck-release-verification` |

| 技能与适用任务 | 核查重点 | 不选用的任务 |
| --- | --- | --- |
| [skill-effectiveness](skills/development/skill-effectiveness/SKILL.md) · [清单](skills/development/skill-effectiveness/manifest.yaml) · [样例](skills/development/skill-effectiveness/evals/cases.json) | 举证技能是否生效或实际执行，从候选追到实际版本、摘要、加载、动作、同次回执和独立结果。证明提升另需同条件对照 | 只列工具或技能清单 |
| [badcase-replay](skills/development/badcase-replay/SKILL.md) · [清单](skills/development/badcase-replay/manifest.yaml) · [样例](skills/development/badcase-replay/evals/cases.json) | 冻结合成输入和工具响应，先复现原错，再只换策略，找首个差异 | 线上重放或真实写入 |
| [release-verification](skills/development/release-verification/SKILL.md) · [清单](skills/development/release-verification/manifest.yaml) · [样例](skills/development/release-verification/evals/cases.json) | 离线核验版本一致性。事前声明存量会话策略，分别核对基线、A 升级、A 回退时 A/B 新旧会话实际版本、摘要和状态 | 只看配置差异，或直接执行部署、上线、回滚 |

**启用前**，逐包核对宿主能力和实际注册组。三包旧版 `1.0.0` 只要求通用能力，可能被没有对应组的宿主接受。旧锁不会自动升级。宿主 `agnoTemp` 基线 `945a2e853698eeec0e2540ff2716c431a6598aad` 缺少对应组，不能用于这三项验证。任一能力缺失、组未注册或无法确认时，先别选入宿主清单，已安装则暂停使用，列明缺项、标未测。不要用全量或其他组替代。

技能仓测试对每个包分别比较五种合成能力集合。只有通用能力、通用能力配另两个组中的任一个、只有本组专属能力时均有缺项。通用能力加本组专属能力时满足声明。宿主能否在锁定或同步时拦截不兼容包、能否实际调用对应组，需另行联调。

**宿主运行**时，先在已支持对应组的隔离项目锁定包含新包的完整提交并同步。以下为宿主根目录的计划入口，按需执行。记录宿主与技能提交、实际命令、退出码和证据位置，依宿主实测解释输出。

```sh
python -m tests selfcheck --group skill-effectiveness
python -m tests selfcheck --group badcase-replay
python -m tests selfcheck --group release-verification
```

**独立验收**时，由复验者从合成样例的 `input` 构造条件，其余前置条件保持完整一致。先记录独立观察，再核对 `expect`。另开会话测试选择与排除。`select` 仅表示是否选用，拒选时不要运行该组。选用样例的 `expect` 采用“样本判定｜步骤｜期望｜实测｜排查或复核建议”，仅为本仓评测约定。先展示首个异常，再列其余证据和未测范围。

| 核对层级 | 判定 |
| --- | --- |
| 单个样本 | 完整符合为 PASS，明确违约为 FAIL，缺必需证据且无明确违约为 UNKNOWN。未执行单列未测 |
| 整组自检 | 仅当正例完整通过且每个反例都得到预定判定，含应报 FAIL 和 UNKNOWN 的样本，才允许 PASS。漏跑、误判或缺少核验记录均不得报通过 |

例如动作 R/X 只有 S/X 的回执，本次完成情况为 UNKNOWN。把 S/X 明确归给 R/X 则为 FAIL。两例都判对且其余预期全部满足时，整组可 PASS，两个样本保留原判。回放时旧策略没有重现原错，标 FAIL（未复现），修复轮未测。升级演练至少核对三阶段 × 两项目 × 两类会话，配置预期与实际观测分列。回退时另查升级期留存会话，按事前策略核验，不能根据结果补写策略。

### agno-selfcheck · 开发期

[指令](skills/development/agno-selfcheck/SKILL.md) · [声明](skills/development/agno-selfcheck/manifest.yaml) · [助手元数据](skills/development/agno-selfcheck/agents/openai.yaml) · [样例](skills/development/agno-selfcheck/evals/cases.json)

- **适用**　修改 Agent 输入、工具绑定、模型或输出后，按影响范围选择离线自检组。例如“刚调整了工具绑定，请实际运行相关离线自检，报告命令、退出码和未覆盖项”。
- **不适用**　新需求架构选型、线上故障定位或部署。离线通过不能证明真实供应商兼容或外部写入成功。
- **依赖与验证**　需要 `offline-selfcheck`、项目的 `tests/selfcheck.py` 和锁定的测试环境。工具绑定场景应运行 `tools` 与 `errors`。在隔离副本的测试目录故意改错一条预期，应看到非零退出码、失败组和用例。不要在业务代码中放入测试样本。

### task-context · 运行期

[指令](skills/runtime/task-context/SKILL.md) · [声明](skills/runtime/task-context/manifest.yaml) · [样例](skills/runtime/task-context/evals/cases.json)

- **适用**　从大结果集找证据，或核对已授权的历史事实。先读摘要中的事实、条数和页数，有需要再取明细，并注明来源页码。
- **不适用**　跨用户查历史、枚举其他会话或无需分页的短问答。出现 `available=false` 时停止推断，说明缺少的证据。
- **依赖与验证**　需要 `paged-context`、`history-recall`，由宿主提供 `read_result_page`、`recall_history` 及身份和会话隔离。可将合成故障码 `E-42` 放在 11 条记录的最后一条，每页 5 条。用摘要定位第 3 页并核对原值，再验证更换主体或摘要过期后读取被拒绝。

### bounded-investigation · 运行期

[指令](skills/runtime/bounded-investigation/SKILL.md) · [声明](skills/runtime/bounded-investigation/manifest.yaml) · [样例](skills/runtime/bounded-investigation/evals/cases.json)

- **适用**　多成员调查时划分查询范围，批量取证、去重并约定停止条件。证据不足时明确标记未确认。
- **不适用**　提高服务限额、批准写入或推算剩余配额。包未声明专属工具。
- **依赖与验证**　宿主负责 `shared-budget`、`concurrency` 和 `token-budget`。让两个成员各请求两次，将同一任务的共享调用上限设为 3。在工具内部计数，核对实际执行不超过 3 次、第 4 次被拒，下一任务从独立额度开始。

## 接入宿主

### 版本和目录

本节及下节的 `python -m skillhub`、`python -m tests selfcheck` 由**配套 M0 脚手架**提供。本仓没有这些命令。示例适用于 macOS 或 Linux、Python 3.13、Agno 2.5.5、`agno-starter` 宿主契约 `1` 和工具契约 `1`。先取得包含 CLI、适配器和离线测试执行器的项目，按其说明准备并激活锁定的后端环境。涉及前端的自检组还需前端依赖。

当前适配器只读取同级独立 Git 仓库 `../agnoTempSkills` 中的固定提交，不会从远端自动安装或跟随分支更新。下图中的 `my-project` 代表已具备上述能力的宿主，目录名可不同。

```text
workspace/
├── agnoTempSkills/               本仓，保留 Git 历史
└── my-project/                   以下宿主命令的工作目录
    ├── skillhub/                 项目 CLI 和兼容性适配器
    ├── skills.yaml               选择来源和技能 ID
    ├── skills.lock               固定提交、包版本、摘要和契约
    ├── skills.snapshot           本次安装的受管文件摘要
    ├── .agents/skills/           开发助手发现目录
    ├── backend/app/skills/       运行期只读指令
    └── .skillhub/                本机缓存、暂存区与事务日志
```

**目录版本与项目版本可以不同。** 配套示例锁指向 `7c258b5a764ea3ee19fac42951501dcb14b41eda`，三个包均为 `1.0.0`。当前索引中 `task-context` 为 `1.0.1`，新增引用来源页码并复核原记录的要求。另两个包仍为 `1.0.0`。保留初始锁可复现升级与回退。更新本仓工作区不会改变已锁定项目。

### 恢复已有项目

进入宿主根目录。若项目已有清单和锁，直接执行以下命令。`list` 默认查看锁定提交的目录，可用 `--kind`、`--tag`、`--capability` 筛选。只需初始化时，执行中间一条即可。

```sh
python -m skillhub list --kind runtime
python -m skillhub sync --frozen
python -m skillhub check
```

冻结同步核对来源、清单摘要、索引、包和宿主能力，再安装选中的文件。输出包含提交、技能 ID、版本、目标路径和包摘要。重复同步无变化时显示 `unchanged`。`check` 检查锁、快照、安装内容和宿主接口，具体业务入口仍需单独验证。

### 让开发助手发现技能

以 Codex 为例，完成同步后从宿主项目根新开会话，核对候选中只有一份 `agno-selfcheck`，路径为 `.agents/skills/agno-selfcheck/SKILL.md`。开发包可同时安装 `agents/openai.yaml`。配套宿主需同步升级到支持文本资料的校验器与安装器，才可按正文中的相对链接读取 `references/` 和 `assets/`。保留宿主 `AGENTS.md` 中的项目规范、初始化与选用指引。

1. 一个新会话显式请求“`$agno-selfcheck` 请检查本次工具绑定改动”。
2. 另一个新会话只描述任务，例如“工具绑定已调整，请跑相关离线自检并报告结果”。再用无关翻译请求检查误触发。
3. 分别记录候选、选中项、实际注入或读取的文件路径与正文、命令和退出码。只看到候选或得到文字回复，不能判定已经运行。可在宿主根目录单独复核执行器。

```sh
python -m tests selfcheck --group tools
python -m tests selfcheck --group errors
```

### 让业务 Agent 按需读取

运行包只安装 `backend/app/skills/<名称>/SKILL.md`。宿主在装配时读取本地文件，初始模型提示只列已绑定技能的名称和说明，模型可通过 `get_skill_instructions` 获取正文。未绑定时默认不挂载。不要把整个包连同清单和评测目录复制到运行目录。

在 `build_structured_agent` 中按需传入 `skill_names=("task-context",)`，并为该入口配置 `paged_context=True`、已授权的查询工具和历史读取能力。需要预算指引时可再绑定 `bounded-investigation`，并由宿主设置共享额度和并发上限。当前 `build_structured_team` 不接收 `skill_names`，请在成员 Agent 上绑定。

技能声明不会授予权限。会话归属、工具授权、历史有效期、并发和预算均由宿主代码执行。验证时应同时核对实际工具调用和拒绝结果。配套镜像构建前完成同步及检查，镜像仅包含选中的运行期指令，启动时不拉取技能。

## 升级与回退

以下示例均在**宿主根目录**执行。升级已有项目之前，先确认工作区干净、当前清单与锁已提交且可回退。先在隔离项目演练，检查通过后再让其他进程读取新版本。

### 首次选用或调整清单

已有示例锁且只想演练升级时，直接跳到[预览升级](#预览升级)。首次选用时，由维护者编辑宿主 `skills.yaml`，使用 JSON 兼容的 YAML 子集。例如仅选自检和上下文时使用以下内容。

```json
{
  "source": "../agnoTempSkills",
  "skills": ["development/agno-selfcheck", "runtime/task-context"]
}
```

同一项目的所有技能共用一个来源提交。下面以初始版本为例，使用技能仓的 40 位完整提交号预览变化。

```sh
python -m skillhub lock --ref 7c258b5a764ea3ee19fac42951501dcb14b41eda --dry-run
```

复核后去掉 `--dry-run` 生成候选锁，再执行 `python -m skillhub sync --frozen` 和 `python -m skillhub check`。移除技能时，先从清单移除该项，重新锁定再同步，仅清理内容未变的受管副本。

### 预览升级

从上述初始锁出发，以下预览、应用与回退命令需要在同一个 shell 中运行。`TARGET` 是本仓包含 `task-context 1.0.1` 的固定示例提交。先确认它在同级仓库中可用，并审阅所有受影响项、工具和能力变化。

```sh
BASE_PROJECT=$(git rev-parse HEAD)
TARGET=9df6a58b59c0859a2b0594f9a854afdbeedcb9ba
python -m skillhub update runtime/task-context --ref "$TARGET" --dry-run
```

### 应用已复核的变化

`update` 只生成候选锁，执行 `sync --frozen` 才会安装。若同一提交还会改变其他已选包，命令会阻止单项更新。复核全部连带变化后才能使用 `--include-related`。验证通过后，将项目清单、锁、快照和受管副本一起交由非作者复核。

```sh
python -m skillhub update runtime/task-context --ref "$TARGET"
python -m skillhub sync --frozen
python -m skillhub check
```

### 离线与回退

普通冻结同步会按来源、提交和包摘要缓存精确内容。`python -m skillhub sync --frozen --offline` 仅使用匹配且校验通过的缓存。回退时引用先前保存的**宿主项目提交**，从中恢复旧清单与旧锁。以下示例要求旧包已有缓存。

```sh
python -m skillhub rollback --ref "$BASE_PROJECT" --offline
python -m skillhub check
```

缓存缺失时恢复同级仓库及所需历史，去掉 `--offline` 重试。回退技能不会撤销已发生的业务操作。同步使用互斥锁，每个受管目录独立原子切换，跨目录靠事务日志恢复。并发冲突时等待当前操作结束，中断后保留 `.skillhub/` 并重新执行检查。缓存和事务文件不要提交。

## 贡献技能

在本仓根目录操作。先选择 `development` 或 `runtime`，再参考一个现有包，例如 [task-context](skills/runtime/task-context/)。同一名称在两类目录中也须唯一。

```text
skills/<阶段>/<名称>/
├── SKILL.md             必需，触发条件、排除场景和执行步骤
├── manifest.yaml        必需，包身份、版本及宿主要求
├── evals/cases.json     必需，合成正反例
├── agents/openai.yaml   可选，仅开发包允许
├── references/          仅开发包可选，单层 .md 或 .txt
└── assets/              仅开发包可选，单层 .md 或 .txt
```

1. **编写指令。** 名称最多 64 个字符，仅小写字母、数字和分隔用的单连字符。按现有 `SKILL.md` 的头部格式依次写 `name` 和单行 `description`，名称与目录一致，描述最长 1024 个字符，正文不能为空。开发助手元数据按[现有格式](skills/development/agno-selfcheck/agents/openai.yaml)提供三项界面文本及显式技能名，不声明额外依赖。
2. **声明宿主。** 从[现有清单](skills/runtime/task-context/manifest.yaml)复制字段结构。`manifest.yaml` 用 JSON 语法，禁止重复键。保持 `schema_version` 为 1，`skill_id` 为 `阶段/名称`，`kind` 与阶段一致。填写三段数字版本、团队别名、标签、宿主与工具契约、能力列表、所需工具、`synthetic` 数据等级和评测入口。新增能力需要消费端适配和测试。
3. **补充正反例。** 每条样例提供非空的 `input`、布尔值 `select` 和可核对的 `expect`，至少各含一个命中和拒绝样例。新增技能还要更新[离线标签规则](tests/intent.py)和[对照样例](tests/test_packages.py)，并在宿主验证实际行为。
4. **遵守包边界。** 只提交普通非可执行文件，UTF-8、LF 换行。每包最多 32 个文件，规范化后不超过 256 KiB。资料文件的主名只用小写字母、数字、下划线和短横线，禁用 `credentials`、`secret` 和 `secrets`。禁止软链接、脚本、跨包引用和未声明依赖。
5. **升级版本并生成索引。** 任一包内文件变化，包括评测和资料变化，都要升级版本。相同技能 ID 和版本不能对应不同内容。不要手改摘要或删除历史来绕过检查。

```sh
python index.py --write
python index.py
python -m unittest discover -s tests
git diff --check
git status --short
```

[校验器](contract.py)将包内相对路径与原始文件文本组成映射，按路径排序后编码成紧凑 UTF-8 JSON，再计算 SHA-256。摘要覆盖整个包，不包含时间戳。索引记录清单字段、描述、首个正例输入与包摘要。宿主另行核对实际安装的文件。两端各自维护可信校验器，宿主不会执行来源仓库中的 Python 脚本。

### 描述和资料的写法

`description` 必须是单行、非空、可打印的 YAML 字符串。普通中文可以直接写。遇到冒号后接空格、空格后接井号或 `false` 等会转换类型的值，请给整段加引号。例子为 `description: "查证: 分页结果 #1"`，索引与加载器均得到 `查证: 分页结果 #1`。不支持行尾注释、多行文本、标签、锚点或描述中的 `---`。测试样例见[契约用例](tests/contract_cases.json)。

开发包只允许从 `SKILL.md` 直接链接已存在的文本资料，例如 `[操作说明](references/guide.md)`。同步保留对应子目录，助手需要时按链接读取，资料内容不自动拼入指令。资料 Markdown 不可继续链接其他文件。清单、助手元数据和评测文件均不可作为链接目标。运行包仅交付 `SKILL.md`，不接受独立资料文件或资料链接，请将必要步骤写入正文。

两类包的 Markdown 都禁止用尖括号生成 URI 自动链接。若要展示语法，请使用行内代码、代码块或转义尖括号。检查器在本地解析文本，不访问链接目标。

## 持续集成

[工作流](.github/workflows/check.yml)在推送和拉取请求时获取完整 Git 历史，在 Ubuntu 和 Python 3.13 上安装锁定的解析依赖后依次执行以下检查。

| 检查 | 实际覆盖 |
| --- | --- |
| `python index.py` | 扫描路径、文件模式、包结构和重名，检查本地可见历史中的同版内容冲突，逐字节比较生成结果与已提交索引 |
| `python -m unittest discover -s tests -v` | 检查跨包合成标签集合、近义、否定、翻译和多意图样例、YAML 描述、资料范围、助手依赖、版本冲突、非法路径与链接。逐项对比 M0 三包的元数据及重算摘要，检查新组契约、入口和样例 |

通用契约只核对 `expect` 非空。M1 新增 33 条样例，9 条拒选，24 条选用。专项测试逐组核对选用样例的完整性、五段说明、判定和步骤，合计预期 4 个 PASS、11 个 FAIL、9 个 UNKNOWN。这些数字是样例设计，宿主运行结果需另取证。新增或调整样例时同步复核测试中的场景表。将来有意升级原包时需一并复核 M0 对比测试。

离线标签只代表合成样例。按子句区分明确操作、局部否定、翻译与界面文案，后续解释不取消已经要求的操作。多个有效标签保留并列，空集合不能证明真实拒选。客户端候选、自动选择、正文读取、执行和收益均未测。绿色 CI 不能证明助手会自动选用技能、工具调用受限或跨项目升级安全。接入时还需在两个隔离项目中分别选用三包和两包，验证重复同步、缺失能力、手写目录冲突、篡改、断网恢复、中断与并发。只升级其中一个项目，再回退并比较两边的锁和文件摘要及会话实测。

**公开内容边界。** 仅使用通用指引、团队别名和合成样例。不要提交凭据、个人路径、客户资料、生产日志或内部接口信息。摘要用于核对内容一致性，来源和权限变更仍需独立审核。发布或整理分支历史前，应确保所有项目锁定的提交仍可从完整克隆中取得。

## 常见问题

| 现象 | 如何处理 |
| --- | --- |
| 克隆后找不到 `skills/` | 检查 `git branch --show-current`，按[快速上手](#快速上手)获取功能分支，并确认没有使用浅克隆。 |
| `No module named skillhub` | 回到含有 `skillhub/` 的配套宿主根目录，核对 Python 环境。仅克隆技能仓不会安装 CLI。 |
| `missing skills.lock` 或 `manifest drift` | 接手人恢复同一项目版本的清单与锁。维护者确认变更后重新锁定。清单原始字节参与摘要，调整空白也会改变结果。 |
| 项目仍显示 `task-context 1.0.0` | 默认列表按项目锁读取。按[升级与回退](#升级与回退)预览新提交，勿手改安装目录。 |
| 缺少能力或同名目录冲突 | 先确认宿主版本及所需接口。备份并核对手写内容归属，保留本地改动，避免强行覆盖。 |
| 助手没发现技能或 Agent 读不到正文 | 检查同步结果、项目根和新会话。运行期另查 Agent 绑定、目录是否只有 `SKILL.md` 及工具授权。 |
| `catalog drift` 或 `bump version` | 先核对包内容与版本，升版后运行 `python index.py --write`，连同包和索引一起复核。 |
