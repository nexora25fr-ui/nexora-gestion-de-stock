# NEXORA - GESTION DE STOCK — nouveautés par version

## Version 1.1.1 — petits écrans et « Afficher le mot de passe »
- **Paramètres** : les boutons « Enregistrer » et « Changer mon mot de passe » sont toujours visibles, même sur un portable
  1366 × 768 ou avec un affichage agrandi (avant, le texte du bouton Enregistrer pouvait être caché). Si l'écran est trop petit,
  le haut de la page défile avec une barre de défilement.
- **Case « Afficher le mot de passe »** dans toutes les fenêtres où l'on tape un mot de passe : nouvel utilisateur,
  réinitialisation par le directeur, « Mon mot de passe », premier compte, code de secours.
- Mise à jour chez un client : lancez le nouvel installateur par-dessus ; données et licence conservées. Le journal technique
  note « Mise à jour du logiciel 1.1.0 → 1.1.1 ». L'outil de l'éditeur ne change pas (inutile de recopier la clé USB).

## Version 1.1.0 — espace NEXORA (maintenance)
- **Espace NEXORA**, réservé à l'éditeur : lien « Espace NEXORA (maintenance) » sur l'écran de connexion, ouvert par un
  **code d'accès du jour** signé pour CE PC et CE jour (préfixe NSA). Aucun secret dans le logiciel ; un code de la Gestion
  commerciale (NXA) n'ouvre pas NEXORA Stock. Chaque visite est notée au journal du client (utilisateur « NEXORA »).
- Onglets : licence et état (emplacements, sauvegardes, intégrité, nouvelle clé), **rôles et droits** (droits des rôles prévus,
  rôles personnalisés), **identité de l'entreprise**, **carnet de maintenance** avec fiche d'intervention imprimable,
  **journal technique** (mises à jour, licences, codes refusés, réglages).
- Nom, IFU et RCCM **verrouillés** pour le directeur une fois la licence activée (un champ vide peut encore être rempli).
- Le directeur garde tous les droits et continue de créer, bloquer et dépanner les comptes de ses employés.
- Outil de l'éditeur : option 3 (code du jour pour un client) et option 4 (codes d'une tournée, fichier
  `codes_du_jour_stock_AAAA-MM-JJ.txt`), registre `codes_admin_emis_stock.csv`.
- 23 nouveaux tests (91 au total). Vérification `--verifier` étendue à l'espace NEXORA.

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
