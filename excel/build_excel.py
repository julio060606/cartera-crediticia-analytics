"""
Construye los CSV limpios en `data/clean/` y genera el archivo base
`excel/cartera_microcreditos_base.xlsx` listo para Excel Web (tablas dinámicas
y fórmulas de seguimiento).
"""

import csv
import re
from datetime import datetime, date
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
CLEAN_DIR = BASE_DIR / "data" / "clean"
EXCEL_PATH = BASE_DIR / "excel" / "cartera_microcreditos_base.xlsx"


def parse_fecha(raw: str) -> date | None:
    s = (raw or "").strip()
    if not s or s.upper() == "N/A":
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def clean_text(raw: str, default: str = "No Especificado") -> str:
    s = re.sub(r"\s+", " ", (raw or "").strip())
    if not s or s.upper() == "N/A":
        return default
    # Preserva acentos y capitaliza cada palabra (incluyendo Yape/Plin)
    parts = re.split(r"([ /])", s.lower())
    return "".join(p.capitalize() if p not in (" ", "/") else p for p in parts)


def clean_amount(raw: str) -> float:
    cleaned = re.sub(r"[^0-9.]", "", (raw or "").strip())
    return round(float(cleaned), 2) if cleaned else 0.0


def clean_int(raw: str) -> int:
    s = (raw or "").strip()
    if not s:
        return 0
    return max(int(float(s)), 0)


def load_clean_data() -> tuple[dict, dict, list[dict]]:
    # 1. Clientes
    clientes: dict[str, dict] = {}
    with (RAW_DIR / "clientes.csv").open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            cid = row["cliente_id"].strip().upper()
            f_reg = parse_fecha(row["fecha_registro"])
            if not cid or not f_reg:
                continue
            if cid not in clientes or f_reg > clientes[cid]["fecha_registro"]:
                clientes[cid] = {
                    "cliente_id": cid,
                    "nombre_completo": clean_text(row["nombre_completo"]),
                    "documento_identidad": row["documento_identidad"].strip(),
                    "region": clean_text(row["region"]),
                    "sector_economico": clean_text(row["sector_economico"]),
                    "fecha_registro": f_reg,
                }

    # 2. Créditos
    creditos: dict[str, dict] = {}
    with (RAW_DIR / "creditos.csv").open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            cr_id = row["credito_id"].strip().upper()
            cl_id = row["cliente_id"].strip().upper()
            f_des = parse_fecha(row["fecha_desembolso"])
            f_ven = parse_fecha(row["fecha_vencimiento"])
            if not cr_id or cl_id not in clientes or not f_des or not f_ven:
                continue
            if cr_id not in creditos or f_des > creditos[cr_id]["fecha_desembolso"]:
                creditos[cr_id] = {
                    "credito_id": cr_id,
                    "cliente_id": cl_id,
                    "fecha_desembolso": f_des,
                    "fecha_vencimiento": f_ven,
                    "monto_desembolsado": clean_amount(row["monto_desembolsado"]),
                    "tasa_interes_anual": clean_amount(row["tasa_interes_anual"]),
                    "plazo_meses": clean_int(row["plazo_meses"]),
                    "dias_mora": clean_int(row["dias_mora"]),
                    "estado_credito": clean_text(row["estado_credito"]),
                }

    # 3. Recuperaciones
    rec_map: dict[str, dict] = {}
    with (RAW_DIR / "recuperaciones.csv").open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rec_id = row["recuperacion_id"].strip().upper()
            cr_id = row["credito_id"].strip().upper()
            f_pag = parse_fecha(row["fecha_pago"])
            if not rec_id or cr_id not in creditos or not f_pag:
                continue
            if rec_id not in rec_map or f_pag > rec_map[rec_id]["fecha_pago"]:
                rec_map[rec_id] = {
                    "recuperacion_id": rec_id,
                    "credito_id": cr_id,
                    "fecha_pago": f_pag,
                    "monto_recuperado": clean_amount(row["monto_recuperado"]),
                    "canal_pago": clean_text(row["canal_pago"]),
                }

    recuperaciones = sorted(rec_map.values(), key=lambda x: x["recuperacion_id"])
    return clientes, creditos, recuperaciones


