-- ============================================================================
-- 01_schema.sql
-- Definición de tablas staging (raw) y tablas limpias (producción BI)
-- Base de datos: PostgreSQL (Neon)
-- ============================================================================

-- Limpieza previa si se re-ejecuta el script
DROP VIEW IF EXISTS vw_recuperaciones_detalle CASCADE;
DROP VIEW IF EXISTS vw_cartera_creditos CASCADE;
DROP TABLE IF EXISTS recuperaciones CASCADE;
DROP TABLE IF EXISTS creditos CASCADE;
DROP TABLE IF EXISTS clientes CASCADE;
DROP TABLE IF EXISTS stg_recuperaciones CASCADE;
DROP TABLE IF EXISTS stg_creditos CASCADE;
DROP TABLE IF EXISTS stg_clientes CASCADE;

-- ============================================================================
-- 1. TABLAS STAGING (Ingesta cruda desde CSV sin fallos de tipo)
-- ============================================================================

CREATE TABLE stg_clientes (
    cliente_id          TEXT,
    nombre_completo     TEXT,
    documento_identidad TEXT,
    region              TEXT,
    sector_economico    TEXT,
    fecha_registro      TEXT
);

CREATE TABLE stg_creditos (
    credito_id          TEXT,
    cliente_id          TEXT,
    fecha_desembolso    TEXT,
    fecha_vencimiento   TEXT,
    monto_desembolsado  TEXT,
    tasa_interes_anual  TEXT,
    plazo_meses         TEXT,
    dias_mora           TEXT,
    estado_credito      TEXT
);

CREATE TABLE stg_recuperaciones (
    recuperacion_id     TEXT,
    credito_id          TEXT,
    fecha_pago          TEXT,
    monto_recuperado    TEXT,
    canal_pago          TEXT
);

-- ============================================================================
-- 2. TABLAS PRODUCCIÓN (Modelo relacional normalizado para BI)
-- ============================================================================

CREATE TABLE clientes (
    cliente_id          VARCHAR(20) PRIMARY KEY,
    nombre_completo     VARCHAR(150) NOT NULL,
    documento_identidad VARCHAR(15) NOT NULL,
    region              VARCHAR(60) NOT NULL,
    sector_economico    VARCHAR(40) NOT NULL,
    fecha_registro      DATE NOT NULL
);

CREATE TABLE creditos (
    credito_id          VARCHAR(20) PRIMARY KEY,
    cliente_id          VARCHAR(20) NOT NULL REFERENCES clientes(cliente_id),
    fecha_desembolso    DATE NOT NULL,
    fecha_vencimiento   DATE NOT NULL,
    monto_desembolsado  NUMERIC(12, 2) NOT NULL CHECK (monto_desembolsado > 0),
    tasa_interes_anual  NUMERIC(5, 2) NOT NULL CHECK (tasa_interes_anual > 0),
    plazo_meses         INTEGER NOT NULL CHECK (plazo_meses > 0),
    dias_mora           INTEGER NOT NULL DEFAULT 0 CHECK (dias_mora >= 0),
    estado_credito      VARCHAR(20) NOT NULL
);

CREATE TABLE recuperaciones (
    recuperacion_id     VARCHAR(20) PRIMARY KEY,
    credito_id          VARCHAR(20) NOT NULL REFERENCES creditos(credito_id),
    fecha_pago          DATE NOT NULL,
    monto_recuperado    NUMERIC(12, 2) NOT NULL CHECK (monto_recuperado > 0),
    canal_pago          VARCHAR(30) NOT NULL
);

-- Índices para acelerar joins y filtros en Power BI / consultas analíticas
CREATE INDEX idx_clientes_region_sector ON clientes(region, sector_economico);
CREATE INDEX idx_creditos_cliente ON creditos(cliente_id);
CREATE INDEX idx_creditos_fecha_desembolso ON creditos(fecha_desembolso);
CREATE INDEX idx_creditos_dias_mora ON creditos(dias_mora);
CREATE INDEX idx_recuperaciones_credito ON recuperaciones(credito_id);
CREATE INDEX idx_recuperaciones_fecha_pago ON recuperaciones(fecha_pago);
