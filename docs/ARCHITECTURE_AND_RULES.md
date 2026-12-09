# Arquitectura, Reglas de Código y Convenciones de Datos

Este documento fija las reglas de ingeniería, modelado de datos y definiciones matemáticas del proyecto `cartera-crediticia-analytics`. Cualquier evolución futura (manual o asistida por IA) debe respetar estos lineamientos.

## 1. Arquitectura General

El proyecto implementa un pipeline analítico modular de extremo a extremo:

```text
[Python Generator] --> data/raw/*.csv (datos crudos con anomalías controladas)
        |
        v
[Python DB Loader] --> PostgreSQL / Neon (esquema `raw`, columnas TEXT)
        |
        v
[SQL ETL Scripts]  --> PostgreSQL / Neon (esquema `analytics`, tipado estricto + vistas BI)
        |
        +--> Power BI Desktop (conexión directa a `analytics.*` + modelo estrella + DAX)
        +--> Python Excel Exporter --> excel/reporte_cartera_crediticia.xlsx
```

## 2. Reglas de Código Limpio y Modularidad (Python)

- **Responsabilidad única y tamaño acotado:** Cada archivo en `src/` debe mantenerse por debajo de ~150 líneas y cumplir una sola responsabilidad:
  - `src/config.py`: configuración, rutas, semillas y lectura de `.env`.
  - `src/generator.py`: generación determinística (`seed` fija) de datasets sintéticos en `data/raw/`.
  - `src/db_pipeline.py`: conexión a PostgreSQL/Neon, carga `COPY` hacia `raw.*` y ejecución ordenada de `sql/`.
  - `src/excel_exporter.py`: generación del libro `.xlsx` desde las vistas limpias de Neon (o desde un fallback local limpio para pruebas sin BD).
  - `main.py`: orquestador CLI único (`--generate`, `--load-db`, `--export-excel`, `--all`).
- **Estilo:** usar *type hints*, *early returns*, `logging` estándar (evitar `print()` dispersos) y funciones pequeñas.
- **Idempotencia:** ejecutar `python main.py --all` múltiples veces debe producir exactamente el mismo estado en Neon y en el Excel, sin duplicar registros.
- **Seguridad:** `DATABASE_URL` vive exclusivamente en `.env` (ignorado por `.gitignore`). Jamás hardcodear credenciales.

## 3. Reglas de Datos y SQL (PostgreSQL / Neon)

- **Separación estricta de capas:**
  - **`raw.*`:** todas las columnas son `TEXT`. Ninguna carga debe fallar por espacios extra, formatos de fecha mixtos o nulos.
  - **`analytics.*`:** tipado estricto (`NUMERIC(12,2)`, `DATE`, `INTEGER`), llaves primarias (`PRIMARY KEY`), foráneas (`FOREIGN KEY`) y restricciones `CHECK`.
- **Prohibido `FLOAT` / `DOUBLE PRECISION` para montos monetarios:** todo importe financiero usa `NUMERIC(12,2)` en SQL y `Decimal` en Python.
- **Limpieza trazable en SQL:**
  - Normalización de texto con `TRIM()` e `INITCAP()`.
  - Parsing defensivo de fechas soportando formatos `YYYY-MM-DD` y `DD/MM/YYYY`.
  - Deduplicación determinística mediante `ROW_NUMBER() OVER (PARTITION BY ...)`.
  - Valores nulos categóricos resueltos con `COALESCE(..., 'No Especificado')`.
- **Scripts separados por capa:**
  - `sql/01_schemas_raw.sql`
  - `sql/02_etl_analytics.sql`
  - `sql/03_views_bi.sql`
  - `sql/04_kpis_negocio.sql`

## 4. Reglas Matemáticas y Definiciones de KPIs

Las fórmulas son únicas y deben cuadrar exactamente al centavo entre SQL, Power BI y Excel:

| Métrica | Fórmula / Regla |
| :--- | :--- |
| **Coherencia crédito-pago** | Si `estado = 'Cancelado'`, `total_recuperado = monto_otorgado`. Si `estado` es `Vigente` o `Vencido`, `0 <= total_recuperado < monto_otorgado`. |
| **Saldo Pendiente** | `GREATEST(0, monto_otorgado - total_recuperado)` |
| **Tramos de Morosidad** | `Al día` (`dias_mora = 0`), `1-30 días` (`1..30`), `31-90 días` (`31..90`), `+90 días` (`> 90`). |
| **Cartera Activa** | Suma de `saldo_pendiente` donde `estado IN ('Vigente', 'Vencido')`. |
| **Cartera en Mora (PAR > 0)** | Suma de `saldo_pendiente` donde `dias_mora > 0` y `estado IN ('Vigente', 'Vencido')`. |
| **Cartera en Riesgo (PAR > 30)** | Suma de `saldo_pendiente` donde `dias_mora > 30` y `estado IN ('Vigente', 'Vencido')`. |
| **% Morosidad (PAR > 0)** | `Cartera en Mora / NULLIF(Cartera Activa, 0) * 100` |
| **% Morosidad > 30 (PAR > 30)** | `Cartera en Riesgo / NULLIF(Cartera Activa, 0) * 100` |
| **% Tasa de Recuperación** | `Total Recuperado / NULLIF(Total Colocado, 0) * 100` |

- **División segura obligatoria:** siempre usar `NULLIF(denominador, 0)` en SQL y `DIVIDE(numerador, denominador, 0)` en DAX.

## 5. Convenciones de Power BI y Excel

- **Modelo Estrella:** `dim_clientes` (1) -> `fact_creditos` (*), `fact_creditos` (1) -> `fact_recuperaciones` (*), más una tabla `Dim_Calendario` generada en DAX.
- **Single Source of Truth:** Power BI y Excel consumen el esquema `analytics` (no la capa `raw`).
- **Tests automatizados:** toda regla financiera y de limpieza debe estar cubierta en `tests/test_invariants.py`.
