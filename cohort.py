"""Fabricated longitudinal cost histories. No external records or personal identifiers."""

import random, math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PARTS = {"Train": 8000, "Tune": 3000, "Calibrate": 3000, "Test": 3000, "Monitor": 3000}
INPUTS = [
    "paid_12m",
    "paid_3m",
    "peak_month",
    "visits",
    "emergency",
    "admissions",
    "rx_fills",
    "active_months",
    "trend",
    "rx_gaps",
]
LIMIT = 15000


def features(history, year):
    if len(history) != 12 or [r["month"] for r in history] != [
        f"{year-1}-{i:02}" for i in range(1, 13)
    ]:
        raise ValueError("Invalid observation window")
    if len({r["member"] for r in history}) != 1:
        raise ValueError("Mixed members")
    totals = [r["paid"] for r in history]
    return dict(
        zip(
            INPUTS,
            [
                sum(totals),
                sum(totals[-3:]),
                max(totals),
                sum(r["visits"] for r in history),
                sum(r["ed"] for r in history),
                sum(r["ip"] for r in history),
                sum(r["rx"] or 0 for r in history),
                sum(x > 0 for x in totals),
                sum(totals[-3:]) - sum(totals[:3]),
                sum(r["rx"] is None for r in history),
            ],
        )
    )


def generate(
    keep=False,
    *,
    variants=None,
    trial=None,
    missing_shift=1,
    demand=1,
    price=1,
    restore=False,
):
    rng = random.Random(81224)
    rows = []
    ledger = []
    summary = []
    parts = enumerate(PARTS.items(), 2021)
    if trial is not None:
        rng.setstate(trial)
        parts = [(2025, ("Monitor", 3000))]
    for year, (split, n) in parts:
        if variants is not None and split == "Monitor":
            variants.append(rng.getstate())
        drift = int(split == "Monitor")
        for j in range(n):
            key = f"S{year}-{j:05}"
            age = rng.choice(["18-39", "40-59", "60+"])
            market = rng.choice(["Metro", "Metro", "Regional", "Rural"])
            tier = rng.choice(["A", "B"])
            latent = (
                rng.gauss(0, 1)
                + 0.30 * (age == "60+")
                - 0.19 * (age == "18-39")
                + 0.35 * drift
            )
            recent = rng.gauss(0, 0.65)
            months = []
            for index in range(18):
                future = index >= 12
                level = latent + (recent if index >= 9 else 0)
                intensity = 1 / (1 + math.exp(1.5 - level))
                # Keep the original latent path for random draw synchronization.
                original = intensity
                if drift and demand != 1:
                    intensity = 1 / (1 + math.exp(1.5 - level + 0.35 * (1 - demand)))
                contact = int(rng.random() < 0.17 + intensity) + int(
                    rng.random() < intensity
                )
                ed = int(rng.random() < 0.01 + 0.22 * intensity**2)
                ip = int(rng.random() < 0.002 + 0.24 * intensity**3)
                rx = int(rng.random() < 0.2 + intensity) + int(rng.random() < intensity)
                paid = (
                    contact * rng.randint(80, 470)
                    + ed * rng.randint(650, 2500)
                    + ip * rng.randint(9000, 26000)
                    + rx * rng.randint(40, 440)
                )
                if future:
                    u = rng.random()
                    if u < 0.003 + 0.03 * original**2:
                        shock = rng.randint(10500, 26000)
                        if u < 0.003 + 0.03 * intensity**2:
                            paid += shock
                if future and drift and price:
                    paid = paid * 128 // 100
                missing = (
                    rng.random()
                    < 0.015 + 0.04 * (market == "Rural") + 0.25 * drift * missing_shift
                )
                if (
                    not future
                    and market == "Rural"
                    and rng.random() < 0.16
                    and not restore
                ):
                    paid = contact = ed = ip = 0
                months.append(
                    dict(
                        member=key,
                        month=f"{year-1+int(future)}-{index%12+1:02}",
                        paid=paid,
                        visits=contact,
                        ed=ed,
                        ip=ip,
                        rx=None if missing else rx,
                    )
                )
            if keep:
                ledger.extend(months)
            future = sum(r["paid"] for r in months[12:])
            rows.append(
                dict(
                    member=key,
                    split=split,
                    year=year,
                    age=age,
                    market=market,
                    plan=tier,
                    **features(months[:12], year),
                    future_cost=future,
                    actual=int(future >= LIMIT),
                )
            )
        sub = rows[-n:]
        summary.append(
            dict(
                split=split,
                history=f"{year-1} Jan–Dec",
                outcomes=f"{year} Jan–Jun",
                members=n,
                events=sum(r["actual"] for r in sub),
                mean_cost=round(sum(r["future_cost"] for r in sub) / n, 2),
            )
        )
    return rows, ledger, summary
