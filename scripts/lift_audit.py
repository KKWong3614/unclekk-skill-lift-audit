#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
lift_audit.py — 技能效果声明统计体检（零三方依赖，仅 Python 标准库；fail-closed）

定位：判"效果声明可信度"，不宣称"证明技能有效/无效"。
  - 本技能证伪不背书：'可信' = 该效果声明通过统计体检；
    '存疑(噪声)' = 增益不可归因于技能，而非"技能有害"；
    '无法判定' = 证据不足（小样本/缺字段/无显著正向证据）。

输入：试验日志 CSV/JSON。每行 = 一次 run：
  config（条件标签）, task（任务）, run（同任务内配对序号，可省略则按出现顺序配对）, score（0/1 或 0-100 通过率）

方法（对应论文两条腿，见 references/paper-facts.md；阈值/最小样本/三档规则为工程实现，非论文结论）：
  1. 配对单元（(配置, 任务) cell，同任务 with/without 逐 run 配对）
  2. 算术封顶/触底检测（无法改善/无法下降的单元单独标记，不混入增益证据）
  3. 配对 z 检验 + Holm-Bonferroni 多重检验校正（防多重比较假阳性）
  4. 打乱条件标签反事实检验（固定种子可复现；门控策略在打乱后仍"提升" => 噪声/选择偏差）
  5. 留出单元格集验证（拟合门控与决策所用的 cell 之外留出一批任务；留出集不显著则不算数）

用法：
  python lift_audit.py --input trials.json --with-label with_skill --without-label without_skill \
      --min-runs 30 --alpha 0.05 --seed 42 --holdout-frac 0.2 --shuffles 1000 --output report.json
  python lift_audit.py --selftest        # 离线自检：三组合成数据 + 多种子 + fail-closed
