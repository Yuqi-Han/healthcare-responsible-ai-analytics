"""Replay the same random draws and frozen estimators under controlled shocks."""

from train import train, load, np
from cohort import ROOT, generate, INPUTS
import gzip, json, sys, random
from sklearn.metrics import average_precision_score

FILE = ROOT / "replay.gz"
DESIGNS = {
    "Reference": (0, 0, 0, False),
    "Rx only": (1, 0, 0, False),
    "Demand only": (0, 1, 0, False),
    "Price only": (0, 0, 1, False),
    "Combined": (1, 1, 1, False),
    "Repaired": (0, 1, 1, False),
    "Full history": (0, 1, 1, True),
}


def run():
    fitted, pred, cal, margin = train(True)
    states = []
    raw = generate(variants=states)[0]
    result = {"trials": {}, "months": [], "drivers": []}

    def score(rows, full=False):
        z = np.array([[r[k] for k in INPUTS] for r in rows])
        scores = {"Calibrated": cal.predict_proba(margin(z))[:, 1]}
        if full:
            scores.update({k: pred(m, z) for k, m in fitted.items()})
        return [
            dict(
                member=r["member"],
                actual=r["actual"],
                rx_gaps=r["rx_gaps"],
                Prior=r["paid_12m"],
                **{k: round(float(s[i]), 6) for k, s in scores.items()}
            )
            for i, r in enumerate(rows)
        ]

    for name, (a, b, c, d) in DESIGNS.items():
        rows = generate(trial=states[0], missing_shift=a, demand=b, price=c, restore=d)[
            0
        ]
        result["trials"][name] = score(rows, name == "Repaired")
    base = result["trials"]["Combined"]
    assert all(
        a["member"] == b["member"] and abs(a["Calibrated"] - b["Calibrated"]) < 0.001
        for a, b in zip(base, load()["scores"][-3000:])
    )
    for i in range(12):
        # New independent batches with relative monthly windows, shifted to the given index date.
        rows = generate(
            trial=random.Random(4200 + i).getstate(),
            missing_shift=min(1, i / 6),
            demand=min(1, i / 7),
            price=i >= 6,
        )[0]
        result["months"].append(score(rows))
    for split in ["Test", "Monitor"]:
        rows = [r for r in raw if r["split"] == split]
        z = np.array([[r[k] for k in INPUTS] for r in rows])
        y = [r["actual"] for r in rows]
        tree = fitted["XGBoost"]
        ap = average_precision_score(y, pred(tree, z))
        for j, k in enumerate(INPUTS):
            drops = []
            for seed in range(5):
                shuffled = z.copy()
                shuffled[:, j] = np.random.default_rng(seed).permutation(z[:, j])
                drops.append(ap - average_precision_score(y, pred(tree, shuffled)))
            result["drivers"].append(
                dict(
                    split=split,
                    feature=k,
                    standardized_logit=round(
                        float(fitted["Logistic"][-1].coef_[0, j]), 6
                    ),
                    permutation_ap_drop=round(float(np.mean(drops)), 6),
                    sd=round(float(np.std(drops)), 6),
                )
            )
    return result


def read():
    return json.loads(gzip.decompress(FILE.read_bytes()))


if __name__ == "__main__":
    result = run()
    if "--check" in sys.argv:
        old = read()
        for a, b in zip(
            [*result["trials"].values(), *result["months"]],
            [*old["trials"].values(), *old["months"]],
            strict=True,
        ):
            for r, q in zip(a, b, strict=True):
                assert r.keys() == q.keys()
                for k, v in r.items():
                    assert abs(v - q[k]) < 0.002 if type(v) == float else v == q[k], k
        for a, b in zip(result["drivers"], old["drivers"], strict=True):
            for k, v in a.items():
                assert abs(v - b[k]) < 0.002 if type(v) == float else v == b[k]
        print("Replay matched")
    else:
        FILE.write_bytes(
            gzip.compress(json.dumps(result, separators=(",", ":")).encode(), mtime=0)
        )
