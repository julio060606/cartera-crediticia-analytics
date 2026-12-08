"""
Generador de dataset sintético para el portafolio de Inteligencia de Negocios:
Cartera de microcréditos, morosidad y recuperaciones en Perú.

Genera ~1,800 registros distribuidos en 3 archivos CSV en `data/raw/`:
  - clientes.csv
  - creditos.csv
  - recuperaciones.csv

Incluye errores intencionales (espacios extra, mayúsculas/minúsculas mixtas,
nulos, duplicados, prefijos de moneda y formatos de fecha inconsistentes)
para demostrar el proceso de limpieza ETL en PostgreSQL.
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 42
random.seed(SEED)

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"

NOMBRES = [
    "Juan", "María", "Carlos", "Ana", "Luis", "Rosa", "José", "Carmen",
    "Pedro", "Lucía", "Jorge", "Elena", "Miguel", "Sofía", "Diego", "Valeria",
    "Fernando", "Patricia", "Ricardo", "Andrea", "Hugo", "Gabriela", "Raúl", "Claudia",
]

APELLIDOS = [
    "Quispe", "Mamani", "Flores", "Rodríguez", "Gonzales", "Pérez", "Sánchez",
    "Ramírez", "Torres", "Vargas", "Castro", "Huamán", "Chávez", "Rojas",
    "Mendoza", "Salazar", "Castillo", "Gutiérrez", "Vásquez", "Espinoza",
]

REGIONES = [
    ("Lima", 0.28),
    ("Arequipa", 0.14),
    ("La Libertad", 0.12),
    ("Piura", 0.10),
    ("Cusco", 0.09),
    ("Junín", 0.08),
    ("Lambayeque", 0.07),
    ("Puno", 0.05),
    ("Áncash", 0.04),
    ("Loreto", 0.03),
]

SECTORES = [
    ("Comercio", 0.42),
    ("Servicios", 0.28),
    ("Agricultura", 0.18),
    ("Manufactura", 0.12),
]

CANALES_PAGO = ["Agencia", "Yape/Plin", "Agente", "Transferencia"]


def weighted_choice(options: list[tuple[str, float]]) -> str:
    values, weights = zip(*options)
    return random.choices(values, weights=weights, k=1)[0]


def dirty_date(d: date) -> str:
    """Devuelve la fecha en formatos variados para simular fuentes heterogéneas."""
    r = random.random()
    if r < 0.55:
        return d.strftime("%Y-%m-%d")
    elif r < 0.78:
        return d.strftime("%d/%m/%Y")
    elif r < 0.90:
        return d.strftime("%d-%m-%Y")
    else:
        return f" {d.strftime('%Y/%m/%d')} "


def dirty_text(value: str, allow_null: bool = False) -> str:
    """Introduce espacios extra, variaciones de mayúsculas/minúsculas o nulos."""
    r = random.random()
    if allow_null and r < 0.025:
        return random.choice(["", "N/A", "   "])
    if r < 0.12:
        return f"  {value.lower()} "
    if r < 0.22:
        return f" {value.upper()}  "
    if r < 0.28:
        return value.replace(" ", "  ")
    return value


def dirty_amount(amount: float) -> str:
    """Introduce prefijos de moneda o espacios en algunos montos."""
    r = random.random()
    if r < 0.04:
        return f"S/ {amount:.2f}"
    if r < 0.08:
        return f" {amount:.2f} "
    return f"{amount:.2f}"


def generate_clientes(n_unique: int = 450) -> list[dict]:
    rows = []
    start_date = date(2023, 1, 1)

    for i in range(1, n_unique + 1):
        cliente_id = f"CLI-{i:04d}"
        nombre = f"{random.choice(NOMBRES)} {random.choice(APELLIDOS)} {random.choice(APELLIDOS)}"
        dni = f"{random.randint(10000000, 79999999)}"
        region = weighted_choice(REGIONES)
        sector = weighted_choice(SECTORES)
        reg_date = start_date + timedelta(days=random.randint(0, 900))

        rows.append({
            "cliente_id": cliente_id,
            "nombre_completo": dirty_text(nombre),
            "documento_identidad": dni,
            "region": dirty_text(region, allow_null=True),
            "sector_economico": dirty_text(sector, allow_null=True),
            "fecha_registro": dirty_date(reg_date),
        })

    # Agregar duplicados intencionales (~3%)
    duplicates = random.sample(rows, k=15)
    rows.extend(duplicates)
    random.shuffle(rows)
    return rows


def generate_creditos(n_unique: int = 600, n_clientes: int = 450) -> tuple[list[dict], list[dict]]:
    rows = []
    clean_meta = []
    start_date = date(2024, 1, 1)
    cutoff_date = date(2026, 6, 30)

    for i in range(1, n_unique + 1):
        credito_id = f"CRE-{i:04d}"
        cliente_id = f"CLI-{random.randint(1, n_clientes):04d}"
        desembolso = start_date + timedelta(days=random.randint(0, (cutoff_date - start_date).days - 60))
        plazo = random.choice([6, 9, 12, 18, 24])
        vencimiento = desembolso + timedelta(days=plazo * 30)
        monto = round(random.uniform(1200, 25000), 2)
        tasa = round(random.uniform(19.5, 44.0), 2)

        # Distribución realista de morosidad en microfinanzas
        mora_roll = random.random()
        if mora_roll < 0.68:
            dias_mora = 0
            estado = "Cancelado" if vencimiento < cutoff_date and random.random() < 0.7 else "Vigente"
        elif mora_roll < 0.82:
            dias_mora = random.randint(1, 30)
            estado = "Vigente"
        elif mora_roll < 0.93:
            dias_mora = random.randint(31, 90)
            estado = "Vencido"
        else:
            dias_mora = random.randint(91, 180)
            estado = random.choice(["Vencido", "Castigado"])

        # Errores intencionales en dias_mora
        mora_str: str
        if dias_mora == 0 and random.random() < 0.04:
            mora_str = random.choice(["", "-3"])
        else:
            mora_str = str(dias_mora)

        rows.append({
            "credito_id": credito_id,
            "cliente_id": cliente_id,
            "fecha_desembolso": dirty_date(desembolso),
            "fecha_vencimiento": dirty_date(vencimiento),
            "monto_desembolsado": dirty_amount(monto),
            "tasa_interes_anual": f"{tasa:.2f}",
            "plazo_meses": str(plazo),
            "dias_mora": mora_str,
            "estado_credito": dirty_text(estado),
        })

        clean_meta.append({
            "credito_id": credito_id,
            "desembolso": desembolso,
            "monto": monto,
            "dias_mora": dias_mora,
            "estado": estado,
        })

    # Duplicados intencionales
    duplicates = random.sample(rows, k=12)
    rows.extend(duplicates)
    random.shuffle(rows)
    return rows, clean_meta


def generate_recuperaciones(creditos_meta: list[dict], n_unique: int = 750) -> list[dict]:
    rows = []
    cutoff_date = date(2026, 6, 30)

    for i in range(1, n_unique + 1):
        recuperacion_id = f"REC-{i:04d}"
        credito = random.choice(creditos_meta)

        # Créditos con mayor mora suelen tener menor proporción recuperada
        if credito["dias_mora"] == 0:
            ratio = random.uniform(0.35, 0.95)
        elif credito["dias_mora"] <= 30:
            ratio = random.uniform(0.20, 0.65)
        elif credito["dias_mora"] <= 90:
            ratio = random.uniform(0.10, 0.40)
        else:
            ratio = random.uniform(0.05, 0.25)

        monto_pago = round(credito["monto"] * ratio * random.uniform(0.4, 0.9), 2)
        max_days = max(15, (cutoff_date - credito["desembolso"]).days)
        fecha_pago = credito["desembolso"] + timedelta(days=random.randint(10, min(max_days, 360)))
        canal = random.choice(CANALES_PAGO)

        rows.append({
            "recuperacion_id": recuperacion_id,
            "credito_id": credito["credito_id"],
            "fecha_pago": dirty_date(fecha_pago),
            "monto_recuperado": dirty_amount(monto_pago),
            "canal_pago": dirty_text(canal, allow_null=True),
        })

    # Duplicados intencionales
    duplicates = random.sample(rows, k=13)
    rows.extend(duplicates)
    random.shuffle(rows)
    return rows


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    clientes = generate_clientes(n_unique=450)
    creditos, creditos_meta = generate_creditos(n_unique=600, n_clientes=450)
    recuperaciones = generate_recuperaciones(creditos_meta, n_unique=750)

    write_csv(
        RAW_DIR / "clientes.csv",
        ["cliente_id", "nombre_completo", "documento_identidad", "region", "sector_economico", "fecha_registro"],
        clientes,
    )
    write_csv(
        RAW_DIR / "creditos.csv",
        [
            "credito_id", "cliente_id", "fecha_desembolso", "fecha_vencimiento",
            "monto_desembolsado", "tasa_interes_anual", "plazo_meses", "dias_mora", "estado_credito",
        ],
        creditos,
    )
    write_csv(
        RAW_DIR / "recuperaciones.csv",
        ["recuperacion_id", "credito_id", "fecha_pago", "monto_recuperado", "canal_pago"],
        recuperaciones,
    )

    total = len(clientes) + len(creditos) + len(recuperaciones)
    print(f"Dataset generado en {RAW_DIR}:")
    print(f"  - clientes.csv:       {len(clientes)} filas")
    print(f"  - creditos.csv:       {len(creditos)} filas")
    print(f"  - recuperaciones.csv: {len(recuperaciones)} filas")
    print(f"  - Total registros:    {total} filas")


if __name__ == "__main__":
    main()
