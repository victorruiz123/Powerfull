@echo off
rem Dubbelklicka for att starta appen. Forsta gangen installeras det som behovs.
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Skapar Python-miljon, det tar nagra minuter...
  python -m venv .venv || goto :error
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :error
)

rem Nya paket kan ha tillkommit sedan miljon skapades.
".venv\Scripts\python.exe" -c "import pypdf, PIL, xlrd, odf, pyarrow" 2>nul || ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :error

if not exist "frontend\dist\index.html" (
  echo Bygger webbappen...
  pushd frontend
  call npm install || goto :error
  call npm run build || goto :error
  popd
)

cd backend
"..\.venv\Scripts\python.exe" -m energy.cli serve --open
pause
exit /b

:error
echo.
echo Nagot gick fel. Se meddelandet ovan.
pause
exit /b 1
