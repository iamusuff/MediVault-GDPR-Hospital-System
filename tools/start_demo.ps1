# tools/start_demo.ps1 - Start MediVault on a FRESH demo database (for recording the demo video).
# Every run wipes demo_data/ and starts clean, so each take begins from the same state.
# Your real hospital.db / secret.key are never touched.
#
# Run from the project folder:
#   powershell -ExecutionPolicy Bypass -File tools\start_demo.ps1

$root = Split-Path $PSScriptRoot -Parent
$data = Join-Path $root "demo_data"
if (Test-Path $data) { Remove-Item -Recurse -Force $data }
New-Item -ItemType Directory -Force $data | Out-Null
$env:MEDIVAULT_DATA_DIR = $data
Write-Host "Fresh demo database in $data" -ForegroundColor Green
Write-Host "Opening http://localhost:8501  (press Ctrl+C here to stop)" -ForegroundColor Green
& (Join-Path $root ".venv\Scripts\streamlit.exe") run (Join-Path $root "app.py")
