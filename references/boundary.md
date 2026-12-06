# 与已有技能的边界（划界，互不替代）

| 技能 | 审什么 | 本技能与它的关系 |
|---|---|---|
| `skill-auditor` | 技能包**代码/文档质量**（P0/P1/P2 分级、一致性） | 它审"写得对不对、代码与文档一不一致"；本技能审"效果声明是否可信、增益是不是噪声"。维度不同 |
| `unclekk-eval-opt-loop` (gate_check.py) | **优化结果是否达标**（一票否决） | 它判"自己优化后达标否"；本技能判"别人报来的增益数字可信否"。可复用其"一票否决判据形态"，不复用门禁逻辑 |
| `unclekk-skill-spec` (spec_audit.py) | **规范合规**（C01-C18 质量门禁） | 规范合规 vs 统计可信，正交维度。本技能交付时须过 spec 门禁，但判据不同 |
| `unclekk-audit-then-optimize` / hermes_audit | 独立复审（自检复审分离） | 交付流程用它，非本技能功能的一部分 |
| `skills-security-check` | 安全审计（越权写入、注入面） | 强制门禁，交付前必过 |
| `skill-creator` | SKILL 脚手架 | 本技能复用其骨架 |

## 一句话分工
- 代码/文档写得对不对 → `skill-auditor`
- 规范合不合规 → `unclekk-skill-spec`
- 优化结果达没达标 → `unclekk-eval-opt-loop`
- **报来的"增益"数字可信不可信** → 本技能（`unclekk-skill-lift-audit`）
