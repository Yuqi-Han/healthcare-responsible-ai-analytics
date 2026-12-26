# Healthcare Risk Prediction, Model Risk Management & Responsible AI Governance

[Yuqi Han](https://github.com/Yuqi-Han) · **08 / Model governance** · Synthetic study · [Read-only demo](https://yuqi-han.github.io/healthcare-responsible-ai-analytics/)

[Explore the dashboard](https://yuqi-han.github.io/healthcare-responsible-ai-analytics/) · [Download Excel](https://yuqi-han.github.io/healthcare-responsible-ai-analytics/risk.xlsx) · [Model card](MODEL_CARD.md) · [Methods](REVIEW.md) · [Reproduce](RUNBOOK.md) · [BI kit](BI.md)

**The pharmacy feed was repaired. Why is the model still on hold?** Restoring missing records improved calibration, but the same threshold now sends 785 cases to a team with 450 slots. Two subgroup findings and the workload finding remain open in the simulation.

## Dashboard walkthrough

Compare **Calibration**, **Subgroups** and **Staffing lab**. After repair, 785 cases compete for 450 review slots. A threshold change affects who gets reviewed.

[![Responsible AI walkthrough, with numbered steps and captions](https://raw.githubusercontent.com/Yuqi-Han/Yuqi-Han/main/assets/p8.gif)](https://yuqi-han.github.io/healthcare-responsible-ai-analytics/)

<details>
<summary>Static preview</summary>

![V2 review decision, capacity and observed outcomes](overview.png)

</details>

### Decision flow

```mermaid
flowchart TD
    A["Pharmacy feed"] --> C["Calibration and subgroup checks"]
    B["Outcome history"] --> C
    C --> D{"Review capacity"}
    D -->|Review| E["Hold and retest"]
    D -->|Pass| F["Consider approval"]
    E -->|Reassess| C
```


## Three decisions to explore

| Question | Where to look | What the synthetic records show |
|---|---|---|
| Did the data repair work? | [Controlled experiments](docs/trials.csv) → [retests](docs/retests.csv) | Missing pharmacy months fell from 27.242% to 2.386%. Calibration error fell from 0.044834 to 0.026131. Six holds became three. |
| Can the team act on every flag? | Staffing lab → [queue](docs/queue.csv) | Before repair, 208 of 600 flags were events. Only 169 fell within the first 450 slots. The remaining 150 included 39 events. |
| Should we switch to logistic regression? | Challengers → [paired intervals](docs/paired.csv) | At 450 reviews logistic captured 178 events, calibrated XGBoost 169 and historical spending 146. The paired interval for the nine-hit advantage includes zero. Keep the switch under review. |

## Audit trail

1. [Generate](cohort.py) 20,000 fictional member histories with 360,000 monthly records. [Train](train.py) four model families on earlier years. Use the following two years for tuning and calibration.
2. [Replay](replay.py) the same monitoring members with controlled shocks. Twelve additional independent monthly batches demonstrate outcome delays.
3. [Test](controls.py) nine injected defects and fifteen prohibited input or export changes. [Evaluate](governance.py) drift, subgroup intervals and resource constraints. [Reconcile](sql/queue.sql) queue outcomes in SQL.
4. Inspect the [registry](docs/inventory.csv), [incident history](docs/events_log.csv), [retest decisions](docs/verdict.csv) and [release manifest](docs/manifest.csv). Windows, Linux and container checks precede publication of the static site.

**Scope** — Independent synthetic portfolio study by Yuqi Han. All roles, tickets, policies, review costs and decisions are simulated. Cost cannot measure clinical need. Never use this material for care, eligibility, outreach, coverage or payment decisions. No employer records or external scoring service are involved.

---

**Related studies** · [AI privacy](https://github.com/Yuqi-Han/ai-privacy-governance-monitoring) · [Medicare](https://github.com/Yuqi-Han/cms-medicare-healthcare-analytics) · [Lakehouse](https://github.com/Yuqi-Han/healthcare-cloud-data-platform)

[Back to Yuqi Han’s portfolio](https://github.com/Yuqi-Han)
