# Estándar de trabajo con IA

## Flujo por cada cambio
1. **Spec primero:** toda regla o tabla nueva se define antes en `SPEC.md`.
2. **Tests antes de aceptar código:** ninguna función pasa a `src/` sin tests en `tests/` que cubran casos normales y casos borde.
3. **Verificación obligatoria antes del commit:**
   - Ejecutar `pytest` y comprobar que el 100% pasa en verde.
   - Revisar `git diff` completo línea por línea (sin aceptar código "casi bien").
   - Comprobar que no se suben datos ni archivos `.db` o `.venv/`.

## Baseline de control
- Tests pasando (`pytest`): 0 → (se actualiza en cada hito)
- Reglas de fraude cubiertas por tests: 0 / 4