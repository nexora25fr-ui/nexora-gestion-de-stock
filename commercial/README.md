# Documents commerciaux NEXORA Stock

| Fichier | Pour qui | Contenu |
| --- | --- | --- |
| `Catalogue_prix_NEXORA_Stock.pdf` | **Clients** (WhatsApp, e-mail) | Offres Boutique / Pro / Multi-sites, services, paiement |
| Politique de prix (confidentielle) | **NEXORA seulement** | **Volontairement absente du dépôt** : gardée sur le PC de NEXORA (fichier `.gitignore`) |

Sources modifiables : `catalogue.py` (textes), `_commun.py` (habillage). Pour refaire le PDF :
`python catalogue.py && node _pdf.js` (demande Node.js et Playwright).
