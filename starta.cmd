@echo off
rem Double-click to start Powerfull. The first time, what is needed gets installed.
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Setting up Python, this takes a few minutes...
  python -m venv .venv || goto :error
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :error
)

rem Packages may have been added since the environment was created.
".venv\Scripts\python.exe" -c "import pypdf, PIL, xlrd, odf, pyarrow" 2>nul || ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :error

if not exist "frontend\dist\index.html" (
  echo Building the web app...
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
echo Something went wrong. See the message above.
pause
exit /b 1
