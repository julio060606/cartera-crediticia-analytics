"""Deterministic synthetic generator for raw credit portfolio CSV datasets."""

from __future__ import annotations

import csv
import logging
import random
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from src.config import DATA_RAW_DIR, NUM_CLIENTES, NUM_CREDITOS, RANDOM_SEED

logger = logging.getLogger(__name__)

REGIONES = [
    "Cajamarca", "Junin", "San Martin", "Piura",
    "Puno", "Arequipa", "Cusco", "La Libertad", "Lambayeque",
]
SECTORES = ["Comercio", "Agricultura", "Servicios", "Manufactura", "Ganaderia"]
TIPOS_PERSONA = ["Persona Natural", "Microempresa", "Pequena Empresa"]
CANALES_PAGO = ["Agencia", "Agente Corresponsal", "Banca Movil", "Transferencia"]
TWO_PLACES = Decimal("0.01")


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def _dirty_text(rng: random.Random, value: str) -> str:
    roll = rng.random()
    if roll < 0.08:
        return f"  {value.upper()} "
    if roll < 0.14:
        return f"{value.lower()}  "
    return value


def _format_date(rng: random.Random, d: date) -> str:
    if rng.random() < 0.10:
        return d.strftime("%d/%m/%Y")
    return d.isoformat()


def _write_csv(path: Path, headers: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def generate_raw_datasets(output_dir: Path = DATA_RAW_DIR, seed: int = RANDOM_SEED) -> dict[str, int]:
    """Generate clientes.csv, creditos.csv, and recuperaciones.csv with controlled anomalies."""
    rng = random.Random(seed)
    start_date, cutoff_date = date(2024, 1, 1), date(2026, 11, 30)
    span_days = (cutoff_date - start_date).days

    clientes: list[dict[str, str]] = []
    for idx in range(1, NUM_CLIENTES + 1):
        sector = "" if rng.random() < 0.03 else _dirty_text(rng, rng.choice(SECTORES))
        clientes.append({
            "id_cliente": f"CLI-{idx:04d}",
            "tipo_persona": rng.choice(TIPOS_PERSONA),
            "region": _dirty_text(rng, rng.choice(REGIONES)),
            "sector_economico": sector,
        })

    creditos: list[dict[str, str]] = []
    recuperaciones: list[dict[str, str]] = []
    pago_seq = 1

    for idx in range(1, NUM_CREDITOS + 1):
        cid = f"CRD-{idx:05d}"
        cliente_id = f"CLI-{rng.randint(1, NUM_CLIENTES):04d}"
        desembolso = start_date + timedelta(days=rng.randint(0, span_days - 45))
        monto = _quantize(Decimal(rng.randint(1500, 45000)))
        plazo = rng.choice([6, 12, 18, 24, 36])
        tasa = _quantize(Decimal(str(rng.uniform(14.5, 34.0))))

        estado_roll = rng.random()
        if estado_roll < 0.38:
            estado, dias_mora, target_ratio = "Cancelado", 0, Decimal("1.00")
        elif estado_roll < 0.76:
            estado = "Vigente"
            dias_mora = 0 if rng.random() < 0.85 else rng.randint(1, 15)
            target_ratio = Decimal(str(rng.uniform(0.15, 0.75)))
        else:
            estado = "Vencido"
            dias_mora = rng.randint(16, 180)
            target_ratio = Decimal(str(rng.uniform(0.0, 0.55)))

        creditos.append({
            "id_credito": cid,
            "id_cliente": cliente_id,
            "fecha_desembolso": _format_date(rng, desembolso),
            "monto_otorgado": f"{monto:.2f}",
            "plazo_meses": str(plazo),
            "tasa_anual": f"{tasa:.2f}",
            "estado": _dirty_text(rng, estado),
            "dias_mora": str(dias_mora),
        })

        total_target = monto if estado == "Cancelado" else _quantize(monto * target_ratio)
        if total_target <= Decimal("0.00"):
            continue

        num_pagos = rng.randint(1, 4)
        remaining = total_target
        max_pay_days = max(1, (cutoff_date - desembolso).days)

        for p_idx in range(num_pagos):
            if remaining <= Decimal("0.00"):
                break
            if p_idx == num_pagos - 1:
                abono = remaining
            else:
                share = Decimal(str(rng.uniform(0.20, 0.55)))
                abono = _quantize(min(remaining - Decimal("0.01"), remaining * share))
                if abono <= Decimal("0.00"):
                    abono = remaining
            remaining = _quantize(remaining - abono)
            fecha_pago = desembolso + timedelta(days=rng.randint(1, max_pay_days))
            recuperaciones.append({
                "id_pago": f"PAG-{pago_seq:06d}",
                "id_credito": cid,
                "fecha_pago": _format_date(rng, fecha_pago),
                "monto_recuperado": f"{abono:.2f}",
                "canal_pago": _dirty_text(rng, rng.choice(CANALES_PAGO)),
            })
            pago_seq += 1

    # Append controlled duplicates (~2%) to test SQL deduplication
    clientes.extend(rng.sample(clientes, k=max(1, len(clientes) // 50)))
    creditos.extend(rng.sample(creditos, k=max(1, len(creditos) // 50)))
    recuperaciones.extend(rng.sample(recuperaciones, k=max(1, len(recuperaciones) // 50)))

    _write_csv(output_dir / "clientes.csv", list(clientes[0].keys()), clientes)
    _write_csv(output_dir / "creditos.csv", list(creditos[0].keys()), creditos)
    _write_csv(output_dir / "recuperaciones.csv", list(recuperaciones[0].keys()), recuperaciones)

    counts = {
        "clientes_raw": len(clientes),
        "creditos_raw": len(creditos),
        "recuperaciones_raw": len(recuperaciones),
    }
    logger.info("Raw CSVs generados en %s: %s", output_dir, counts)
    return counts
