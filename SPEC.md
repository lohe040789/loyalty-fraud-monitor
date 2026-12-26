# SPEC · Loyalty Fraud Monitor (v1)

## 1. Objetivo
Detectar cadenas sospechosas de fraude en un programa de fidelización con datos sintéticos y generar una cola semanal de cuentas priorizadas por riesgo, almacenada en SQLite y lista para Power BI.

## 2. Esquema de datos (SQLite)
- `accounts`: `account_id`, `created_at`, `holder_name`, `country`
- `transfers`: `transfer_id`, `from_account_id`, `to_account_id`, `partner`, `points`, `transfer_at`
- `redemptions`: `redemption_id`, `account_id`, `beneficiary_name`, `points`, `redeemed_at`

## 3. Reglas de riesgo y puntuación
- **R1 · Cuenta nueva con entrada alta (+35 pts):** cuenta con < 7 días desde `created_at` recibe ≥ 20.000 puntos.
- **R2 · Canje rápido para tercero (+30 pts):** canje en ≤ 48 h tras recibir puntos, con `beneficiary_name` distinto de `holder_name`.
- **R3 · Reenvío en cascada (+25 pts):** una cuenta recibe puntos y reenvía ≥ 50% a otra cuenta en ≤ 24 h.
- **R4 · Triangulación multi-partner (+20 pts):** recibe transferencias de ≥ 2 partners distintos en ≤ 72 h.

**Niveles de prioridad:** Alta (≥ 60), Media (30–59), Baja (1–29), Sin alerta (0).

## 4. Casos borde que deben pasar tests (`pytest`)
- Tablas vacías (0 filas): devuelve resultado vacío sin error.
- Puntos nulos, cero o negativos: detectados y rechazados por la validación de calidad.
- Autotransferencia (`from_account_id == to_account_id`): ignorada o marcada como inválida.
- Fechas incoherentes (canje anterior a `created_at`): marcada en validación.

## 5. Entregables
- Generador reproducible de datos sintéticos (con casos normales y casos fraudulentos conocidos).
- Motor de reglas en Python + base `fraud_monitor.db` con vistas SQL de control.
- Suite de tests en `pytest` + CSV/tablas listas para Power BI.