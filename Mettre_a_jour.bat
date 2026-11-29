@echo off
setlocal
cd /d "%~dp0"
rem ====================================================================================================
rem  NEXORA Stock : met ce dossier a jour depuis GitHub (dernier code), puis propose de refabriquer.
rem  Demande Git pour Windows (git-scm.com). La premiere fois, GitHub demande de se connecter (navigateur).
rem  Les fichiers du logiciel sont remplaces par ceux de GitHub ; dist, build, installateur ne sont pas touches.
rem  Les DONNEES des clients ne sont pas dans ce dossier : elles ne sont jamais touchees.
rem ====================================================================================================
echo.
echo  === NEXORA Stock : mise a jour depuis GitHub ===
echo.
where git >nul 2>&1
if errorlevel 1 goto sans_git
tasklist /FI "IMAGENAME eq NEXORA-Stock.exe" 2>nul | find /I "NEXORA-Stock.exe" >nul
if not errorlevel 1 goto ouvert
if not exist ".git" (
    echo  Premiere utilisation : ce dossier est relie au depot GitHub.
    git init -q
    git remote add origin https://github.com/nexora25fr-ui/nexora-gestion-de-stock.git
)
echo  Telechargement de la derniere version...
git fetch origin main
if errorlevel 1 goto reseau
rem Bloc lu en entier AVANT d'etre execute : ce fichier peut etre remplace pendant la mise a jour sans risque.
(
    git reset --hard origin/main >nul
    if errorlevel 1 goto echec
    echo.
    echo  OK : dossier a jour.
    git log -1 --format="  Derniere modification : %%cd%%n  %%s" --date=format:"%%d/%%m/%%Y %%H:%%M"
    echo.
    choice /C ON /M "  Fabriquer l'installateur maintenant"
    if errorlevel 2 exit /b 0
    call Fabriquer_installateur.bat
    exit /b
)

:sans_git
echo  Git n'est pas installe. Installez "Git for Windows" depuis https://git-scm.com (options par defaut),
echo  puis relancez ce fichier.
pause
exit /b 1
:ouvert
echo  NEXORA Stock est OUVERT : fermez-le, puis relancez ce fichier.
pause
exit /b 1
:reseau
echo.
echo  Telechargement impossible : verifiez la connexion Internet et la connexion a votre compte GitHub.
pause
exit /b 1
:echec
echo  ECHEC de la mise a jour.
pause
exit /b 1
