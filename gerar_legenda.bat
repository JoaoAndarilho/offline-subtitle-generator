@echo off
rem Arraste um ou mais videos (ou pastas) para cima deste arquivo.
chcp 65001 >nul
"%~dp0.venv\Scripts\python.exe" "%~dp0gerar_legenda.py" %*
pause
