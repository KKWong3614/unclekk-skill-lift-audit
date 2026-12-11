---
name: unclekk-skill-lift-audit
slug: unclekk-skill-lift-audit
displayName: UncleKK Skill 增益真实性自检（你的Skill真有用吗？）
version: 1.2.0
summary: >
  用反事实打乱标签 + Holm 多重检验 + 留出集验证，对技能"增益 pp"效果声明做三档判定
  （可信/存疑·噪声/无法判定）的离线统计体检技能；fail-closed，证伪不背书。
description: >
  给一组技能的效果声明/试验数据做统计体检——配对单元 + 打乱标签反事实 + Holm 多重检验校正 +
  留出集验证，三档判定「可信 / 存疑(噪声) / 无法判定」，fail-closed。证伪不背书：它识别
  "看起来有用"里哪些是噪声，不宣称证明技能有效/无效。
  适用受众（含新手）：有基本 CSV/JSON 与命令行基础即可上手，无需统计学背景；
  详细判读方法见正文与 references/。
license: MIT
tags:
  - skill-lift-audit
  - 统计审计
  - 证伪
  - fail-closed
  - SkillsBench
triggers:
  - 拿到技能"增益 pp"数字想核验真不真
  - 被门控/淘汰策略的效果声称要复核
  - 小样本（≤3 run/条件）试验结果解读
  - SkillsBench 类基准复现
  - 想知道某 benchmark 提升是"真效应"还是"选择偏差/均值回归"
  - 有人用"门控策略选低分任务再提升"的话术背书技能，要反事实检验
  - 要给"每条件几次运行才够"定门槛，复现论文留出集/多重检验纪律
  - 技能评估报告只有一句"提升了 X%"，要它交出证据链与置信口径
---

# Skill Lift Audit — 技能增益真实性自检

## 一句话定位
给一组技能效果数据做统计体检：**判"效果声明可信度"**——用反事实打乱标签识破"假增益"，
把"看起来有用"和"真的有用"分开。它证伪，不背书：输出三档判定（可信 / 存疑·噪声 / 无法判定），
不宣称"证明技能有效/无效"。

## 方法论依据（溯源）
- 论文：arXiv:2611.33943（0⭐ 新预印本，2026-11-25），GitHub `rrrrr4788/skillsbench-lift-reanalysis`（0⭐/MIT）。
- 论文给的是**证伪判据**：打乱条件标签、留出集、多重检验。事实表见 `references/paper-facts.md`。
- **阈值 / 最小样本 / 三档输出 = 工程实现，非论文结论**，见 `references/engineering-decisions.md`。
- 与 `skill-auditor` / `eval-opt-loop` / `skill-spec` 的边界见 `references/boundary.md`。

## 双模式工作流

### 模式① 试验日志统计审计（主路径，自动）
输入 CSV/JSON（`config`/`task`/`run`/`score`，schema 见 `templates/trial-log.schema.json`）：

```
python scripts/lift_audit.py --input trials.json \
    --with-label with_skill --without-label without_skill \
    --min-runs 30 --alpha 0.05 --seed 42 --holdout-frac 0.2 --shuffles 1000 \
    --output report.json
```

离线自检（三组合成数据 + 多种子 + fail-closed，无三方依赖）：
```
python scripts/lift_audit.py --selftest     # 期望 SELFTEST PASS
```

### 模式② 源码级排查（人工清单）
按 `templates/audit-checklist.md` 逐项勾选 grader 依赖 / 定义缺口 / 占位目录 / 内置技能混入 / 样本量。
命中污染 → 报告中注明"对照组不干净"，统计结论只对洁净子集成立；无法核查 → fail-closed 判「无法判定」。

## 三档判定（fail-closed）
| 判定 | 条件（均满足/任一） | 措辞纪律 |
|---|---|---|
| **可信** | 决策集（不含留出集）配对增益显著 且 留出集（未参与拟合/决策）也显著 且 打乱标签未触发噪声 | "该效果声明通过统计体检"，≠证明机制有效 |
| **存疑（噪声）** | 打乱标签后门控日志增益中位数 ≥ max(2pp, 0.5×日志增益) | "增益不可归因于技能"，≠"技能有害" |
| **无法判定** | 样本 < min_runs / 缺字段 / 无显著正向证据 / 留出不显著 | fail-closed，不得硬算显著性 |

> v1.2.0 口径修正：判可信的"决策集显著性"只用决策 cell（不含留出集），留出集保持独立确认；
> 报告 `pooled` 字段是全量口径（含留出集，仅供参考），`pooled_decision` 才是决策口径。

