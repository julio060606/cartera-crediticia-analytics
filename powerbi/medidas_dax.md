# Guía de Power BI Desktop y Medidas DAX

## 1. Conexión a Neon (PostgreSQL)

1. Abrir **Power BI Desktop** -> **Obtener datos** -> **Base de datos PostgreSQL**.
2. Ingresar el **Servidor** (host de tu proyecto en Neon, ej. `ep-xxxx.us-east-2.aws.neon.tech`) y la **Base de datos** (`neondb` o el nombre de tu BD).
3. Seleccionar modo **Importar** y credenciales de base de datos de Neon.
4. Cargar las tablas del esquema `analytics`:
   - `analytics.dim_clientes`
   - `analytics.fact_creditos`
   - `analytics.fact_recuperaciones`
   - *(Opcional para validación rápida)* `analytics.vw_resumen_cartera`

## 2. Modelo Estrella (Vista de Modelo)

Verificar las siguientes relaciones (`1 a muchos`, dirección de filtro único):

- `dim_clientes[id_cliente]` (1) ---> `fact_creditos[id_cliente]` (*)
- `fact_creditos[id_credito]` (1) ---> `fact_recuperaciones[id_credito]` (*)
- `Dim_Calendario[Fecha]` (1) ---> `fact_creditos[fecha_desembolso]` (*) *(relación activa)*
- `Dim_Calendario[Fecha]` (1) ---> `fact_recuperaciones[fecha_pago]` (*) *(relación inactiva, usada con `USERELATIONSHIP`)*

### Tabla Calendario (DAX)

Crear una nueva tabla en **Modelado -> Nueva tabla**:

```dax
Dim_Calendario =
ADDCOLUMNS (
    CALENDAR ( DATE ( 2024, 1, 1 ), DATE ( 2026, 12, 31 ) ),
    "Año", YEAR ( [Date] ),
    "MesNum", MONTH ( [Date] ),
    "Mes", FORMAT ( [Date], "mmm", "es-PE" ),
    "AñoMes", FORMAT ( [Date], "YYYY-MM" )
)
```

> Marcar `Dim_Calendario` como tabla de fechas usando la columna `[Date]`, y ordenar `[Mes]` por `[MesNum]`.

## 3. Medidas DAX (Crear tabla vacía `_Medidas`)

```dax
Total Colocado =
SUM ( fact_creditos[monto_otorgado] )
```

```dax
Total Recuperado =
SUM ( fact_recuperaciones[monto_recuperado] )
```

```dax
Total Recuperado por Fecha Pago =
CALCULATE (
    [Total Recuperado],
    USERELATIONSHIP ( Dim_Calendario[Date], fact_recuperaciones[fecha_pago] )
)
```

```dax
Saldo Pendiente =
SUMX (
    fact_creditos,
    VAR _rec =
        CALCULATE ( SUM ( fact_recuperaciones[monto_recuperado] ) )
    RETURN
        MAX ( 0, fact_creditos[monto_otorgado] - _rec )
)
```

```dax
Cartera Activa =
CALCULATE (
    [Saldo Pendiente],
    fact_creditos[estado] IN { "Vigente", "Vencido" }
)
```

```dax
Cartera en Mora =
CALCULATE (
    [Saldo Pendiente],
    fact_creditos[estado] IN { "Vigente", "Vencido" },
    fact_creditos[dias_mora] > 0
)
```

```dax
Cartera PAR 30 =
CALCULATE (
    [Saldo Pendiente],
    fact_creditos[estado] IN { "Vigente", "Vencido" },
    fact_creditos[dias_mora] > 30
)
```

```dax
% Morosidad (PAR > 0) =
DIVIDE ( [Cartera en Mora], [Cartera Activa], 0 )
```

```dax
% Morosidad (PAR > 30) =
DIVIDE ( [Cartera PAR 30], [Cartera Activa], 0 )
```

```dax
% Tasa Recuperacion =
DIVIDE ( [Total Recuperado], [Total Colocado], 0 )
```

```dax
Cantidad Creditos =
COUNTROWS ( fact_creditos )
```

## 4. Diseño Recomendado del Dashboard (1 Página Ejecutiva)

- **Fila superior (4 tarjetas KPI):** `Total Colocado`, `Total Recuperado`, `% Tasa Recuperacion`, `% Morosidad (PAR > 30)`.
- **Panel izquierdo superior (Líneas):** Evolución mensual de `Total Colocado` vs. `Total Recuperado por Fecha Pago` (`Dim_Calendario[AñoMes]`).
- **Panel derecho superior (Barras horizontales):** `Cartera en Mora` y `% Morosidad (PAR > 30)` por `dim_clientes[region]`.
- **Panel inferior izquierdo (Columnas):** Distribución de `Cantidad Creditos` y `Saldo Pendiente` por `fact_creditos[tramo_mora]`.
- **Panel inferior derecho (Matriz/Tabla):** Resumen por `dim_clientes[sector_economico]` mostrando `Total Colocado`, `Total Recuperado`, `% Tasa Recuperacion` y `% Morosidad (PAR > 30)`.
- **Segmentadores (arriba o barra lateral):** `Año`, `region`, `sector_economico`, `estado`.
