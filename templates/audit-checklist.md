# 源码级排查清单（模式②，人工勾选 —— 对应论文两条腿之一）

> 依据 arXiv:2611.33943 源码审计发现的三类污染（2 grader dependence + 1 定义缺口 + 4 占位目录 + 48 内置技能混入）。
> 勾选结果**不改变**统计判定，但会写入报告「对照组洁净度」一节；任何一项命中即触发 fail-closed 备注
> 「对照组不干净，统计结论降一级解读」。

## 如何把本清单接入统计报告（1.1.0 起）
勾完后，把结论存成 JSON 并传给脚本，报告即带「对照组洁净度」一节：
```json
{"status": "contaminated", "hits": ["A1 grader 依赖特定输出格式"], "notes": "A1 命中，D2 未枚举内置技能"}
```
```bash
python scripts/lift_audit.py --input trials.json \
    --with-label with_skill --without-label without_skill \
    --checklist-result checklist_result.json --output report.json
```
`status` 三选一：`clean`（洁净，判定可直接采用）/ `contaminated`（有污染，结论降一级解读）/ `unverifiable`（无法核查，fail-closed 判「无法判定」）。
不传 `--checklist-result` 时，报告会注明「未提供源码级排查结论，按未核查对照洁净度解读」。

## A. Grader dependence（评分器依赖）
- [ ] A1 评分逻辑是否依赖特定输出格式/正则（换个合法等价输出就判错）？
- [ ] A2 是否存在受控验证（同任务换 grader 版本，结果翻转 >10pp）？
- 发现（填任务/任务ID）：____

## B. Operational definition gap（操作定义缺口）
- [ ] B1 "完成/通过"的判据是否对某配置有歧义（如同一行为在 with/without 下判法不同）？
- 发现：____

## C. Placeholder skill 目录（占位技能）
- [ ] C1 技能目录内是否存在空目录 / 仅占位 README / 无实际指令文件？
- 涉及任务数：____（论文基线：4 个任务）

## D. 对照组污染（内置技能混入）
- [ ] D1 without-skill 条件运行时，harness 是否仍加载了内置技能（论文：某 harness 多数运行额外 48 个）？
- [ ] D2 内置技能清单是否已枚举并逐条排除影响？
- 污染规模：____

## E. 采样噪声（样本量）
- [ ] E1 每单元每条件 run 数是否 ≥ 本技能 min_runs（默认 30）？论文基线 ≤3 为反面教材。
- [ ] E2 是否已标记"算术上不可能下降"（without 全通过/全不通过）的单元，且不把它们计入有害证据？

## 结论（三选一）
- [ ] 洁净：以上均无命中 → 统计判定可直接采用
- [ ] 有污染：命中项 ____ → 报告中须注明，增益/下降结论仅对"洁净子集"成立
- [ ] 无法核查：缺源码/缺日志 → fail-closed，判「无法判定」
