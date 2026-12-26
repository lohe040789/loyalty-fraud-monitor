import pandas as pd
import pytest
from src.rules import evaluate_fraud_risk


def _empty_tables():
    accounts = pd.DataFrame(columns=["account_id", "created_at", "holder_name", "country"])
    transfers = pd.DataFrame(
        columns=["transfer_id", "from_account_id", "to_account_id", "partner", "points", "transfer_at"]
    )
    redemptions = pd.DataFrame(
        columns=["redemption_id", "account_id", "beneficiary_name", "points", "redeemed_at"]
    )
    return accounts, transfers, redemptions


def test_empty_tables_do_not_crash():
    accounts, transfers, redemptions = _empty_tables()
    result = evaluate_fraud_risk(accounts, transfers, redemptions)
    assert result.empty
    assert list(result.columns) == ["account_id", "risk_score", "priority", "triggered_rules"]


def test_r1_new_account_high_incoming_points():
    accounts = pd.DataFrame([
        {"account_id": "A1", "created_at": "2026-11-01 10:00:00", "holder_name": "Ana", "country": "ES"},
    ])
    transfers = pd.DataFrame([
        {
            "transfer_id": "T1",
            "from_account_id": "A0",
            "to_account_id": "A1",
            "partner": "Iberia",
            "points": 25000,
            "transfer_at": "2026-11-03 10:00:00",
        }
    ])
    _, _, redemptions = _empty_tables()

    result = evaluate_fraud_risk(accounts, transfers, redemptions)
    row = result.loc[result["account_id"] == "A1"].iloc[0]
    assert row["risk_score"] == 35
    assert row["priority"] == "Media"
    assert "R1" in row["triggered_rules"]


def test_r1_plus_r2_triggers_high_priority():
    accounts = pd.DataFrame([
        {"account_id": "A1", "created_at": "2026-11-01 10:00:00", "holder_name": "Ana", "country": "ES"},
    ])
    transfers = pd.DataFrame([
        {
            "transfer_id": "T1",
            "from_account_id": "A0",
            "to_account_id": "A1",
            "partner": "Iberia",
            "points": 30000,
            "transfer_at": "2026-11-02 10:00:00",
        }
    ])
    redemptions = pd.DataFrame([
        {
            "redemption_id": "C1",
            "account_id": "A1",
            "beneficiary_name": "Carlos Tercero",
            "points": 15000,
            "redeemed_at": "2026-11-03 08:00:00",
        }
    ])

    result = evaluate_fraud_risk(accounts, transfers, redemptions)
    row = result.loc[result["account_id"] == "A1"].iloc[0]
    assert row["risk_score"] == 65
    assert row["priority"] == "Alta"
    assert "R1" in row["triggered_rules"]
    assert "R2" in row["triggered_rules"]


def test_r3_cascade_forwarding():
    accounts = pd.DataFrame([
        {"account_id": "A1", "created_at": "2025-01-01 10:00:00", "holder_name": "Luis", "country": "ES"},
    ])
    transfers = pd.DataFrame([
        {
            "transfer_id": "T1",
            "from_account_id": "A0",
            "to_account_id": "A1",
            "partner": "BA",
            "points": 10000,
            "transfer_at": "2026-11-05 10:00:00",
        },
        {
            "transfer_id": "T2",
            "from_account_id": "A1",
            "to_account_id": "A2",
            "partner": "BA",
            "points": 6000,
            "transfer_at": "2026-11-05 18:00:00",
        },
    ])
    _, _, redemptions = _empty_tables()

    result = evaluate_fraud_risk(accounts, transfers, redemptions)
    row = result.loc[result["account_id"] == "A1"].iloc[0]
    assert row["risk_score"] == 25
    assert "R3" in row["triggered_rules"]


def test_r4_multi_partner_triangulation():
    accounts = pd.DataFrame([
        {"account_id": "A1", "created_at": "2025-01-01 10:00:00", "holder_name": "Marta", "country": "ES"},
    ])
    transfers = pd.DataFrame([
        {
            "transfer_id": "T1",
            "from_account_id": "A0",
            "to_account_id": "A1",
            "partner": "Iberia",
            "points": 5000,
            "transfer_at": "2026-11-05 10:00:00",
        },
        {
            "transfer_id": "T2",
            "from_account_id": "A9",
            "to_account_id": "A1",
            "partner": "Qatar",
            "points": 5000,
            "transfer_at": "2026-11-06 10:00:00",
        },
    ])
    _, _, redemptions = _empty_tables()

    result = evaluate_fraud_risk(accounts, transfers, redemptions)
    row = result.loc[result["account_id"] == "A1"].iloc[0]
    assert row["risk_score"] == 20
    assert "R4" in row["triggered_rules"]


def test_negative_points_raise_value_error():
    accounts = pd.DataFrame([
        {"account_id": "A1", "created_at": "2026-11-01 10:00:00", "holder_name": "Ana", "country": "ES"},
    ])
    transfers = pd.DataFrame([
        {
            "transfer_id": "T1",
            "from_account_id": "A0",
            "to_account_id": "A1",
            "partner": "Iberia",
            "points": -500,
            "transfer_at": "2026-11-02 10:00:00",
        }
    ])
    _, _, redemptions = _empty_tables()

    with pytest.raises(ValueError):
        evaluate_fraud_risk(accounts, transfers, redemptions)


def test_self_transfer_is_ignored():
    accounts = pd.DataFrame([
        {"account_id": "A1", "created_at": "2026-11-01 10:00:00", "holder_name": "Ana", "country": "ES"},
    ])
    transfers = pd.DataFrame([
        {
            "transfer_id": "T1",
            "from_account_id": "A1",
            "to_account_id": "A1",
            "partner": "Iberia",
            "points": 50000,
            "transfer_at": "2026-11-02 10:00:00",
        }
    ])
    _, _, redemptions = _empty_tables()

    result = evaluate_fraud_risk(accounts, transfers, redemptions)
    row = result.loc[result["account_id"] == "A1"].iloc[0]
    assert row["risk_score"] == 0
    assert row["priority"] == "Sin alerta"