@echo off
setlocal
cd /d "%~dp0"
echo.
echo  === NEXORA Stock : fabrication du programme ===
echo.
py -3 --version >nul 2>&1
if errorlevel 1 goto sans_python

rem NEXORA Stock ne doit pas etre ouvert : un programme ouvert verrouille ses fichiers
tasklist /FI "IMAGENAME eq NEXORA-Stock.exe" 2>nul | find /I "NEXORA-Stock.exe" >nul
if not errorlevel 1 goto ouvert
if exist "dist\NEXORA-Stock" rmdir /s /q "dist\NEXORA-Stock" >nul 2>&1
if exist "dist\NEXORA-Stock" goto verrou

echo  1/4 Tests automatiques...
py -3 -m unittest
if errorlevel 1 goto tests
echo  2/4 Installation de PyInstaller...
py -3 -m pip install --quiet --upgrade pyinstaller
if errorlevel 1 goto pyinstaller
echo  3/4 Fabrication de NEXORA-Stock.exe...
py -3 -m PyInstaller --noconfirm --clean --windowed --name "NEXORA-Stock" --icon "nexora_stock.ico" --add-data "nexora_stock.ico;." app.py
if errorlevel 1 goto echec
echo  4/4 Verification du programme fabrique...
dist\NEXORA-Stock\NEXORA-Stock.exe --verifier
if errorlevel 1 goto verification
echo.
echo  OK : dist\NEXORA-Stock\NEXORA-Stock.exe  - programme fabrique et verifie.
if not "%~1"=="sanspause" pause
exit /b 0

:sans_python
echo  Python est introuvable. Installez Python 3.12 ou plus recent depuis python.org, case "py launcher" cochee.
goto fin_erreur
:ouvert
echo.
echo  NEXORA Stock est OUVERT sur ce PC : fermez-le (toutes ses fenetres), puis relancez ce fichier.
echo  S'il ne semble pas ouvert : Gestionnaire des taches (Ctrl+Maj+Echap), NEXORA-Stock.exe, Fin de tache.
goto fin_erreur
:verrou
echo.
echo  Impossible d'effacer l'ancienne version (dossier dist\NEXORA-Stock) : un fichier est encore utilise.
echo  Fermez NEXORA Stock et les fenetres ouvertes dans ce dossier, attendez 30 secondes (antivirus) et relancez.
echo  Si cela persiste : redemarrez le PC, ou supprimez le dossier dist a la main, puis relancez.
goto fin_erreur
:tests
echo.
echo  LES TESTS ONT ECHOUE : rien n'est fabrique. Ne jamais livrer dans cet etat.
goto fin_erreur
:pyinstaller
echo  Impossible d'installer PyInstaller : verifiez la connexion Internet.
goto fin_erreur
:echec
echo.
echo  ECHEC de la fabrication. Verifiez que NEXORA Stock est ferme, puis relancez.
echo  Si Smart App Control de Windows bloque, desactivez-le le temps de la fabrication.
goto fin_erreur
:verification
echo  Le programme fabrique ne passe pas la verification : ne pas livrer. Detail dans "NEXORA Stock\verification.txt".
goto fin_erreur
:fin_erreur
if not "%~1"=="sanspause" pause
exit /b 1
