@echo off
setlocal
cd /d "%~dp0"
call Construire_exe.bat sanspause
if errorlevel 1 goto erreur
rem Recherche d'Inno Setup (version 6 ou plus recente, installe pour tous ou pour moi seul)
set "ISCC="
for /f "delims=" %%P in ('where ISCC.exe 2^>nul') do set "ISCC=%%P"
for /d %%D in ("%ProgramFiles(x86)%\Inno Setup*") do if exist "%%D\ISCC.exe" set "ISCC=%%D\ISCC.exe"
for /d %%D in ("%ProgramFiles%\Inno Setup*") do if exist "%%D\ISCC.exe" set "ISCC=%%D\ISCC.exe"
for /d %%D in ("%LocalAppData%\Programs\Inno Setup*") do if exist "%%D\ISCC.exe" set "ISCC=%%D\ISCC.exe"
if not defined ISCC goto sans_inno
echo.
echo  Inno Setup trouve : %ISCC%
"%ISCC%" installateur.iss
if errorlevel 1 goto erreur
echo.
echo  OK : l'installateur est dans le dossier "installateur" (Installer_NEXORA_Stock_1.0.0.exe).
pause
exit /b 0
:sans_inno
echo.
echo  Inno Setup est introuvable. Le programme lui-meme est pret : dist\NEXORA-Stock\NEXORA-Stock.exe
echo  Pour fabriquer l'installateur : installez Inno Setup gratuitement depuis https://jrsoftware.org/isdl.php
echo  (options par defaut), puis relancez ce fichier.
pause
exit /b 1
:erreur
echo  ECHEC : l'installateur n'a pas ete fabrique.
pause
exit /b 1
