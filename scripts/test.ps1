$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$env:PYTHONUTF8 = '1'
& '.\.venv\Scripts\python.exe' -X utf8 -m pytest --junitxml=docs/04-testing/phase-2-pytest.xml
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& '.\.venv\Scripts\python.exe' -X utf8 -m ruff check backend scripts
exit $LASTEXITCODE
