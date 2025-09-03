# === Resumen RAW vs CLEAN al final de pytest ===
import os
import json
from pathlib import Path
from datetime import datetime
import pandas as pd

def _safe_to_datetime(series):
    # Intenta parsear múltiples formatos (incl. dayfirst)
    return pd.to_datetime(series, errors="coerce", infer_datetime_format=True, dayfirst=True)

def _summarize_raw(raw_json_path: Path):
    with open(raw_json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    pac = pd.DataFrame(data["pacientes"])
    cit = pd.DataFrame(data["citas_medicas"])

    # Parseos básicos para indicadores
    pac_fec = _safe_to_datetime(pac.get("fecha_nacimiento"))
    cit_fec = _safe_to_datetime(cit.get("fecha_cita"))

    today = pd.Timestamp.today().normalize()
    lower = pd.Timestamp("1990-01-01")
    upper = today + pd.DateOffset(years=5)

    resumen = {}
    # PACIENTES (RAW)
    resumen["raw_pacientes"] = {
        "total": int(len(pac)),
        "duplicados_id_paciente": int(pac["id_paciente"].duplicated().sum()) if "id_paciente" in pac else None,
        "nulos_%": {
            "edad": float(pac["edad"].isna().mean()*100) if "edad" in pac else None,
            "sexo": float(pac["sexo"].isna().mean()*100) if "sexo" in pac else None,
            "email": float(pac["email"].isna().mean()*100) if "email" in pac else None,
            "telefono": float(pac["telefono"].isna().mean()*100) if "telefono" in pac else None,
        },
        "fecha_nacimiento_parseable_%": float(pac_fec.notna().mean()*100) if pac_fec is not None else None,
        "top_sexo": pac.get("sexo", pd.Series(dtype=object)).astype(str).str.strip().str.upper().value_counts().head(5).to_dict(),
    }

    # CITAS (RAW)
    fk_missing = int((~cit["id_paciente"].isin(pac["id_paciente"])).sum()) if {"id_paciente"}.issubset(cit.columns) else None
    out_of_range = int(((cit_fec < lower) | (cit_fec > upper)).sum()) if cit_fec is not None else None
    resumen["raw_citas"] = {
        "total": int(len(cit)),
        "duplicados_id_cita": int(cit["id_cita"].duplicated().sum()) if "id_cita" in cit else None,
        "nulos_%": {
            "fecha_cita": float(cit["fecha_cita"].isna().mean()*100) if "fecha_cita" in cit else None,
            "especialidad": float(cit["especialidad"].isna().mean()*100) if "especialidad" in cit else None,
            "medico": float(cit["medico"].isna().mean()*100) if "medico" in cit else None,
            "estado_cita": float(cit["estado_cita"].isna().mean()*100) if "estado_cita" in cit else None,
        },
        "fecha_cita_parseable_%": float(cit_fec.notna().mean()*100) if cit_fec is not None else None,
        "citas_fuera_de_rango(1990..hoy+5a)": out_of_range,
        "citas_sin_paciente": fk_missing,
        "top_estado_cita": cit.get("estado_cita", pd.Series(dtype=object)).astype(str).str.strip().str.upper().value_counts().head(5).to_dict(),
        "costos_negativos": int((cit.get("costo").dropna() < 0).sum()) if "costo" in cit else None,
    }
    return resumen

def _summarize_clean(clean_dir: Path):
    pac_path = clean_dir / "pacientes_clean.csv"
    cit_path = clean_dir / "citas_medicas_clean.csv"

    if not pac_path.exists() or not cit_path.exists():
        return {"note": "No se encontraron archivos limpios en data/clean. Ejecuta la Parte 2 (limpieza)."}

    pac = pd.read_csv(pac_path)
    cit = pd.read_csv(cit_path)

    pac_fec = _safe_to_datetime(pac.get("fecha_nacimiento"))
    cit_fec = _safe_to_datetime(cit.get("fecha_cita"))

    today = pd.Timestamp.today().normalize()
    lower = pd.Timestamp("1990-01-01")
    upper = today + pd.DateOffset(years=5)

    fk_missing = int((~cit["id_paciente"].isin(pac["id_paciente"])).sum()) if {"id_paciente"}.issubset(cit.columns) else None
    out_of_range = int(((cit_fec < lower) | (cit_fec > upper)).sum()) if cit_fec is not None else None

    resumen = {}
    # PACIENTES (CLEAN)
    resumen["clean_pacientes"] = {
        "total": int(len(pac)),
        "duplicados_id_paciente": int(pac["id_paciente"].duplicated().sum()) if "id_paciente" in pac else None,
        "nulos_%": {
            "edad": float(pac["edad"].isna().mean()*100) if "edad" in pac else None,
            "sexo": float(pac["sexo"].isna().mean()*100) if "sexo" in pac else None,
            "email": float(pac["email"].isna().mean()*100) if "email" in pac else None,
            "telefono": float(pac["telefono"].isna().mean()*100) if "telefono" in pac else None,
        },
        "fecha_nacimiento_parseable_%": float(pac_fec.notna().mean()*100) if pac_fec is not None else None,
        "valores_sexo": set(map(str, pac.get("sexo", pd.Series(dtype=object)).dropna().unique())),
    }

    # CITAS (CLEAN)
    resumen["clean_citas"] = {
        "total": int(len(cit)),
        "duplicados_id_cita": int(cit["id_cita"].duplicated().sum()) if "id_cita" in cit else None,
        "nulos_%": {
            "fecha_cita": float(cit["fecha_cita"].isna().mean()*100) if "fecha_cita" in cit else None,
            "especialidad": float(cit["especialidad"].isna().mean()*100) if "especialidad" in cit else None,
            "medico": float(cit["medico"].isna().mean()*100) if "medico" in cit else None,
            "estado_cita": float(cit["estado_cita"].isna().mean()*100) if "estado_cita" in cit else None,
        },
        "fecha_cita_parseable_%": float(cit_fec.notna().mean()*100) if cit_fec is not None else None,
        "citas_fuera_de_rango(1990..hoy+5a)": out_of_range,
        "citas_sin_paciente": fk_missing,
        "valores_estado_cita": set(map(str, cit.get("estado_cita", pd.Series(dtype=object)).dropna().unique())),
        "costos_negativos": int((cit.get("costo").dropna() < 0).sum()) if "costo" in cit else None,
    }
    return resumen

def _format_summary_text(summary: dict) -> str:
    # Construye un texto legible para terminal + log
    lines = []
    lines.append("="*80)
    lines.append("RESUMEN DE HALLAZGOS (RAW vs CLEAN)")
    lines.append("="*80)

    # RAW
    if "raw_pacientes" in summary:
        rp = summary["raw_pacientes"]
        lines.append("\nRAW – PACIENTES")
        lines.append(f"- total: {rp.get('total')}")
        lines.append(f"- duplicados_id_paciente: {rp.get('duplicados_id_paciente')}")
        n = rp.get("nulos_%", {})
        lines.append(f"- nulos_%: edad={n.get('edad'):.2f} sexo={n.get('sexo'):.2f} email={n.get('email'):.2f} telefono={n.get('telefono'):.2f}")
        lines.append(f"- fecha_nacimiento_parseable_%: {rp.get('fecha_nacimiento_parseable_%'):.2f}")
        lines.append(f"- top_sexo: {rp.get('top_sexo')}")

    if "raw_citas" in summary:
        rc = summary["raw_citas"]
        lines.append("\nRAW – CITAS")
        lines.append(f"- total: {rc.get('total')}")
        lines.append(f"- duplicados_id_cita: {rc.get('duplicados_id_cita')}")
        n = rc.get("nulos_%", {})
        lines.append(f"- nulos_%: fecha_cita={n.get('fecha_cita'):.2f} especialidad={n.get('especialidad'):.2f} medico={n.get('medico'):.2f} estado_cita={n.get('estado_cita'):.2f}")
        lines.append(f"- fecha_cita_parseable_%: {rc.get('fecha_cita_parseable_%'):.2f}")
        lines.append(f"- citas_fuera_de_rango(1990..hoy+5a): {rc.get('citas_fuera_de_rango(1990..hoy+5a)')}")
        lines.append(f"- citas_sin_paciente: {rc.get('citas_sin_paciente')}")
        lines.append(f"- top_estado_cita: {rc.get('top_estado_cita')}")
        lines.append(f"- costos_negativos: {rc.get('costos_negativos')}")

    # CLEAN
    if "clean_pacientes" in summary:
        cp = summary["clean_pacientes"]
        lines.append("\nCLEAN – PACIENTES")
        lines.append(f"- total: {cp.get('total')}")
        lines.append(f"- duplicados_id_paciente: {cp.get('duplicados_id_paciente')}")
        n = cp.get("nulos_%", {})
        lines.append(f"- nulos_%: edad={n.get('edad'):.2f} sexo={n.get('sexo'):.2f} email={n.get('email'):.2f} telefono={n.get('telefono'):.2f}")
        lines.append(f"- fecha_nacimiento_parseable_%: {cp.get('fecha_nacimiento_parseable_%'):.2f}")
        lines.append(f"- valores_sexo: {sorted(list(cp.get('valores_sexo', [])))}")

    if "clean_citas" in summary:
        cc = summary["clean_citas"]
        lines.append("\nCLEAN – CITAS")
        lines.append(f"- total: {cc.get('total')}")
        lines.append(f"- duplicados_id_cita: {cc.get('duplicados_id_cita')}")
        n = cc.get("nulos_%", {})
        lines.append(f"- nulos_%: fecha_cita={n.get('fecha_cita'):.2f} especialidad={n.get('especialidad'):.2f} medico={n.get('medico'):.2f} estado_cita={n.get('estado_cita'):.2f}")
        lines.append(f"- fecha_cita_parseable_%: {cc.get('fecha_cita_parseable_%'):.2f}")
        lines.append(f"- citas_fuera_de_rango(1990..hoy+5a): {cc.get('citas_fuera_de_rango(1990..hoy+5a)')}")
        lines.append(f"- citas_sin_paciente: {cc.get('citas_sin_paciente')}")
        lines.append(f"- valores_estado_cita: {sorted(list(cc.get('valores_estado_cita', [])))}")
        lines.append(f"- costos_negativos: {cc.get('costos_negativos')}")

    lines.append("\n" + "="*80)
    return "\n".join(lines)

def pytest_terminal_summary(terminalreporter, exitstatus, config):
    """Imprime y guarda un resumen RAW vs CLEAN al final de pytest."""
    # Resolver ROOT y rutas ya usadas en conftest
    try:
        root = Path(__file__).resolve().parents[1]
    except NameError:
        root = Path.cwd()
    raw_candidates = [
        root / "data" / "raw" / "dataset_hospital.json",
        root / "data" / "raw" / "dataset_hospital 2.json",
        Path("/Users/franciscopena/Downloads") / "dataset_hospital 2.json",
    ]
    raw = next((p for p in raw_candidates if p.exists()), None)
    clean_dir = root / "data" / "clean"

    summary = {}
    if raw is not None:
        summary.update(_summarize_raw(raw))
    else:
        summary["raw_note"] = "No se encontró dataset RAW."

    summary.update(_summarize_clean(clean_dir))

    text = _format_summary_text(summary)

    # 1) Mostrar en terminal (se verá también con tee)
    terminalreporter.write_sep("=", "RESUMEN RAW vs CLEAN")
    for line in text.splitlines():
        terminalreporter.write_line(line)

    # 2) Guardar en logs con timestamp
    logs_dir = root / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    out = logs_dir / f"quality_summary_{ts}.log"
    out.write_text(text, encoding="utf-8")
    terminalreporter.write_line(f"\nResumen guardado en: {out}")
