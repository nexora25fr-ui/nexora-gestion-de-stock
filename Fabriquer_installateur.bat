@echo off
setlocal
cd /d "%~dp0"
call Construire_exe.bat sanspause
if errorlevel 1 goto erreur

rem ---- Recherche d'Inno Setup (ISCC.exe), dans cet ordre :
rem 1) chemin deja memorise  2) PATH  3) dossiers habituels  4) registre Windows  5) on le demande
set "ISCC="
if exist chemin_iscc.txt set /p ISCC=<chemin_iscc.txt
if defined ISCC if not exist "%ISCC%" set "ISCC="
if not defined ISCC for /f "delims=" %%P in ('where ISCC.exe 2^>nul') do set "ISCC=%%P"
if not defined ISCC for /d %%D in ("%ProgramFiles(x86)%\Inno Setup*") do if exist "%%D\ISCC.exe" set "ISCC=%%D\ISCC.exe"
if not defined ISCC for /d %%D in ("%ProgramFiles%\Inno Setup*") do if exist "%%D\ISCC.exe" set "ISCC=%%D\ISCC.exe"
if not defined ISCC for /d %%D in ("%LocalAppData%\Programs\Inno Setup*") do if exist "%%D\ISCC.exe" set "ISCC=%%D\ISCC.exe"
if not defined ISCC call :registre "HKLM\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1"
if not defined ISCC call :registre "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1"
if not defined ISCC call :registre "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1"
if not defined ISCC call :registre "HKLM\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 7_is1"
if not defined ISCC call :registre "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 7_is1"
if not defined ISCC call :registre "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 7_is1"
if not defined ISCC call :registre "HKLM\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 5_is1"
if not defined ISCC goto demander

:fabriquer
> chemin_iscc.txt echo %ISCC%
echo.
echo  Inno Setup : %ISCC%
"%ISCC%" installateur.iss
if errorlevel 1 goto erreur
echo.
echo  OK : l'installateur est pret :
echo       %~dp0installateur\Installer_NEXORA_Stock_1.0.0.exe
pause
exit /b 0

:demander
echo.
echo  Inno Setup n'a pas ete trouve automatiquement.
echo  Ouvrez le dossier d'Inno Setup dans l'Explorateur, GLISSEZ le fichier ISCC.exe dans cette fenetre,
echo  puis appuyez sur Entree. (Il sera memorise pour les prochaines fois.)
set "ISCC="
set /p "ISCC=ISCC.exe : "
if not defined ISCC goto sans_inno
set "ISCC=%ISCC:"=%"
if exist "%ISCC%\ISCC.exe" set "ISCC=%ISCC%\ISCC.exe"
if not exist "%ISCC%" goto sans_inno
goto fabriquer

:registre
for /f "tokens=2,*" %%A in ('reg query "%~1" /v InstallLocation 2^>nul ^| find "InstallLocation"') do if exist "%%BISCC.exe" set "ISCC=%%BISCC.exe"
for /f "tokens=2,*" %%A in ('reg query "%~1" /v InstallLocation 2^>nul ^| find "InstallLocation"') do if exist "%%B\ISCC.exe" set "ISCC=%%B\ISCC.exe"
exit /b 0

:sans_inno
echo.
echo  Fichier ISCC.exe introuvable. Le programme lui-meme est pret : dist\NEXORA-Stock\NEXORA-Stock.exe
echo  Installez Inno Setup depuis https://jrsoftware.org/isdl.php (options par defaut), puis relancez ce fichier.
pause
exit /b 1

:erreur
echo  ECHEC : l'installateur n'a pas ete fabrique.
pause
exit /b 1
