@echo off
setlocal
cd /d "%~dp0"
if exist "..\..\work\pp3runtime\llama_cpp" set "PYTHONPATH=%CD%\..\..\work\pp3runtime"
if exist "..\..\work\model.gguf" set "PP3_GGUF=%CD%\..\..\work"
set "PY=python"
if exist "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" set "PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" serve.py
if errorlevel 1 pause
