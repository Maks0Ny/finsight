@echo off
setlocal
set "PYTHONIOENCODING=utf-8"
pushd "%~dp0" || exit /b 1
title FinSight
if not exist ".env" (
    echo Missing .env. See README.md for PostgreSQL setup and .env.example.
    goto error
)
if not exist "venv\Scripts\python.exe" (
    echo Creating the Python environment...
    python -m venv venv || goto error
    "venv\Scripts\python.exe" -m pip install -r backend\backend_requirements.txt || goto error
)
if not exist "frontend\node_modules\vite\bin\vite.js" (
    call npm.cmd --prefix frontend ci || goto error
)
"venv\Scripts\python.exe" -u -m scripts.start_finsight %*
if errorlevel 1 goto error
popd
exit /b 0

:error
echo FinSight could not start. See the message above.
popd
pause
exit /b 1
