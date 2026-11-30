@echo off
setlocal
cd /d "%~dp0"
rem ====================================================================================================
rem  NEXORA Stock : DEMONSTRATION pour les prospects.
rem  Une quincaillerie FICTIVE (5 magasins, 5 depots, 3 mois d'activite) est recreee a chaque lancement
rem  dans le dossier "NEXORA Stock DEMO" : les vraies donnees ne sont jamais touchees.
rem  Connexion : directeur (ou gestion, magasin, compta) / mot de passe : demo2026
rem ====================================================================================================
if exist "dist\NEXORA-Stock\NEXORA-Stock.exe" (
    start "" "dist\NEXORA-Stock\NEXORA-Stock.exe" --demo
) else if exist "NEXORA-Stock.exe" (
    start "" "NEXORA-Stock.exe" --demo
) else (
    python app.py --demo
)
