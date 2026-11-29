@echo off
rem Outil de l'editeur NEXORA : a garder sur la cle USB, dans le dossier "NEXORA Stock" (avec licence.py, ed25519.py,
rem emetteur_licences_stock.py). La cle privee cle_privee_EDITEUR.txt est cherchee ici ou dans le dossier au-dessus.
cd /d "%~dp0"
py -3 emetteur_licences_stock.py
pause
