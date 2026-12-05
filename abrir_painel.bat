@echo off
REM Abre o Painel de desempenho PSCPP no navegador (http://127.0.0.1:8765). Feche esta janela para parar.
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
.venv\Scripts\python.exe painel\servidor.py
pause
