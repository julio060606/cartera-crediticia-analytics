-- ============================================================================
-- 02_etl_limpieza.sql
-- Limpieza, normalización y deduplicación de datos desde staging hacia
-- tablas finales + creación de vistas analíticas listas para Power BI.
-- ============================================================================

-- Función auxiliar para parsear fechas en múltiples formatos heterogéneos
CREATE OR REPLACE FUNCTION fn_parse_fecha_segura(fecha_raw TEXT)
RETURNS DATE AS $$
DECLARE
    v_limpio TEXT;
BEGIN
    v_limpio := TRIM(fecha_raw);
    IF v_limpio IS NULL OR v_limpio = '' OR UPPER(v_limpio) = 'N/A' THEN
        RETURN NULL;
    END IF;

    IF v_limpio ~ '^\d{4}-\d{2}-\d{2}$' THEN
        RETURN TO_DATE(v_limpio, 'YYYY-MM-DD');
    ELSIF v_limpio ~ '^\d{2}/\d{2}/\d{4}$' THEN
        RETURN TO_DATE(v_limpio, 'DD/MM/YYYY');
    ELSIF v_limpio ~ '^\d{2}-\d{2}-\d{4}$' THEN
        RETURN TO_DATE(v_limpio, 'DD-MM-YYYY');
    ELSIF v_limpio ~ '^\d{4}/\d{2}/\d{2}$' THEN
        RETURN TO_DATE(v_limpio, 'YYYY/MM/DD');
    ELSE
        RETURN NULL;
    END IF;
END;
$$ LANGUAGE plpgsql IMMUTABLE;

-- Idempotencia: limpiar tablas destino antes de recargar
TRUNCATE TABLE recuperaciones, creditos, clientes CASCADE;

-- ============================================================================
-- 1. CARGA LIMPIA DE CLIENTES (Deduplicación + Trim + Initcap + Nulos)
-- ============================================================================
WITH clientes_limpios AS (
    SELECT
        UPPER(TRIM(cliente_id)) AS cliente_id,
        INITCAP(REGEXP_REPLACE(TRIM(nombre_completo), '\s+', ' ', 'g')) AS nombre_completo,
        TRIM(documento_identidad) AS documento_identidad,
        COALESCE(
            NULLIF(INITCAP(REGEXP_REPLACE(TRIM(NULLIF(UPPER(TRIM(region)), 'N/A')), '\s+', ' ', 'g')), ''),
            'No Especificado'
        ) AS region,
        COALESCE(
            NULLIF(INITCAP(REGEXP_REPLACE(TRIM(NULLIF(UPPER(TRIM(sector_economico)), 'N/A')), '\s+', ' ', 'g')), ''),
            'No Especificado'
        ) AS sector_economico,
        fn_parse_fecha_segura(fecha_registro) AS fecha_registro,
        ROW_NUMBER() OVER (
            PARTITION BY UPPER(TRIM(cliente_id))
            ORDER BY fn_parse_fecha_segura(fecha_registro) DESC NULLS LAST
        ) AS rn
    FROM stg_clientes
    WHERE TRIM(cliente_id) <> ''
)
INSERT INTO clientes (
    cliente_id, nombre_completo, documento_identidad, region, sector_economico, fecha_registro
)
SELECT
    cliente_id, nombre_completo, documento_identidad, region, sector_economico, fecha_registro
FROM clientes_limpios
WHERE rn = 1
  AND fecha_registro IS NOT NULL;

-- ============================================================================
-- 2. CARGA LIMPIA DE CRÉDITOS (Limpieza de moneda, mora negativa y duplicados)
-- ============================================================================
WITH creditos_limpios AS (
    SELECT
        UPPER(TRIM(credito_id)) AS credito_id,
        UPPER(TRIM(cliente_id)) AS cliente_id,
        fn_parse_fecha_segura(fecha_desembolso) AS fecha_desembolso,
        fn_parse_fecha_segura(fecha_vencimiento) AS fecha_vencimiento,
        REGEXP_REPLACE(TRIM(monto_desembolsado), '[^0-9.]', '', 'g')::NUMERIC(12, 2) AS monto_desembolsado,
        TRIM(tasa_interes_anual)::NUMERIC(5, 2) AS tasa_interes_anual,
        TRIM(plazo_meses)::INTEGER AS plazo_meses,
        GREATEST(COALESCE(NULLIF(TRIM(dias_mora), '')::INTEGER, 0), 0) AS dias_mora,
        INITCAP(REGEXP_REPLACE(TRIM(estado_credito), '\s+', ' ', 'g')) AS estado_credito,
        ROW_NUMBER() OVER (
            PARTITION BY UPPER(TRIM(credito_id))
            ORDER BY fn_parse_fecha_segura(fecha_desembolso) DESC NULLS LAST
        ) AS rn
    FROM stg_creditos
    WHERE TRIM(credito_id) <> ''
)
INSERT INTO creditos (
    credito_id, cliente_id, fecha_desembolso, fecha_vencimiento,
    monto_desembolsado, tasa_interes_anual, plazo_meses, dias_mora, estado_credito
)
SELECT
    cl.credito_id, cl.cliente_id, cl.fecha_desembolso, cl.fecha_vencimiento,
    cl.monto_desembolsado, cl.tasa_interes_anual, cl.plazo_meses, cl.dias_mora, cl.estado_credito
