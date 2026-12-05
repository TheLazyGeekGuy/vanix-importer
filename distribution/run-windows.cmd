@echo off
where py >nul 2>nul
if errorlevel 1 (
  python "%~dp0vanix-importer.pyz" %*
) else (
  py -3 "%~dp0vanix-importer.pyz" %*
)
exit /b
