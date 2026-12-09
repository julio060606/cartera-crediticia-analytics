"""PostgreSQL / Neon loader and SQL ETL runner."""

from __future__ import annotations

import logging
from pathlib import Path
import psycopg2

from src.config import DATA_RAW_DIR, SQL_DIR, get_database_url

logger = logging.getLogger(__name__)

RAW_TABLES = [
    ("raw.clientes", "clientes.csv"),
    ("raw.creditos", "creditos.csv"),
    ("raw.recuperaciones", "recuperaciones.csv"),
]

ETL_SCRIPTS = [
    "01_schemas_raw.sql",
    "02_etl_analytics.sql",
    "03_views_bi.sql",
]


def _execute_sql_file(cursor, path: Path) -> None:
    sql_text = path.read_text(encoding="utf-8")
    cursor.execute(sql_text)
    logger.info("Ejecutado script SQL: %s", path.name)


def run_db_pipeline(raw_dir: Path = DATA_RAW_DIR, sql_dir: Path = SQL_DIR) -> None:
    """Idempotently load raw CSVs into Neon and build the analytics schema."""
    db_url = get_database_url()
    with psycopg2.connect(db_url) as conn:
        with conn.cursor() as cur:
            _execute_sql_file(cur, sql_dir / ETL_SCRIPTS[0])

            for table_name, filename in RAW_TABLES:
                csv_path = raw_dir / filename
                if not csv_path.exists():
                    raise FileNotFoundError(f"Falta archivo crudo: {csv_path}")
                cur.execute(f"TRUNCATE TABLE {table_name};")
                with csv_path.open("r", encoding="utf-8") as fh:
                    cur.copy_expert(
                        f"COPY {table_name} FROM STDIN WITH (FORMAT CSV, HEADER TRUE)",
                        fh,
                    )
                logger.info("Cargado %s desde %s", table_name, filename)

            for script_name in ETL_SCRIPTS[1:]:
                _execute_sql_file(cur, sql_dir / script_name)

        conn.commit()
    logger.info("Pipeline SQL en Neon completado correctamente.")
