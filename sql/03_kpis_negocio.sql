-- ============================================================================
-- 03_kpis_negocio.sql
-- 6 consultas analíticas de negocio sobre la cartera de microcréditos en Perú.
-- Utiliza JOIN, GROUP BY, CASE WHEN y CTEs sobre tablas limpias.
-- ============================================================================

-- ============================================================================
-- KPI 1: Resumen ejecutivo de cartera (Colocado, Recuperado, Vencida, % Mora)
-- ============================================================================
WITH rec_totales AS (
    SELECT
        credito_id,
        SUM(monto_recuperado) AS total_pagado
    FROM recuperaciones
    GROUP BY credito_id
)
SELECT
    COUNT(c.credito_id) AS total_creditos,
    ROUND(SUM(c.monto_desembolsado), 2) AS total_colocado_pen,
    ROUND(COALESCE(SUM(r.total_pagado), 0), 2) AS total_recuperado_pen,
    ROUND(SUM(
        CASE
            WHEN c.dias_mora > 30 OR c.estado_credito IN ('Vencido', 'Castigado')
            THEN GREATEST(c.monto_desembolsado - COALESCE(r.total_pagado, 0), 0)
            ELSE 0
        END
    ), 2) AS cartera_vencida_pen,
    ROUND(
        100.0 * SUM(
            CASE
                WHEN c.dias_mora > 30 OR c.estado_credito IN ('Vencido', 'Castigado')
                THEN GREATEST(c.monto_desembolsado - COALESCE(r.total_pagado, 0), 0)
                ELSE 0
            END
        ) / NULLIF(SUM(c.monto_desembolsado), 0),
        2
    ) AS pct_morosidad,
    ROUND(
        100.0 * COALESCE(SUM(r.total_pagado), 0) / NULLIF(SUM(c.monto_desembolsado), 0),
        2
    ) AS pct_tasa_recuperacion
FROM creditos c
LEFT JOIN rec_totales r ON r.credito_id = c.credito_id;

-- ============================================================================
-- KPI 2: Distribución de cartera por tramo de morosidad (CASE WHEN)
-- Tramos: Al día, 1-30, 31-90, +90 días
-- ============================================================================
WITH cartera_tramos AS (
    SELECT
        c.credito_id,
        c.monto_desembolsado,
        CASE
            WHEN c.dias_mora = 0 THEN 'Al día'
            WHEN c.dias_mora BETWEEN 1 AND 30 THEN '1-30'
            WHEN c.dias_mora BETWEEN 31 AND 90 THEN '31-90'
            ELSE '+90 días'
        END AS tramo_mora,
        CASE
            WHEN c.dias_mora = 0 THEN 1
            WHEN c.dias_mora BETWEEN 1 AND 30 THEN 2
            WHEN c.dias_mora BETWEEN 31 AND 90 THEN 3
            ELSE 4
        END AS orden_tramo
    FROM creditos c
)
SELECT
    tramo_mora,
    COUNT(*) AS cantidad_creditos,
    ROUND(SUM(monto_desembolsado), 2) AS monto_colocado_pen,
    ROUND(100.0 * SUM(monto_desembolsado) / SUM(SUM(monto_desembolsado)) OVER (), 2) AS pct_participacion
FROM cartera_tramos
GROUP BY tramo_mora, orden_tramo
ORDER BY orden_tramo;

-- ============================================================================
-- KPI 3: Tasa de recuperación y morosidad por región y sector económico (CTE + JOIN)
-- ============================================================================
WITH base_creditos AS (
    SELECT
        cl.region,
        cl.sector_economico,
        cr.credito_id,
        cr.monto_desembolsado,
        cr.dias_mora,
        cr.estado_credito,
        COALESCE(SUM(r.monto_recuperado), 0) AS recuperado_credito
    FROM creditos cr
    INNER JOIN clientes cl ON cl.cliente_id = cr.cliente_id
    LEFT JOIN recuperaciones r ON r.credito_id = cr.credito_id
    GROUP BY cl.region, cl.sector_economico, cr.credito_id, cr.monto_desembolsado, cr.dias_mora, cr.estado_credito
)
SELECT
    region,
    sector_economico,
    COUNT(*) AS total_creditos,
    ROUND(SUM(monto_desembolsado), 2) AS total_colocado_pen,
    ROUND(SUM(recuperado_credito), 2) AS total_recuperado_pen,
    ROUND(100.0 * SUM(recuperado_credito) / NULLIF(SUM(monto_desembolsado), 0), 2) AS pct_tasa_recuperacion,
    ROUND(
        100.0 * SUM(
            CASE
                WHEN dias_mora > 30 OR estado_credito IN ('Vencido', 'Castigado')
                THEN GREATEST(monto_desembolsado - recuperado_credito, 0)
                ELSE 0
            END
        ) / NULLIF(SUM(monto_desembolsado), 0),
        2
    ) AS pct_morosidad
