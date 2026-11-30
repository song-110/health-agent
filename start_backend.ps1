param(
    [string]$CsvPath = "tests\fixtures\smoke.csv"
)

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

$py = "C:\Users\Lenovo\miniconda3\python.exe"
if (-not (Test-Path -LiteralPath $py)) {
    $py = "python"
}

if ([System.IO.Path]::IsPathRooted($CsvPath)) {
    $resolvedCsv = $CsvPath
} else {
    $resolvedCsv = Join-Path $PSScriptRoot $CsvPath
}

Write-Host "Starting health backend: $resolvedCsv"
& $py main.py --serve --csv-path $resolvedCsv --interval 60
