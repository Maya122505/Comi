$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$tempPath = Join-Path $projectRoot '.tmp'
New-Item -ItemType Directory -Force -Path $tempPath | Out-Null
$env:TEMP = $tempPath
$env:TMP = $tempPath
$env:PYTHONUTF8 = '1'
if (-not (Test-Path -LiteralPath '.venv/Scripts/python.exe')) {
    python -X utf8 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create venv.' }
}
& '.\.venv\Scripts\python.exe' -X utf8 -m pip install -r requirements.lock.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
& '.\.venv\Scripts\python.exe' -X utf8 -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency compatibility check failed.' }
