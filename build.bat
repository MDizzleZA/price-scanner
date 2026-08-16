@echo off
rem Builds the portable PriceScanner folder into dist\PriceScanner\
cd /d "%~dp0"
python -m PyInstaller ^
  --noconfirm --clean --onedir --noconsole ^
  --name PriceScanner ^
  --add-data "stores\stores.json;stores" ^
  --collect-submodules engines ^
  --collect-submodules stores ^
  --collect-all curl_cffi ^
  app.py
if errorlevel 1 exit /b 1
copy /y README.txt dist\PriceScanner\ >nul
echo.
echo Build done: dist\PriceScanner\  (copy that whole folder to the staff PC)
