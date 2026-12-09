"""Automated Excel workbook exporter for portfolio tracking."""

from __future__ import annotations

import csv
import logging
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path
import openpyxl
from openpyxl.styles import Font, PatternFill
import psycopg2

from src.config import DATA_RAW_DIR, EXCEL_OUTPUT_PATH, get_database_url

logger = logging.getLogger(__name__)

HEADER_FILL = PatternFill(start_color="1E3A5F", end_color="1E3A5F", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True)


def _parse_date(raw_val: str) -> str:
    text = raw_val.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    raise ValueError(f"Formato de fecha no soportado: {raw_val}")


def _tramo_mora(dias: int) -> str:
    if dias <= 0:
        return "Al dia"
    if dias <= 30:
        return "1-30 dias"
    if dias <= 90:
        return "31-90 dias"
    return "+90 dias"


def _build_local_clean_rows(raw_dir: Path) -> tuple[list[str], list[list]]:
    """Mirror SQL ETL rules locally to build Excel even without an active DB connection."""
    clientes: dict[str, dict[str, str]] = {}
    with (raw_dir / "clientes.csv").open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            cid = row["id_cliente"].strip()
            if cid in clientes:
                continue
            clientes[cid] = {
                "tipo_persona": row["tipo_persona"].strip(),
                "region": row["region"].strip().title(),
                "sector": row["sector_economico"].strip().title() or "No Especificado",
            }

    pagos_by_credito: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    seen_pagos: set[str] = set()
    with (raw_dir / "recuperaciones.csv").open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            pid = row["id_pago"].strip()
            if pid in seen_pagos:
                continue
            seen_pagos.add(pid)
            pagos_by_credito[row["id_credito"].strip()] += Decimal(row["monto_recuperado"])

    headers = [
        "id_credito", "id_cliente", "region", "sector_economico", "tipo_persona",
        "fecha_desembolso", "monto_otorgado", "total_recuperado", "saldo_pendiente",
        "estado", "dias_mora", "tramo_mora",
    ]
    rows: list[list] = []
    seen_creditos: set[str] = set()
    with (raw_dir / "creditos.csv").open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            cr_id = row["id_credito"].strip()
            if cr_id in seen_creditos:
                continue
            seen_creditos.add(cr_id)
            cli = clientes[row["id_cliente"].strip()]
            monto = Decimal(row["monto_otorgado"])
            rec = pagos_by_credito[cr_id]
            saldo = max(Decimal("0.00"), monto - rec)
            dias = int(row["dias_mora"].strip())
            rows.append([
                cr_id, row["id_cliente"].strip(), cli["region"], cli["sector"],
                cli["tipo_persona"], _parse_date(row["fecha_desembolso"]),
                float(monto), float(rec), float(saldo),
                row["estado"].strip().title(), dias, _tramo_mora(dias),
            ])
    return headers, rows


def _fetch_db_rows() -> tuple[list[str], list[list]]:
    query = """
        SELECT id_credito, id_cliente, region, sector_economico, tipo_persona,
               fecha_desembolso::TEXT, monto_otorgado::FLOAT, total_recuperado::FLOAT,
               saldo_pendiente::FLOAT, estado, dias_mora, tramo_mora
        FROM analytics.vw_resumen_cartera
        ORDER BY id_credito;
    """
    with psycopg2.connect(get_database_url()) as conn:
        with conn.cursor() as cur:
            cur.execute(query)
            headers = [desc[0] for desc in cur.description]
            rows = [list(r) for r in cur.fetchall()]
    return headers, rows


def export_excel_report(output_path: Path = EXCEL_OUTPUT_PATH, use_local: bool = False) -> Path:
    """Write clean portfolio dataset and KPI summary sheet to an Excel workbook."""
    headers, rows = _build_local_clean_rows(DATA_RAW_DIR) if use_local else _fetch_db_rows()

    wb = openpyxl.Workbook()
    ws_data = wb.active
    ws_data.title = "Cartera_Limpia"
    ws_data.append(headers)
    for cell in ws_data[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT

    for r in rows:
        ws_data.append(r)

    ws_kpi = wb.create_sheet("Resumen_KPIs")
    last_row = len(rows) + 1
    ws_kpi.append(["Indicador", "Formula Excel"])
    for cell in ws_kpi[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT

    kpi_rows = [
        ("Cantidad de Creditos", f"=COUNTA(Cartera_Limpia!A2:A{last_row})"),
        ("Total Colocado (S/.)", f"=SUM(Cartera_Limpia!G2:G{last_row})"),
        ("Total Recuperado (S/.)", f"=SUM(Cartera_Limpia!H2:H{last_row})"),
        ("Saldo Pendiente Total (S/.)", f"=SUM(Cartera_Limpia!I2:I{last_row})"),
        ("Saldo en Mora > 30 dias (S/.)", f'=SUMIFS(Cartera_Limpia!I2:I{last_row},Cartera_Limpia!K2:K{last_row},">30")'),
        ("Tasa de Recuperacion", "=IF(B3=0,0,B4/B3)"),
        ("Morosidad PAR > 30", "=IF(B5=0,0,B6/B5)"),
    ]
    for label, formula in kpi_rows:
        ws_kpi.append([label, formula])

    ws_kpi["B7"].number_format = "0.00%"
    ws_kpi["B8"].number_format = "0.00%"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    logger.info("Reporte Excel generado en %s (%d creditos)", output_path, len(rows))
    return output_path
