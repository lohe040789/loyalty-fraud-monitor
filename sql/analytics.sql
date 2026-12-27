-- ============================================================
-- Loyalty Fraud Monitor · Consultas analíticas (SQLite)
-- ============================================================

-- 1. Resumen ejecutivo por nivel de prioridad
WITH totals AS (
    SELECT COUNT(*) AS total_accounts FROM risk_scores
)
SELECT
    r.priority,
    COUNT(*) AS accounts_count,
    ROUND(100.0 * COUNT(*) / t.total_accounts, 1) AS pct_accounts,
    ROUND(AVG(r.risk_score), 1) AS avg_risk_score
FROM risk_scores r
CROSS JOIN totals t
GROUP BY r.priority
ORDER BY avg_risk_score DESC;


-- 2. Exposición por partner en cuentas con alerta (Alta y Media)
WITH partner_exposure AS (
    SELECT
        t.partner,
        COUNT(DISTINCT t.to_account_id) AS flagged_accounts,
        SUM(t.points) AS points_to_flagged
    FROM transfers t
    JOIN risk_scores r ON t.to_account_id = r.account_id
    WHERE r.priority IN ('Alta', 'Media')
    GROUP BY t.partner
)
SELECT
    partner,
    flagged_accounts,
    points_to_flagged,
    RANK() OVER (ORDER BY points_to_flagged DESC) AS risk_rank
FROM partner_exposure;


-- 3. Cadenas de reenvío rápido (<= 24 h) detectadas en SQL puro
SELECT
    t_in.to_account_id AS intermediary_account,
    t_in.from_account_id AS source_account,
    t_out.to_account_id AS destination_account,
    t_in.points AS points_in,
    t_out.points AS points_out,
    ROUND((julianday(t_out.transfer_at) - julianday(t_in.transfer_at)) * 24, 1) AS hours_between
FROM transfers t_in
JOIN transfers t_out
    ON t_in.to_account_id = t_out.from_account_id
   AND t_out.transfer_at >= t_in.transfer_at
   AND (julianday(t_out.transfer_at) - julianday(t_in.transfer_at)) * 24 <= 24
WHERE t_in.from_account_id <> t_in.to_account_id
  AND t_out.from_account_id <> t_out.to_account_id
ORDER BY hours_between ASC;


-- 4. Cola semanal enriquecida (base para Power BI)
WITH incoming AS (
    SELECT to_account_id AS account_id, SUM(points) AS total_points_in, COUNT(*) AS transfers_in
    FROM transfers
    WHERE from_account_id <> to_account_id
    GROUP BY to_account_id
),
redeemed AS (
    SELECT account_id, SUM(points) AS total_points_redeemed, COUNT(*) AS redemptions_count
    FROM redemptions
    GROUP BY account_id
)
SELECT
    q.account_id,
    q.holder_name,
    q.country,
    q.risk_score,
    q.priority,
    q.triggered_rules,
    COALESCE(i.total_points_in, 0) AS total_points_in,
    COALESCE(i.transfers_in, 0) AS transfers_in,
    COALESCE(rd.total_points_redeemed, 0) AS total_points_redeemed,
    COALESCE(rd.redemptions_count, 0) AS redemptions_count
FROM v_weekly_review_queue q
LEFT JOIN incoming i ON q.account_id = i.account_id
LEFT JOIN redeemed rd ON q.account_id = rd.account_id
ORDER BY q.risk_score DESC, q.account_id ASC;