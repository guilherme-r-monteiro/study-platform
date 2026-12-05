# Instala e roda o transcritor GPU da plataforma PSCPP neste computador (placa NVIDIA, rede Tailscale).
# Uso (PowerShell): irm http://pscpp/remoto/instalar.ps1 | iex
$ErrorActionPreference = 'Stop'
$pasta = Join-Path $env:LOCALAPPDATA 'pscpp-transcritor'
New-Item -ItemType Directory -Force $pasta | Out-Null
Set-Location $pasta
if (-not (Get-Command py -ErrorAction SilentlyContinue) -and -not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host 'Instalando Python 3.12…'
    winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
    $env:PATH = [Environment]::GetEnvironmentVariable('PATH', 'User') + ';' + [Environment]::GetEnvironmentVariable('PATH', 'Machine')
}
$py = if (Get-Command py -ErrorAction SilentlyContinue) { 'py' } else { 'python' }
if (-not (Test-Path .venv)) { & $py -3.12 -m venv .venv 2>$null; if (-not (Test-Path .venv)) { & $py -m venv .venv } }
& .\.venv\Scripts\python.exe -m pip install -q --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -q faster-whisper truststore nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*"
Invoke-RestMethod http://pscpp/remoto/trabalhador.py | Out-File -Encoding utf8 trabalhador.py
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
& .\.venv\Scripts\python.exe trabalhador.py --servidor http://pscpp
