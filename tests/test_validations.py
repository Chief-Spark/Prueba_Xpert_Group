# tests/test_validations.py
import pandas as pd

def _ensure_datetime(df, col):
    if not pd.api.types.is_datetime64_any_dtype(df[col]):
        df = df.copy()
        df[col] = pd.to_datetime(df[col], errors="coerce")
    return df

def test_fk_integrity(cit_clean, pac_clean):
    missing = (~cit_clean["id_paciente"].isin(pac_clean["id_paciente"])).sum()
    assert missing == 0, f"Citas huérfanas detectadas: {missing}"

def test_date_logical_order(cit_clean, pac_clean):
    cit = _ensure_datetime(cit_clean, "fecha_cita")
    pac = _ensure_datetime(pac_clean, "fecha_nacimiento")
    m = cit.merge(pac[["id_paciente", "fecha_nacimiento"]], on="id_paciente", how="left")
    bad = (m["fecha_cita"] < m["fecha_nacimiento"]).sum()
    assert bad == 0, f"Citas antes del nacimiento: {bad}"

def test_age_in_cita_range(cit_clean, pac_clean):
    cit = _ensure_datetime(cit_clean, "fecha_cita")
    pac = _ensure_datetime(pac_clean, "fecha_nacimiento")
    m = cit.merge(pac[["id_paciente","fecha_nacimiento"]], on="id_paciente", how="left")
    edad_en_cita = ((m["fecha_cita"] - m["fecha_nacimiento"]).dt.days / 365.25)
    out = edad_en_cita.dropna().pipe(lambda s: (s < 0) | (s > 120)).sum()
    assert out == 0, f"Edades en cita fuera de rango (0-120): {out}"

def test_cita_date_range(cit_clean):
    cit = _ensure_datetime(cit_clean, "fecha_cita")
    lower = pd.Timestamp("1990-01-01")
    upper = pd.Timestamp.today().normalize() + pd.DateOffset(years=5)
    out = cit["fecha_cita"].dropna().pipe(lambda s: (s < lower) | (s > upper)).sum()
    assert out == 0, f"Fechas de cita fuera de rango operativo: {out}"
