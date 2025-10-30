#!/bin/bash
# Activate venv and generate an interactive graph for a chosen major

cd "$(dirname "$0")"
source .venv/bin/activate

echo "Available majors:"
python - <<'PY'
from msumap import MSUMap
m = MSUMap()
m.import_data("20250919_Registrars_Data(in).csv", "CNS_Majors_Data.xlsx")
print(", ".join(m.get_all_majors()))
PY

echo ""
read -p "Enter a major (e.g., CMSE, CEM, PHY): " major

python - <<PY
from msumap import MSUMap
from visualization_utils import export_major_to_html

m = MSUMap()
m.import_data("20250919_Registrars_Data(in).csv", "CNS_Majors_Data.xlsx")

export_major_to_html(
    m, "${major}", f"out/{major}_interactive.html",
    same_subject="${major}",
    levels=[100,200,300,400],
    hide_isolated=True,
    left_to_right=True
)
print(f"✅ Saved: out/{major}_interactive.html")
PY

open "out/${major}_interactive.html"
