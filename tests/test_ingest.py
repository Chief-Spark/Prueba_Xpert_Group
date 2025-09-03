# tests/test_ingest.py
import pandas as pd

def test_raw_has_basic_columns(pac_raw, cit_raw):
    assert {"id_paciente", "nombre"}.issubset(pac_raw.columns)
    assert {"id_cita", "id_paciente", "fecha_cita"}.issubset(cit_raw.columns)

def test_clean_artifacts_exist(pac_clean, cit_clean):
    # El pipeline de limpieza debió exportarlos
    assert len(pac_clean) > 0
    assert len(cit_clean) > 0
