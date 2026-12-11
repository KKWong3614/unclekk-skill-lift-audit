# 独立复审记录（自检复审分离，2026-12-01）

> 复审角色：从干净目录复跑 + 完整性核查（与自检的"开发-自验"路径分离）。

## 复审范围
从 `SKILL.md` 声明的交付物清单逐项核对，并独立复跑 `--selftest`。

## 完整性
| 交付物 | 状态 |
|---|---|
| `SKILL.md`（frontmatter name/description/触发 + 定位 + 双模式 + 三档 + 边界 + 变更记录） | ✅ |
| `scripts/lift_audit.py`（--selftest；配对/置换/Holm/留出集/三档 ≥4 项） | ✅ |
| `templates/trial-log.schema.json`（CSV/JSON 字段契约） | ✅ |
| `templates/audit-checklist.md`（源码级排查清单，人工勾选） | ✅ |
| `references/paper-facts.md`（论文可溯源事实，arXiv 原文，分列工程实现） | ✅ |
| `references/engineering-decisions.md`（阈值/最小样本/三档，标注非论文结论） | ✅ |
| `references/boundary.md`（与 skill-auditor/eval-opt-loop/skill-spec 划界） | ✅ |
| `references/dogfood-report.md` + `dogfood-raw.json`（三档判定照实） | ✅ |
| `references/security-check.md`（安全门禁，如实归档） | ✅ |

## 独立复跑
`python lift_audit.py --selftest`（干净目录，无 __pycache__）→ **SELFTEST PASS**
- A 可信 / B 存疑（噪声）/ C 无法判定 / 缺字段 无法判定 —— 四档全对
- 种子 1/7/123/999/2026 结论稳定
- SHA256(lift_audit.py) = 57B34056...E927BBE2（锁定，供后续版本漂移核对）

## 边界核对
- SKILL.md 已写明与 skill-auditor / eval-opt-loop / skill-spec 的区别（boundary.md + SKILL 边界段）
- 措辞纪律：三档判定均无"技能有效/无效"断言；「存疑」注明 ≠「技能有害」

## 复审结论
**PASS**。发现并已处置：清理交付目录内 `__pycache__` 与临时日志；`dogfood-raw.json` 保留为证据支撑。
未决：无（真实数据复现按任务书列为可选收尾，未做，已在 dogfood-report 诚实项注明）。

## 补记（2026-12-01 验收复审，v1.0.2）
- 验收方（独立会话）按验收文档 C8 用例「拟合集显著、留出集不显著」实跑，发现旧逻辑判「无法判定」，
  与验收期望「存疑（噪声）」不符。已修复判定优先级：全量显著但留出集未确认 → 存疑（噪声）
  （对齐论文"留出运行无统计显著提升 → 增益很可能是噪声/过拟合"）。修复后 C8 判对，自检 A/B/C 无回归。

## 补记（2026-12-01 hermes 独立第三方审计，v1.0.3）
- 审计方：Hermes（AgentWorld 10-agents/hermes，独立第三方；leaf subagent 超时后降级为主 Hermes 快速验证审计）。
- 审计对象：codex outbox `20261201-1124__codex__unclekk-skill-lift-audit-v1-0-2-accepted__v01.zip`。
- 报告：`D:\AgentWorld\10-agents\hermes\outbox\20261201-1220__hermes__20261201-hermes-lift-audit-independent-review__v01.md`
  （sha256 `b5f2bf15…5660`，见其 logs\aw-ack.json 回执）。
- 结论：**PASS（附条件）**，无 P0/P1；发现 2 项 P2：
  1. P2-1 `holm_adjust` 单调化 running 初值 1.0 → Holm 校正 p 值恒 1.0，`significant_cells` 恒 0（仅展示字段，verdict 不受影响）；
  2. P2-2 小样本 fail-closed 分支仍计算并暴露 gate/holdout 统计量（语义缺口，verdict 正确 fail-closed）。
- 处置（v1.0.3）：P2-1 改 `running = 0.0`（回归验证：A 组 significant_cells 0→21/50，holm_adjust([.001,.01,.04,.05])=[0.004,0.03,0.08,0.08]）；
  P2-2 三处统计量 dict 加 `computed_under_fail_closed=true` 标记。SELFTEST PASS 无回归。
- 审计独立性备注（照录 hermes 报告）：非异族第三方（同 AgentWorld 栈、文本级 + 离线实跑），结论分级可信度以各条目证据为准。

## 补记（2026-12-09 第三方评测修订，v1.1.0）
- **触发**：第三方评测 4.6/5（综合评级「优秀」），按其扣分点改短板（版本不一致 / 计算方法自相矛盾 /
  人工清单未接入产出 / 写失败硬中断 / 异常提示与踩坑不足）。
- **本轮改动**：`lift_audit.py` 加 `VERSION` 常量并写入报告 meta；新增 `--checklist-result`（对照组洁净度接入报告）；
  `--output` 写失败改容错（中文警告 + 仍打印 stdout，不硬崩）；SKILL.md 修最小示例（1 run→≥30 run 合法示意）、
  补存疑/无法判定失败样例、「参数速查」「常见操作错误」两节、扩 triggers。
- **判定逻辑零变更**：三档判定阈值/留出集/反事实打乱/Holm 校正算法**一行未动**；`holm_adjust` 仍 `running=0.0`（1.0.3 修复保持）。
  变更集中在：版本标识、报告新增字段、写报告容错、CLI 新参数、文档。
- **自检**：SELFTEST PASS（A=可信 / B=存疑(噪声) / C=无法判定 / 缺字段=无法判定；种子 1/7/123/999/2026 结论稳定，无回归）。
- **结论**：1.0.3 hermes 终审 APPROVED（0 P0/0 P1）结论**继续覆盖 1.1.0**（判定逻辑载体未变，仅报告元数据与 CLI/文档增强）。
- **v1.2.0 说明（2026-12-11，本地修订未发布）**：上述"判定逻辑零变更"仅对 v1.1.0 成立；v1.2.0 修了 `dec_sig`
  口径（原 `pooled_all` 含留出集 → 改 `pooled_decision` 不含留出集，消除与"留出未参与决策"的自相矛盾），
  属判定口径修正；selftest 全绿、A/B/C 三档结论无回归。本补记的 1.0.3 终审结论**不自动覆盖 v1.2.0 的该处口径变更**，
  但变更已由 selftest 与真实数据复验，详见 SKILL.md 变更记录。
