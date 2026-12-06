# 论文事实（仅 arXiv 摘要原文可溯源，核验日期 2026-12-01）

**来源**：*What Does Skill Lift Actually Measure? A Source-Code-Level Audit and Noise-Aware Reanalysis of SkillsBench*
arXiv:2611.33943 ｜ cs.AI/cs.CL/cs.SE ｜ Haozhe Zhang, Zhen Long ｜ 预印本 2026-11-25 ｜
GitHub `rrrrr4788/skillsbench-lift-reanalysis`（0⭐，MIT）

**交叉核对**：raw 摘要（`D:\图书馆\raw\paper-skillsbench-lift-audit.md`）/ wiki 编译层 / 中文译稿三份材料
已逐条比对，无事实冲突。以下数字**仅限摘要原文**，摘要未给出的统计量（p 值分布、效应量 CI 等）一律不扩展。

## 可溯源事实表

| 事实 | 出处（摘要原句要义） |
|---|---|
| SkillsBench 原宣称：人工整理技能平均 +16.6pp，但某些任务反而下降 | "raise the passing rate by about 16.6 pp … reduced the results for some tasks" |
| 后续研究据"单任务增益"对技能做门控或淘汰——本审计质疑该判断链 | "Later research has started to gate or eliminate skills according to the above per-task gains" |
| 审计规模：7,554 条公开试验 → 1,421 个配对「(配置, 任务) 单元」 | "analysed 7,554 public trials to form 1,421 paired (configuration, task) cells" |
| 源码审计：2 例受控验证 grader dependence + 1 例 operational definition gap；三任务平均增益 74.6pp vs 全集 18.7pp | "two controlled-verified cases of grader dependence and one operational definition gap; average lift 74.6 pp … overall 18.7 pp" |
| 4 个任务含 placeholder skill 目录；某 harness 多数运行额外加入 48 个内置技能 | "four tasks contained placeholder skill directories … additionally added 48 built-in skills in most runs" |
| 多重检验校正的合并重分析中，无任何任务级下降达统计显著 | "No task-level reduction achieved statistical significance" |
| 每单元每条件最多 3 次运行；算术上 58% 单元不可能出现下降 | "at most three runs per condition … arithmetically, 58% of the cells could not have shown a decrease" |
| 门控策略日志中看似 +2–3pp；打乱条件标签后仍 +4–7pp；留出运行无统计显著提升 | "seems to improve by 2-3 pp … after shuffling condition labels … still achieves an increase of 4-7 pp … no statistically significant improvement" |
| 审计账本与分析脚本已公开 | "The audit ledger and analysis scripts have been published" |

## 证伪性边界（写报告时必须遵守）
- 论文结论是**证伪性的**："负单元计数不能证明技能有害"、"门控增益可能是噪声"。
- **不得写成**"论文证明技能没用/有害"。
- 摘要未给 p 值分布、效应量置信区间——引用时不得编造。
- GitHub 仓 0⭐/新仓：脚本可能被作者后续改动，引用时注明核验日期。
