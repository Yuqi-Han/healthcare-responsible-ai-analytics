"""Independent checks on the frozen demonstration and its release decision."""

import unittest, math
from collections import defaultdict
from cohort import INPUTS, features
from evaluate import study, MODELS, cutoff, wilson, distribution, matrix
from train import load

D = study()
import sqlite3
from pipeline import save

with sqlite3.connect(":memory:") as con:
    save(con, D)
cases = {r["member"]: r for r in D["cases"]}
evidence = defaultdict(list)
for r in D["explanations"]:
    evidence[r["member"]].append(r)


class Audit(unittest.TestCase):
    def test_contract(self):
        self.assertEqual(len(set(INPUTS)), 10)
        self.assertFalse(set(INPUTS) & set(cases[next(iter(cases))]))
        self.assertEqual(len(cases), 6000)
        self.assertEqual(len(evidence), 96)
        self.assertEqual(sum(r["members"] for r in D["cohorts"]), 20000)

    def test_invalid_history(self):
        rows = [
            dict(
                member="a", month=f"2023-{i:02}", paid=i, visits=0, ed=0, ip=0, rx=None
            )
            for i in range(1, 13)
        ]
        self.assertEqual(features(rows, 2024)["paid_3m"], 33)
        self.assertEqual(features(rows, 2024)["rx_gaps"], 12)
        for bad in [
            rows[:-1],
            rows[::-1],
            rows[:-1] + [dict(rows[-1], member="b")],
            rows[:-1] + [dict(rows[-1], month="2024-01")],
        ]:
            self.assertRaises(ValueError, features, bad, 2024)

    def test_policy(self):
        breaches = {r["check_id"] for r in D["checks"] if r["observed"] > r["maximum"]}
        self.assertEqual(breaches, {r["check_id"] for r in D["actions"]})
        self.assertEqual(
            breaches, {r["check_id"] for r in D["checks"] if r["status"] == "Hold"}
        )
        self.assertEqual(len(breaches), 5)
        self.assertEqual(sum(r["slot"] == "Overflow" for r in D["flags"]), 150)

    def test_locked(self):
        cal = load()["scores"][:3000]
        self.assertTrue(all(r["member"].startswith("S2023-") for r in cal))
        for k in MODELS:
            cut = cutoff(cal, k)
            self.assertLessEqual(sum(r[k] >= cut for r in cal), 450)
            self.assertEqual(
                {r["threshold"] for r in D["models"] if r["model"] == k}, {cut}
            )

    def test_boundaries(self):
        self.assertEqual(wilson(0, 0), (None, None))
        self.assertIsNone(matrix([], "score", 0.5)["precision"])
        a = [dict(v=1)] * 20
        self.assertEqual(distribution(a, a, "v")[0]["psi"], 0)
        self.assertGreater(distribution(a, [dict(v=2)] * 20, "v")[0]["psi"], 0.2)

    def test_reconcile(self):
        for m in D["models"]:
            rs = [r for r in cases.values() if r["split"] == m["split"]]
            for label, a, b in [("tp", 1, 1), ("tn", 0, 0), ("fp", 1, 0), ("fn", 0, 1)]:
                self.assertEqual(
                    m[label],
                    sum(
                        (r[m["model"]] >= m["threshold"]) == a and r["actual"] == b
                        for r in rs
                    ),
                )
            self.assertAlmostEqual(
                m["brier"],
                sum((r[m["model"]] - r["actual"]) ** 2 for r in rs) / len(rs),
                5,
            )

    def test_bi(self):
        for g in D["reconciliation"]:
            rows = [
                r
                for r in D["bi"]
                if (r["market"], r["split"]) == (g["market"], g["split"])
            ]
            self.assertEqual(len(rows), g["members"])
            for k in ["paid_usd", "events", "flagged", "missed", "hits"]:
                self.assertEqual(
                    sum(r[k] for r in rows), g["true_positive" if k == "hits" else k]
                )


def check_case(self, key):
    r = cases[key]
    self.assertEqual(r["actual"], int(r["future_cost"] >= 15000))
    self.assertEqual(r["flag"], int(r["Calibrated"] >= 0.149448))
    self.assertEqual(
        r["outcome"],
        ("T" if r["actual"] == r["flag"] else "F") + ("P" if r["flag"] else "N"),
    )
    self.assertTrue(all(0 <= r[k] <= 1 for k in MODELS))
    self.assertEqual(r["split"], "Test" if key.startswith("S2024-") else "Monitor")
    if key in evidence:
        rs = evidence[key]
        self.assertEqual(set(INPUTS), {x["feature"] for x in rs})
        self.assertAlmostEqual(
            1 / (1 + math.exp(-rs[0]["base"] - sum(x["shap"] for x in rs))),
            r["XGBoost"],
            4,
        )


for key in cases:
    setattr(
        Audit, "test_" + key.replace("-", "_"), lambda self, k=key: check_case(self, k)
    )