## 最小示例（合成，A 组真增益）
合法输入（**每单元每条件 ≥ min_runs=30** 才可能进入显著性判定）：
```json
{"trials":[
  {"config":"with_skill","task":"t0","run":0,"score":1},
  {"config":"with_skill","task":"t0","run":1,"score":1},
  {"config":"with_skill","task":"t0","run":2,"score":0},
  {"config":"without_skill","task":"t0","run":0,"score":0},
  {"config":"without_skill","task":"t0","run":1,"score":0},
  {"config":"without_skill","task":"t0","run":2,"score":1}
]}
```
> 上面 6 行只是**结构示意**（实际每个 task 需每条件 30 行）。少于 min_runs 会 fail-closed 判「无法判定」——
> 这正是论文"每条件 ≤3 次运行导致 58% 单元不可能下降"的教训落地，不是脚本坏了。
>
> **想直接跑通三态**：用 `templates/example-run/` 的成套样例（trials-trust/noise/unknown + 清单结论），
> 命令见 [example-run/README.md](templates/example-run/README.md)；或 `python scripts/lift_audit.py --selftest`（内含三组合成数据）。

**失败/存疑长什么样**（v1.2.0 起附完整真实报告样例，数字照实，不再只给片段）：

| 判定 | 完整报告样例 | 关键 `evidence`（真实产出） |
|---|---|---|
| 可信 | [report-trust.json](templates/example-run/report-trust.json) | 决策集配对增益显著 + 留出集独立确认 + 反事实未超阈值 |
| **存疑（噪声）** | [report-noise.json](templates/example-run/report-noise.json) | "打乱条件标签后门控日志增益中位数 13.3pp ≥ 阈值 4.6pp；1000 次中 99% 正增益……增益不可归因，非'有害'" |
| **无法判定** | [report-unknown.json](templates/example-run/report-unknown.json) | "fail-closed：50/50 单元每条件 run 数 < 30（论文 ≤3 次/条件是反面教材）" |

每份报告均含完整字段：`meta`（版本/种子/阈值）、`data_quality`、`pooled`（全量，仅供参考）、`pooled_decision`（决策集，参与判定）、`multiple_testing`、`gate`、`holdout`、`verdict`、`evidence`、`disclaimer`、`control_group_cleanliness`。
判「无法判定」则写明卡在哪一关（样本不足 / 缺字段 / 决策集不显著 / 留出不显著），**不会**硬算显著性。措辞纪律："存疑"说"不可归因"，不说"有害"。

> 三份样例由 `templates/example-run/trials-*.json` 真实跑出，可照抄命令复现（见 [example-run/README.md](templates/example-run/README.md)）。

## 安全 / 依赖
- **零三方依赖**：纯 Python 标准库（`random`/`csv`/`json`/`statistics`/`math`）。无 numpy/scipy。
- 脚本只读输入、只写 `--output`；不联网、不写技能库、密钥不落盘不进日志。
- 随机全部 `random.Random(seed)`，可复现（`--seed` 默认 42）。
- 报告写不进目标路径时会打中文警告到 stderr，**不会**静默崩溃；报告同时打印到 stdout，可 `> report.json` 重定向。

## 参数速查（各参数对判定的影响）
| 参数 | 默认 | 对判定的作用 |
|---|---|---|
| `--min-runs` | 30 | 每单元每条件最小 run 数。小于即 fail-closed 判「无法判定」——最关键的参数。 |
| `--alpha` | 0.05 | 单侧显著性阈值。0.01 更严（更难判可信），0.10 更松。 |
| `--holdout-frac` | 0.2 | 留出集切分比例。0→无留出集（跳过独立确认）；>0.3 会让决策集变小。 |
| `--shuffles` | 1000 | 反事实打乱次数。10000+ 结论更稳但耗时约 10×；小值只影响 cf_median 精度，不影响判定方向。 |
| `--seed` | 42 | 随机种子。换种子只影响打乱顺序，不影响最终判定（selftest 已验证种子 1–2026 结论一致）。 |
| `--checklist-result` | 无 | 接入模式② 源码级排查结论（`{"status":"contaminated","hits":[...]}`）。污染→报告「对照组洁净度」降级提示。 |

## 受众
面向**有基本 CSV/JSON 与命令行基础的新手/小白**即可上手，无需统计学背景；
也适合会做 benchmark 复现的工程/研究用户。判读方法与阈值说明见正文与 references/。

## 新手快速上手
1. 准备试验日志：每行 = 一次运行（`config` / `task` / `run` / `score`），schema 见 `templates/trial-log.schema.json`。
2. 跑离线自检确认环境：`python scripts/lift_audit.py --selftest`（期望 `SELFTEST PASS`）。
3. 跑真实数据：`python scripts/lift_audit.py --input trials.json --with-label with_skill --without-label without_skill`。
4. 读判定：三档（可信/存疑·噪声/无法判定），证据链在 `evidence` 字段；判「无法判定」是 fail-closed 的正常结果，不是脚本坏了。
5. 源码级排查（可选）：按 `templates/audit-checklist.md` 人工勾选对照组洁净度。

