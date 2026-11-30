@echo off
REM Builds "Armor Fitter.exe" so friends can run the app without installing Python.
REM Output: dist\Armor Fitter\ (the app folder) and dist\Armor-Fitter-Windows.zip
cd /d "%~dp0"
python -m pip install -r requirements.txt pyinstaller || goto :fail
python -m PyInstaller --noconfirm --clean --windowed --name "Armor Fitter" ^
  --add-data "models\original;models\original" ^
  --collect-all trimesh --collect-all manifold3d --collect-all shapely ^
  --collect-all rtree --hidden-import networkx ^
  app.py || goto :fail
mkdir "dist\Armor Fitter\profiles" 2>nul
copy /y "profiles\example.json" "dist\Armor Fitter\profiles\" >nul
copy /y "docs\measurements.md" "dist\Armor Fitter\How to measure.md" >nul
powershell -NoProfile -Command "Compress-Archive -Path 'dist\Armor Fitter' -DestinationPath 'dist\Armor-Fitter-Windows.zip' -Force" || goto :fail
echo.
echo Built dist\Armor-Fitter-Windows.zip
exit /b 0
:fail
echo Build failed.
exit /b 1
