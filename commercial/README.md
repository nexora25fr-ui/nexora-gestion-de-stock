# Documents commerciaux NEXORA Stock

| Fichier | Pour qui | Contenu |
| --- | --- | --- |
| `Catalogue_prix_NEXORA_Stock.pdf` | **Clients** (WhatsApp, e-mail) | Offres Boutique / Pro / Multi-sites, services, paiement |
| `Politique_prix_NEXORA_Stock_CONFIDENTIEL.pdf` | **NEXORA seulement** — ne jamais l'envoyer à un client | Principes, concurrence, remises maximales, paiements, revendeurs, projections |

Sources modifiables : `catalogue.py`, `politique.py` (textes), `_commun.py` (habillage). Pour refaire les PDF :
`python catalogue.py && python politique.py && node _pdf.js` (demande Node.js et Playwright).
