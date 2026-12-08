# Credit Portfolio BI Analytics — Microcréditos y Morosidad en Perú

Proyecto de Inteligencia de Negocios end-to-end orientado al monitoreo de cartera de microcréditos, control de morosidad y efectividad de cobranza en Perú (sectores **Comercio**, **Servicios**, **Agricultura** y **Manufactura**).

---

## 1. Problema de Negocio

En entidades microfinancieras, el crecimiento de las colocaciones sin control oportuno de la mora erosiona la rentabilidad. Este proyecto responde a preguntas clave de gestión:

- ¿Cuál es el nivel real de **Total Colocado**, **Total Recuperado**, **Cartera Vencida** y **% Morosidad**?
- ¿Cómo se distribuye el riesgo por tramos de atraso (**Al día**, **1-30**, **31-90**, **+90 días**)?
- ¿Qué regiones y sectores económicos presentan mayor deterioro de cartera y menor tasa de recuperación?
- ¿Cómo evoluciona mensualmente el flujo de desembolsos frente a las recuperaciones y qué canales de pago concentran la cobranza?

---

## 2. Arquitectura y Stack

```text
data/raw/*.csv (datos sucios simulados)
       │
       ├──► PostgreSQL (Neon)
       │       ├── 01_schema.sql        (Staging + Tablas normalizadas PK/FK)
       │       ├── 02_etl_limpieza.sql  (Limpieza, deduplicación y vistas BI)
       │       └── 03_kpis_negocio.sql  (6 consultas analíticas de negocio)
       │              │
       │              ▼
       │       Power BI Desktop (DAX + Dashboard ejecutivo de 1 página)
       │
       └──► excel/build_excel.py ──► data/clean/*.csv + cartera_microcreditos_base.xlsx
                                           └──► Excel Web (Tablas dinámicas y seguimiento)
```

- **Python**: Generación de dataset sintético realista (~1,840 registros crudos con errores intencionales para ETL) y construcción del libro Excel base.
- **PostgreSQL (Neon)**: Almacenamiento en la nube, limpieza SQL (staging -> producción) y vistas analíticas.
- **Power BI Desktop**: Modelado relacional, medidas DAX y visualización ejecutiva.
- **Excel Web**: Seguimiento operativo con fórmulas dinámicas y tablas preparadas para tablas dinámicas.

---

## 3. Estructura del Repositorio

```text
credit-portfolio-bi-analytics/
├── data/
│   ├── raw/                     # CSVs crudos con errores intencionales
│   └── clean/                   # CSVs normalizados y deduplicados
├── docs/                        # Capturas del dashboard y evidencias
├── excel/
│   ├── build_excel.py           # Exporta CSVs limpios y genera el .xlsx
│   └── cartera_microcreditos_base.xlsx
├── powerbi/
│   └── medidas_dax.md           # Modelo, medidas DAX y guía visual
├── scripts/
│   └── generate_data.py         # Generador de dataset sintético Perú
├── sql/
│   ├── 01_schema.sql            # Tablas staging, producción e índices
│   ├── 02_etl_limpieza.sql      # Limpieza ETL y vistas vw_cartera_creditos / vw_recuperaciones_detalle
│   └── 03_kpis_negocio.sql      # 6 consultas KPI (JOIN, GROUP BY, CASE WHEN, CTE)
├── .gitignore
└── README.md
```

---

## 4. Cómo Ejecutarlo

### Paso 1: Generar datos crudos (opcional, ya incluidos en `data/raw/`)
```bash
python scripts/generate_data.py
```

### Paso 2: Regenerar CSVs limpios y libro Excel (opcional, ya generado)
```bash
pip install openpyxl
python excel/build_excel.py
```

### Paso 3: Cargar y limpiar en PostgreSQL (Neon)
1. Ejecuta `sql/01_schema.sql` en tu base de datos Neon.
2. Importa los CSVs de `data/raw/` en `stg_clientes`, `stg_creditos` y `stg_recuperaciones` (vía `psql \copy` o Neon SQL Editor / importador).
3. Ejecuta `sql/02_etl_limpieza.sql` para poblar las tablas limpias y crear las vistas BI.
4. Ejecuta `sql/03_kpis_negocio.sql` para validar los 6 indicadores clave.

### Paso 4: Conectar Power BI Desktop
Sigue las instrucciones de [powerbi/medidas_dax.md](powerbi/medidas_dax.md) para configurar relaciones, crear las 5 medidas DAX y armar el dashboard de 1 página.

---

## 5. Capturas del Dashboard

> Guarda tus capturas en `docs/` y actualiza los enlaces cuando publiques tu tablero:

### Dashboard Ejecutivo — Power BI Desktop
![Dashboard Power BI](docs/dashboard_powerbi.png)

### Seguimiento Operativo — Excel Web
![Tabla Dinámica Excel Web](docs/seguimiento_excel_web.png)
