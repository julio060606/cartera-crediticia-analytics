"""CLI entrypoint for the cartera-crediticia-analytics pipeline."""

from __future__ import annotations

import argparse
import logging

from src.config import configure_logging
from src.db_pipeline import run_db_pipeline
from src.excel_exporter import export_excel_report
from src.generator import generate_raw_datasets

logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Pipeline ETL y BI de Cartera Crediticia")
    parser.add_argument("--generate", action="store_true", help="Genera los CSV crudos en data/raw/")
    parser.add_argument("--load-db", action="store_true", help="Carga raw y ejecuta ETL SQL en Neon")
    parser.add_argument("--export-excel", action="store_true", help="Exporta Excel desde Neon")
    parser.add_argument("--local-excel", action="store_true", help="Exporta Excel localmente sin Neon")
    parser.add_argument("--all", action="store_true", help="Ejecuta generate + load-db + export-excel")
    return parser.parse_args()


def main() -> None:
    configure_logging()
    args = parse_args()

    if not any([args.generate, args.load_db, args.export_excel, args.local_excel, args.all]):
        logger.info("Sin argumentos. Usa --all, --generate, --load-db, --export-excel o --local-excel.")
        return

    if args.all or args.generate:
        generate_raw_datasets()
    if args.all or args.load_db:
        run_db_pipeline()
    if args.all or args.export_excel:
        export_excel_report(use_local=False)
    elif args.local_excel:
        export_excel_report(use_local=True)


if __name__ == "__main__":
    main()
