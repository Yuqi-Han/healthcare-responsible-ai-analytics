"""Evaluate a locked score file. No tuning on held-out outcomes."""

from cohort import INPUTS, PARTS, generate
from train import load
from collections import Counter
from math import log, exp, sqrt, fsum
import random
from sklearn.metrics import (
    average_precision_score,
    roc_auc_score,
    precision_recall_curve,
    auc,
)

MODELS = ["Logistic", "Forest", "LightGBM", "XGBoost", "Calibrated"]


def pct(n, total):
    return round(100 * n / total, 3) if total else None


def mean(values):
    v = list(values)
    return round(fsum(v) / len(v), 6)


def cutoff(rows, k):
    scores = sorted((r[k] for r in rows), reverse=True)
    return round(scores[len(rows) * 15 // 100] + 0.000001, 6)


def matrix(rows, k, threshold):
    c = Counter((int(r[k] >= threshold), r["actual"]) for r in rows)
    tp, fp, fn, tn = [c[i] for i in [(1, 1), (1, 0), (0, 1), (0, 0)]]
    return dict(
        members=len(rows),
        events=tp + fn,
        selected=tp + fp,
        tp=tp,
        fp=fp,
        fn=fn,
        tn=tn,
        precision=pct(tp, tp + fp),
        recall=pct(tp, tp + fn),
        fpr=pct(fp, fp + tn),
        fnr=pct(fn, tp + fn),
        flag_pct=pct(tp + fp, len(rows)),
    )


def assess(rows, k, cut):
    y = [r["actual"] for r in rows]
    scores = [r[k] for r in rows]
    prec, rec, _ = precision_recall_curve(y, scores)
    return dict(
        model=k,
        threshold=cut,
        pr_auc=round(float(auc(rec, prec)), 6),
        average_precision=round(float(average_precision_score(y, scores)), 6),
        roc_auc=round(float(roc_auc_score(y, scores)), 6),
        brier=mean((a - b) ** 2 for a, b in zip(y, scores)),
        prevalence=pct(sum(y), len(y)),
        **matrix(rows, k, cut)
    )


def calibration(rows, k):
    result = []
    for i in range(10):
        rs = [r for r in rows if min(int(r[k] * 10), 9) == i]
        if rs:
            expected = mean(r[k] for r in rs)
            actual = mean(r["actual"] for r in rs)
            result.append(
                dict(
                    model=k,
                    bin=i,
                    members=len(rs),
                    expected=expected,
                    observed=actual,
                    gap=round(actual - expected, 6),
                )
            )
    return result


def distribution(base, now, key):
    ref = sorted(r[key] for r in base)
    bounds = sorted(set(ref[len(ref) * i // 10] for i in range(1, 10)))

    def counts(rs):
        return Counter(sum(r[key] > v for v in bounds) for r in rs)

    a, b = counts(base), counts(now)
    n = len(bounds) + 1
    result = []
    psi = 0
    for i in range(n):
        x = (a[i] + 0.5) / (len(base) + 0.5 * n)
        y = (b[i] + 0.5) / (len(now) + 0.5 * n)
        psi += (y - x) * log(y / x)
        result.append(
            dict(
                feature=key,
                bin=i,
                test=a[i],
                monitor=b[i],
                upper=str(bounds[i]) if i < len(bounds) else "Open",
            )
        )
    return (
        dict(
            feature=key,
            test_mean=mean(ref),
            monitor_mean=mean(r[key] for r in now),
            psi=round(psi, 5),
            status="Investigate" if psi >= 0.2 else "Observe",
        ),
        result,
    )


def wilson(n, d):
    if not d:
        return None, None
    p = n / d
    z = 1.96
    den = 1 + z * z / d
    center = (p + z * z / (2 * d)) / den
    err = z * sqrt(p * (1 - p) / d + z * z / (4 * d * d)) / den
    return round((center - err) * 100, 2), round((center + err) * 100, 2)


def interval(rows, cut):
    rng = random.Random(912)
    out = []
    results = []
    for _ in range(200):
        sample = rng.choices(rows, k=len(rows))
        m = matrix(sample, "Calibrated", cut)
        results.append(
            dict(
                precision=m["precision"],
                recall=m["recall"],
                brier=mean((r["Calibrated"] - r["actual"]) ** 2 for r in sample),
            )
        )
    for key in results[0]:
        v = sorted(x[key] for x in results)
        out.append(dict(metric=key, low=v[4], high=v[195], resamples=len(v)))
    return out


def study():
    raw, _, cohorts = generate()
    snap = load()
    scores = snap["scores"]
    data = [r for r in raw if r["split"] in ("Calibrate", "Test", "Monitor")]
    assert len(data) == len(scores)
    for r, p in zip(data, scores):
        assert r["member"] == p["member"]
        r.update(p)
    cal, test, mon = [
        [r for r in data if r["split"] == s] for s in ("Calibrate", "Test", "Monitor")
    ]
    cuts = {k: cutoff(cal, k) for k in MODELS}
    key = "Calibrated"
    cut = cuts[key]
    output = {
        "cohorts": cohorts,
        "tuning": snap["tuning"],
        "coefficients": [dict(slope=snap["slope"], intercept=snap["intercept"])],
        "contract": [
            dict(
                feature=k,
                role=(
                    "Input"
                    if k in INPUTS
                    else "Audit only" if k in ("market", "age", "plan") else "Excluded"
                ),
                window="Prior 12 months" if k in INPUTS else "Excluded from fitting",
            )
            for k in raw[0]
        ],
    }
    for name in [
        "models",
        "calibration",
        "subgroups",
        "gaps",
        "lift",
        "thresholds",
        "importance",
        "risk_bands",
        "capacity",
        "quality",
        "periods",
        "edits",
        "pr_curve",
        "checks",
        "actions",
        "calibration_error",
        "scenario_cost",
        "loss",
        "case_mix",
        "source_quality",
        "controls",
        "quantiles",
        "uncertainty",
    ]:
        output[name] = []
    for split, rows in [("Test", test), ("Monitor", mon)]:
        for k in MODELS:
            m = assess(rows, k, cuts[k])
            output["models"].append(dict(split=split, **m))
            for i in range(0, 101, 5):
                z = matrix(rows, k, i / 100)
                output["pr_curve"].append(
                    dict(
                        split=split,
                        model=k,
                        threshold=i / 100,
                        precision=z["precision"],
                        recall=z["recall"],
                    )
                )
        for k in ["XGBoost", key]:
            parts = calibration(rows, k)
            output["calibration"].extend(dict(split=split, **x) for x in parts)
            output["calibration_error"].append(
                dict(
                    split=split,
                    model=k,
                    ece=round(
                        sum(abs(x["gap"]) * x["members"] for x in parts) / len(rows), 6
                    ),
                    mean_risk=mean(r[k] for r in rows),
                    observed=mean(r["actual"] for r in rows),
                )
            )
        for dim in ["age", "market", "plan"]:
            results = []
            for val in sorted({r[dim] for r in rows}):
                subset = [r for r in rows if r[dim] == val]
                m = matrix(subset, key, cut)
                lo, hi = wilson(m["tp"], m["events"])
                results.append(
                    dict(
                        split=split,
                        dimension=dim,
                        segment=val,
                        **m,
                        recall_low=lo,
                        recall_high=hi
                    )
                )
                output["case_mix"].append(
                    dict(
                        split=split,
                        dimension=dim,
                        segment=val,
                        events=m["events"],
                        prevalence=pct(m["events"], m["members"]),
                        mean_paid=mean(r["paid_12m"] for r in subset),
                        rx_missing_pct=pct(
                            sum(r["rx_gaps"] for r in subset), len(subset) * 12
                        ),
                    )
                )
            output["subgroups"].extend(results)
            for metric in ["recall", "fpr", "flag_pct"]:
                v = [x[metric] for x in results]
                output["gaps"].append(
                    dict(
                        split=split,
                        dimension=dim,
                        metric=metric,
                        minimum=min(v),
                        maximum=max(v),
                        gap_pp=round(max(v) - min(v), 3),
                    )
                )
        rank = sorted(rows, key=lambda r: (-r[key], r["member"]))
        n = len(rows)
        events = sum(r["actual"] for r in rows)
        for i in range(10):
            band = rank[i * n // 10 : (i + 1) * n // 10]
            output["risk_bands"].append(
                dict(
                    split=split,
                    decile=i + 1,
                    members=len(band),
                    mean_score=mean(r[key] for r in band),
                    events=sum(r["actual"] for r in band),
                    mean_future=mean(r["future_cost"] for r in band),
                )
            )
        for size in [1, 5, 10, 15, 20, 25, 30, 50]:
            band = rank[: n * size // 100]
            hits = sum(r["actual"] for r in band)
            output["lift"].append(
                dict(
                    split=split,
                    top_pct=size,
                    members=len(band),
                    events=hits,
                    recall=pct(hits, events),
                    precision=pct(hits, len(band)),
                    lift=round(hits * n / len(band) / events, 3),
                )
            )
        for i in range(2, 81, 2):
            m = matrix(rows, key, i / 100)
            output["thresholds"].append(dict(split=split, threshold=i / 100, **m))
            output["scenario_cost"].append(
                dict(
                    split=split,
                    threshold=i / 100,
                    reviews=m["selected"],
                    hours=round(m["selected"] / 6, 2),
                    illustrative_usd=m["selected"] * 8,
                    misses=m["fn"],
                )
            )
        m = matrix(rows, key, cut)
        output["capacity"].append(
            dict(
                split=split,
                limit_cases=450,
                requested=m["selected"],
                excess=max(0, m["selected"] - 450),
                hours=round(m["selected"] / 6, 2),
            )
        )
        output["periods"].append(
            dict(
                split=split,
                mean_future=mean(r["future_cost"] for r in rows),
                future_total=sum(r["future_cost"] for r in rows),
                flagged_cost=sum(r["future_cost"] for r in rows if r[key] >= cut),
                events=events,
            )
        )
        for j, k in enumerate(INPUTS):
            output["importance"].append(
                dict(
                    split=split,
                    feature=k,
                    mean_abs_shap=mean(abs(r["shap"][j]) for r in rows),
                )
            )
            vals = sorted(r[k] for r in rows)
            output["quantiles"].append(
                dict(
                    split=split,
                    feature=k,
                    p10=vals[300],
                    median=vals[1500],
                    p90=vals[2700],
                    maximum=max(vals),
                )
            )
        for attr in ["Metro", "Regional", "Rural"]:
            block = [r for r in rows if r["market"] == attr]
            output["source_quality"].append(
                dict(
                    split=split,
                    market=attr,
                    expected=len(block) * 12,
                    missing=sum(r["rx_gaps"] for r in block),
                    missing_pct=pct(sum(r["rx_gaps"] for r in block), len(block) * 12),
                )
            )
        for metric, value in [
            ("Unique keys", n - len(set(r["member"] for r in rows))),
            ("Negative cost", sum(r["paid_12m"] < 0 for r in rows)),
            ("Unscored", sum(not 0 <= r[key] <= 1 for r in rows)),
            (
                "Target disagreement",
                sum(r["actual"] != int(r["future_cost"] >= 15000) for r in rows),
            ),
        ]:
            output["quality"].append(
                dict(
                    split=split,
                    control=metric,
                    exceptions=value,
                    status="Pass" if not value else "Hold",
                )
            )
        for truth in [0, 1]:
            for pred in [0, 1]:
                members = [
                    r
                    for r in rows
                    if r["actual"] == truth and int(r[key] >= cut) == pred
                ]
                label = ("T" if pred == truth else "F") + ("P" if pred else "N")
                output["loss"].append(
                    dict(
                        split=split,
                        outcome=label,
                        members=len(members),
                        mean_future=mean(r["future_cost"] for r in members),
                    )
                )
                for r in members:
                    r.update(outcome=label, flag=pred)
        output["uncertainty"].extend(
            dict(split=split, **v) for v in interval(rows, cut)
        )
    output["drift"] = []
    output["bins"] = []
    for k in INPUTS + [key]:
        summary, bins = distribution(test, mon, k)
        output["drift"].append(summary)
        output["bins"].extend(bins)
    output["cases"] = [
        {
            k: r[k]
            for k in [
                "member",
                "split",
                "market",
                "age",
                "plan",
                "actual",
                "flag",
                "outcome",
                *MODELS,
                "future_cost",
            ]
        }
        for r in test + mon
    ]
    sample = []
    for s in [test, mon]:
        for label in ["TP", "TN", "FP", "FN"]:
            sample += sorted(
                [r for r in s if r["outcome"] == label],
                key=lambda r: abs(r[key] - r["actual"]),
                reverse=True,
            )[:12]
    output["explanations"] = [
        dict(
            member=r["member"],
            split=r["split"],
            outcome=r["outcome"],
            feature=k,
            value=r[k],
            shap=r["shap"][i],
            base=r["shap"][-1],
        )
        for r in sample
        for i, k in enumerate(INPUTS)
    ]
    output["scenarios"] = [
        dict(
            split="Monitor",
            change="Rx missing probability",
            assumption="+25 percentage points",
        ),
        dict(split="Monitor", change="Latent utilization", assumption="+0.35"),
        dict(
            split="Monitor", change="Future paid amounts", assumption="1.28 multiplier"
        ),
    ]
    for part, rows in [("Test", test), ("Monitor", mon)]:
        checks = [
            (
                "Rx missing %",
                pct(sum(r["rx_gaps"] for r in rows), 12 * len(rows)),
                10,
                "Feed owner",
                "Reconcile missing pharmacy months",
            ),
            (
                "Recall gap pp",
                max(
                    x["gap_pp"]
                    for x in output["gaps"]
                    if x["split"] == part and x["metric"] == "recall"
                ),
                10,
                "Model risk",
                "Review error slices and support",
            ),
            (
                "Queue size",
                matrix(rows, key, cut)["selected"],
                450,
                "Operations",
                "Review capacity with operations",
            ),
            (
                "Calibration ECE",
                next(
                    x["ece"]
                    for x in output["calibration_error"]
                    if x["split"] == part and x["model"] == key
                ),
                0.04,
                "Validation",
                "Review calibration on a new cohort",
            ),
        ]
        if part == "Monitor":
            checks.append(
                (
                    "Score PSI",
                    output["drift"][-1]["psi"],
                    0.2,
                    "Analytics",
                    "Inspect score and feature changes",
                )
            )
        for name, v, limit, owner, action in checks:
            code = "RA-" + str(100 + len(output["checks"]))
            output["checks"].append(
                dict(
                    check_id=code,
                    split=part,
                    control=name,
                    observed=v,
                    maximum=limit,
                    status="Hold" if v > limit else "Pass",
                )
            )
            if v > limit:
                output["actions"].append(
                    dict(
                        check_id=code,
                        split=part,
                        owner=owner,
                        action=action,
                        status="Open",
                    )
                )
    output["controls"] = [
        dict(step=i + 1, control=k, scope=v)
        for i, (k, v) in enumerate(
            [
                ("Schema allowlist", "10 prior-use inputs"),
                ("No overlapping members", "All five partitions"),
                ("Outcome separation", "Six future months excluded"),
                ("Public data boundary", "Synthetic only"),
                ("Model authority", "Review simulation only"),
            ]
        )
    ]
    output["edits"] = [
        dict(
            stage="Baseline",
            issue="Missing pharmacy rows represented as zero",
            mitigation="Keep missing-month counter",
        ),
        dict(
            stage="Review", issue="Proxy target", mitigation="Cost is not medical need"
        ),
        dict(
            stage="Monitoring",
            issue="Observed drift",
            mitigation="Require new validation before any change",
        ),
    ]
    output["eda"] = []
    output["correlations"] = []
    for split in PARTS:
        sub = [r for r in raw if r["split"] == split]
        for f in INPUTS:
            values = sorted(r[f] for r in sub)
            output["eda"].append(
                dict(
                    split=split,
                    feature=f,
                    average=mean(values),
                    median=values[len(values) // 2],
                    p95=values[int(0.95 * len(values))],
                    zeros=values.count(0),
                )
            )
            output["correlations"].append(
                dict(
                    split=split,
                    feature=f,
                    positive_mean=mean(r[f] for r in sub if r["actual"]),
                    negative_mean=mean(r[f] for r in sub if not r["actual"]),
                )
            )
    output["flags"] = [
        dict(
            member=r["member"],
            split=r["split"],
            score=r[key],
            actual=r["actual"],
            outcome=r["outcome"],
            queue_rank=i + 1,
            slot="Within" if i < 450 else "Overflow",
        )
        for rs in [test, mon]
        for i, r in enumerate(
            sorted([x for x in rs if x["flag"]], key=lambda x: (-x[key], x["member"]))
        )
    ]
    output["coverage"] = [
        dict(
            split=s,
            source="Claims",
            months=n * 12,
            features="Utilization and paid amounts",
        )
        for s, n in PARTS.items()
    ]
    output["policy"] = [
        dict(control=c, rule=r, owner=o)
        for c, r, o in [
            ("Target", "Future six-month paid total at least $15,000", "Analytics"),
            ("Capacity", "450 reviews per split", "Operations"),
            ("Exclusions", "No identity or audit fields as model inputs", "Privacy"),
            (
                "Escalation",
                "Any breached review gate holds the simulation",
                "Model risk",
            ),
            ("Use", "No eligibility, coverage or care decisions", "Governance"),
        ]
    ]
    output["bi"] = [
        dict(
            split=r["split"],
            market=r["market"],
            age=r["age"],
            plan=r["plan"],
            events=r["actual"],
            flagged=r["flag"],
            hits=r["flag"] * r["actual"],
            missed=r["actual"] * (1 - r["flag"]),
            paid_usd=r["future_cost"],
        )
        for r in test + mon
    ]
    output["features"] = [
        {k: r[k] for k in ["member", "split"] + INPUTS} for r in sample
    ]
    return output
