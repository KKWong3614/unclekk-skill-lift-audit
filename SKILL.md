---
name: unclekk-skill-lift-audit
slug: unclekk-skill-lift-audit
displayName: UncleKK Skill 增益真实性自检（你的Skill真有用吗？）
version: 1.0.6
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
| **可信** | 决策集全量配对增益显著 且 留出集（未参与拟合/决策）也显著 且 打乱标签未触发噪声 | "该效果声明通过统计体检"，≠证明机制有效 |
| **存疑（噪声）** | 打乱标签后门控日志增益中位数 ≥ max(2pp, 0.5×日志增益) | "增益不可归因于技能"，≠"技能有害" |
| **无法判定** | 样本 < min_runs / 缺字段 / 无显著正向证据 / 留出不显著 | fail-closed，不得硬算显著性 |

## 最小示例（合成，A 组真增益）
```json
{"trials":[{"config":"with_skill","task":"t0","run":0,"score":1},
           {"config":"without_skill","task":"t0","run":0,"score":0}]}
```
> 注意：真实判定需每单元每条件 ≥ `min_runs`（默认 30），小样本会 fail-closed 判「无法判定」——
> 这正是论文"每条件 ≤3 次运行导致 58% 单元不可能下降"的教训落地。

## 安全 / 依赖
- **零三方依赖**：纯 Python 标准库（`random`/`csv`/`json`/`statistics`/`math`）。无 numpy/scipy。
- 脚本只读输入、只写 `--output`；不联网、不写技能库、密钥不落盘不进日志。
- 随机全部 `random.Random(seed)`，可复现（`--seed` 默认 42）。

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

## 步数上限与兜底（fail-safe）
- 单步审计 ≤ 6 个阶段（装载 → 配对 → 全量检验 → 门控拟合 → 反事实 → 判定），
  每阶段 O(cells × runs)；`--shuffles` 默认 1000 次打乱，约 10⁴–10⁵ 次轻运算。
- 兜底：任一前置失败（缺字段/样本不足/标签缺失）→ 直接输出「无法判定」+ 证据，不抛异常、不臆造结果。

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
