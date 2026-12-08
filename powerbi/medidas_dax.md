# Guía de Modelado y Medidas DAX — Power BI Desktop

Esta guía define el modelo relacional, las medidas DAX exactas y el diseño de una sola página para el dashboard ejecutivo de cartera de microcréditos en Perú.

---

## 1. Modelo Relacional y Conexión a Neon (PostgreSQL)

Conecta Power BI Desktop a tu base de datos Neon usando el conector **PostgreSQL database** e importa las **tablas limpias** (o las vistas analíticas):

- `clientes` (Dimensión)
- `creditos` (Hechos de colocación y mora)
- `recuperaciones` (Hechos de cobranza)

### Relaciones entre tablas

| Tabla origen (Muchos) | Columna | Tabla destino (Uno) | Columna | Cardinalidad | Dirección filtro |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `creditos` | `cliente_id` | `clientes` | `cliente_id` | Varios a uno (`*:1`) | Única (`clientes` -> `creditos`) |
| `recuperaciones` | `credito_id` | `creditos` | `credito_id` | Varios a uno (`*:1`) | Única (`creditos` -> `recuperaciones`) |

> **Recomendación**: Crea una tabla de calendario (`Calendario = CALENDARAUTO()`) y relaciónala con `creditos[fecha_desembolso]` (relación activa) y con `recuperaciones[fecha_pago]` (relación inactiva, activada con `USERELATIONSHIP` cuando necesites analizar cobros por mes).

### Columna calculada sugerida en `creditos` (Tramo de Morosidad)

```dax
Tramo Mora =
SWITCH(
    TRUE(),
    creditos[dias_mora] = 0, "Al día",
    creditos[dias_mora] <= 30, "1-30",
    creditos[dias_mora] <= 90, "31-90",
    "+90 días"
)
```

---

## 2. Medidas DAX Exactas

Crea una tabla vacía llamada `_Medidas` (con **Especificar datos**) para organizar tus KPIs:

### `Total Colocado`
```dax
Total Colocado =
SUM(creditos[monto_desembolsado])
```
*(Formato: Moneda `S/` con 0 o 2 decimales)*

### `Total Recuperado`
```dax
Total Recuperado =
SUM(recuperaciones[monto_recuperado])
```
*(Formato: Moneda `S/` con 0 o 2 decimales)*

### `Cartera Vencida`
```dax
Cartera Vencida =
SUMX(
    FILTER(
        creditos,
        creditos[dias_mora] > 30
            || creditos[estado_credito] IN {"Vencido", "Castigado"}
    ),
    VAR RecuperadoCredito =
        CALCULATE(SUM(recuperaciones[monto_recuperado]))
    RETURN
        MAX(creditos[monto_desembolsado] - RecuperadoCredito, 0)
)
```
*(Formato: Moneda `S/` con 0 o 2 decimales)*

### `% Morosidad`
```dax
% Morosidad =
DIVIDE([Cartera Vencida], [Total Colocado], 0)
```
*(Formato: Porcentaje `0.00%`)*

### `% Tasa Recuperación`
```dax
% Tasa Recuperación =
DIVIDE([Total Recuperado], [Total Colocado], 0)
```
*(Formato: Porcentaje `0.00%`)*

---

## 3. Diseño del Dashboard (1 sola página — 16:9)

Organiza el lienzo en 3 zonas visuales claras para lectura ejecutiva:

### Fila superior — Tarjetas KPI + Segmentadores (20% altura)
1. **5 Tarjetas (KPI Cards)**:
   - `Total Colocado`
   - `Total Recuperado`
   - `Cartera Vencida`
   - `% Morosidad`
   - `% Tasa Recuperación`
2. **Segmentadores (Slicers)** en la parte superior o barra lateral izquierda:
   - `clientes[region]` (Lista desplegable)
   - `clientes[sector_economico]` (Mosaico / Botones)
   - `creditos[Tramo Mora]` (Mosaico / Botones)

### Fila central — Evolución y Riesgo (40% altura)
3. **Gráfico de líneas y columnas agrupadas**:
   - Eje X: `Mes` (desde `Calendario` o `fecha_desembolso`)
   - Columnas: `Total Colocado`
   - Línea: `Total Recuperado` *(si usas tabla Calendario con relación inactiva a `fecha_pago`, usa `CALCULATE([Total Recuperado], USERELATIONSHIP(Calendario[Date], recuperaciones[fecha_pago]))`)*
4. **Gráfico de barras apiladas o donut**:
   - Leyenda / Eje: `creditos[Tramo Mora]` (`Al día`, `1-30`, `31-90`, `+90 días`)
   - Valores: `Total Colocado`

### Fila inferior — Geografía, Sectores y Canales (40% altura)
5. **Gráfico de barras horizontales (Top Regiones con Cartera Vencida)**:
   - Eje Y: `clientes[region]`
   - Eje X: `Cartera Vencida` y `% Morosidad` (en tooltip)
6. **Matriz o gráfico de columnas agrupadas (Sector Económico)**:
   - Filas / Eje: `clientes[sector_economico]`
   - Valores: `Total Colocado`, `% Tasa Recuperación`, `% Morosidad`
7. **Gráfico de anillos (Canales de Pago)**:
   - Leyenda: `recuperaciones[canal_pago]`
   - Valores: `Total Recuperado`
