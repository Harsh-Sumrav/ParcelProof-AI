@echo off
cd /d "%~dp0"
setlocal
set "PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "..\..\work\deps\onnxruntime" (
 set "PYTHONPATH=%CD%\..\..\work\deps"
 set "PP_CACHE=%CD%\..\..\work"
) else (
 set "PY=python"
)
"%PY%" serve.py
pause
