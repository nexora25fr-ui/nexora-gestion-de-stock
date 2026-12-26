# NEXORA — Gestion de stock

Logiciel de **gestion de stock hors ligne** pour les commerces à plusieurs magasins et dépôts. Il est configuré au départ pour les **matériaux de construction et la plomberie**, mais reste utilisable dans d'autres métiers. Les montants sont en FCFA par défaut.

Il fait partie de la gamme NEXORA : même technologie, même habillage et même système de licence que **NEXORA Gestion commerciale** (dépôt `nexora-gestion`), mais les deux logiciels et leurs licences sont strictement séparés.

**Version 1.1.0.** Windows 10/11, Python 3.12+, Tkinter, SQLite. Bibliothèque standard seulement : aucun module à installer pour faire tourner le logiciel.

## Ce que fait le logiciel

| Module | Contenu |
| --- | --- |
| Emplacements | Magasins et dépôts (5 + 5 pour le premier client), avec un stock par emplacement |
| Articles | Références automatiques, familles et sous-familles, dimension, marque, unités entières ou décimales, conditionnement (carton de 50…), code-barres, stock minimum, prix |
| Entrées | Achats fournisseurs, retours clients, stock initial. Chaque ligne peut être rangée dans un emplacement différent (« Rangé dans »). Le coût moyen pondéré est recalculé automatiquement |
| Sorties | Vente, livraison sur chantier, casse, perte, usage interne, retour fournisseur. Un même bon peut regrouper des articles pris dans plusieurs magasins et dépôts : chaque ligne garde sa provenance (« Pris dans »), imprimée sur le bon. Refus si le stock est insuffisant à l'emplacement choisi |
| Transferts | D'un emplacement à l'autre, avec un bon imprimable à signer au départ et à l'arrivée |
| Annulation | Mouvements inverses, motif obligatoire, réservée au directeur. Rien n'est jamais effacé |
| Inventaires | Fiche de comptage « à l'aveugle », saisie au clavier ou à la douchette, écarts valorisés, ajustement par écart (les ventes pendant le comptage sont respectées) |
| Alertes | Articles à commander par fournisseur, quantité suggérée d'après les ventes réelles, ruptures, articles dormants |
| Rapports | Stock valorisé, stock par emplacement, stock à une date, mouvements, sorties par article, achats par fournisseur, valeur par emplacement. Ils couvrent tous les magasins et dépôts, quel que soit leur nombre, et rappellent leurs critères (emplacement, famille). Un contrôle croisé automatique les compare à un calcul indépendant. Impression, PDF ou vrai fichier Excel (.xlsx) |
| Import | Fichier Excel (.xlsx) ou CSV lus directement, colonnes reconnues par leur nom. Une simple liste peut aussi être collée |
| Sécurité | 4 rôles (directeur, gestionnaire, magasinier sans les prix d'achat ni la valeur du stock, consultation). Journal des actions et mouvements scellés (toute modification de la base hors logiciel est détectée), code de secours, code maître de l'éditeur |
| Espace NEXORA | Réservé à l'éditeur, ouvert par un code d'accès du jour (un PC, un jour) : droits des rôles et rôles personnalisés, identité légale (nom, IFU, RCCM, verrouillée après la licence), nouvelle clé, carnet de maintenance et fiche d'intervention, journal technique |
| Licence | Essai de 14 jours, puis lecture seule. Licence perpétuelle liée au PC, signée Ed25519, sans Internet |
| Sauvegardes | Enregistrement immédiat de chaque opération, brouillon des bons en cours de saisie (coupures de courant), copie automatique toutes les 30 minutes et à la fermeture, second dossier possible (clé USB), restauration contrôlée |

## Fichiers

| Fichier | Rôle |
| --- | --- |
| `app.py` | Programme principal : connexion, menu, barre d'état, vérification `--verifier` |
| `ecrans.py` | Tous les écrans et fenêtres de saisie |
| `ui.py` | Composants communs : tableaux triables, formulaires, recherche d'article avec douchette |
| `db.py` | Base de données et règles métier : stock par emplacement, coût moyen, bons, inventaires, rapports |
| `tableur.py` | Lecture et écriture Excel (.xlsx) et CSV sans module externe |
| `documents.py` | Bons et rapports imprimables (HTML, puis impression ou PDF depuis le navigateur) |
| `licence.py`, `ed25519.py` | Essai et licence (repris de la Gestion commerciale, séparés par le préfixe `NS2` ; l'offre et le nombre d'emplacements sont inscrits dans la clé) |
| `droits.py`, `theme.py` | Rôles et droits ; habillage NEXORA |
| `emetteur_licences_stock.py`, `Licences_Stock.bat` | **Outil de l'éditeur**, à garder sur la clé USB : licences, codes de réinitialisation, codes d'accès du jour (un client ou une tournée) |
| `Construire_exe.bat`, `Fabriquer_installateur.bat`, `installateur.iss` | Fabrication du programme et de l'installateur |
| `modeles_import/` | Modèles Excel vides à faire remplir par le client : articles et fournisseurs (feuille à remplir, mode d'emploi, exemples). Les mêmes que le bouton « Modèle » du logiciel |
| `demo.py`, `Demo_NEXORA_Stock.bat` | **Démonstration** : quincaillerie fictive (5 magasins, 5 dépôts, 3 mois d'activité), recréée à chaque lancement dans « NEXORA Stock DEMO », sous la licence du PC. `NEXORA-Stock.exe --demo`, ou le raccourci « NEXORA Stock - Démonstration » du menu Démarrer |
| `.github/workflows/installateur-windows.yml` | Fabrication automatique de l'installateur sur GitHub (onglet Actions) |
| `manuel_utilisation.html`, `Manuel_utilisation_NEXORA_Stock.pdf` | Manuel du client (installé avec le logiciel) |
| `documentation/` | Fabrication des manuels en PDF : `python fabriquer_manuels.py && node _pdf.js`. Le manuel d'utilisation est mis en page par `manuel_utilisation_pdf.py`, avec les captures de `images/` (refaites par `captures_manuel.py`, sur la démonstration) |
| `MANUEL_PROCEDURE.md` | **Confidentiel NEXORA** : fabrication, installation, licences, récupération d'accès, espace NEXORA |
| `fiche_maintenance.html` | **Interne NEXORA** : fiche pratique d'une page « faire une maintenance chez un client » (à imprimer) |
| `commercial/` | Catalogue de prix pour les clients (PDF). La politique de prix confidentielle n'est jamais mise dans le dépôt |

## Lancer et tester

```bash
python app.py              # lancer le logiciel (données dans ~/NEXORA Stock)
python -m unittest         # tous les tests (base, Excel, licence, rapports, espace NEXORA) : 91
python -m unittest test_rapports   # contrôle croisé de tous les rapports : 1+1, 5+5, 10+10, 3+12 et 20+20 emplacements
python app.py --verifier   # vérification sans fenêtre d'une installation
python app.py --demo       # démonstration : directeur (ou gestion, magasin, compta) / demo2026
```

## À ne jamais mettre dans ce dépôt

Ces fichiers sont écartés par le `.gitignore` :
- `cle_privee_EDITEUR.txt` ;
- `licences_emises*.csv`, `resets_emis*.csv` et `codes_admin_emis*.csv` ;
- les fichiers de tournée `codes_du_jour_*.txt` ;
- les bases `*.db` des clients.
