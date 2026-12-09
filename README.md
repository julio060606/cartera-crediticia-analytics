# Cartera Crediticia Analytics — Pipeline ETL, SQL & BI

Proyecto modular de **Inteligencia de Negocios y Analítica de Datos** orientado al seguimiento de cartera crediticia, control de morosidad por tramos (PAR) y tasas de recuperación en regiones y sectores económicos del Perú.

## Problema de Negocio

Las áreas de Inteligencia de Negocios y Recuperaciones necesitan transformar registros operativos dispersos (con inconsistencias de formato, duplicados y nulos) en una **única fuente de verdad** que permita responder:

1. ¿Cuánto capital se ha colocado y cuánto se ha recuperado por región y sector económico?
2. ¿Cuál es el nivel de morosidad real de la cartera activa (`PAR > 0` y `PAR > 30`) y cómo se distribuye por tramos (`Al día`, `1-30`, `31-90`, `+90 días`)?
3. ¿Cómo evoluciona mensualmente el flujo de desembolsos frente a las recuperaciones?

## Arquitectura del Proyecto

```text
cartera-crediticia-analytics/
├── data/raw/                   # CSV crudos generados (con anomalías controladas)
├── docs/
│   └── ARCHITECTURE_AND_RULES.md  # Reglas de código, datos y fórmulas financieras
├── excel/
│   └── reporte_cartera_crediticia.xlsx  # Reporte limpio listo para Tablas Dinámicas
├── powerbi/
│   └── medidas_dax.md          # Modelo estrella, calendario DAX y medidas KPI
├── sql/
│   ├── 01_schemas_raw.sql      # Esquema raw (ingesta segura en TEXT)
│   ├── 02_etl_analytics.sql    # Limpieza, deduplicación y tablas tipadas
│   ├── 03_views_bi.sql         # Vistas analíticas listas para Power BI y Excel
│   └── 04_kpis_negocio.sql     # Consultas de negocio (JOIN, CTE, CASE WHEN)
├── src/
│   ├── config.py               # Configuración y lectura de .env
│   ├── generator.py            # Generador determinístico de datos sintéticos
│   ├── db_pipeline.py          # Carga COPY a Neon y ejecución ETL SQL
│   └── excel_exporter.py       # Exportación automatizada a Excel (.xlsx)
├── tests/
│   └── test_invariants.py      # Validación de reglas financieras y de limpieza
├── main.py                     # Orquestador CLI idempotente
├── .env.example
└── requirements.txt
```

## Stack Tecnológico

- **Base de datos y ETL:** PostgreSQL (Neon), SQL (`CTE`, `WINDOW FUNCTIONS`, `CASE WHEN`, vistas analíticas).
- **Automatización:** Python 3 (`psycopg2`, `openpyxl`, `python-dotenv`, `pytest`).
- **Reportería y BI:** Power BI Desktop (Power Query, Modelo Estrella, DAX) y Excel (Tablas Dinámicas y fórmulas de control).

## Cómo Ejecutarlo

1. **Instalar dependencias:**
   ```bash
   pip install -r requirements.txt
   ```
2. **Configurar Neon (PostgreSQL):**
   Copia `.env.example` como `.env` y coloca tu `DATABASE_URL` de Neon.
3. **Ejecutar el pipeline completo (idempotente):**
   ```bash
   python main.py --all
   ```
   También puedes ejecutar etapas individuales:
   - `python main.py --generate` (genera `data/raw/*.csv`)
   - `python main.py --load-db` (carga `raw.*` y ejecuta el ETL a `analytics.*` en Neon)
   - `python main.py --export-excel` (genera `excel/reporte_cartera_crediticia.xlsx` desde Neon o modo local con `--local-excel`)
4. **Ejecutar pruebas de integridad:**
   ```bash
   pytest
   ```

## Capturas del Dashboard (Power BI)

![Dashboard Cartera Crediticia](docs/img/dashboard_general.png)

### Resultados Verificados (1,500 créditos)
- **Total Colocado:** S/. 35,104,540.00
- **Total Recuperado:** S/. 21,244,064.54 (`60.52%`)
- **Saldo Pendiente Total:** S/. 13,860,475.46
- **Morosidad (PAR > 30):** `42.04%` (S/. 5,827,560.40)
