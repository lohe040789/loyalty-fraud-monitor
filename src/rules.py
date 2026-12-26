import pandas as pd

OUTPUT_COLUMNS = ["account_id", "risk_score", "priority", "triggered_rules"]


def _validate_points(df: pd.DataFrame, table_name: str) -> None:
    if df.empty:
        return
    if df["points"].isna().any() or (df["points"] <= 0).any():
        raise ValueError(f"{table_name} contiene puntos nulos, cero o negativos.")


def _priority_label(score: int) -> str:
    if score >= 60:
        return "Alta"
    if score >= 30:
        return "Media"
    if score >= 1:
        return "Baja"
    return "Sin alerta"


def evaluate_fraud_risk(
    accounts: pd.DataFrame,
    transfers: pd.DataFrame,
    redemptions: pd.DataFrame,
) -> pd.DataFrame:
    _validate_points(transfers, "transfers")
    _validate_points(redemptions, "redemptions")

    if accounts.empty:
        return pd.DataFrame(columns=OUTPUT_COLUMNS)

    acc = accounts.copy()
    acc["created_at"] = pd.to_datetime(acc["created_at"])

    tr = transfers.copy()
    if not tr.empty:
        tr["transfer_at"] = pd.to_datetime(tr["transfer_at"])
        tr = tr[tr["from_account_id"] != tr["to_account_id"]]

    red = redemptions.copy()
    if not red.empty:
        red["redeemed_at"] = pd.to_datetime(red["redeemed_at"])

    rows = []
    for _, account in acc.iterrows():
        acc_id = account["account_id"]
        created_at = account["created_at"]
        holder = str(account["holder_name"]).strip().lower()

        incoming = tr[tr["to_account_id"] == acc_id] if not tr.empty else tr
        outgoing = tr[tr["from_account_id"] == acc_id] if not tr.empty else tr
        acc_red = red[red["account_id"] == acc_id] if not red.empty else red

        score = 0
        rules = []

        # R1: cuenta nueva (<7 días) recibe >= 20.000 puntos
        if not incoming.empty:
            age_at_transfer = incoming["transfer_at"] - created_at
            early_in = incoming[
                (age_at_transfer >= pd.Timedelta(0))
                & (age_at_transfer < pd.Timedelta(days=7))
            ]
            if early_in["points"].sum() >= 20000:
                score += 35
                rules.append("R1")

        # R2: canje rápido (<=48h tras entrada) para un tercero
        if not incoming.empty and not acc_red.empty:
            r2_hit = False
            for _, r in acc_red.iterrows():
                beneficiary = str(r["beneficiary_name"]).strip().lower()
                if beneficiary == holder:
                    continue
                deltas = r["redeemed_at"] - incoming["transfer_at"]
                if ((deltas >= pd.Timedelta(0)) & (deltas <= pd.Timedelta(hours=48))).any():
                    r2_hit = True
                    break
            if r2_hit:
                score += 30
                rules.append("R2")

        # R3: reenvío en cascada (>=50% en <=24h)
        if not incoming.empty and not outgoing.empty:
            r3_hit = False
            for _, inc in incoming.iterrows():
                deltas = outgoing["transfer_at"] - inc["transfer_at"]
                fast_out = outgoing[
                    (deltas >= pd.Timedelta(0)) & (deltas <= pd.Timedelta(hours=24))
                ]
                if (fast_out["points"] >= 0.5 * inc["points"]).any():
                    r3_hit = True
                    break
            if r3_hit:
                score += 25
                rules.append("R3")

        # R4: triangulación multi-partner (>=2 partners en <=72h)
        if not incoming.empty and incoming["partner"].nunique() >= 2:
            r4_hit = False
            for _, inc in incoming.iterrows():
                window = incoming[
                    (incoming["transfer_at"] >= inc["transfer_at"])
                    & (incoming["transfer_at"] <= inc["transfer_at"] + pd.Timedelta(hours=72))
                ]
                if window["partner"].nunique() >= 2:
                    r4_hit = True
                    break
            if r4_hit:
                score += 20
                rules.append("R4")

        rows.append({
            "account_id": acc_id,
            "risk_score": score,
            "priority": _priority_label(score),
            "triggered_rules": ", ".join(rules),
        })

    result = pd.DataFrame(rows, columns=OUTPUT_COLUMNS)
    return result.sort_values(["risk_score", "account_id"], ascending=[False, True]).reset_index(drop=True)