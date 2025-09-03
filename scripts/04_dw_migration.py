#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Simulación de migración a un Data Warehouse (modelo estrella) en SQLite.
Fuente: data/clean/*_clean.csv
Destino: data/warehouse/hospital_dw.sqlite
Artefactos: data/warehouse/export/*.csv + informe/DW_build_report.json
"""

import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd


# --------------------------- Helpers ---------------------------

def to_native(obj):
    """Convierte recursivamente numpy/pandas a tipos nativos JSON-serializables."""
    if isinstance(obj, dict):
        return {k: to_native(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_native(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    return obj


def _canon_upper(s: pd.Series) -> pd.Series:
    """Normaliza texto: NaN->'NONE', trim y UPPERCASE (para catálogos)."""
    return s.fillna("NONE").astype(str).str.strip().str.upper()


def build_dim_fecha(df_dates: pd.Series) -> pd.DataFrame:
    """Dimensión de fechas a partir del rango observado en df_dates."""
    s = df_dates.dropna().dt.normalize()
    if s.empty:
        return pd.DataFrame(columns=["fecha_sk", "fecha", "anio", "mes", "dia", "trimestre", "dia_semana"])
    min_d, max_d = s.min(), s.max()
    all_days = pd.date_range(min_d, max_d, freq="D")
    dim = pd.DataFrame({"fecha": all_days})
    dim["fecha_sk"] = dim["fecha"].dt.strftime("%Y%m%d").astype(int)
    dim["anio"] = dim["fecha"].dt.year
    dim["mes"] = dim["fecha"].dt.month
    dim["dia"] = dim["fecha"].dt.day
    dim["trimestre"] = dim["fecha"].dt.quarter
    dim["dia_semana"] = dim["fecha"].dt.weekday + 1  # 1=Lunes
    return dim[["fecha_sk", "fecha", "anio", "mes", "dia", "trimestre", "dia_semana"]]


def q(conn: sqlite3.Connection, sql: str) -> pd.DataFrame:
    return pd.read_sql_query(sql, conn)


# --------------------------- Rutas ---------------------------

ROOT = Path("/Users/franciscopena/prueba_xpertgroup")
CLEAN = ROOT / "data" / "clean"
WH_DIR = ROOT / "data" / "warehouse"
EXP_DIR = WH_DIR / "export"
OUT_DIR = ROOT / "informe"

WH_DIR.mkdir(parents=True, exist_ok=True)
EXP_DIR.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)

pac_path = CLEAN / "pacientes_clean.csv"
cit_path = CLEAN / "citas_medicas_clean.csv"

if not pac_path.exists() or not cit_path.exists():
    raise FileNotFoundError("Faltan CSV limpios en data/clean. Ejecuta la Parte 2 (limpieza) primero.")


# --------------------------- 1) Cargar data limpia ---------------------------

pac = pd.read_csv(pac_path)
cit = pd.read_csv(cit_path)

# Fechas: limpio y sin warnings deprecados
pac["fecha_nacimiento"] = pd.to_datetime(pac["fecha_nacimiento"], errors="coerce")
cit["fecha_cita"] = pd.to_datetime(cit["fecha_cita"], errors="coerce")

# Canonicalizar catálogos en CITAS para dimensiones (uppercase, 'NONE' explícito)
cit["especialidad"] = _canon_upper(cit["especialidad"])
cit["medico"] = _canon_upper(cit["medico"])
cit["estado_cita"] = _canon_upper(cit["estado_cita"])

# Canonicalizar sexo en PACIENTES (debería venir ya normalizado en clean, preservamos 'NONE')
pac["sexo"] = _canon_upper(pac["sexo"])


# --------------------------- 2) Construir dimensiones ---------------------------

# dim_fecha a partir de fecha_cita
dim_fecha = build_dim_fecha(cit["fecha_cita"])

# dim_especialidad
dim_especialidad = (
    pd.DataFrame({"especialidad": sorted(cit["especialidad"].dropna().unique(), key=str)})
    .reset_index(drop=True)
)
dim_especialidad.insert(0, "especialidad_sk", range(1, len(dim_especialidad) + 1))

# dim_medico
dim_medico = (
    pd.DataFrame({"medico": sorted(cit["medico"].dropna().unique(), key=str)})
    .reset_index(drop=True)
)
dim_medico.insert(0, "medico_sk", range(1, len(dim_medico) + 1))

# dim_estado_cita
dim_estado = (
    pd.DataFrame({"estado_cita": sorted(cit["estado_cita"].dropna().unique(), key=str)})
    .reset_index(drop=True)
)
dim_estado.insert(0, "estado_sk", range(1, len(dim_estado) + 1))

# dim_paciente (surrogate key + atributos principales)
dim_paciente_cols = [
    "id_paciente", "nombre", "fecha_nacimiento", "edad", "sexo", "email", "telefono", "ciudad"
]
dim_paciente = pac[dim_paciente_cols].copy()
dim_paciente.insert(0, "paciente_sk", range(1, len(dim_paciente) + 1))


# --------------------------- 3) Mapeos (natural -> SK) ---------------------------

# Mapas para acelerar (dict)
map_especialidad = dict(zip(dim_especialidad["especialidad"], dim_especialidad["especialidad_sk"]))
map_medico = dict(zip(dim_medico["medico"], dim_medico["medico_sk"]))
map_estado = dict(zip(dim_estado["estado_cita"], dim_estado["estado_sk"]))
map_paciente = dict(zip(dim_paciente["id_paciente"], dim_paciente["paciente_sk"]))

# fecha_sk desde fecha_cita
fecha_sk = cit["fecha_cita"].dt.strftime("%Y%m%d").astype("Int64")  # NaT -> <NA>

# Construir tabla de hechos con SKs
fact_cita = pd.DataFrame({
    "id_cita": cit["id_cita"],
    "paciente_sk": cit["id_paciente"].map(map_paciente),
    "fecha_sk": fecha_sk,
    "especialidad_sk": cit["especialidad"].map(map_especialidad),
    "medico_sk": cit["medico"].map(map_medico),
    "estado_sk": cit["estado_cita"].map(map_estado),
    "costo": cit["costo"]
})


# --------------------------- 4) Crear DB SQLite y cargar ---------------------------

db_path = WH_DIR / "hospital_dw.sqlite"
if db_path.exists():
    db_path.unlink()

conn = sqlite3.connect(db_path)
conn.execute("PRAGMA foreign_keys = ON;")

# Cargar tablas (nota: to_sql no crea FKs, usaremos índices + validaciones lógicas)
dim_fecha.to_sql("dim_fecha", conn, index=False)
dim_especialidad.to_sql("dim_especialidad", conn, index=False)
dim_medico.to_sql("dim_medico", conn, index=False)
dim_estado.to_sql("dim_estado_cita", conn, index=False)
dim_paciente.to_sql("dim_paciente", conn, index=False)
fact_cita.to_sql("fact_cita", conn, index=False)

# Índices analíticos
conn.executescript("""
CREATE INDEX IF NOT EXISTS ix_dim_paciente_nk      ON dim_paciente(id_paciente);
CREATE INDEX IF NOT EXISTS ix_dim_fecha_sk         ON dim_fecha(fecha_sk);
CREATE INDEX IF NOT EXISTS ix_dim_especialidad_sk  ON dim_especialidad(especialidad_sk);
CREATE INDEX IF NOT EXISTS ix_dim_medico_sk        ON dim_medico(medico_sk);
CREATE INDEX IF NOT EXISTS ix_dim_estado_sk        ON dim_estado_cita(estado_sk);

CREATE INDEX IF NOT EXISTS ix_fact_paciente_sk     ON fact_cita(paciente_sk);
CREATE INDEX IF NOT EXISTS ix_fact_fecha_sk        ON fact_cita(fecha_sk);
CREATE INDEX IF NOT EXISTS ix_fact_especialidad_sk ON fact_cita(especialidad_sk);
CREATE INDEX IF NOT EXISTS ix_fact_medico_sk       ON fact_cita(medico_sk);
CREATE INDEX IF NOT EXISTS ix_fact_estado_sk       ON fact_cita(estado_sk);
""")
conn.commit()


# --------------------------- 5) Validaciones post-carga ---------------------------

counts = {
    "dim_paciente":     int(q(conn, "SELECT COUNT(*) AS n FROM dim_paciente").iloc[0, 0]),
    "dim_fecha":        int(q(conn, "SELECT COUNT(*) AS n FROM dim_fecha").iloc[0, 0]),
    "dim_especialidad": int(q(conn, "SELECT COUNT(*) AS n FROM dim_especialidad").iloc[0, 0]),
    "dim_medico":       int(q(conn, "SELECT COUNT(*) AS n FROM dim_medico").iloc[0, 0]),
    "dim_estado_cita":  int(q(conn, "SELECT COUNT(*) AS n FROM dim_estado_cita").iloc[0, 0]),
    "fact_cita":        int(q(conn, "SELECT COUNT(*) AS n FROM fact_cita").iloc[0, 0]),
}

null_keys_row = q(conn, """
SELECT 
  SUM(CASE WHEN paciente_sk    IS NULL THEN 1 ELSE 0 END) AS null_paciente_sk,
  SUM(CASE WHEN fecha_sk       IS NULL THEN 1 ELSE 0 END) AS null_fecha_sk,
  SUM(CASE WHEN especialidad_sk IS NULL THEN 1 ELSE 0 END) AS null_especialidad_sk,
  SUM(CASE WHEN medico_sk      IS NULL THEN 1 ELSE 0 END) AS null_medico_sk,
  SUM(CASE WHEN estado_sk      IS NULL THEN 1 ELSE 0 END) AS null_estado_sk
FROM fact_cita;
""").iloc[0].to_dict()

null_keys = {k: int(v) for k, v in null_keys_row.items()}

neg_costs = int(q(conn, "SELECT COUNT(*) AS neg FROM fact_cita WHERE costo < 0").iloc[0, 0])


# --------------------------- 6) Export a CSV ---------------------------

EXP_DIR.mkdir(parents=True, exist_ok=True)
dim_paciente.to_csv(EXP_DIR / "dim_paciente.csv", index=False)
dim_fecha.to_csv(EXP_DIR / "dim_fecha.csv", index=False)
dim_especialidad.to_csv(EXP_DIR / "dim_especialidad.csv", index=False)
dim_medico.to_csv(EXP_DIR / "dim_medico.csv", index=False)
dim_estado.to_csv(EXP_DIR / "dim_estado_cita.csv", index=False)
fact_cita.to_csv(EXP_DIR / "fact_cita.csv", index=False)


# --------------------------- 7) Reporte JSON ---------------------------

report = {
    "db_path": str(db_path),
    "row_counts": counts,
    "fact_null_keys": null_keys,
    "fact_negative_costs": neg_costs,
    "notes": [
        "Dimensiones con claves sustitutas (SK) enteras y catálogos en UPPER.",
        "Se conserva 'NONE' como marcador explícito de faltantes en dimensiones de texto.",
        "Validaciones lógicas post-carga para simular FKs en SQLite (to_sql no las crea)."
    ],
}

(OUT_DIR / "DW_build_report.json").write_text(
    json.dumps(to_native(report), ensure_ascii=False, indent=2),
    encoding="utf-8"
)


# --------------------------- 8) Consultas de humo (impresión) ---------------------------

print("DW construido en:", db_path)
print("Filas:", counts)
print("Nulls en claves de hecho:", null_keys)
print("Costos negativos en fact_cita:", neg_costs)
print("Export CSV:", EXP_DIR)
print("Reporte JSON:", OUT_DIR / "DW_build_report.json")

print("\n-- TOP 5 especialidades por costo total --")
print(q(conn, """
SELECT e.especialidad, ROUND(SUM(f.costo),2) AS total_costo, COUNT(*) AS n_citas
FROM fact_cita f
JOIN dim_especialidad e ON e.especialidad_sk = f.especialidad_sk
GROUP BY 1 ORDER BY 2 DESC LIMIT 5;
"""))

print("\n-- Citas por estado --")
print(q(conn, """
SELECT s.estado_cita, COUNT(*) AS n
FROM fact_cita f
JOIN dim_estado_cita s ON s.estado_sk = f.estado_sk
GROUP BY 1 ORDER BY 2 DESC;
"""))

conn.close()
