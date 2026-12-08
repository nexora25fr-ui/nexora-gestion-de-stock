# Documents commerciaux NEXORA Stock

| Fichier | Pour qui | Contenu |
| --- | --- | --- |
| `Catalogue_prix_NEXORA_Stock.pdf` | **Clients** (WhatsApp, e-mail) | Offres Boutique / Pro / Multi-sites, services, paiement |
| `Depliant_NEXORA_Stock_IMPRIMEUR.pdf` | **Imprimeur**, puis prospects | Dépliant A4 3 volets (pli roulé 100/100/97 mm), recto-verso, fonds perdus 3 mm (page 303 × 216 mm). Aperçus avec traits de coupe et de pli : `Depliant_apercu_*.png` |
| Politique de prix (confidentielle) | **NEXORA seulement** | **Volontairement absente du dépôt** : gardée sur le PC de NEXORA (fichier `.gitignore`) |

Sources modifiables : `catalogue.py` (textes), `_commun.py` (habillage). Pour refaire le PDF :
`python catalogue.py && node _pdf.js` (demande Node.js et Playwright).

Dépliant : `depliant.py` (textes et mise en page), images dans `depliant_img/` (le QR code ouvre WhatsApp). Pour le refaire :
`python depliant.py && node _pdf_depliant.js` (ajouter `--hd DOSSIER` pour des JPEG/PNG 300 dpi de secours).
