-- =============================================================================
-- 03_views_bi.sql
-- Vistas analiticas consolidadas para consumo directo en Power BI y Excel.
-- =============================================================================

CREATE OR REPLACE VIEW analytics.vw_resumen_cartera AS
WITH pagos_por_credito AS (
    SELECT
        id_credito,
        COALESCE(SUM(monto_recuperado), 0.00)::NUMERIC(12,2) AS total_recuperado,
        COUNT(*) AS cantidad_pagos,
        MAX(fecha_pago) AS ultima_fecha_pago
    FROM analytics.fact_recuperaciones
    GROUP BY id_credito
)
SELECT
    cr.id_credito,
    cr.id_cliente,
    cl.tipo_persona,
    cl.region,
    cl.sector_economico,
    cr.fecha_desembolso,
    cr.monto_otorgado,
    COALESCE(p.total_recuperado, 0.00)::NUMERIC(12,2) AS total_recuperado,
    GREATEST(0.00, cr.monto_otorgado - COALESCE(p.total_recuperado, 0.00))::NUMERIC(12,2) AS saldo_pendiente,
    ROUND(
        COALESCE(p.total_recuperado, 0.00) / NULLIF(cr.monto_otorgado, 0) * 100,
        2
    ) AS pct_recuperacion,
    COALESCE(p.cantidad_pagos, 0) AS cantidad_pagos,
    p.ultima_fecha_pago,
    cr.plazo_meses,
    cr.tasa_anual,
    cr.estado,
    cr.dias_mora,
    cr.tramo_mora
FROM analytics.fact_creditos cr
INNER JOIN analytics.dim_clientes cl ON cl.id_cliente = cr.id_cliente
LEFT JOIN pagos_por_credito p ON p.id_credito = cr.id_credito;

CREATE OR REPLACE VIEW analytics.vw_flujo_mensual AS
WITH desembolsos AS (
    SELECT
        DATE_TRUNC('month', fecha_desembolso)::DATE AS mes,
        COUNT(*) AS creditos_otorgados,
        SUM(monto_otorgado)::NUMERIC(12,2) AS total_desembolsado
    FROM analytics.fact_creditos
    GROUP BY 1
),
pagos AS (
    SELECT
        DATE_TRUNC('month', fecha_pago)::DATE AS mes,
        COUNT(*) AS pagos_recibidos,
        SUM(monto_recuperado)::NUMERIC(12,2) AS total_recuperado
    FROM analytics.fact_recuperaciones
    GROUP BY 1
)
SELECT
    COALESCE(d.mes, p.mes) AS mes,
    COALESCE(d.creditos_otorgados, 0) AS creditos_otorgados,
    COALESCE(d.total_desembolsado, 0.00)::NUMERIC(12,2) AS total_desembolsado,
    COALESCE(p.pagos_recibidos, 0) AS pagos_recibidos,
    COALESCE(p.total_recuperado, 0.00)::NUMERIC(12,2) AS total_recuperado
FROM desembolsos d
FULL OUTER JOIN pagos p ON p.mes = d.mes
ORDER BY mes;
