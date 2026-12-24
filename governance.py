"""Capacity-constrained evaluation, delay-aware monitoring and retest evidence."""

from controls import P, K, alarm, exercise
from cohort import INPUTS, ROOT
from replay import read, DESIGNS
from collections import defaultdict
from math import log, fsum
from statistics import mean
from datetime import date
import hashlib, numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score

KEY = "Calibrated"


def rank(rows, key):
    return sorted(rows, key=lambda r: (-r[key], r["member"]))


def rate(x, n):
    return round(100 * x / n, 3) if n else None


def pick(rows, key, k=K):
    a = rank(rows, key)
    n = min(k, len(a))
    e = sum(r["actual"] for r in a)
    h = sum(r["actual"] for r in a[:n])
    boundary = a[n - 1][key]
    return dict(
        model=key,
        slots=n,
        hits=h,
        missed=e - h,
        precision=rate(h, n),
        recall=rate(h, e),
        lift=round(h * len(a) / (n * e), 3),
        boundary=boundary,
        tied=sum(r[key] == boundary for r in a),
        crossing=int(n < len(a) and boundary == a[n][key]),
        hours=round(n / P["per_hour"], 2),
        usd=n * P["unit_cost"],
    )


def pairs(rows):
    # Paired resampling, re-rank the same bootstrap draw under both policies.
    y = np.array([r["actual"] for r in rows])
    order = [
        np.array(
            [
                q[0]
                for q in sorted(
                    enumerate(rows), key=lambda q: (-q[1][k], q[1]["member"])
                )
            ]
        )
        for k in ["Logistic", KEY]
    ]
    rng = np.random.default_rng(823)
    diffs = []
    for i in range(500):
        idx = rng.integers(0, len(rows), len(rows))
        counts = np.bincount(idx, minlength=len(rows))
        values = [int(y[np.repeat(o, counts[o])[:K]].sum()) for o in order]
        diffs.append(values[0] - values[1])
    low, high = np.percentile(diffs, [2.5, 97.5])
    return dict(
        delta=pick(rows, "Logistic")["hits"] - pick(rows, KEY)["hits"],
        lower=round(float(low), 3),
        upper=round(float(high), 3),
        draws=len(diffs),
        interpretation="Inconclusive" if low <= 0 <= high else "Review on fresh data",
    )


def diagnostics(rows, key):
    y = np.array([r["actual"] for r in rows])
    p = np.clip([r[key] for r in rows], 1e-6, 1 - 1e-6)
    base = y.mean()
    reg = LogisticRegression(C=1e6, tol=1e-9).fit(np.log(p / (1 - p)).reshape(-1, 1), y)
    return dict(
        skill=round(float(1 - ((p - y) ** 2).mean() / (base * (1 - base))), 6),
        slope=round(float(reg.coef_[0, 0]), 4),
        intercept=round(float(reg.intercept_[0]), 4),
    )


def slices(rows, cut, cap=False):
    from evaluate import wilson

    for attr in ["age", "market", "plan", "market_age"]:
        parts = defaultdict(list)
        for r in rows:
            parts[
                r[attr] if attr != "market_age" else r["market"] + " / " + r["age"]
            ].append(r)
        chosen = (
            {r["member"] for r in rank(rows, KEY)[:K]}
            if cap
            else {r["member"] for r in rows if r[KEY] >= cut}
        )
        stats = []
        for group, rs in sorted(parts.items()):
            n = len(rs)
            events = sum(r["actual"] for r in rs)
            flags = [r for r in rs if r["member"] in chosen]
            hits = sum(r["actual"] for r in flags)
            lo, hi = wilson(hits, events)
            stats.append(
                dict(
                    dimension=attr,
                    segment=group,
                    members=n,
                    events=events,
                    recall=rate(hits, events),
                    low=lo,
                    high=hi,
                    fpr=rate(len(flags) - hits, n - events),
                    flag_pct=rate(len(flags), n),
                    calibration_gap=round(mean(r[KEY] for r in rs) - events / n, 5),
                    support="Low" if events < P["support"] else "Reviewable",
                )
            )
        peak = max(r["flag_pct"] for r in stats)
        for r in stats:
            yield dict(
                **r, selection_ratio=round(r["flag_pct"] / peak, 3) if peak else None
            )


