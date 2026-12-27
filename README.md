# Loyalty Fraud Monitor
[![CI](https://github.com/lohe040789/loyalty-fraud-monitor/actions/workflows/ci.yml/badge.svg)](https://github.com/lohe040789/loyalty-fraud-monitor/actions/workflows/ci.yml)

Pipeline reproducible en Python + SQLite para detectar patrones de fraude en un programa de fidelización (datos 100% sintéticos) y generar una cola semanal de revisión priorizada por riesgo, lista para Power BI.

## Problema de negocio
En programas de puntos con múltiples partners, un patrón habitual de fraude consiste en cuentas recién creadas que reciben transferencias elevadas, canjean cupones para terceros en pocas horas y reenvían saldo en cascada. Este proyecto automatiza esa detección con reglas explicables y priorizadas.

## Reglas implementadas
- **R1 (+35 pts):** Cuenta nueva (< 7 días) con entrada ≥ 20.000 puntos.
- **R2 (+30 pts):** Canje en ≤ 48 h tras recibir puntos para un beneficiario distinto al titular.
- **R3 (+25 pts):** Reenvío en cascada (≥ 50% de los puntos recibidos en ≤ 24 h).
- **R4 (+20 pts):** Triangulación multi-partner (≥ 2 partners distintos en ≤ 72 h).

Prioridades: **Alta** (≥ 60), **Media** (30–59), **Baja** (1–29).

## Enfoque de ingeniería (Spec-First + Verificación)
- `SPEC.md`: especificación de esquema, reglas y casos borde redactada antes del código.
- `WORKFLOW.md`: estándar de trabajo con IA y checklist obligatorio antes de cada commit.
- `tests/test_rules.py`: 7 tests en `pytest` cubriendo las 4 reglas y casos borde (tablas vacías, puntos negativos/nulos y autotransferencias).

## Cómo ejecutarlo
```bash
python -m venv .venv
.venv\Scripts\activate
pip install pandas sqlalchemy pytest
python -m pytest
python -m src.pipeline
