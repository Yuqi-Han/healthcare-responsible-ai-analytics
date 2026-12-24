"""Versioned demonstration limits, input restrictions and publication checks."""

from cohort import ROOT, INPUTS
import json, re
from copy import deepcopy

P = json.loads((ROOT / "policy.json").read_text())
K = P["capacity"]
assert 0 < K <= 3000 and sum(P["weights"].values()) == 100


def alarm(value, limit, psi=False):
    return value >= limit if psi else value > limit


def columns(names):
    if sorted(names) != sorted(INPUTS):
        raise ValueError("Invalid feature contract")
    return list(names)


def export_ok(row):
    # Exact public BI schema, limited strings and bounded numeric indicators.
    return (
        set(row)
        == {
            "split",
            "market",
            "age",
            "plan",
            "events",
            "flagged",
            "hits",
            "missed",
            "paid_usd",
        }
        and row["split"] in ("Test", "Monitor")
        and row["market"] in ("Metro", "Regional", "Rural")
        and row["plan"] in ("A", "B")
        and row["age"] in ("18-39", "40-59", "60+")
        and all(
            type(row[k]) == int and row[k] in (0, 1)
            for k in ["events", "flagged", "hits", "missed"]
        )
        and type(row["paid_usd"]) == int
        and row["paid_usd"] >= 0
    )


def validate(source, target):
    ref = {r["member"]: r for r in source}
    return {
        "Completeness": sum(
            r.get("rx_gaps") is None or r.get("months") != 12 for r in target
        ),
        "Accuracy": sum(
            r["paid_12m"] != ref[r["member"]]["paid_12m"]
            for r in target
            if r["member"] in ref
        ),
        "Consistency": sum(r["paid_3m"] > r["paid_12m"] for r in target),
        "Uniqueness": len(target) - len(set(r["member"] for r in target)),
        "Validity": sum(
            r["paid_12m"] < 0 or not 0 <= r["active_months"] <= 12 for r in target
        ),
        "Timeliness": sum(r["delay_days"] > 2 for r in target),
        "Referential integrity": len(set(ref) ^ {r["member"] for r in target}),
        "Reconciliation": int(
            len(source) != len(target)
            or sum(r["paid_12m"] for r in source) != sum(r["paid_12m"] for r in target)
        ),
        "Schema": sum(set(r) != set(source[0]) for r in target),
    }


def exercise(d, rows):
    src = [
        dict(member=r["member"], months=12, delay_days=1, **{k: r[k] for k in INPUTS})
        for r in rows
    ]
    target = deepcopy(src)
    d["faults"] = []
    for name, edit in zip(
        validate(src, target),
        [
            dict(months=11),
            dict(paid_12m=333333),
            dict(paid_3m=9999999),
            None,
            dict(active_months=13),
            dict(delay_days=8),
            dict(member="Unknown"),
            dict(paid_12m=999999),
            dict(unapproved=1),
        ],
    ):
        copy = target.copy()
        if edit is None:
            copy.append(target[0])
        else:
            copy[0] = dict(target[0], **edit)
        initial = validate(src, target)[name]
        count = validate(src, copy)[name]
        d["faults"].append(
            dict(
                dimension=name,
                injection=str(edit or "Repeated key"),
                clean_exceptions=initial,
                detected=count,
                retest=validate(src, deepcopy(src))[name],
                status="Pass" if count and not initial else "Hold",
            )
        )
    d["privacy"] = []
    for field in [
        "None",
        "member",
        "name",
        "birth_date",
        "address",
        "age",
        "market",
        "plan",
        "future_cost",
        "actual",
        "unknown",
    ]:
        try:
            columns(INPUTS + ([] if field == "None" else [field]))
            ok = True
        except ValueError:
            ok = False
        d["privacy"].append(
            dict(
                stage="Training",
                probe=field,
                expected="Allow" if field == "None" else "Block",
                observed="Allow" if ok else "Block",
            )
        )
    for key in ["None", "member", "email", "phone", "plan", "risk_score"]:
        row = dict(d["bi"][0])
        if key != "None":
            row[key] = "SYNTHETIC_CANARY"
        d["privacy"].append(
            dict(
                stage="BI export",
                probe=key,
                expected="Allow" if key == "None" else "Block",
                observed="Allow" if export_ok(row) else "Block",
            )
        )
    for r in d["privacy"]:
        r["status"] = "Pass" if r["expected"] == r["observed"] else "Hold"
    assert all(export_ok(r) for r in d["bi"])
    assert all(r["status"] == "Pass" for r in d["faults"] + d["privacy"])
    d["validation_summary"] = [
        dict(
            suite="Injected defects",
            positives=len(d["faults"]),
            detected=sum(r["detected"] > 0 for r in d["faults"]),
            clean_checks=len(d["faults"]),
            false_alerts=sum(r["clean_exceptions"] > 0 for r in d["faults"]),
        ),
        dict(
            suite="Privacy probes",
            positives=sum(r["expected"] == "Block" for r in d["privacy"]),
            detected=sum(
                r["expected"] == r["observed"] == "Block" for r in d["privacy"]
            ),
            clean_checks=2,
            false_alerts=sum(
                r["expected"] == "Allow" and r["observed"] == "Block"
                for r in d["privacy"]
            ),
        ),
    ]
