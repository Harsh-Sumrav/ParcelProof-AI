$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$workspace = Join-Path $PSScriptRoot '..\..\work'
$python = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
$model = Join-Path $workspace 'model.gguf'
if ((Test-Path $model) -and (Test-Path $python) -and (Test-Path "$workspace\cpu\llama_cpp")) {
    $env:PYTHONPATH = "$workspace\cpu;$workspace\lib"
    if ((Get-FileHash $model).Hash -ne '6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e') { throw 'Unexpected model checksum' }
    & $python serve.py --model $model
} elseif (Test-Path '.venv\Scripts\python.exe') {
    & .\.venv\Scripts\python.exe serve.py --model model.gguf
} else {
    Write-Host 'Open index.html for offline replay, or see README.md to install the model.'
}
