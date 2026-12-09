"""Centralized configuration and environment loading."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_RAW_DIR = BASE_DIR / "data" / "raw"
SQL_DIR = BASE_DIR / "sql"
EXCEL_DIR = BASE_DIR / "excel"
EXCEL_OUTPUT_PATH = EXCEL_DIR / "reporte_cartera_crediticia.xlsx"

RANDOM_SEED = 20261208
NUM_CLIENTES = 450
NUM_CREDITOS = 1500

load_dotenv(BASE_DIR / ".env")


def configure_logging() -> None:
    """Configure consistent application-wide logging."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
    )


def get_database_url() -> str:
    """Return DATABASE_URL from environment or raise a clear configuration error."""
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        raise ValueError(
            "DATABASE_URL no está configurada. Copia .env.example a .env y coloca tu URL de Neon."
        )
    return url
