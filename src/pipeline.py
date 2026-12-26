from datetime import datetime, timedelta
from pathlib import Path
import random

import pandas as pd
from sqlalchemy import create_engine, text

from src.rules import evaluate_fraud_risk

PARTNERS = ["AeroPlus", "SkyBridge", "GlobalAir"]


def generate_synthetic_data(seed: int = 42):
    rng = random.Random(seed)
    now = datetime(2026, 11, 20, 12, 0, 0)

    accounts = []
    transfers = []
    redemptions = []

    # 45 cuentas normales
    for i in range(1, 46):
        created = now - timedelta(days=rng.randint(30, 500))
        holder = f"Cliente {i:02d}"
        accounts.append({
            "account_id": f"ACC-{i:03d}",
            "created_at": created.strftime("%Y-%m-%d %H:%M:%S"),
            "holder_name": holder,
            "country": rng.choice(["ES", "UK", "FR", "DE"]),
        })
        t_date = now - timedelta(days=rng.randint(2, 20))
        transfers.append({
            "transfer_id": f"TR-{i:03d}",
            "from_account_id": f"ACC-{rng.randint(1, 45):03d}",
            "to_account_id": f"ACC-{i:03d}",
            "partner": rng.choice(PARTNERS),
            "points": rng.randint(1000, 8000),
            "transfer_at": t_date.strftime("%Y-%m-%d %H:%M:%S"),
        })
        if i % 3 == 0:
            redemptions.append({
                "redemption_id": f"RED-{i:03d}",
                "account_id": f"ACC-{i:03d}",
                "beneficiary_name": holder,
                "points": rng.randint(500, 3000),
                "redeemed_at": (t_date + timedelta(days=5)).strftime("%Y-%m-%d %H:%M:%S"),
            })

    # 5 cuentas sintéticas con patrones de fraude (R1..R4)
    fraud_start = now - timedelta(days=3)
    for idx in range(46, 51):
        acc_id = f"ACC-{idx:03d}"
        accounts.append({
            "account_id": acc_id,
            "created_at": fraud_start.strftime("%Y-%m-%d %H:%M:%S"),
            "holder_name": f"Sospechoso {idx}",
            "country": "ES",
        })
        t1 = fraud_start + timedelta(hours=12)
        transfers.append({
            "transfer_id": f"TR-F{idx}A",
            "from_account_id": "ACC-001",
            "to_account_id": acc_id,
            "partner": "AeroPlus",
            "points": 24000,
            "transfer_at": t1.strftime("%Y-%m-%d %H:%M:%S"),
        })
        if idx in (46, 47, 48):
            redemptions.append({
                "redemption_id": f"RED-F{idx}",
                "account_id": acc_id,
                "beneficiary_name": f"Tercero Externo {idx}",
                "points": 12000,
                "redeemed_at": (t1 + timedelta(hours=10)).strftime("%Y-%m-%d %H:%M:%S"),
            })
        if idx in (46, 49):
            transfers.append({
                "transfer_id": f"TR-F{idx}B",
                "from_account_id": acc_id,
                "to_account_id": "ACC-050" if acc_id != "ACC-050" else "ACC-048",
                "partner": "SkyBridge",
                "points": 15000,
                "transfer_at": (t1 + timedelta(hours=6)).strftime("%Y-%m-%d %H:%M:%S"),
            })
        if idx in (46, 47, 50):
            transfers.append({
                "transfer_id": f"TR-F{idx}C",
                "from_account_id": "ACC-002",
                "to_account_id": acc_id,
                "partner": "GlobalAir",
                "points": 8000,
                "transfer_at": (t1 + timedelta(hours=20)).strftime("%Y-%m-%d %H:%M:%S"),
            })

    return pd.DataFrame(accounts), pd.DataFrame(transfers), pd.DataFrame(redemptions)


def run_pipeline(db_path: str = "fraud_monitor.db") -> pd.DataFrame:
    accounts, transfers, redemptions = generate_synthetic_data()
    scores = evaluate_fraud_risk(accounts, transfers, redemptions)

    engine = create_engine(f"sqlite:///{db_path}")
    with engine.begin() as conn:
        accounts.to_sql("accounts", conn, if_exists="replace", index=False)
        transfers.to_sql("transfers", conn, if_exists="replace", index=False)
        redemptions.to_sql("redemptions", conn, if_exists="replace", index=False)
        scores.to_sql("risk_scores", conn, if_exists="replace", index=False)
        conn.execute(text("DROP VIEW IF EXISTS v_weekly_review_queue"))
        conn.execute(text("""
            CREATE VIEW v_weekly_review_queue AS
            SELECT
                r.account_id,
                a.holder_name,
                a.country,
                a.created_at,
                r.risk_score,
                r.priority,
                r.triggered_rules
            FROM risk_scores r
            JOIN accounts a ON r.account_id = a.account_id
            WHERE r.risk_score > 0
            ORDER BY r.risk_score DESC, r.account_id ASC
        """))

    Path("data").mkdir(exist_ok=True)
    queue = pd.read_sql("SELECT * FROM v_weekly_review_queue", engine)
    queue.to_csv("data/weekly_review_queue.csv", index=False, encoding="utf-8-sig")
    return queue


if __name__ == "__main__":
    queue = run_pipeline()
    print(f"Cuentas en cola de revisión: {len(queue)}")
    print(queue.head(10).to_string(index=False))