def gap(groups):
    return max(
        round(max(q) - min(q), 3)
        for a in ["market", "age", "plan"]
        if (
            q := [
                r["recall"]
                for r in groups
                if r["dimension"] == a and r["recall"] is not None
            ]
        )
    )


def ece(rows):
    from evaluate import calibration

    return round(
        fsum(abs(r["gap"]) * r["members"] for r in calibration(rows, KEY)) / len(rows),
        6,
    )


def checks(rows, base, cut):
    from evaluate import distribution

    vals = [
        (
            "Rx missing %",
            rate(sum(r["rx_gaps"] for r in rows), 12 * len(rows)),
            "rx_pct",
            "Feed owner",
            "Reconcile pharmacy months",
        ),
        (
            "Recall gap pp",
            gap(list(slices(rows, cut))),
            "recall_gap",
            "Model risk",
            "Review marginal recall and support",
        ),
        (
            "Queue size",
            sum(r[KEY] >= cut for r in rows),
            "capacity",
            "Operations",
            "Evaluate staffed K and overflow",
        ),
        (
            "Calibration ECE",
            ece(rows),
            "ece",
            "Validation",
            "Recalibrate only on new mature data",
        ),
    ]
    if rows is not base:
        for k in [KEY, *INPUTS]:
            vals.append(
                (
                    "Score PSI" if k == KEY else k + " PSI",
                    distribution(base, rows, k)[0]["psi"],
                    "psi",
                    "Analytics",
                    "Trace distribution shift to input feed",
                )
            )
    return {
        name: dict(
            observed=x,
            maximum=P[rule],
            operator=">=" if rule == "psi" else ">",
            status=(
                "Hold"
                if alarm(x, P[rule], rule == "psi")
                else ("Warning" if x >= P[rule] * 0.9 else "Pass")
            ),
            owner=owner,
            action=action,
        )
        for name, x, rule, owner, action in vals
    }


def decision(rows):
    return max(
        (r["status"] for r in rows),
        key=["Pass", "Warning", "Hold"].index,
        default="Pass",
    )