## 审计报告样例（节选自 C2-A dogfood，数字照实）
```json
{
  "verdict": "可信",
  "evidence": [
    "决策集全量配对增益 33.0pp（z=19.50, p=0 < 0.05）",
    "留出集（10 单元，未参与拟合与决策）增益 35.0pp，p=1.32e-06 < 0.05，显著提升",
    "反事实打乱增益中位数 21.1pp < 阈值 max(2pp, 0.5×日志增益)，未触发噪声警报"
  ]
}
```
完整三组 dogfood 报告见 `references/dogfood-report.md`；独立复审意见见 `references/independent-review.md`。

## FAQ
- **Q：判了「存疑（噪声）」是说明技能有害吗？** A：不是。只能说该"增益"不可归因于技能本身
  （选择偏差/均值回归/过拟合），与"技能有害"是两个概念（论文同口径）。
- **Q：为什么小样本一律「无法判定」？** A：fail-closed 设计——论文"每条件 ≤3 次运行"正是
  噪声根源，硬算显著性只会制造假结论。
- **Q：需要联网或调 LLM 吗？** A：不需要。纯标准库离线运行，零 LLM 调用。
- **Q：和 skill-auditor / unclekk-skill-spec 什么区别？** A：它们审代码文档质量与规范合规；
  本技能只审"效果声明统计可信度"，互不替代（详见 `references/boundary.md`）。

## 避坑清单（v1.2.0 汇总，动手前先看这张）

> 把散落在 FAQ / 边界与风险 / 参数速查 / engineering-decisions 的误用点集中成一张表。

| # | 坑 | 后果 | 正确做法 |
|---|---|---|---|
| 1 | 每条件只跑 1–5 次 run | 必判「无法判定」——fail-closed，不是脚本坏了 | 每单元每条件 ≥ `--min-runs`（默认 30）；见 example-run 三态样例 |
| 2 | 列名不是 `--with-label`/`--without-label` 指定值（如 `skill_a`/`skill_b`） | 标签不匹配 → 无法构建单元 → 判「无法判定」 | 传 `--with-label skill_a --without-label skill_b` 对齐实际列名 |
| 3 | 把 `--shuffles 0` 当"跳过反事实" | cf_median 为 None，打乱证据缺失，结论偏弱 | 用默认值 1000；要更快用较小值（如 200），别用 0 |
| 4 | 把「可信」当成"证明技能有效" | 过度宣称，违背证伪不背书原则 | 「可信」= 通过统计体检，≠证明机制有效（见 DISCLAIMER） |
| 5 | 把「存疑（噪声）」说成"技能有害" | 语义错误 | 只能说"增益不可归因于技能"（选择偏差/均值回归/过拟合） |
| 6 | 以为 Holm 显著单元不达标就不能判可信 | 误读判定口径 | Holm 仅作任务级参考，不一票否决；全局以决策集配对 + 留出集显著性为准 |
| 7 | 以为留出集参与了决策集显著性判定 | 口径误解 | v1.2.0 起 `dec_sig` 用 `pooled_decision`（不含留出）；`pooled` 含留出仅供参考 |
| 8 | 只跑统计不看源码洁净度就背书 | 对照组污染（如 without 混入内置技能）→ 假增益 | 按 `templates/audit-checklist.md` 人工勾选，用 `--checklist-result` 接入报告 |
| 9 | 传了 `--checklist-result` 但 status 写错（如 `"dirty"`） | 清单结论未采信，注明原因 | status 三选一：`clean`/`contaminated`/`unverifiable` |
| 10 | 封顶/触底单元（with 或 without 全通过）计入增益证据 | 算术上不可能上升/下降的单元污染结论 | 脚本已自动单列 `capped_cells_with_all_pass`/`floored_cells`，不需手工处理，但读报告时要留意 |
| 11 | 换 `--seed` 期望翻转判定 | 误以为随机性影响结论 | 种子只影响打乱/切分顺序，selftest 已验证 1–2026 结论一致；波动大说明效应本就在临界 |
| 12 | 报告写不进 `--output` 就以为脚本崩了 | 误判失败 | v1.1.0 起写失败发中文警告 + 仍打印 stdout，可 `> report.json` 重定向保存 |

## 步数上限与兜底（fail-safe）
## 边界与风险（单列）
- **0⭐ 新预印本**：arXiv:2611.33943（2026-11-25）无社区背书，价值在测量纪律，禁止写成"权威方法"；
  GitHub 仓 0⭐/MIT 且脚本可能被作者改动，引用时注明核验日期。
