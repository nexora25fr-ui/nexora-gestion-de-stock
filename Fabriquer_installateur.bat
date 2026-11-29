@echo off
setlocal
cd /d "%~dp0"
call Construire_exe.bat sanspause
if errorlevel 1 goto erreur
set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%LocalAppData%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC goto sans_inno
"%ISCC%" installateur.iss
if errorlevel 1 goto erreur
echo.
echo  OK : l'installateur est dans le dossier "installateur" (Installer_NEXORA_Stock_1.0.0.exe).
pause
exit /b 0
:sans_inno
echo  Inno Setup 6 est introuvable : installez-le gratuitement depuis jrsoftware.org, puis relancez.
pause
exit /b 1
:erreur
echo  ECHEC : l'installateur n'a pas ete fabrique.
pause
exit /b 1