def month(index):
    return date(2025 + index // 12, index % 12 + 1, 1).isoformat()


def monitor(batches, test, cut):
    from evaluate import distribution

    out = []
    for i, rows in enumerate(batches):
        maturity = month(i + 6 + P["runout_months"])
        mature = maturity <= P["as_of"]
        flagged = [r for r in rows if r[KEY] >= cut]
        psi = distribution(test, rows, KEY)[0]["psi"]
        rx = rate(sum(r["rx_gaps"] for r in rows), 12 * len(rows))
        out.append(
            dict(
                prediction=month(i),
                history_start=month(i - 12),
                outcome_end_exclusive=month(i + 6),
                mature_on=maturity,
                as_of=P["as_of"],
                label_state="Mature" if mature else "Pending",
                rx_missing=rx,
                rx_psi=distribution(test, rows, "rx_gaps")[0]["psi"],
                score_psi=psi,
                selected=len(flagged),
                mean_score=round(mean(r[KEY] for r in rows), 5),
                alert=(
                    "Review"
                    if rx > P["rx_pct"] or psi >= P["psi"] or len(flagged) > K
                    else "Observe"
                ),
                recall=(
                    rate(
                        sum(r["actual"] for r in flagged),
                        sum(r["actual"] for r in rows),
                    )
                    if mature
                    else None
                ),
                average_precision=(
                    round(
                        float(
                            average_precision_score(
                                [r["actual"] for r in rows], [r[KEY] for r in rows]
                            )
                        ),
                        5,
                    )
                    if mature
                    else None
                ),
                ece=ece(rows) if mature else None,
            )
        )
        eligible = [r for r in out[-3:] if r["label_state"] == "Mature"]
        for k in ["recall", "average_precision", "ece"]:
            out[-1]["rolling_" + k] = (
                round(mean(r[k] for r in eligible), 5) if mature else None
            )
    return out


def extend(d, test, mon, cut, models):
    batch = read()
    for k in [
        "topk",
        "paired",
        "retests",
        "intersections",
        "trials",
        "diagnostics",
        "tickets",
        "sensitivity",
        "queue",
        "inventory",
        "ranking",
        "events_log",
    ]:
        d[k] = []
    for r, row in zip(d["cases"], test + mon):
        r["Prior"] = row["paid_12m"]
    exercise(d, test + mon)
    d["settings"] = [{k: v for k, v in P.items() if k != "weights"}]
    d["drivers"] = batch["drivers"]
    d["monthly"] = monitor(batch["months"], test, cut)
    d["checks"] = []
    d["actions"] = []
    trial = {}
    for name, rs in batch["trials"].items():
        assert all(r["member"] == m["member"] for r, m in zip(rs, mon, strict=True))
        a, b, c, h = DESIGNS[name]
        joined = [dict(m, **r) for r, m in zip(rs, mon)]
        trial[name] = joined
        flags = [r for r in rs if r[KEY] >= cut]
        d["trials"].append(
            dict(
                scenario=name,
                rx_shock=a,
                demand_shift=b,
                price_shift=c,
                restore_rural=int(h),
                missing_pct=rate(sum(r["rx_gaps"] for r in rs), 12 * len(rs)),
                events=sum(r["actual"] for r in rs),
                selected=len(flags),
                hits=sum(r["actual"] for r in flags),
                recall_gap=gap(list(slices(joined, cut))),
                ece=ece(rs),
                changed_flags=sum(
                    (r[KEY] >= cut) != bool(m["flag"]) for r, m in zip(rs, mon)
                ),
            )
        )
    assert all(
        a["actual"] == b["actual"] and a[KEY] == b[KEY]
        for a, b in zip(trial["Combined"], mon)
    )
    repaired = trial["Repaired"]
    d["repaired"] = [
        dict(
            member_key=r["member"],
            future_cost=r["future_cost"],
            actual=r["actual"],
            Prior=r["Prior"],
            **{k: r[k] for k in models},
        )
        for r in repaired
    ]
    candidates = models + ["Prior"]
    for part, rs in [("Test", test), ("Monitor", mon), ("Repaired", repaired)]:
        ranked = [dict(r, Prior=r["paid_12m"]) if "Prior" not in r else r for r in rs]
        d["paired"].append(dict(split=part, **pairs(rs)))
        for k in candidates:
            d["topk"].append(dict(split=part, **pick(ranked, k)))
            if k != "Prior":
                d["diagnostics"].append(dict(split=part, model=k, **diagnostics(rs, k)))
        for cap in [False, True]:
            groups = list(slices(rs, cut, cap))
            d["intersections"].extend(
                dict(split=part, rule="Top K" if cap else "Locked", **r) for r in groups
            )
            for limit in [5, 10, 15, 20]:
                delta = gap(groups)
                d["sensitivity"].append(
                    dict(
                        split=part,
                        rule="Top K" if cap else "Locked",
                        gap=delta,
                        limit=limit,
                        status="Review" if delta > limit else "Observe",
                    )
                )
        for i, r in enumerate(rank(rs, KEY), 1):
            if i <= K or r[KEY] >= cut:
                d["queue"].append(
                    dict(
                        split=part,
                        member_key=r["member"],
                        position=i,
                        score=r[KEY],
                        event=r["actual"],
                        top_k=int(i <= K),
                        locked=int(r[KEY] >= cut),
                        served=int(i <= K and r[KEY] >= cut),
                    )
                )
    after = checks(repaired, test, cut)
    for part, rs in [("Test", test), ("Monitor", mon)]:
        for name, r in checks(rs, test, cut).items():
            code = "RA-" + str(100 + len(d["checks"]))
            d["checks"].append(dict(check_id=code, split=part, control=name, **r))
            target = after[name] if part == "Monitor" else r
            status = "No retest" if part == "Test" else target["status"]
            d["retests"].append(
                dict(
                    check_id=code,
                    control=name,
                    before=r["observed"],
                    after=target["observed"],
                    initial=r["status"],
                    retest=status,
                )
            )
            if r["status"] == "Hold" or target["status"] == "Hold":
                closed = status == "Pass"
                state = (
                    "Closed in replay"
                    if closed
                    else "Escalated" if part == "Monitor" else "Open"
                )
                d["actions"].append(
                    dict(
                        check_id=code,
                        split=part,
                        owner=r["owner"],
                        action=r["action"],
                        status=state,
                    )
                )
                d["tickets"].append(
                    dict(
                        ticket="INC-" + code[3:],
                        check_id=code,
                        severity=(
                            "High" if "Rx" in name or "rx_gaps" in name else "Medium"
                        ),
                        owner=r["owner"],
                        cause=(
                            "Injected missing feed"
                            if "Rx" in name or "rx_gaps" in name
                            else "Multiple shifts possible"
                        ),
                        remedy=(
                            "Replay without incremental Rx loss"
                            if part == "Monitor"
                            else "Await independent validation"
                        ),
                        sla_days=P["max_incident_days"],
                        evidence=code + " / retests.csv",
                        status=state,
                    )
                )
                for seq, step in enumerate(
                    ["Detected", "Assigned", "Investigated"]
                    + (["Replayed", "Retested"] if part == "Monitor" else [])
                    + [state]
                ):
                    d["events_log"].append(
                        dict(
                            ticket="INC-" + code[3:],
                            step=seq + 1,
                            event=step,
                            owner=r["owner"],
                        )
                    )
    d["verdict"] = [
        dict(
            stage="Original",
            status=decision(d["checks"]),
            holds=sum(r["status"] == "Hold" for r in d["checks"]),
        ),
        dict(
            stage="After Rx repair",
            status=decision(
                [r for r in d["checks"] if r["split"] == "Test"] + list(after.values())
            ),
            holds=sum(
                r["status"] == "Hold"
                for r in [r for r in d["checks"] if r["split"] == "Test"]
                + list(after.values())
            ),
        ),
    ]
    register(d, models, test, mon)


def register(d, models, test, mon):
    from evaluate import distribution

    for i, k in enumerate(models + ["Prior"]):
        d["inventory"].append(
            dict(
                model_id="HCR-00" + str(i + 1),
                model=k,
                role=(
                    "Incumbent"
                    if k == KEY
                    else "Benchmark" if k == "Prior" else "Challenger"
                ),
                model_version="1.0",
                review_version="2.0",
                owner="Analytics",
                validator="Model risk",
                tier="High",
                use="Synthetic retrospective review",
                prohibited="Care, coverage or payment",
                status=d["verdict"][0]["status"] if k == KEY else "Evaluation only",
                next_review="Next mature cohort",
            )
        )
        if k == "Prior":
            continue
        bm = next(r for r in d["models"] if r["model"] == k and r["split"] == "Monitor")
        top = next(r for r in d["topk"] if r["model"] == k and r["split"] == "Monitor")
        g = gap(list(slices([dict(r, Calibrated=r[k]) for r in mon], bm["threshold"])))
        psi = distribution(test, mon, k)[0]["psi"]
        scores = dict(
            ranking=100 * bm["average_precision"],
            calibration=100 * (1 - ece([dict(r, Calibrated=r[k]) for r in mon])),
            capacity=top["recall"],
            parity=100 - g,
            simplicity=100 if k == "Logistic" else 50,
            stability=100 * max(0, 1 - psi),
        )
        for mode, weights in [
            ("Policy", P["weights"]),
            ("Equal", {k: 100 / 6 for k in scores}),
        ]:
            d["ranking"].append(
                dict(
                    weights=mode,
                    model=k,
                    **{k: round(v, 3) for k, v in scores.items()},
                    total=round(
                        fsum(v * weights[k] / 100 for k, v in scores.items()), 3
                    ),
                    authority="Comparison only",
                )
            )
    d["lifecycle"] = [
        dict(sequence=i + 1, event=s, owner=a, evidence=e)
        for i, (s, a, e) in enumerate(
            [
                ("Registered", "Analytics", "inventory"),
                ("Trained", "Analytics", "tuning"),
                ("Evaluated", "Validation", "topk"),
                ("Risk review", "Governance", "checks"),
                ("Remediation replay", "Data owner", "trials"),
                ("Retest", "Validation", "retests"),
                (d["verdict"][1]["status"], "Governance", "verdict"),
            ]
        )
    ]
    d["framework"] = [
        dict(function=k, owner=o, control=c, evidence=e)
        for k, o, c, e in [
            ("Govern", "Governance", "Inventory and restrictions", "inventory"),
            ("Map", "Data owner", "Feature contract", "contract"),
            ("Measure", "Validation", "Capacity and errors", "intersections"),
            ("Manage", "Model risk", "Retest and escalation", "tickets"),
        ]
    ]
    d["manifest"] = [
        dict(
            artifact=f,
            sha256=hashlib.sha256((ROOT / f).read_bytes()).hexdigest(),
            release="2.0",
        )
        for f in [
            "cohort.py",
            "policy.json",
            "scores.json.gz",
            "replay.gz",
            "train.py",
            "replay.py",
            "controls.py",
            "governance.py",
            "requirements.txt",
        ]
    ]