FROM creditos_limpios cl
INNER JOIN clientes c ON c.cliente_id = cl.cliente_id
WHERE cl.rn = 1
  AND cl.fecha_desembolso IS NOT NULL
  AND cl.fecha_vencimiento IS NOT NULL;

-- ============================================================================
-- 3. CARGA LIMPIA DE RECUPERACIONES
-- ============================================================================
WITH recuperaciones_limpias AS (
    SELECT
        UPPER(TRIM(recuperacion_id)) AS recuperacion_id,
        UPPER(TRIM(credito_id)) AS credito_id,
        fn_parse_fecha_segura(fecha_pago) AS fecha_pago,
        REGEXP_REPLACE(TRIM(monto_recuperado), '[^0-9.]', '', 'g')::NUMERIC(12, 2) AS monto_recuperado,
        COALESCE(
            NULLIF(INITCAP(REGEXP_REPLACE(TRIM(NULLIF(UPPER(TRIM(canal_pago)), 'N/A')), '\s+', ' ', 'g')), ''),
            'No Especificado'
        ) AS canal_pago,
        ROW_NUMBER() OVER (
            PARTITION BY UPPER(TRIM(recuperacion_id))
            ORDER BY fn_parse_fecha_segura(fecha_pago) DESC NULLS LAST
        ) AS rn
    FROM stg_recuperaciones
    WHERE TRIM(recuperacion_id) <> ''
)
INSERT INTO recuperaciones (
    recuperacion_id, credito_id, fecha_pago, monto_recuperado, canal_pago
)
SELECT
    rl.recuperacion_id, rl.credito_id, rl.fecha_pago, rl.monto_recuperado, rl.canal_pago
FROM recuperaciones_limpias rl
INNER JOIN creditos cr ON cr.credito_id = rl.credito_id
WHERE rl.rn = 1
  AND rl.fecha_pago IS NOT NULL;

-- ============================================================================
-- 4. VISTAS ANALÍTICAS PARA POWER BI Y EXCEL
-- ============================================================================

-- Vista consolidada a nivel de crédito (ideal para KPIs de colocación y mora)
CREATE OR REPLACE VIEW vw_cartera_creditos AS
WITH rec_por_credito AS (
    SELECT
        credito_id,
        COALESCE(SUM(monto_recuperado), 0)::NUMERIC(12, 2) AS monto_recuperado_total,
        COUNT(*) AS cantidad_pagos,
        MAX(fecha_pago) AS ultima_fecha_pago
    FROM recuperaciones
    GROUP BY credito_id
)
SELECT
    cr.credito_id,
    cr.cliente_id,
    cl.nombre_completo,
    cl.region,
    cl.sector_economico,
    cr.fecha_desembolso,
    cr.fecha_vencimiento,
    DATE_TRUNC('month', cr.fecha_desembolso)::DATE AS mes_desembolso,
    cr.monto_desembolsado,
    COALESCE(r.monto_recuperado_total, 0) AS monto_recuperado_total,
    GREATEST(cr.monto_desembolsado - COALESCE(r.monto_recuperado_total, 0), 0)::NUMERIC(12, 2) AS saldo_pendiente,
    cr.tasa_interes_anual,
    cr.plazo_meses,
    cr.dias_mora,
    cr.estado_credito,
    CASE
        WHEN cr.dias_mora = 0 THEN 'Al día'
        WHEN cr.dias_mora BETWEEN 1 AND 30 THEN '1-30'
        WHEN cr.dias_mora BETWEEN 31 AND 90 THEN '31-90'
        ELSE '+90 días'
    END AS tramo_mora,
    CASE
        WHEN cr.dias_mora > 30 OR cr.estado_credito IN ('Vencido', 'Castigado') THEN TRUE
        ELSE FALSE
    END AS es_cartera_vencida,
    COALESCE(r.cantidad_pagos, 0) AS cantidad_pagos,
    r.ultima_fecha_pago
FROM creditos cr
INNER JOIN clientes cl ON cl.cliente_id = cr.cliente_id
LEFT JOIN rec_por_credito r ON r.credito_id = cr.credito_id;

-- Vista de recuperaciones enriquecida con región y sector
CREATE OR REPLACE VIEW vw_recuperaciones_detalle AS
SELECT
    r.recuperacion_id,
    r.credito_id,
    cr.cliente_id,
    cl.region,
    cl.sector_economico,
    r.fecha_pago,
    DATE_TRUNC('month', r.fecha_pago)::DATE AS mes_pago,
    r.monto_recuperado,
    r.canal_pago,
    cr.estado_credito,
    cr.dias_mora
FROM recuperaciones r
INNER JOIN creditos cr ON cr.credito_id = r.credito_id
INNER JOIN clientes cl ON cl.cliente_id = cr.cliente_id;
