@echo off
setlocal
cd /d "%~dp0"
echo.
echo  === NEXORA Stock : fabrication du programme ===
echo.
py -3 --version >nul 2>&1
if errorlevel 1 goto sans_python
echo  1/3 Tests automatiques...
py -3 -m unittest
if errorlevel 1 goto tests
echo  2/3 Installation de PyInstaller...
py -3 -m pip install --quiet --upgrade pyinstaller
if errorlevel 1 goto pyinstaller
echo  3/3 Fabrication de NEXORA-Stock.exe...
py -3 -m PyInstaller --noconfirm --clean --windowed --name "NEXORA-Stock" --icon "nexora_stock.ico" --add-data "nexora_stock.ico;." app.py
if errorlevel 1 goto echec
dist\NEXORA-Stock\NEXORA-Stock.exe --verifier
if errorlevel 1 goto verification
echo.
echo  OK : dist\NEXORA-Stock\NEXORA-Stock.exe  - programme fabrique et verifie.
if not "%~1"=="sanspause" pause
exit /b 0

:sans_python
echo  Python est introuvable. Installez Python 3.12 ou plus recent depuis python.org, case "py launcher" cochee.
goto fin_erreur
:tests
echo.
echo  LES TESTS ONT ECHOUE : rien n'est fabrique. Ne jamais livrer dans cet etat.
goto fin_erreur
:pyinstaller
echo  Impossible d'installer PyInstaller : verifiez la connexion Internet.
goto fin_erreur
:echec
echo  ECHEC de la fabrication. Si Smart App Control de Windows bloque, desactivez-le le temps de la fabrication.
goto fin_erreur
:verification
echo  Le programme fabrique ne passe pas la verification : ne pas livrer.
goto fin_erreur
:fin_erreur
if not "%~1"=="sanspause" pause
exit /b 1
