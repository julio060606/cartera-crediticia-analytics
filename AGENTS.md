# AGENTS.md — Cartera Crediticia Analytics

Instrucciones y reglas del proyecto para agentes de desarrollo y herramientas de IA (`gentle-ai`, `engram`, `herdr`).

## Contexto del Proyecto
Proyecto de Inteligencia de Negocios end-to-end sobre cartera de microcréditos, morosidad y recuperaciones en Perú (sectores: Comercio, Servicios, Agricultura, Manufactura).

## Arquitectura
- `data/raw/`: CSVs crudos con datos sucios intencionales (`clientes.csv`, `creditos.csv`, `recuperaciones.csv`).
- `data/clean/`: CSVs normalizados y deduplicados.
- `scripts/generate_data.py`: Generador sintético reproducible (Python stdlib, `SEED = 42`).
- `sql/01_schema.sql`: Tablas staging (`stg_*` tipo `TEXT`) y tablas limpias (`clientes`, `creditos`, `recuperaciones`) con PK/FK e índices.
- `sql/02_etl_limpieza.sql`: Limpieza SQL idempotente (staging -> producción) y vistas BI (`vw_cartera_creditos`, `vw_recuperaciones_detalle`).
- `sql/03_kpis_negocio.sql`: 6 consultas analíticas de negocio.
- `excel/build_excel.py` + `excel/cartera_microcreditos_base.xlsx`: Exportación limpia y libro base para Excel Web.
- `powerbi/medidas_dax.md`: Modelo relacional, medidas DAX y guía de tablero de 1 página.
- `docs/`: Capturas de Power BI Desktop y Excel Web.

## Reglas de Negocio y Convenciones
1. **Definición de Cartera Vencida**: Crédito con `dias_mora > 30` o `estado_credito IN ('Vencido', 'Castigado')`. El monto vencido es `MAX(monto_desembolsado - monto_recuperado_total, 0)`.
2. **Tramos de Morosidad**: Exactamente 4 categorías: `Al día` (`0`), `1-30`, `31-90`, `+90 días`.
3. **ETL Idempotente**: Todo cambio en la limpieza SQL debe mantener `TRUNCATE ... CASCADE` sobre tablas finales antes de reinsertar desde `stg_*`.
4. **Seguridad**: Nunca subir `.env` ni exponer `DATABASE_URL` o credenciales de Neon en código, commits o documentación.
5. **Documentación**: Cualquier nueva métrica o vista SQL debe reflejarse en `powerbi/medidas_dax.md` y `README.md`.
