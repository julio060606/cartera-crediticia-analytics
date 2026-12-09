-- =============================================================================
-- 01_schemas_raw.sql
-- Crea esquemas base y tablas de ingesta en capa `raw` (todo TEXT para evitar
-- fallos de carga ante fechas mixtas, espacios o nulos).
-- =============================================================================

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS analytics;

CREATE TABLE IF NOT EXISTS raw.clientes (
    id_cliente       TEXT,
    tipo_persona     TEXT,
    region           TEXT,
    sector_economico TEXT
);

CREATE TABLE IF NOT EXISTS raw.creditos (
    id_credito       TEXT,
    id_cliente       TEXT,
    fecha_desembolso TEXT,
    monto_otorgado   TEXT,
    plazo_meses      TEXT,
    tasa_anual       TEXT,
    estado           TEXT,
    dias_mora        TEXT
);

CREATE TABLE IF NOT EXISTS raw.recuperaciones (
    id_pago          TEXT,
    id_credito       TEXT,
    fecha_pago       TEXT,
    monto_recuperado TEXT,
    canal_pago       TEXT
);
