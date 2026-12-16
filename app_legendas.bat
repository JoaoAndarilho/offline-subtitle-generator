@echo off
rem Abre o app. Também aceita videos/pastas arrastados para cima deste arquivo.
start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0app_legendas.py" %*
