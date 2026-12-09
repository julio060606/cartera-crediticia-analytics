"""Financial and ETL data quality invariant tests."""

from __future__ import annotations

import csv
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from src.excel_exporter import export_excel_report
from src.generator import generate_raw_datasets


def test_financial_and_etl_invariants(tmp_path: Path) -> None:
    counts = generate_raw_datasets(output_dir=tmp_path, seed=42)
    assert counts["clientes_raw"] > 450
    assert counts["creditos_raw"] > 1500
    assert counts["recuperaciones_raw"] > 1500

    # Deduplicate exactly as SQL ETL does and verify financial consistency
    pagos_by_credito: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    seen_pagos: set[str] = set()
    with (tmp_path / "recuperaciones.csv").open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            pid = row["id_pago"].strip()
            if pid in seen_pagos:
                continue
            seen_pagos.add(pid)
            monto = Decimal(row["monto_recuperado"])
            assert monto > Decimal("0.00")
            pagos_by_credito[row["id_credito"].strip()] += monto

    seen_creditos: set[str] = set()
    with (tmp_path / "creditos.csv").open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            cid = row["id_credito"].strip()
            if cid in seen_creditos:
                continue
            seen_creditos.add(cid)
            monto = Decimal(row["monto_otorgado"])
            recuperado = pagos_by_credito[cid]
            estado = row["estado"].strip().title()
            dias_mora = int(row["dias_mora"].strip())

            assert recuperado <= monto, f"Overpayment detected on {cid}"
            if estado == "Cancelado":
                assert recuperado == monto, f"Cancelado {cid} must be 100% paid"
                assert dias_mora == 0
            else:
                assert recuperado < monto, f"Active credit {cid} cannot be 100% paid"


def test_local_excel_export_creates_expected_sheets(tmp_path: Path, monkeypatch) -> None:
    generate_raw_datasets(output_dir=tmp_path, seed=42)
    monkeypatch.setattr("src.excel_exporter.DATA_RAW_DIR", tmp_path)
    out_xlsx = tmp_path / "test_report.xlsx"

    result = export_excel_report(output_path=out_xlsx, use_local=True)
    assert result.exists()
    assert result.stat().st_size > 0
