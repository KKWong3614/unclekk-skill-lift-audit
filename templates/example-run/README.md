# 成套可跑样例（example-run）

> v1.2.0 新增。所有数据/报告均由本技能脚本真实产出，数字照实，可直接照抄命令跑通。
> 三态样例覆盖：可信 / 存疑（噪声）/ 无法判定。

## 文件清单

| 文件 | 用途 |
|---|---|
| `trials-trust.json` | A 组真增益（50 任务×30 run/条件，+30pp）→ 期望「可信」 |
| `trials-noise.json` | B 组纯噪声+门控过拟合假象 → 期望「存疑（噪声）」 |
| `trials-unknown.json` | C 组小样本（每条件 2 run）→ 期望「无法判定」（fail-closed） |
| `checklist-clean.json` | 模式② 清单结论：洁净（可直接采用） |
| `checklist-contaminated.json` | 模式② 清单结论：有污染（触发降级提示） |
| `report-trust.json` / `report-noise.json` / `report-unknown.json` | 上述三份数据的真实报告输出（含全字段结构，可作撰写参考） |

## 照抄就能跑

在技能根目录执行（下列命令已用 Python 3.13 实测）：

```bash
# ① 可信
python scripts/lift_audit.py --input templates/example-run/trials-trust.json

# ② 存疑（噪声）
python scripts/lift_audit.py --input templates/example-run/trials-noise.json

# ③ 无法判定（小样本 fail-closed）
python scripts/lift_audit.py --input templates/example-run/trials-unknown.json

# ④ 接入模式② 人工清单（污染 → 报告多出「对照组洁净度」降级提示）
python scripts/lift_audit.py --input templates/example-run/trials-trust.json \
  --checklist-result templates/example-run/checklist-contaminated.json \
  --output report.json
```

四者判定依次应为「可信 / 存疑（噪声）/ 无法判定 / 可信（但证据链附污染降级提示）」。

## 读报告字段（v1.2.0 口径）

- `verdict`：三档判定（可信 / 存疑（噪声）/ 无法判定）。
- `meta`：种子/alpha/min_runs/脚本版本 + 标签 + 口径声明。
- `pooled`：**全量**配对统计（含留出集），仅供参考，**不参与判定**。
- `pooled_decision`：**决策集**配对统计（不含留出集），`dec_sig` 用它——与"留出集未参与决策"一致。
- `gate` / `holdout`：门控日志增益 + 打乱标签反事实；留出集独立确认。
- `control_group_cleanliness`：模式② 清单结论（未传 `--checklist-result` 时为 null+提示）。
- `evidence` / `disclaimer`：证据链与证伪不背书的边界声明。

> 三份 `report-*.json` 是真实产出，含完整字段（含 `pooled` 与 `pooled_decision` 双口径），
> 可直接对照理解"失败长什么样"，不必自己拼凑样例。