def export_clean_csvs(clientes: dict, creditos: dict, recuperaciones: list[dict]) -> None:
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)

    with (CLEAN_DIR / "clientes_clean.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=["cliente_id", "nombre_completo", "documento_identidad", "region", "sector_economico", "fecha_registro"],
        )
        w.writeheader()
        for c in sorted(clientes.values(), key=lambda x: x["cliente_id"]):
            w.writerow(c)

    with (CLEAN_DIR / "creditos_clean.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "credito_id", "cliente_id", "fecha_desembolso", "fecha_vencimiento",
                "monto_desembolsado", "tasa_interes_anual", "plazo_meses", "dias_mora", "estado_credito",
            ],
        )
        w.writeheader()
        for cr in sorted(creditos.values(), key=lambda x: x["credito_id"]):
            w.writerow(cr)

    with (CLEAN_DIR / "recuperaciones_clean.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=["recuperacion_id", "credito_id", "fecha_pago", "monto_recuperado", "canal_pago"],
        )
        w.writeheader()
        w.writerows(recuperaciones)


def style_header(ws, row_idx: int, num_cols: int) -> None:
    fill = PatternFill("solid", fgColor="1F4E78")
    font = Font(bold=True, color="FFFFFF", size=11)
    for col in range(1, num_cols + 1):
        cell = ws.cell(row=row_idx, column=col)
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(horizontal="center", vertical="center")


def auto_fit_columns(ws, min_width: int = 12, max_width: int = 28) -> None:
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            val = str(cell.value or "")
            if val.startswith("="):
                val = "123,456.78"
            max_len = max(max_len, len(val))
        ws.column_dimensions[col_letter].width = max(min_width, min(max_len + 3, max_width))


