$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

$py = "C:\Users\Lenovo\miniconda3\python.exe"
if (-not (Test-Path -LiteralPath $py)) {
    $py = "python"
}

$csv = Join-Path $PSScriptRoot "output\dynamic_2026_h1.csv"
Write-Host "Starting demo backend: $csv"
& $py main.py --serve --csv-path $csv --demo-stream --interval 5
