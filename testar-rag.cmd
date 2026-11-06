@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Ambiente Python nao encontrado. Siga COMO_RODAR_WINDOWS.md primeiro.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -X utf8 -m backend.demo_rag %*
set "RAG_EXIT_CODE=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RAG_EXIT_CODE%
