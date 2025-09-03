Prueba Técnica XpertGroup — Calidad de Datos Hospitalarios

Pipeline de exploración, limpieza, validación automática y simulación de migración a un Data Warehouse (modelo estrella) a partir de un dataset hospitalario.

📁 Estructura del proyecto
prueba_xpertgroup/
├─ data/
│  ├─ raw/                  # dataset_hospital.json (original)
│  └─ clean/                # *outputs* de limpieza (CSV/Parquet)
├─ notebooks/
│  └─ 01_analisis_limpieza_validacion.ipynb
├─ scripts/
│  └─ 04_dw_migration.py    # ETL → SQLite (modelo estrella)
├─ tests/
│  ├─ conftest.py           # fixtures + resumen RAW vs CLEAN (log)
│  ├─ test_ingest.py
│  ├─ test_cleaning.py
│  ├─ test_validations.py
│  └─ (opc) test_raw_*.py   # diagnósticos/fallas esperadas del RAW
├─ informe/
│  ├─ figs/                 # gráficos para el PDF
│  ├─ issues/               # CSVs con casos problemáticos
│  ├─ indicadores_*.tex     # tablas LaTeX (Parte 3)
│  ├─ tabla_fechas_*.tex    # tablas LaTeX (fechas)
│  ├─ DW_build_report.json  # reporte ETL DW
│  └─ (tu proyecto LaTeX)   # main.tex, secciones, etc.
├─ data/warehouse/
│  ├─ hospital_dw.sqlite    # DW simulado (SQLite)
│  └─ export/               # dimensiones + hechos (CSV)
├─ logs/                    # salidas de pytest y jobs
├─ requirements.txt
└─ README.md

🚀 Quickstart
cd /Users/franciscopena/prueba_xpertgroup

# (Opcional) entorno aislado
python3 -m venv venv
source venv/bin/activate

# Dependencias
python -m pip install -r requirements.txt


Coloca el dataset original en data/raw/dataset_hospital.json.

🔎 Parte 1 y 2 (Exploración + Limpieza/Validación)

Ejecuta el notebook notebooks/01_analisis_limpieza_validacion.ipynb.

Artefactos principales:

data/clean/pacientes_clean.csv, data/clean/citas_medicas_clean.csv

informe/issues/*.csv, informe/figs/*.png

informe/tabla_fechas_*.tex, informe/indicadores_*.tex

En la limpieza se normalizan fechas, edad coherente, catálogos (sexo, estado_cita), unicidad de llaves y referencialidad, costos no negativos.
Marcadores explícitos: NONE (faltante) y estado operativo adicional REPROGRAMADA (documentado).

✅ Bonus — Pruebas automáticas (pytest + Pandera)
Ejecutar con log completo y resumen RAW vs CLEAN
cd /Users/franciscopena/prueba_xpertgroup
mkdir -p logs
python3 -u -m pytest -vv -rA -o console_output_style=classic --color=no |& tee "logs/pytest_$(date '+%Y-%m-%d_%H-%M-%S').log"


El hook en tests/conftest.py genera un resumen comparativo:

logs/quality_summary_<timestamp>.log → “RAW – hallazgos” y “CLEAN – hallazgos”.

Ejecutar subset:

pytest tests/test_cleaning.py -vv -rA
pytest -k raw_strict -vv -rA          # si creas tests que fallen adrede en RAW

📊 Parte 3 — Indicadores antes vs. después

En el notebook se exportan:

informe/indicadores_pacientes.tex, informe/indicadores_citas.tex

Barras comparativas + radar: informe/figs/*.png

Incluye en tu LaTeX con \input{...} y \includegraphics{...}.

🗄️ Bonus — Simulación de DW (modelo estrella)
Ejecutar ETL a SQLite
python -u scripts/04_dw_migration.py | tee "logs/dw_$(date '+%Y-%m-%d_%H-%M-%S').log"


Salida:

Base: data/warehouse/hospital_dw.sqlite

Export CSV: data/warehouse/export/

Reporte: informe/DW_build_report.json

Consultas de validación (ejemplo):

sqlite3 data/warehouse/hospital_dw.sqlite 'SELECT COUNT(*) FROM fact_cita;'
sqlite3 data/warehouse/hospital_dw.sqlite 'SELECT estado_cita, COUNT(*) FROM dim_estado_cita GROUP BY 1;'


Notas DW: claves sustitutas (SK), id_cita como degenerada, NONE como faltante explícito. En SQLite las FKs no se crean vía to_sql, por eso se validan lógicamente y se crean índices.

🧪 Catálogos y reglas (resumen)

sexo ∈ {MASCULINO, FEMENINO, NONE} (NONE = faltante explícito).

estado_cita ∈ {PENDIENTE, COMPLETADA, CANCELADA, REPROGRAMADA, NONE} (documentados).

Rango de edad: 0–120; coherencia con fecha de nacimiento (±1 año).

Fechas válidas y parseables; citas no antes del nacimiento; integridad referencial.

Costos ≥ 0.

Si tu negocio restringe aún más los catálogos, ajusta constantes en tests/test_cleaning.py.

📝 Compilar el informe (LaTeX)

Desde la carpeta donde está tu main.tex:

latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex


Asegúrate de incluir en el preámbulo:

\usepackage{booktabs}
\usepackage{graphicx}
\usepackage{float}
\usepackage{tabularx} % si usas X

🧰 Comandos útiles
# Ver últimos logs
ls -t logs | head
less logs/pytest_YYYY-MM-DD_HH-MM-SS.log
less logs/quality_summary_YYYY-MM-DD_HH-MM-SS.log

# Ejecutar solo un test
pytest tests/test_validations.py::test_fk_integrity -vv

🐞 Troubleshooting

pip: command not found → python3 -m ensurepip --upgrade y luego python3 -m pip install -r requirements.txt.

ModuleNotFoundError: pandas → instala dependencias (arriba).

FileNotFoundError data/raw → coloca dataset_hospital.json en data/raw/.

no tests ran → ejecuta pytest -vv -rA (no ejecutes conftest.py directo).

Warnings de fechas → ya mitigados; usamos pd.to_datetime(..., errors="coerce").

int64 is not JSON serializable → resuelto en 04_dw_migration.py con to_native().

📦 Reproducibilidad

Instalar dependencias.

Colocar dataset en data/raw/.

Ejecutar notebook (Partes 1–3).

Ejecutar tests (pytest) y revisar logs/quality_summary_*.log.

Ejecutar ETL DW (scripts/04_dw_migration.py) y revisar informe/DW_build_report.json.

Compilar PDF LaTeX.

📄 Licencia / Autor

Uso académico/técnico para la prueba XpertGroup.

Autor: Francisco Peña.