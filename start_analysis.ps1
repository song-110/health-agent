$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

$py = "C:\Users\Lenovo\miniconda3\python.exe"
if (-not (Test-Path -LiteralPath $py)) {
    $py = "python"
}

Write-Host "Running one-off health analysis..."
& $py main.py --slow-brain-mode mock --chart