FROM base_creditos
GROUP BY region, sector_economico
ORDER BY total_colocado_pen DESC;

-- ============================================================================
-- KPI 4: Evolución mensual — Desembolso vs. Recuperación (CTEs + FULL OUTER JOIN)
-- ============================================================================
WITH desembolsos_mes AS (
    SELECT
        DATE_TRUNC('month', fecha_desembolso)::DATE AS mes,
        COUNT(*) AS creditos_desembolsados,
        SUM(monto_desembolsado) AS monto_desembolsado
    FROM creditos
    GROUP BY 1
),
recuperaciones_mes AS (
    SELECT
        DATE_TRUNC('month', fecha_pago)::DATE AS mes,
        COUNT(*) AS pagos_recibidos,
        SUM(monto_recuperado) AS monto_recuperado
    FROM recuperaciones
    GROUP BY 1
)
SELECT
    COALESCE(d.mes, r.mes) AS mes,
    COALESCE(d.creditos_desembolsados, 0) AS creditos_desembolsados,
    ROUND(COALESCE(d.monto_desembolsado, 0), 2) AS monto_desembolsado_pen,
    COALESCE(r.pagos_recibidos, 0) AS pagos_recibidos,
    ROUND(COALESCE(r.monto_recuperado, 0), 2) AS monto_recuperado_pen,
    ROUND(COALESCE(r.monto_recuperado, 0) - COALESCE(d.monto_desembolsado, 0), 2) AS flujo_neto_pen
FROM desembolsos_mes d
FULL OUTER JOIN recuperaciones_mes r ON d.mes = r.mes
ORDER BY mes;

-- ============================================================================
-- KPI 5: Top 5 regiones con mayor cartera vencida sobre el promedio regional
-- (CTE + HAVING + COUNT(DISTINCT ...) + Subconsulta)
-- ============================================================================
WITH saldo_por_credito AS (
    SELECT
        cl.region,
        cr.credito_id,
        cr.monto_desembolsado,
        GREATEST(cr.monto_desembolsado - COALESCE(SUM(r.monto_recuperado), 0), 0) AS saldo_pendiente,
        CASE
            WHEN cr.dias_mora > 30 OR cr.estado_credito IN ('Vencido', 'Castigado') THEN TRUE
            ELSE FALSE
        END AS es_vencida
    FROM creditos cr
    INNER JOIN clientes cl ON cl.cliente_id = cr.cliente_id
    LEFT JOIN recuperaciones r ON r.credito_id = cr.credito_id
    GROUP BY cl.region, cr.credito_id, cr.monto_desembolsado, cr.dias_mora, cr.estado_credito
),
mora_regional AS (
    SELECT
        region,
        COUNT(DISTINCT credito_id) AS total_creditos_region,
        COUNT(*) FILTER (WHERE es_vencida) AS creditos_vencidos,
        ROUND(SUM(monto_desembolsado), 2) AS total_colocado_pen,
        ROUND(COALESCE(SUM(saldo_pendiente) FILTER (WHERE es_vencida), 0), 2) AS cartera_vencida_pen
    FROM saldo_por_credito
    GROUP BY region
    HAVING COUNT(DISTINCT credito_id) >= 15
)
SELECT
    region,
    total_creditos_region,
    creditos_vencidos,
    total_colocado_pen,
    cartera_vencida_pen,
    ROUND(100.0 * cartera_vencida_pen / NULLIF(total_colocado_pen, 0), 2) AS pct_morosidad_regional
FROM mora_regional
WHERE cartera_vencida_pen > (
    SELECT AVG(cartera_vencida_pen) FROM mora_regional
)
ORDER BY cartera_vencida_pen DESC
LIMIT 5;

-- ============================================================================
-- KPI 6: Efectividad de cobranza por canal de pago
-- ============================================================================
SELECT
    canal_pago,
    COUNT(*) AS total_transacciones,
    COUNT(DISTINCT credito_id) AS creditos_atendidos,
    ROUND(SUM(monto_recuperado), 2) AS monto_total_recuperado_pen,
    ROUND(AVG(monto_recuperado), 2) AS ticket_promedio_pen,
    ROUND(100.0 * SUM(monto_recuperado) / SUM(SUM(monto_recuperado)) OVER (), 2) AS pct_participacion
FROM recuperaciones
GROUP BY canal_pago
ORDER BY monto_total_recuperado_pen DESC;
