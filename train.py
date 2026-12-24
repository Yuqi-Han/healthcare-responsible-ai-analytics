"""Fit, select, calibrate and export an auditable score snapshot."""

import gzip, json, sys, os

for key in ["OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"]:
    os.environ[key] = "1"
from cohort import generate, ROOT, INPUTS
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import average_precision_score
from xgboost import XGBClassifier, DMatrix
from lightgbm import LGBMClassifier

SNAP = ROOT / "scores.json.gz"


def train(experiment=False):
    from controls import columns

    columns(INPUTS)
    rows, _, _ = generate()

    def sample(part):
        sub = [r for r in rows if r["split"] == part]
        return np.array([[r[k] for k in INPUTS] for r in sub]), np.array(
            [r["actual"] for r in sub]
        )

    x, y = sample("Train")
    vx, vy = sample("Tune")
    cx, cy = sample("Calibrate")
    models = {
        "Logistic": (
            [0.01, 1],
            lambda c: make_pipeline(
                StandardScaler(),
                LogisticRegression(C=c, solver="liblinear", random_state=8),
            ),
        ),
        "Forest": (
            [4, 8],
            lambda depth: RandomForestClassifier(
                n_estimators=70,
                max_depth=depth,
                min_samples_leaf=20,
                random_state=8,
                n_jobs=1,
            ),
        ),
        "XGBoost": (
            [2, 4],
            lambda depth: XGBClassifier(
                max_depth=depth,
                n_estimators=65,
                learning_rate=0.07,
                tree_method="hist",
                random_state=8,
                n_jobs=1,
            ),
        ),
        "LightGBM": (
            [7, 15],
            lambda leaves: LGBMClassifier(
                num_leaves=leaves,
                n_estimators=65,
                learning_rate=0.07,
                verbosity=-1,
                deterministic=True,
                force_col_wise=True,
                n_jobs=1,
                random_state=8,
            ),
        ),
    }
    fitted = {}
    tuning = []

    def pred(m, z):
        return (
            m.booster_.predict(z, num_threads=1)
            if hasattr(m, "booster_")
            else m.predict_proba(z)[:, 1]
        )

    for k, (settings, factory) in models.items():
        ranked = []
        for q in settings:
            model = factory(q).fit(x, y)
            ap = float(average_precision_score(vy, pred(model, vx)))
            ranked.append((ap, q, model))
        _, opt, fitted[k] = max(ranked, key=lambda r: r[0])
        for ap, q, _ in ranked:
            tuning.append(
                dict(
                    model=k,
                    setting=str(q),
                    tune_ap=round(ap, 6),
                    selected=int(q == opt),
                )
            )
    tree = fitted["XGBoost"]

    def margin(z):
        return tree.predict(z, output_margin=True).reshape(-1, 1)

    cal = LogisticRegression(C=10, random_state=8).fit(margin(cx), cy)
    if experiment:
        return fitted, pred, cal, margin
    export = []
    for split in ("Calibrate", "Test", "Monitor"):
        z, _ = sample(split)
        raw = {k: pred(m, z) for k, m in fitted.items()}
        raw["Calibrated"] = cal.predict_proba(margin(z))[:, 1]
        contrib = tree.get_booster().predict(DMatrix(z), pred_contribs=True)
        assert np.allclose(contrib.sum(axis=1), margin(z).ravel(), atol=1e-4)
        for i, row in enumerate(r for r in rows if r["split"] == split):
            export.append(
                dict(
                    member=row["member"],
                    **{k: round(float(v[i]), 6) for k, v in raw.items()},
                    shap=[round(float(q), 6) for q in contrib[i]]
                )
            )
    return dict(
        scores=export,
        tuning=tuning,
        slope=round(float(cal.coef_[0, 0]), 8),
        intercept=round(float(cal.intercept_[0]), 8),
    )


def load():
    return json.loads(gzip.decompress(SNAP.read_bytes()))


if __name__ == "__main__":
    d = train()
    if "--check" in sys.argv:
        old = load()
        assert len(old["scores"]) == len(d["scores"])
        assert [(x["model"], x["setting"], x["selected"]) for x in old["tuning"]] == [
            (x["model"], x["setting"], x["selected"]) for x in d["tuning"]
        ]
        for model in ["Logistic", "Forest", "XGBoost", "LightGBM", "Calibrated"]:
            delta = np.abs(
                np.array([r[model] for r in d["scores"]])
                - np.array([r[model] for r in old["scores"]])
            )
            print(model, delta.mean(), delta.max())
            assert delta.mean() < 0.002 and delta.max() < 0.05
    else:
        SNAP.write_bytes(
            gzip.compress(json.dumps(d, separators=(",", ":")).encode(), mtime=0)
        )
        print(d["tuning"])