def build_workbook(clientes: dict, creditos: dict, recuperaciones: list[dict]) -> None:
    wb = Workbook()

    # Totales recuperados por crédito
    rec_por_credito: dict[str, float] = {}
    for r in recuperaciones:
        rec_por_credito[r["credito_id"]] = round(
            rec_por_credito.get(r["credito_id"], 0.0) + r["monto_recuperado"], 2
        )

    # ------------------------------------------------------------------------
    # Hoja 1: Resumen_KPIs (Fórmulas dinámicas de seguimiento)
    # ------------------------------------------------------------------------
    ws_kpi = wb.active
    ws_kpi.title = "Resumen_KPIs"
    ws_kpi.views.sheetView[0].showGridLines = True

    ws_kpi["B2"] = "Panel de Seguimiento — Cartera de Microcréditos (Perú)"
    ws_kpi["B2"].font = Font(bold=True, size=14, color="1F4E78")

    n_cred = len(creditos) + 1  # última fila de Cartera_Consolidada

    kpi_rows = [
        ("Indicador", "Valor", "Descripción"),
        ("Total Créditos", f"=COUNTA(Cartera_Consolidada!A2:A{n_cred})", "Cantidad de créditos únicos en cartera"),
        ("Total Colocado (S/)", f"=SUM(Cartera_Consolidada!H2:H{n_cred})", "Monto total desembolsado"),
        ("Total Recuperado (S/)", f"=SUM(Cartera_Consolidada!I2:I{n_cred})", "Monto total cobrado a la fecha"),
        ("Cartera Vencida (S/)", f'=SUMIF(Cartera_Consolidada!O2:O{n_cred},"Sí",Cartera_Consolidada!J2:J{n_cred})', "Saldo pendiente con >30 días de mora o estado Vencido/Castigado"),
        ("% Morosidad", "=B7/B5", "Cartera Vencida / Total Colocado"),
        ("% Tasa Recuperación", "=B6/B5", "Total Recuperado / Total Colocado"),
    ]

    for idx, (label, formula, desc) in enumerate(kpi_rows, start=4):
        ws_kpi.cell(row=idx, column=2, value=label)
        ws_kpi.cell(row=idx, column=3, value=formula)
        ws_kpi.cell(row=idx, column=4, value=desc)

    style_header(ws_kpi, 4, 4)
    ws_kpi.cell(row=4, column=1).fill = PatternFill(fill_type=None)

    thin = Side(border_style="thin", color="D9D9D9")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    for r in range(5, 11):
        ws_kpi.cell(row=r, column=2).font = Font(bold=True)
        c_val = ws_kpi.cell(row=r, column=3)
        c_val.border = border
        if r == 5:
            c_val.number_format = "#,##0"
        elif r in (6, 7, 8):
            c_val.number_format = '"S/ "#,##0.00'
        else:
            c_val.number_format = "0.00%"

    # Tabla resumen por Tramo de Mora
    ws_kpi["B13"] = "Distribución por Tramo de Mora"
    ws_kpi["B13"].font = Font(bold=True, size=12, color="1F4E78")
    tramo_headers = ["Tramo de Mora", "Cantidad Créditos", "Monto Colocado (S/)", "% Participación"]
    for col_i, h in enumerate(tramo_headers, start=2):
        ws_kpi.cell(row=14, column=col_i, value=h)
    style_header(ws_kpi, 14, 5)
    ws_kpi.cell(row=14, column=1).fill = PatternFill(fill_type=None)

    tramos = ["Al día", "1-30", "31-90", "+90 días"]
    for i, t in enumerate(tramos, start=15):
        ws_kpi.cell(row=i, column=2, value=t)
        ws_kpi.cell(row=i, column=3, value=f'=COUNTIF(Cartera_Consolidada!N2:N{n_cred},B{i})').number_format = "#,##0"
        ws_kpi.cell(row=i, column=4, value=f'=SUMIF(Cartera_Consolidada!N2:N{n_cred},B{i},Cartera_Consolidada!H2:H{n_cred})').number_format = '"S/ "#,##0.00'
        ws_kpi.cell(row=i, column=5, value=f"=D{i}/$C$6").number_format = "0.00%"

    # Tabla resumen por Sector Económico
    ws_kpi["B21"] = "Desempeño por Sector Económico"
    ws_kpi["B21"].font = Font(bold=True, size=12, color="1F4E78")
    sec_headers = ["Sector Económico", "Cantidad Créditos", "Total Colocado (S/)", "Total Recuperado (S/)"]
    for col_i, h in enumerate(sec_headers, start=2):
        ws_kpi.cell(row=22, column=col_i, value=h)
    style_header(ws_kpi, 22, 5)
    ws_kpi.cell(row=22, column=1).fill = PatternFill(fill_type=None)

    sectores = ["Comercio", "Servicios", "Agricultura", "Manufactura"]
    for i, s in enumerate(sectores, start=23):
        ws_kpi.cell(row=i, column=2, value=s)
        ws_kpi.cell(row=i, column=3, value=f'=COUNTIF(Cartera_Consolidada!E2:E{n_cred},B{i})').number_format = "#,##0"
        ws_kpi.cell(row=i, column=4, value=f'=SUMIF(Cartera_Consolidada!E2:E{n_cred},B{i},Cartera_Consolidada!H2:H{n_cred})').number_format = '"S/ "#,##0.00'
        ws_kpi.cell(row=i, column=5, value=f'=SUMIF(Cartera_Consolidada!E2:E{n_cred},B{i},Cartera_Consolidada!I2:I{n_cred})').number_format = '"S/ "#,##0.00'

    auto_fit_columns(ws_kpi, min_width=16, max_width=48)

    # ------------------------------------------------------------------------
    # Hoja 2: Cartera_Consolidada (Lista para Tabla Dinámica)
    # ------------------------------------------------------------------------
    ws_cartera = wb.create_sheet("Cartera_Consolidada")
    headers_cartera = [
        "credito_id", "cliente_id", "nombre_completo", "region", "sector_economico",
        "fecha_desembolso", "fecha_vencimiento", "monto_desembolsado", "monto_recuperado",
        "saldo_pendiente", "tasa_interes_anual", "plazo_meses", "dias_mora",
        "tramo_mora", "es_cartera_vencida", "estado_credito",
    ]
    ws_cartera.append(headers_cartera)
    style_header(ws_cartera, 1, len(headers_cartera))

    for row_idx, cr in enumerate(sorted(creditos.values(), key=lambda x: x["credito_id"]), start=2):
        cl = clientes[cr["cliente_id"]]
        rec_total = rec_por_credito.get(cr["credito_id"], 0.0)
        ws_cartera.append([
            cr["credito_id"],
            cr["cliente_id"],
            cl["nombre_completo"],
            cl["region"],
            cl["sector_economico"],
            cr["fecha_desembolso"],
            cr["fecha_vencimiento"],
            cr["monto_desembolsado"],
            rec_total,
            f"=MAX(H{row_idx}-I{row_idx},0)",
            cr["tasa_interes_anual"] / 100.0,
            cr["plazo_meses"],
            cr["dias_mora"],
            f'=IF(M{row_idx}=0,"Al día",IF(M{row_idx}<=30,"1-30",IF(M{row_idx}<=90,"31-90","+90 días")))',
            f'=IF(OR(M{row_idx}>30,P{row_idx}="Vencido",P{row_idx}="Castigado"),"Sí","No")',
            cr["estado_credito"],
        ])
        ws_cartera.cell(row=row_idx, column=6).number_format = "yyyy-mm-dd"
        ws_cartera.cell(row=row_idx, column=7).number_format = "yyyy-mm-dd"
        ws_cartera.cell(row=row_idx, column=8).number_format = "#,##0.00"
        ws_cartera.cell(row=row_idx, column=9).number_format = "#,##0.00"
        ws_cartera.cell(row=row_idx, column=10).number_format = "#,##0.00"
        ws_cartera.cell(row=row_idx, column=11).number_format = "0.00%"

    tbl_cartera = Table(displayName="tbl_cartera", ref=f"A1:P{len(creditos) + 1}")
    tbl_cartera.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    ws_cartera.add_table(tbl_cartera)
    auto_fit_columns(ws_cartera)

    # ------------------------------------------------------------------------
    # Hoja 3: Recuperaciones_Detalle
    # ------------------------------------------------------------------------
    ws_rec = wb.create_sheet("Recuperaciones_Detalle")
    headers_rec = [
        "recuperacion_id", "credito_id", "region", "sector_economico",
        "fecha_pago", "monto_recuperado", "canal_pago",
    ]
    ws_rec.append(headers_rec)
    style_header(ws_rec, 1, len(headers_rec))

    for row_idx, r in enumerate(recuperaciones, start=2):
        cl = clientes[creditos[r["credito_id"]]["cliente_id"]]
        ws_rec.append([
            r["recuperacion_id"],
            r["credito_id"],
            cl["region"],
            cl["sector_economico"],
            r["fecha_pago"],
            r["monto_recuperado"],
            r["canal_pago"],
        ])
        ws_rec.cell(row=row_idx, column=5).number_format = "yyyy-mm-dd"
        ws_rec.cell(row=row_idx, column=6).number_format = "#,##0.00"

    tbl_rec = Table(displayName="tbl_recuperaciones", ref=f"A1:G{len(recuperaciones) + 1}")
    tbl_rec.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    ws_rec.add_table(tbl_rec)
    auto_fit_columns(ws_rec)

    EXCEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    wb.save(EXCEL_PATH)


def main() -> None:
    clientes, creditos, recuperaciones = load_clean_data()
    export_clean_csvs(clientes, creditos, recuperaciones)
    build_workbook(clientes, creditos, recuperaciones)
    print(f"CSVs limpios exportados en: {CLEAN_DIR}")
    print(f"  - clientes_clean.csv:       {len(clientes)} filas")
    print(f"  - creditos_clean.csv:       {len(creditos)} filas")
    print(f"  - recuperaciones_clean.csv: {len(recuperaciones)} filas")
    print(f"Libro Excel generado en:    {EXCEL_PATH}")


if __name__ == "__main__":
    main()
