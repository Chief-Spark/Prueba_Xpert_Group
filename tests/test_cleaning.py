# tests/test_cleaning.py
import numpy as np
import pandas as pd

CAT_SEXO = {"MASCULINO", "FEMENINO"}
CAT_ESTADO = {"PENDIENTE", "COMPLETADA", "CANCELADA"}

def test_unique_id_paciente(pac_clean):
    assert pac_clean["id_paciente"].is_unique, "id_paciente debe ser único en limpio"

def test_sexo_catalog(pac_clean):
    # Aceptar nulos si existen; los no nulos deben pertenecer al catálogo
    vals = set(pac_clean["sexo"].dropna().unique())
    assert vals.issubset(CAT_SEXO), f"Valores fuera de catálogo en sexo: {vals - CAT_SEXO}"

def test_estado_catalog(cit_clean):
    vals = set(cit_clean["estado_cita"].dropna().unique())
    assert vals.issubset(CAT_ESTADO), f"Valores fuera de catálogo en estado_cita: {vals - CAT_ESTADO}"

def test_cost_non_negative_or_null(cit_clean):
    neg = cit_clean["costo"].dropna() < 0
    assert neg.sum() == 0, f"Hay costos negativos: {int(neg.sum())}"

def test_age_consistency(pac_clean):
    # Edad calculada desde fecha_nacimiento ≈ edad (tolerancia ±1 año)
    # Si fecha_nacimiento quedó en str, intentar parseo
    if not np.issubdtype(pac_clean["fecha_nacimiento"].dtype, np.datetime64):
        pac_clean = pac_clean.copy()
        pac_clean["fecha_nacimiento"] = pd.to_datetime(pac_clean["fecha_nacimiento"], errors="coerce")
    today = pd.Timestamp.today().normalize()
    edad_calc = ((today - pac_clean["fecha_nacimiento"]).dt.days / 365.25).round(0)
    mask = pac_clean["edad"].notna() & edad_calc.notna()
    dif = (pac_clean.loc[mask, "edad"].round(0) - edad_calc.loc[mask]).abs()
    assert (dif <= 1).all(), "Hay edades con diferencia > 1 año respecto a la calculada"