- **证伪不证实**：论文只说明"负单元计数不能证明技能有害""门控增益可能是噪声"；本技能不输出
  "技能无效/有害"的断言。打乱标签反事实能揭穿虚假提升，但不能证明技能机制有效。
- **数字仅限摘要原文**（74.6pp / 18.7pp / 58% / 4–7pp / 48 内置等照抄），不扩展到摘要未给的
  p 值、置信区间、效应量。
- **小样本常态**：每条件 ≤3 次运行（论文反面教材）→ 本技能 fail-closed 判「无法判定」，不硬算显著性。
- **排查清单靠人工勾选**：源码级 grader 依赖/占位目录/内置技能混入不能自动保证对照组干净。
- **安全面低-中**：读试验日志 + 产出报告；交付前过安全审计与独立复审，不越权写技能库、不联网。

## 变更记录
- 1.2.0（2026-12-11，本地修订，未发布）：修一处真实方法学缺陷——留出集泄漏。
  文档三处声称"决策集全量配对增益显著""留出集未参与拟合/决策"，但旧代码 dec_sig 用的是
  `pooled_all`（含留出集），留出信息泄漏进决策判定、与声明自相矛盾。现改为 `pooled_decision`
  （仅决策 cell）判显著性，`pooled` 保留全量口径仅供参考、不参与判定；报告新增 `pooled_decision`
  字段，evidence 文案改"决策集（不含留出集）"。同步 SKILL.md / engineering-decisions.md 口径。
  selftest 新增"决策集口径独立于留出集"回归，A/B/C + 缺字段 + 多种子全部无回归。
  说明：本次评测报告（4.6/5）多处评语系串台（本技能纯离线、无归因/无 --cases/无网络重试），
  且 v1.1.0 已处理过同分报告的四类短板；本版只修经代码证实的真实缺陷，不追串台项。
- 1.0.0（2026-12-01）：初版。`scripts/lift_audit.py --selftest` 三档判定全对；
  多种子（1/7/123/999/2026）结论稳定；小样本 fail-closed 触发；dogfood 结果见 `references/dogfood-report.md`。
- 1.0.1（2026-12-01，验收修订）：SKILL.md 明写"判效果声明可信度"定位；新增单列「边界与风险」段
  （对应验收 A3/A6）；补齐 frontmatter 九字段 / 受众 / FAQ / 审计报告样例 / 步数兜底（对应规范审计 C01/C06/C11/C13/C14/C15）。
- 1.0.2（2026-12-01，验收修订）：判定逻辑修复——"决策集全量显著 但 留出集不显著"由「无法判定」
  改为「存疑（噪声）」（对应验收 C8；论文口径：留出集未确认的日志改善疑似噪声/过拟合）。
  自检 A/B/C 结果不变（SELFTEST PASS）。
- 1.0.3（2026-12-01，独立审计修订）：按 hermes 独立审计（PASS 附条件，无 P0/P1，2 项 P2）修复：
  P2-1 `holm_adjust` 单调化 running 初值 1.0→0.0（此前 Holm 校正 p 值恒为 1.0，A 组 significant_cells
  由 0/50 修正为 21/50，字段恢复区分力；主判定口径不变）；P2-2 小样本 fail-closed 分支对
  multiple_testing/gate/holdout 统计量加 `computed_under_fail_closed=true` 标记，禁止据此推断。
  自检无回归（SELFTEST PASS）。审计留痕：`references/independent-review.md`。
- 1.0.4–1.0.6（2026-12-03，skillhub 发布对齐）：平台侧展示名更新为「你的Skill真有用吗？」；1.0.4 同步改名、
  1.0.5 对齐 frontmatter 版本、1.0.6 补齐 displayName。判定逻辑载体（`lift_audit.py` + references/templates）
  与 1.0.3 终审包逐位一致，hermes 终审 APPROVED（0 P0/0 P1）结论平移。
- 1.1.0（2026-12-09，评测修订）：按第三方评测 4.6/5 报告的扣分点改短板——
  ① 版本号全量对齐（脚本 `VERSION` 常量 + 报告 meta + changelog + references 引用，消除 1.0.0/1.0.3/1.0.6 混乱）；
  ② 修「计算方法自相矛盾」：最小示例由 1 run 改为 ≥30 run 的合法示意，并补存疑/无法判定失败样例；
  ③ 人工清单**接入产出**：新增 `--checklist-result`，把源码级排查结论写入报告「对照组洁净度」节，污染时显式降级提示；
  ④ **写报告容错**：`--output` 写失败不再硬崩，改中文警告 + 仍打印 stdout + 不中断；
  ⑤ 补「参数速查」「常见操作错误」两节 + 扩 triggers 触发场景。
  自检 A/B/C + 缺字段 + 多种子结论无回归（SELFTEST PASS）。
