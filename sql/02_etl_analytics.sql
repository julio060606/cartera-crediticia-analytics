-- =============================================================================
-- 02_etl_analytics.sql
-- Limpieza, normalizacion, deduplicacion y carga idempotente hacia `analytics`.
-- Prohibido usar FLOAT para dinero: todos los montos usan NUMERIC(12,2).
-- =============================================================================

DROP VIEW IF EXISTS analytics.vw_flujo_mensual;
DROP VIEW IF EXISTS analytics.vw_resumen_cartera;

DROP TABLE IF EXISTS analytics.fact_recuperaciones;
DROP TABLE IF EXISTS analytics.fact_creditos;
DROP TABLE IF EXISTS analytics.dim_clientes;

CREATE TABLE analytics.dim_clientes (
    id_cliente       VARCHAR(20) PRIMARY KEY,
    tipo_persona     VARCHAR(50) NOT NULL,
    region           VARCHAR(60) NOT NULL,
    sector_economico VARCHAR(60) NOT NULL
);

CREATE TABLE analytics.fact_creditos (
    id_credito       VARCHAR(20) PRIMARY KEY,
    id_cliente       VARCHAR(20) NOT NULL REFERENCES analytics.dim_clientes(id_cliente),
    fecha_desembolso DATE NOT NULL,
    monto_otorgado   NUMERIC(12,2) NOT NULL CHECK (monto_otorgado > 0),
    plazo_meses      INTEGER NOT NULL CHECK (plazo_meses > 0),
    tasa_anual       NUMERIC(5,2) NOT NULL CHECK (tasa_anual >= 0),
    estado           VARCHAR(20) NOT NULL CHECK (estado IN ('Vigente', 'Vencido', 'Cancelado')),
    dias_mora        INTEGER NOT NULL CHECK (dias_mora >= 0),
    tramo_mora       VARCHAR(20) NOT NULL
);

CREATE TABLE analytics.fact_recuperaciones (
    id_pago          VARCHAR(20) PRIMARY KEY,
    id_credito       VARCHAR(20) NOT NULL REFERENCES analytics.fact_creditos(id_credito),
    fecha_pago       DATE NOT NULL,
    monto_recuperado NUMERIC(12,2) NOT NULL CHECK (monto_recuperado > 0),
    canal_pago       VARCHAR(50) NOT NULL
);

-- 1. Cargar dim_clientes (deduplicacion + TRIM + INITCAP + COALESCE)
WITH dedup_clientes AS (
    SELECT
        TRIM(id_cliente) AS id_cliente,
        INITCAP(TRIM(tipo_persona)) AS tipo_persona,
        INITCAP(TRIM(region)) AS region,
        COALESCE(NULLIF(INITCAP(TRIM(sector_economico)), ''), 'No Especificado') AS sector_economico,
        ROW_NUMBER() OVER (PARTITION BY TRIM(id_cliente) ORDER BY TRIM(id_cliente)) AS rn
    FROM raw.clientes
    WHERE NULLIF(TRIM(id_cliente), '') IS NOT NULL
)
INSERT INTO analytics.dim_clientes (id_cliente, tipo_persona, region, sector_economico)
SELECT id_cliente, tipo_persona, region, sector_economico
FROM dedup_clientes
WHERE rn = 1;

-- 2. Cargar fact_creditos (parsing seguro de fechas + tramo de mora)
WITH dedup_creditos AS (
    SELECT
        TRIM(id_credito) AS id_credito,
        TRIM(id_cliente) AS id_cliente,
        CASE
            WHEN TRIM(fecha_desembolso) ~ '^\d{4}-\d{2}-\d{2}$'
                THEN TO_DATE(TRIM(fecha_desembolso), 'YYYY-MM-DD')
            WHEN TRIM(fecha_desembolso) ~ '^\d{2}/\d{2}/\d{4}$'
                THEN TO_DATE(TRIM(fecha_desembolso), 'DD/MM/YYYY')
            ELSE NULL
        END AS fecha_desembolso,
        CAST(TRIM(monto_otorgado) AS NUMERIC(12,2)) AS monto_otorgado,
        CAST(TRIM(plazo_meses) AS INTEGER) AS plazo_meses,
        CAST(TRIM(tasa_anual) AS NUMERIC(5,2)) AS tasa_anual,
        INITCAP(TRIM(estado)) AS estado,
        CAST(TRIM(dias_mora) AS INTEGER) AS dias_mora,
        ROW_NUMBER() OVER (PARTITION BY TRIM(id_credito) ORDER BY TRIM(id_credito)) AS rn
    FROM raw.creditos
    WHERE NULLIF(TRIM(id_credito), '') IS NOT NULL
)
INSERT INTO analytics.fact_creditos (
    id_credito, id_cliente, fecha_desembolso, monto_otorgado,
    plazo_meses, tasa_anual, estado, dias_mora, tramo_mora
)
SELECT
    id_credito,
    id_cliente,
    fecha_desembolso,
    monto_otorgado,
    plazo_meses,
    tasa_anual,
    estado,
    dias_mora,
    CASE
        WHEN dias_mora <= 0 THEN 'Al dia'
        WHEN dias_mora BETWEEN 1 AND 30 THEN '1-30 dias'
        WHEN dias_mora BETWEEN 31 AND 90 THEN '31-90 dias'
        ELSE '+90 dias'
    END AS tramo_mora
FROM dedup_creditos
WHERE rn = 1
  AND fecha_desembolso IS NOT NULL;

-- 3. Cargar fact_recuperaciones (deduplicacion + parsing seguro de fechas)
WITH dedup_pagos AS (
    SELECT
        TRIM(id_pago) AS id_pago,
        TRIM(id_credito) AS id_credito,
        CASE
            WHEN TRIM(fecha_pago) ~ '^\d{4}-\d{2}-\d{2}$'
                THEN TO_DATE(TRIM(fecha_pago), 'YYYY-MM-DD')
            WHEN TRIM(fecha_pago) ~ '^\d{2}/\d{2}/\d{4}$'
                THEN TO_DATE(TRIM(fecha_pago), 'DD/MM/YYYY')
            ELSE NULL
        END AS fecha_pago,
        CAST(TRIM(monto_recuperado) AS NUMERIC(12,2)) AS monto_recuperado,
        INITCAP(TRIM(canal_pago)) AS canal_pago,
        ROW_NUMBER() OVER (PARTITION BY TRIM(id_pago) ORDER BY TRIM(id_pago)) AS rn
    FROM raw.recuperaciones
    WHERE NULLIF(TRIM(id_pago), '') IS NOT NULL
)
INSERT INTO analytics.fact_recuperaciones (
    id_pago, id_credito, fecha_pago, monto_recuperado, canal_pago
)
SELECT id_pago, id_credito, fecha_pago, monto_recuperado, canal_pago
FROM dedup_pagos
WHERE rn = 1
  AND fecha_pago IS NOT NULL;

CREATE INDEX idx_creditos_cliente ON analytics.fact_creditos(id_cliente);
CREATE INDEX idx_creditos_fecha ON analytics.fact_creditos(fecha_desembolso);
CREATE INDEX idx_recuperaciones_credito ON analytics.fact_recuperaciones(id_credito);
CREATE INDEX idx_recuperaciones_fecha ON analytics.fact_recuperaciones(fecha_pago);
