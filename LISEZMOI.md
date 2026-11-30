# NEXORA - GESTION DE STOCK — nouveautés par version

## Version 1.0.0 — première version (livraison client : mercredi 2 décembre 2026)
- Stock par emplacement (magasins et dépôts), coût moyen pondéré, bons d'entrée, de sortie et de transfert imprimables.
- Annulation par mouvements inverses (directeur, motif obligatoire) : rien n'est jamais effacé.
- Inventaires : fiche de comptage à l'aveugle, saisie à la douchette, écarts valorisés, ajustement par écart.
- Alertes : articles à commander par fournisseur (quantité suggérée d'après les sorties réelles), ruptures, dormants.
- Rapports imprimables / PDF / Excel (.xlsx), import du catalogue depuis Excel ou une simple liste collée.
- 4 rôles, journal des actions, code de secours, code maître de l'éditeur.
- Licence : essai 14 jours puis lecture seule ; licence perpétuelle liée au PC (préfixe NS1, séparée de la Gestion
  commerciale) ; outil de l'éditeur `emetteur_licences_stock.py` (même clé privée que la Gestion commerciale).
- Sauvegarde automatique quotidienne (30 jours), sauvegarde sur clé USB, restauration contrôlée.
- Installateur Windows (Inno Setup) fabriqué sur le PC de NEXORA ou automatiquement sur GitHub ; vérification `--verifier`.
- Licence : l'offre (Boutique 2, Pro 5, Multi-sites 12+) est inscrite dans la clé (préfixe NS2) et limite les emplacements actifs.
- Journal et mouvements scellés : toute modification du fichier de données hors du logiciel est signalée au directeur.
- Coupures de courant : écriture immédiate sur le disque, brouillon automatique du bon en cours, sauvegardes toutes les 30 min
  et à la fermeture, copie automatique vers un 2e emplacement (clé USB, autre disque, OneDrive).
- Fiche article : stock de départ saisi à la création ; affichage adapté aux écrans agrandis (125 %, 150 %).