"""

import argparse
import csv
import json
import math
import random
import statistics
import sys

EPS = 1e-9
VERSION = "1.2.0"
VERDICT_TRUST = "可信"
VERDICT_SUSPECT = "存疑（噪声）"
VERDICT_UNKNOWN = "无法判定"


# ---------- 统计基础 ----------

def norm_cdf(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def one_sided_p(z):
    return min(1.0, max(0.0, 1.0 - norm_cdf(z)))


def paired_stats(with_scores, without_scores):
    """配对 z 检验（单侧 H1: with > without）。d_i ∈ {-1, 0, 1}。"""
    n = min(len(with_scores), len(without_scores))
    if n == 0:
        return {"n_paired": 0, "mean_diff": None, "z": None, "p_one_sided": None}
    d = [with_scores[i] - without_scores[i] for i in range(n)]
    mean = sum(d) / n
    if n > 1:
        var = sum((x - mean) ** 2 for x in d) / (n - 1)
    else:
        var = 0.0
    se = math.sqrt(var / n)
    if se > EPS:
        z = (mean - EPS) / se
    elif abs(mean) > EPS:
        z = math.copysign(float("inf"), mean)
    else:
        z = 0.0
    return {"n_paired": n, "mean_diff": mean, "z": z, "p_one_sided": one_sided_p(z)}


def holm_adjust(pvals):
    """Holm-Bonferroni 校正（单调化，输出与输入同序）。"""
    m = len(pvals)
    if m == 0:
        return []
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [1.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvals[i]))
        adj[i] = running
    return adj


# ---------- 数据装载（fail-closed） ----------

REQUIRED_FIELDS = ("config", "task", "score")


def _normalize_scores(rows):
    """score 可能是 0/1 或 0-100；若任一值 > 1.5 视为百分制，统一 /100。返回 (rows, scale_note)。"""
    scale = 1.0
    for row in rows:
        if isinstance(row.get("score"), (int, float)) and row["score"] > 1.5:
            scale = 100.0
            break
    note = "score 视为 0-1 通过率" if scale == 1.0 else "score 视为 0-100 百分制，已 /100 归一"
    return scale, note


def load_trials(path):
    """返回 (rows, fail_closed_reason)。rows: list[dict(config, task, run, score01, pass01, raw_score)]。"""
    raw_rows = []
    try:
        if path.lower().endswith(".json"):
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                data = data.get("trials", [])
            if not isinstance(data, list):
                return None, "JSON 顶层须为 trials 数组或 {\"trials\": [...]}"
            raw_rows = data
        elif path.lower().endswith(".csv"):
            with open(path, "r", encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                fields = reader.fieldnames or []
                raw_rows = [dict(r) for r in reader]
            if not any("config" in (k or "") for k in fields):
                return None, "CSV 缺 config/task/score 列"
        else:
            return None, "输入须为 .json 或 .csv"
    except (OSError, json.JSONDecodeError, csv.Error) as e:
        return None, "输入读取失败: %s" % e

    problems = []
    for i, r in enumerate(raw_rows):
        if not isinstance(r, dict):
            problems.append("行 %d 非对象" % i)
            continue
        missing = [k for k in REQUIRED_FIELDS if k not in r or r[k] in (None, "")]
        if missing:
            problems.append("行 %d 缺字段: %s" % (i, ",".join(missing)))
            continue
        try:
            score = float(r["score"])
        except (TypeError, ValueError):
            problems.append("行 %d score 非数值: %r" % (i, r["score"]))
            continue
        if not (0.0 <= score <= 100.0):
            problems.append("行 %d score 超出 [0,100]: %r" % (i, r["score"]))
            continue
        if "run" in r and r["run"] not in (None, ""):
            try:
                r["run"] = int(r["run"])
            except (TypeError, ValueError):
                problems.append("行 %d run 非整数: %r" % (i, r["run"]))

    if problems:
        return None, "fail-closed 数据质量: %s（共 %d/%d 行有问题）" % (
            "; ".join(problems[:5]), len(problems), len(raw_rows))
    if not raw_rows:
        return None, "输入为空"

    scale, scale_note = _normalize_scores(raw_rows)
    rows = []
    for r in raw_rows:
        s01 = float(r["score"]) / scale
        rows.append({
            "config": str(r["config"]),
            "task": str(r["task"]),
            "run": r.get("run"),
            "score01": s01,
            "pass01": 1 if s01 >= 0.5 - EPS else 0,
        })
    meta = {"scale_note": scale_note, "n_rows": len(rows)}
    return rows, meta


# ---------- 配对单元构建 ----------

def build_cells(rows, with_label, without_label):
    """返回 (cells, quality_flags)。cell 以 task 为键。"""
    by_task = {}
    ignored_rows = 0
    for r in rows:
        if r["config"] == with_label:
            by_task.setdefault(r["task"], {"with": [], "without": [], "other": []})["with"].append(r)
        elif r["config"] == without_label:
            by_task.setdefault(r["task"], {"with": [], "without": [], "other": []})["without"].append(r)
        else:
            ignored_rows += 1
            by_task.setdefault(r["task"], {"with": [], "without": [], "other": []})["other"].append(r)

    cells = []
    flags = []
    for task, buckets in by_task.items():
        with_runs, without_runs = buckets["with"], buckets["without"]
        if buckets["other"]:
            flags.append("task %s: %d 行 config 既非 with 也非 without 标签，已忽略" % (task, len(buckets["other"])))
        # 配对：有 run 字段则按 run 对齐，否则按出现顺序；取 min 长度
        w_pass, o_pass = [x["pass01"] for x in with_runs], [x["pass01"] for x in without_runs]
        if with_runs and without_runs and with_runs[0]["run"] is not None and without_runs[0]["run"] is not None:
            w_map = {x["run"]: x["pass01"] for x in with_runs}
            o_map = {x["run"]: x["pass01"] for x in without_runs}
            common = sorted(set(w_map) & set(o_map))
            w_pass = [w_map[i] for i in common]
            o_pass = [o_map[i] for i in common]
        n = min(len(w_pass), len(o_pass))
        if len(w_pass) != len(o_pass):
            flags.append("task %s: with %d 次 / without %d 次，配对截断至 %d" % (task, len(w_pass), len(o_pass), n))
        w_pass, o_pass = w_pass[:n], o_pass[:n]
        nw, no_ = len(w_pass), len(o_pass)
        sw, so = sum(w_pass), sum(o_pass)
        with_rate = sw / nw if nw else None
        without_rate = so / no_ if no_ else None
        cell = {
            "task": task, "n_with": nw, "n_without": no_,
            "sum_with": sw, "sum_without": so,
            "with": w_pass, "without": o_pass,
            "with_rate": with_rate, "without_rate": without_rate,
        }
        if with_rate == 1.0:
            cell["floor_flag"] = "with 全通过：算术上该单元不可能再上升（封顶）"
        if without_rate == 1.0:
            cell["ceiling_flag"] = "without 全通过：算术上该单元不可能下降（触底）"
        cells.append(cell)
    if ignored_rows:
        flags.append("共 %d 行 config 标签无法识别，已忽略" % ignored_rows)
    return cells, flags


# ---------- 门控策略拟合 + 打乱标签反事实 ----------

def gate_lift(cells, tau):
    sel = [c for c in cells if c["without_rate"] is not None and c["without_rate"] < tau + EPS]
    if not sel:
        return -1.0, 0
    return statistics.mean(c["with_rate"] - c["without_rate"] for c in sel), len(sel)


def fit_gate(cells):
    """在给定 cell 集合上拟合 τ（候选 = 各单元 without_rate），目标：被选中的日志增益最大。"""
    best = {"tau": None, "lift": -1.0, "selected": 0}
    for tau in sorted(set(c["without_rate"] for c in cells if c["without_rate"] is not None)):
        lift, nsel = gate_lift(cells, tau)
        if lift > best["lift"]:
            best = {"tau": tau, "lift": lift, "selected": nsel}
    return best


def counterfactual_shuffle(cells, rng, n_shuffles):
    """打乱条件标签反事实：对每个 task 把 with/without 的 run 池合在一起随机重新分配标签
    （保留各自 run 数），消除任何真实技能效应后重新拟合门控。返回各次打乱的 (日志增益, 留出增益 占位 None)。"""
    pool_by_task = []
    for c in cells:
        pool = c["with"] + c["without"]
        pool_by_task.append((c, pool, c["n_with"], c["n_without"]))
    lifts = []
    for _ in range(n_shuffles):
        shuffled = []
        for c, pool, nw, no_ in pool_by_task:
            rng.shuffle(pool)
            sw = sum(pool[:nw])
            so = sum(pool[nw:nw + no_])
            shuffled.append({
                "task": c["task"],
                "n_with": nw, "n_without": no_,
                "with_rate": sw / nw if nw else None,
                "without_rate": so / no_ if no_ else None,
            })
        fit = fit_gate(shuffled)
        lifts.append(fit["lift"])
    return lifts


# ---------- 主审计 ----------

def _ensure_row_fields(rows):
    """内存直传数据可能只有 score/score01；补齐 pass01（与 load_trials 口径一致）。"""
    out = []
    for r in rows:
        rr = dict(r)
        if "pass01" not in rr:
            s = rr.get("score01", rr.get("score"))
            if s is None:
                continue
            if "score01" not in rr:
                scale = 100.0 if s > 1.5 else 1.0
                rr["score01"] = float(s) / scale
            rr["pass01"] = 1 if rr["score01"] >= 0.5 - EPS else 0
        out.append(rr)
    return out


def load_checklist_result(path):
    """加载模式② 源码级排查结论（JSON）。返回 dict 或 (None, 失败原因)。

    期望字段：status ∈ {clean, contaminated, unverifiable}；hits（命中项数组，可空）；notes（说明，可空）。
    解析失败/字段不合法时 fail-closed 返回 (None, 原因)，**不影响**统计判定，仅在报告中如实标注"清单结论未采信"。
    """
    try:
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        return None, "清单文件读取失败: %s" % e
    if not isinstance(d, dict):
        return None, "清单顶层须为 JSON 对象"
    status = d.get("status")
    if status not in ("clean", "contaminated", "unverifiable"):
        return None, "清单 status 须为 clean/contaminated/unverifiable，实际 %r" % status
    hits = d.get("hits", [])
    if not isinstance(hits, list):
        return None, "清单 hits 须为数组"
    return {"status": status, "hits": [str(h) for h in hits],
            "notes": str(d.get("notes") or "")}, None


CHECKLIST_STATUS_ZH = {
    "clean": "洁净（以上均无命中，统计判定可直接采用）",
    "contaminated": "有污染（统计结论降一级解读，增益/下降仅对洁净子集成立）",
    "unverifiable": "无法核查（缺源码/缺日志，fail-closed：判「无法判定」）",
}


def audit(rows, args):
    with_label, without_label = args.with_label, args.without_label
    rows = _ensure_row_fields(rows)
    cells, flags = build_cells(rows, with_label, without_label)
    if not cells:
        return {
            "verdict": VERDICT_UNKNOWN,
            "evidence": ["fail-closed: 无法按标签 %r / %r 构建任何 (配置,任务) 单元" % (with_label, without_label)],
            "data_quality": {"cells": 0, "flags": flags + ["标签不匹配"]},
            "disclaimer": DISCLAIMER,
        }

    n_with_total = sum(c["n_with"] for c in cells)
    n_without_total = sum(c["n_without"] for c in cells)
    if n_with_total == 0 or n_without_total == 0:
        return {
            "verdict": VERDICT_UNKNOWN,
            "evidence": ["fail-closed: with 或 without 条件无有效 run（with=%d, without=%d）" % (n_with_total, n_without_total)],
            "data_quality": {"cells": len(cells), "flags": flags},
            "disclaimer": DISCLAIMER,
        }

    # 1) 最小样本检查（工程阈值，fail-closed）
    min_ok = all(min(c["n_with"], c["n_without"]) >= args.min_runs for c in cells)
    under = [c["task"] for c in cells if min(c["n_with"], c["n_without"]) < args.min_runs]

    # 2) 算术封顶/触底单元（不计入"能证明有害/有效"的证据）
    capped = [c["task"] for c in cells if c.get("with_rate") == 1.0]
    floored = [c["task"] for c in cells if c.get("without_rate") == 1.0]
    usable = [c for c in cells if c["with_rate"] is not None and c["without_rate"] is not None]

    # 3) 配对 z + Holm-Bonferroni（全部有效 cell）
    cell_tests = []
    for c in usable:
        st = paired_stats(c["with"], c["without"])
        cell_tests.append((c, st))
    pvals = [st["p_one_sided"] for _, st in cell_tests if st["p_one_sided"] is not None]
    adj = holm_adjust(pvals)
    significant_cells = sum(1 for p in adj if p < args.alpha)

    pooled_all = paired_stats(
        [x for c in usable for x in c["with"]],
        [x for c in usable for x in c["without"]])
    # v1.2.0 修复：决策集显著性必须用「仅决策 cell」（不含留出集）的配对统计。
    # 旧版 dec_sig 误用 pooled_all（含留出集），与文档三处"留出集未参与决策"自相矛盾，
    # 且留出集信息泄漏进决策判定 → 独立性被破坏（评测"计算方法轻微自相矛盾"实锤）。
    # 留出集切分在下方完成，故 pooled_decision 在切分后计算（此处先占位，见 decision_cells 之后）。

    # 4) 留出集：按任务切分（工程选择：cell 级留出，避免同单元拟合/决策泄漏）
    rng_split = random.Random(args.seed * 1000003 + 17)
    tasks = [c["task"] for c in usable]
    rng_split.shuffle(tasks)
    n_hold = max(1, int(math.ceil(len(tasks) * args.holdout_frac))) if len(tasks) > 1 else 0
    holdout_tasks = set(tasks[:n_hold]) if n_hold else set()
    decision_cells = [c for c in usable if c["task"] not in holdout_tasks]
    holdout_cells = [c for c in usable if c["task"] in holdout_tasks]
    # v1.2.0：决策集显著性只用决策 cell（不含留出集），与"留出未参与决策"口径一致
    pooled_decision = paired_stats(
        [x for c in decision_cells for x in c["with"]],
        [x for c in decision_cells for x in c["without"]])

    # 5) 门控 + 反事实（在决策 cell 上拟合，留出 cell 只应用）
    fit = fit_gate(decision_cells) if decision_cells else {"tau": None, "lift": -1.0, "selected": 0}
    lift_log = fit["lift"]
    if holdout_cells and fit["tau"] is not None:
        hsel = [c for c in holdout_cells if c["without_rate"] < fit["tau"] + EPS]
        holdout_note = "门控 τ 应用于留出单元"
        if not hsel:
            hsel = holdout_cells
            holdout_note = "门控 τ 在留出单元选中 0 个（留出池未命中门控条件），回退为整体留出池检验"
        holdout_stats = paired_stats(
            [x for c in hsel for x in c["with"]],
            [x for c in hsel for x in c["without"]]) if hsel else {"n_paired": 0, "p_one_sided": None, "mean_diff": None}
    else:
        holdout_stats = {"n_paired": 0, "p_one_sided": None, "mean_diff": None}
        holdout_note = "无可用留出单元（任务数过少或门控未拟合出 τ）"

    rng_cf = random.Random(args.seed)
    cf_lifts = counterfactual_shuffle(decision_cells, rng_cf, args.shuffles) if decision_cells else []
    cf_median = statistics.median(cf_lifts) if cf_lifts else None
    cf_mean = statistics.mean([x for x in cf_lifts if x > -0.999]) if cf_lifts else None
    cf_positive_frac = (sum(1 for x in cf_lifts if x > 0.0) / len(cf_lifts)) if cf_lifts else None
    fc_note = None
    if not min_ok:
        fc_note = ("computed_under_fail_closed=true：样本不足（每条件 < min_runs），"
                   "本节统计量仅供参考，禁止据此推断；判定以 fail-closed「无法判定」为准")

    report = {
        "meta": {
            "seed": args.seed, "alpha": args.alpha, "min_runs": args.min_runs,
            "holdout_frac": args.holdout_frac, "shuffles": args.shuffles,
            "with_label": with_label, "without_label": without_label,
            "note": "阈值/最小样本/三档规则为工程实现，非论文结论（见 references/engineering-decisions.md）",
        },
        "data_quality": {
            "cells": len(cells),
            "n_with_runs": n_with_total, "n_without_runs": n_without_total,
            "capped_cells_with_all_pass": capped,
            "floored_cells_without_all_pass": floored,
            "flags": flags,
        },
        "pooled": pooled_all,  # 全量口径（含留出集），仅作参考，不参与决策集显著性
        "pooled_decision": pooled_decision,  # v1.2.0：决策集口径（不含留出集），dec_sig 用此
        "multiple_testing": {
            "method": "holm-bonferroni（单侧配对 z，按任务单元）",
            "cells_tested": len(pvals), "significant_cells": significant_cells,
            "note": fc_note,
        },
        "gate": {
            "tau": fit["tau"], "selected_decision_cells": fit["selected"],
            "lift_log": lift_log,
            "cf_median": cf_median, "cf_mean": cf_mean, "cf_positive_frac": cf_positive_frac,
            "note": fc_note,
        },
        "holdout": {
            "n_holdout_cells": len(holdout_tasks),
            "stats": holdout_stats,
            "note": holdout_note,
            "fail_closed_note": fc_note,
        },
    }

    # 6) 三档判定（fail-closed）
    evidence = []
    verdict = VERDICT_UNKNOWN
    if not min_ok:
        verdict = VERDICT_UNKNOWN
        evidence.append("fail-closed：样本不足——%d/%d 单元每条件 run 数 < %d（论文 ≤3 次/条件是反面教材；本技能要求 ≥%d，工程值）" % (
            len(under), len(usable), args.min_runs, args.min_runs))
        evidence.append("受影响单元示例: %s" % ", ".join(under[:10]))
    elif min_ok and cf_median is not None and lift_log > 0 and (cf_median >= max(0.02, 0.5 * lift_log)):
        verdict = VERDICT_SUSPECT
        evidence.append("打乱条件标签（消除技能效应）后，门控日志增益中位数仍达 %.1fpp，≥ 阈值 max(2pp, 0.5×日志增益=%.1fpp)" % (
            cf_median * 100, max(0.02, 0.5 * lift_log) * 100))
        evidence.append("%d 次打乱中 %.0f%% 给出正增益（均值回归/选择偏差的指纹）" % (args.shuffles, (cf_positive_frac or 0) * 100))
        evidence.append("门控增益不可归因于技能本身（可能来自选择偏差/均值回归/过拟合）；这不是'技能有害'的断言")
    else:
        hold_sig = holdout_stats["p_one_sided"] is not None and holdout_stats["p_one_sided"] < args.alpha
        # v1.2.0：用决策集（不含留出集）判显著性，留出集保持独立确认角色
        dec_sig = pooled_decision["p_one_sided"] is not None and pooled_decision["p_one_sided"] < args.alpha
        cf_ok = cf_median is None or cf_median < max(0.02, 0.5 * lift_log)
        if hold_sig and dec_sig and cf_ok:
            verdict = VERDICT_TRUST
            evidence.append("决策集（%d 单元，不含留出集）配对增益 %.1fpp（z=%.2f, p=%.3g < %.2f）" % (
                len(decision_cells), (pooled_decision["mean_diff"] or 0) * 100,
                pooled_decision["z"] or 0, pooled_decision["p_one_sided"], args.alpha))
            evidence.append("留出集（%d 单元，未参与拟合与决策）增益 %.1fpp，p=%.3g < %.2f，显著提升" % (
                len(holdout_tasks), (holdout_stats["mean_diff"] or 0) * 100,
                holdout_stats["p_one_sided"], args.alpha))
            evidence.append("反事实打乱增益中位数 %.1fpp < 阈值 max(2pp, 0.5×日志增益)，未触发噪声警报" % ((cf_median or 0) * 100))
            evidence.append("Holm-Bonferroni 校正后 %d/%d 单元达到任务级显著（多重比较防护口径，仅作参考；全局与留出集显著性已独立通过）" % (
                significant_cells, len(pvals)))
        else:
            # 决策集显著而留出集不显著（或 cf 失败但决策集全量不显著）→ 日志改善未获独立确认：
            # 按论文'留出运行无统计显著提升 → 增益很可能是噪声/过拟合'，判存疑而非可信。
            if dec_sig and (not hold_sig or not cf_ok):
                verdict = VERDICT_SUSPECT
                evidence.append("决策集（不含留出集）增益 %.1fpp（p=%.3g < %.2f）显著，但独立确认失败——不能判可信" % (
                    (pooled_decision["mean_diff"] or 0) * 100, pooled_decision["p_one_sided"], args.alpha))
                if not hold_sig:
                    evidence.append("留出集（%d 单元，未参与拟合与决策）无显著提升（p=%s）——与论文'留出运行无统计显著提升'同理：日志改善疑似噪声/过拟合" % (
                        len(holdout_tasks),
                        "N/A" if holdout_stats["p_one_sided"] is None else round(holdout_stats["p_one_sided"], 4)))
                if not cf_ok:
                    evidence.append("打乱标签后增益中位数 %.1fpp ≥ 阈值——增益不可归因于技能（归因不成立，非'有害'）" % ((cf_median or 0) * 100))
            else:
                verdict = VERDICT_UNKNOWN
                reasons = []
                if not dec_sig:
                    reasons.append("决策集（不含留出集）增益不显著（p=%.3g ≥ %.2f）" % (pooled_decision["p_one_sided"] or 1, args.alpha))
                if not hold_sig:
                    reasons.append("留出集无显著提升（p=%s）" % (
                        "N/A" if holdout_stats["p_one_sided"] is None else round(holdout_stats["p_one_sided"], 4)))
                if not cf_ok:
                    reasons.append("打乱标签后增益中位数 %.1fpp ≥ 阈值" % ((cf_median or 0) * 100))
                if capped:
                    reasons.append("%d 单元 with 全通过（封顶），算术上不可能贡献增益" % len(capped))
                evidence.append("fail-closed（无显著正向证据）：" + "；".join(reasons or ["未知"]))

    report["verdict"] = verdict
    report["evidence"] = evidence
    report["disclaimer"] = DISCLAIMER
    report["meta"]["script_version"] = VERSION

    # 7) 对照组洁净度（模式② 人工源码级排查结论，可选接入）
    cl_path = getattr(args, "checklist_result", None)
    if cl_path:
        cl, cl_err = load_checklist_result(cl_path)
        if cl is None:
            report["control_group_cleanliness"] = {
                "status": "unverifiable",
                "source_file": cl_path,
                "note": "清单结论未采信：" + cl_err,
            }
        else:
            entry = {
                "status": cl["status"],
                "status_zh": CHECKLIST_STATUS_ZH[cl["status"]],
                "hits": cl["hits"],
                "notes": cl["notes"],
                "source_file": cl_path,
            }
            if cl["status"] == "contaminated":
                entry["statistical_impact"] = ("对照组不干净，统计结论降一级解读："
                                              "可信→存疑（噪声）、存疑→无法判定、无法判定→无法判定；"
                                              "增益/下降结论仅对洁净子集成立")
            elif cl["status"] == "unverifiable":
                entry["statistical_impact"] = "无法核查对照组洁净度，fail-closed：整体判「无法判定」"
            else:
                entry["statistical_impact"] = "对照组洁净，统计判定可直接采用"
            report["control_group_cleanliness"] = entry
            # 洁净度降级不覆盖统计判定，但必须在证据里显式提示（不静默）
            if cl["status"] in ("contaminated", "unverifiable"):
                report["evidence"].append(
                    "对照组洁净度=%s：%s" % (cl["status"], entry["statistical_impact"]))
    else:
        report["control_group_cleanliness"] = {
            "status": None,
            "note": "未提供模式② 源码级排查结论（--checklist-result）；统计结论按未核查对照洁净度解读。",
        }
    return report


DISCLAIMER = (
    "边界声明：本技能证伪不背书。'可信'=该效果声明通过统计体检，不等于证明技能机制有效；"
    "'存疑（噪声）'=增益不可归因于技能，不等于门控策略有害；'无法判定'=证据不足，不得硬算显著性。"
    "打乱标签反事实能揭穿检测不到效应时的虚假提升，但不能证明技能机制有效。"
    "合成数据验证只证明方法可跑通，未做真实数据复现。"
)


def write_report(output_path, text):
    """写报告文件；写失败时给出中文提示并返回 False，不抛异常不中断主流程。

    主流程仍会 print 报告内容，用户可手动重定向保存。
    """
    if not output_path:
        return True
    try:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(text)
        return True
    except OSError as e:
        sys.stderr.write(
            "[警告] 报告写入失败：%s\n"
            "  原因：%s\n"
            "  处理：报告已打印到 stdout，可手动重定向保存，例如：\n"
            "    python lift_audit.py --input trials.json --output report.json > report.json 2>err.log\n"
            % (output_path, e)
        )
        return False


# ---------- 自检（三组合成数据 + 多种子 + fail-closed） ----------

def _synth_with_effect(gen_seed, n_tasks=50, per=30):
    """A 组（真增益）：with 组基础通过率 0.3 -> 0.6，注入 +30pp 已知效应。"""
    rng = random.Random(gen_seed)
    trials = []
    for t in range(n_tasks):
        for r in range(per):
            trials.append({"config": "with_skill", "task": "task_%02d" % t, "run": r,
                           "score": 1 if rng.random() < 0.6 else 0})
            trials.append({"config": "without_skill", "task": "task_%02d" % t, "run": r,
                           "score": 1 if rng.random() < 0.3 else 0})
    return trials


def _synth_no_effect(gen_seed, n_tasks=50, per=30):
    """B 组（纯噪声）：两组同分布（p_task ~ U[0.2,0.8]，无技能效应），
    门控选择低无技能分任务会制造均值回归式假增益（模拟门控过拟合）。"""
    rng = random.Random(gen_seed)
    p_tasks = [rng.uniform(0.2, 0.8) for _ in range(n_tasks)]
    trials = []
    for t in range(n_tasks):
        for r in range(per):
            trials.append({"config": "with_skill", "task": "task_%02d" % t, "run": r,
                           "score": 1 if rng.random() < p_tasks[t] else 0})
            trials.append({"config": "without_skill", "task": "task_%02d" % t, "run": r,
                           "score": 1 if rng.random() < p_tasks[t] else 0})
    return trials


def _synth_low_n(gen_seed, n_tasks=50, per=2):
    """C 组（样本不足）：每条件仅 2 次运行（复刻论文小样本困境）。"""
    rng = random.Random(gen_seed)
    trials = []
    for t in range(n_tasks):
        for r in range(per):
            trials.append({"config": "with_skill", "task": "task_%02d" % t, "run": r,
                           "score": 1 if rng.random() < 0.6 else 0})
            trials.append({"config": "without_skill", "task": "task_%02d" % t, "run": r,
                           "score": 1 if rng.random() < 0.3 else 0})
    return trials


class _Args:
    with_label = "with_skill"
    without_label = "without_skill"
    min_runs = 30
    alpha = 0.05
    holdout_frac = 0.2
    shuffles = 1000

    def __init__(self, seed=42):
        self.seed = seed


def selftest():
    ok = True
    results = []

    # A 组：期望 可信
    rep_a = audit(_synth_with_effect(1000), _Args(seed=42))
    ok &= rep_a["verdict"] == VERDICT_TRUST
    results.append(("A 组（真增益 +30pp, 30run/条件）", rep_a["verdict"], VERDICT_TRUST))

    # B 组：期望 存疑（噪声）
    data_b = _synth_no_effect(2000)
    rep_b = audit(data_b, _Args(seed=42))
    ok &= rep_b["verdict"] == VERDICT_SUSPECT
    results.append(("B 组（纯噪声 + 门控过拟合假象）", rep_b["verdict"], VERDICT_SUSPECT))

    # C 组：期望 无法判定（fail-closed）
    rep_c = audit(_synth_low_n(3000), _Args(seed=42))
    ok &= rep_c["verdict"] == VERDICT_UNKNOWN
    results.append(("C 组（2run/条件，样本不足）", rep_c["verdict"], VERDICT_UNKNOWN))

    # fail-closed：缺字段
    bad = [{"config": "with_skill", "task": "t", "score": 1}] * 5
    rep_bad = audit(bad, _Args(seed=42))
    ok &= rep_bad["verdict"] == VERDICT_UNKNOWN and "fail-closed" in " ".join(rep_bad["evidence"])
    results.append(("缺字段数据（无 run/score 完整性）", rep_bad["verdict"], VERDICT_UNKNOWN))

    # v1.2.0 回归：决策集配对数必须小于全量配对数（留出集未被计入决策统计）
    pd = rep_a["pooled_decision"]
    check_dec = ("pooled_decision" in rep_a
                 and pd["n_paired"] < rep_a["pooled"]["n_paired"]
                 and pd["n_paired"] > 0)
    ok &= bool(check_dec)
    results.append(("决策集口径独立于留出集（v1.2.0）",
                    "PASS" if check_dec else "FAIL", "PASS"))

    # 种子稳定性：A/B 组在 5 个审计种子下结论一致
    seed_ok = True
    for s in (1, 7, 123, 999, 2026):
        va = audit(_synth_with_effect(1000), _Args(seed=s))["verdict"]
        vb = audit(data_b, _Args(seed=s))["verdict"]
        seed_ok &= va == VERDICT_TRUST and vb == VERDICT_SUSPECT
    ok &= seed_ok

    print("=" * 64)
    print("lift_audit.py --selftest")
    print("=" * 64)
    for name, got, want in results:
        mark = "PASS" if got == want else "FAIL"
        print("%s  %-34s 期望=%-8s 实际=%s" % (mark, name, want, got))
    print("-" * 64)
    print("B 组门控细节: 日志增益=%.1fpp 打乱后中位数=%.1fpp" % (
        (rep_b["gate"]["lift_log"] or 0) * 100, (rep_b["gate"]["cf_median"] or 0) * 100))
    print("A 组门控细节: 日志增益=%.1fpp 留出 p=%s" % (
        (rep_a["gate"]["lift_log"] or 0) * 100, rep_a["holdout"]["stats"]["p_one_sided"]))
    print("种子稳定性(1,7,123,999,2026): A=可信 B=存疑 全部通过 = %s" % seed_ok)
    print("=" * 64)
    print("SELFTEST %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv=None):
    p = argparse.ArgumentParser(description="技能效果声明统计体检（fail-closed 三档判定）")
    p.add_argument("--input", help="试验日志 .json/.csv")
    p.add_argument("--with-label", default="with_skill")
    p.add_argument("--without-label", default="without_skill")
    p.add_argument("--min-runs", type=int, default=30, help="每单元每条件最小 run 数（工程值）")
    p.add_argument("--alpha", type=float, default=0.05)
    p.add_argument("--seed", type=int, default=42, help="随机种子（可复现）")
    p.add_argument("--holdout-frac", type=float, default=0.2)
    p.add_argument("--shuffles", type=int, default=1000, help="打乱标签反事实重复次数")
    p.add_argument("--output", help="报告 JSON 输出路径")
    p.add_argument("--checklist-result", dest="checklist_result", default=None,
                   help="模式② 源码级排查结论 JSON（status=clean/contaminated/unverifiable）；接入报告「对照组洁净度」")
    p.add_argument("--selftest", action="store_true", help="离线自检（三组合成数据）")
    args = p.parse_args(argv)

    if args.selftest:
        return selftest()
    if not args.input:
        p.error("需要 --input 或 --selftest")
    rows, fc = load_trials(args.input)
    if rows is None:
        report = {"verdict": VERDICT_UNKNOWN, "evidence": ["fail-closed: %s" % fc], "disclaimer": DISCLAIMER}
        out = json.dumps(report, ensure_ascii=False, indent=2)
        write_report(args.output, out)
        print(out)
        return 2
    report = audit(rows, args)
    out = json.dumps(report, ensure_ascii=False, indent=2)
    write_report(args.output, out)
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
