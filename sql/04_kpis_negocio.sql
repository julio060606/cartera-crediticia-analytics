-- =============================================================================
-- 04_kpis_negocio.sql
-- 6 consultas analiticas clave para auditoria, control de gestion y entrevistas.
-- =============================================================================

-- 1. Resumen ejecutivo global de la cartera
SELECT
    COUNT(*) AS total_creditos,
    SUM(monto_otorgado) AS total_colocado,
    SUM(total_recuperado) AS total_recuperado,
    SUM(saldo_pendiente) AS cartera_activa,
    ROUND(SUM(total_recuperado) / NULLIF(SUM(monto_otorgado), 0) * 100, 2) AS tasa_recuperacion_pct,
    ROUND(
        SUM(CASE WHEN dias_mora > 0 THEN saldo_pendiente ELSE 0 END)
        / NULLIF(SUM(saldo_pendiente), 0) * 100, 2
    ) AS par_mayor_0_pct,
    ROUND(
        SUM(CASE WHEN dias_mora > 30 THEN saldo_pendiente ELSE 0 END)
        / NULLIF(SUM(saldo_pendiente), 0) * 100, 2
    ) AS par_mayor_30_pct
FROM analytics.vw_resumen_cartera;

-- 2. Distribucion de cartera por tramos de morosidad
SELECT
    tramo_mora,
    COUNT(*) AS cantidad_creditos,
    SUM(saldo_pendiente) AS saldo_pendiente,
    ROUND(
        SUM(saldo_pendiente) / NULLIF(SUM(SUM(saldo_pendiente)) OVER (), 0) * 100, 2
    ) AS participacion_saldo_pct
FROM analytics.vw_resumen_cartera
WHERE estado IN ('Vigente', 'Vencido')
GROUP BY tramo_mora
ORDER BY
    CASE tramo_mora
        WHEN 'Al dia' THEN 1
        WHEN '1-30 dias' THEN 2
        WHEN '31-90 dias' THEN 3
        ELSE 4
    END;

-- 3. Ranking de regiones por cartera en riesgo (PAR > 30) y tasa de recuperacion
SELECT
    region,
    COUNT(*) AS creditos,
    SUM(monto_otorgado) AS colocado,
    SUM(total_recuperado) AS recuperado,
    ROUND(SUM(total_recuperado) / NULLIF(SUM(monto_otorgado), 0) * 100, 2) AS tasa_recuperacion_pct,
    SUM(CASE WHEN dias_mora > 30 THEN saldo_pendiente ELSE 0 END) AS saldo_par_30,
    ROUND(
        SUM(CASE WHEN dias_mora > 30 THEN saldo_pendiente ELSE 0 END)
        / NULLIF(SUM(saldo_pendiente), 0) * 100, 2
    ) AS par_30_pct
FROM analytics.vw_resumen_cartera
GROUP BY region
ORDER BY par_30_pct DESC;

-- 4. Desempeno por sector economico
SELECT
    sector_economico,
    COUNT(*) AS creditos,
    SUM(monto_otorgado) AS colocado,
    SUM(saldo_pendiente) AS saldo_pendiente,
    ROUND(SUM(total_recuperado) / NULLIF(SUM(monto_otorgado), 0) * 100, 2) AS tasa_recuperacion_pct
FROM analytics.vw_resumen_cartera
GROUP BY sector_economico
ORDER BY colocado DESC;

-- 5. Evolucion mensual: desembolsos vs. recuperaciones
SELECT
    TO_CHAR(mes, 'YYYY-MM') AS periodo,
    creditos_otorgados,
    total_desembolsado,
    pagos_recibidos,
    total_recuperado,
    ROUND(total_recuperado / NULLIF(total_desembolsado, 0) * 100, 2) AS ratio_rec_vs_desemb_pct
FROM analytics.vw_flujo_mensual
ORDER BY mes;

-- 6. Efectividad por canal de recuperacion
SELECT
    canal_pago,
    COUNT(*) AS cantidad_pagos,
    SUM(monto_recuperado) AS monto_total,
    ROUND(AVG(monto_recuperado), 2) AS ticket_promedio
FROM analytics.fact_recuperaciones
GROUP BY canal_pago
ORDER BY monto_total DESC;
