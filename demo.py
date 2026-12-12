"""Base de DÉMONSTRATION de NEXORA Stock : une quincaillerie FICTIVE (5 magasins, 5 dépôts, une cinquantaine d'articles,
trois mois d'activité) pour présenter le logiciel à un prospect.

« NEXORA-Stock.exe --demo » (ou Demo_NEXORA_Stock.bat) la recrée à CHAQUE lancement dans un dossier séparé
(« NEXORA Stock DEMO »), avec des dates qui finissent aujourd'hui : les vraies données ne sont jamais touchées, et la démo
reste soumise à la licence du PC comme le logiciel normal.

Tout passe par les fonctions ordinaires du logiciel (bons, transferts, inventaires, annulation) : les écrans, les rapports
et le journal scellé de la démo sont exactement ceux d'un vrai client."""
import datetime
import os
import random

import db

VERSION = "1.1.0"
NOM_DOSSIER = "NEXORA Stock DEMO"
MOT_DE_PASSE = "demo2026"
UTILISATEURS = [  # identifiant, nom affiché, rôle
    ("directeur", "Directeur (démo)", "directeur"),
    ("gestion", "Gestionnaire (démo)", "gestionnaire"),
    ("magasin", "Magasinier (démo)", "magasinier"),
    ("compta", "Comptable (démo)", "consultation"),
]
EMPLACEMENTS = [  # code, nom, genre
    ("M1", "Magasin Calavi", "magasin"), ("M2", "Magasin Godomey", "magasin"), ("M3", "Magasin Akpakpa", "magasin"),
    ("M4", "Magasin Porto-Novo", "magasin"), ("M5", "Magasin Ouidah", "magasin"),
    ("D1", "Dépôt central Calavi", "depot"), ("D2", "Dépôt Togba", "depot"), ("D3", "Dépôt Glo", "depot"),
    ("D4", "Dépôt Sèmè", "depot"), ("D5", "Dépôt Pahou", "depot"),
]
FOURNISSEURS = [  # noms inventés
    ("Delta Tubes SARL", "+229 01 90 00 00 01"), ("Alpha Ciments", "+229 01 90 00 00 02"), ("Oméga Aciers", "+229 01 90 00 00 03"),
    ("Lagune Sanitaire", "+229 01 90 00 00 04"), ("Sigma Quincaillerie", "+229 01 90 00 00 05"),
]
# désignation, dimension, unité, (famille, sous-famille), conditionnement (nom, qté), prix d'achat, prix de vente,
# minimum, fournisseur (indice), ventes par jour (moyenne, tous magasins), « vrac » (rangé surtout dans les dépôts)
ARTICLES = [
    ("Tube PVC pression PN10", "Ø20 · 6 m", "barre", ("Tuyauterie PVC", "Tubes PVC pression"), None, 1000, 1300, 150, 0, 14, True),
    ("Tube PVC pression PN10", "Ø25 · 6 m", "barre", ("Tuyauterie PVC", "Tubes PVC pression"), None, 1400, 1800, 150, 0, 12, True),
    ("Tube PVC pression PN10", "Ø32 · 6 m", "barre", ("Tuyauterie PVC", "Tubes PVC pression"), None, 2100, 2700, 100, 0, 8, True),
    ("Tube PVC pression PN10", "Ø40 · 6 m", "barre", ("Tuyauterie PVC", "Tubes PVC pression"), None, 3200, 4000, 60, 0, 4, True),
    ("Tube PVC pression PN10", "Ø50 · 6 m", "barre", ("Tuyauterie PVC", "Tubes PVC pression"), None, 4500, 5600, 40, 0, 3, True),
    ("Tube PVC pression PN10", "Ø63 · 6 m", "barre", ("Tuyauterie PVC", "Tubes PVC pression"), None, 7000, 8800, 30, 0, 2, True),
    ("Tube PVC évacuation", "Ø75 · 4 m", "barre", ("Tuyauterie PVC", "Tubes PVC évacuation"), None, 2600, 3300, 60, 0, 5, True),
    ("Tube PVC évacuation", "Ø100 · 4 m", "barre", ("Tuyauterie PVC", "Tubes PVC évacuation"), None, 3800, 4800, 80, 0, 9, True),
    ("Tube PVC évacuation", "Ø110 · 4 m", "barre", ("Tuyauterie PVC", "Tubes PVC évacuation"), None, 4300, 5400, 80, 0, 7, True),
    ("Tube PVC évacuation", "Ø125 · 4 m", "barre", ("Tuyauterie PVC", "Tubes PVC évacuation"), None, 5800, 7200, 30, 0, 2, True),
    ("Coude PVC 90°", "Ø20", "pce", ("Tuyauterie PVC", "Raccords PVC"), ("Carton", 100), 75, 125, 300, 0, 40, False),
    ("Coude PVC 90°", "Ø32", "pce", ("Tuyauterie PVC", "Raccords PVC"), ("Carton", 50), 150, 250, 150, 0, 18, False),
    ("Coude PVC 90°", "Ø100", "pce", ("Tuyauterie PVC", "Raccords PVC"), ("Carton", 20), 600, 900, 80, 0, 10, False),
    ("Té PVC égal", "Ø25", "pce", ("Tuyauterie PVC", "Raccords PVC"), ("Carton", 100), 120, 200, 200, 0, 20, False),
    ("Té PVC égal", "Ø110", "pce", ("Tuyauterie PVC", "Raccords PVC"), ("Carton", 20), 900, 1300, 40, 0, 4, False),
    ("Manchon PVC", "Ø50", "pce", ("Tuyauterie PVC", "Raccords PVC"), ("Carton", 50), 250, 400, 60, 0, 5, False),
    ("Réduction PVC", "Ø110 / 100", "pce", ("Tuyauterie PVC", "Raccords PVC"), ("Carton", 20), 700, 1000, 30, 0, 3, False),
    ("Tube PEHD", "Ø20 · rouleau 100 m", "rouleau", ("Polyéthylène (PEHD)", "Rouleaux PEHD"), None, 18000, 22500, 10, 0, 0.8, True),
    ("Tube PEHD", "Ø25 · rouleau 100 m", "rouleau", ("Polyéthylène (PEHD)", "Rouleaux PEHD"), None, 25000, 31000, 8, 0, 0.6, True),
    ("Tube PEHD", "Ø32 · rouleau 50 m", "rouleau", ("Polyéthylène (PEHD)", "Rouleaux PEHD"), None, 21000, 26500, 6, 0, 0.4, True),
    ("Tube PPR PN20", "Ø20 · 4 m", "barre", ("Tuyauterie PPR", "Tubes PPR"), None, 1800, 2400, 60, 0, 4, True),
    ("Tube PPR PN20", "Ø25 · 4 m", "barre", ("Tuyauterie PPR", "Tubes PPR"), None, 2600, 3400, 40, 0, 3, True),
    ("Robinet de puisage laiton", "1/2\"", "pce", ("Robinetterie", "Robinets"), ("Boîte", 10), 2500, 3800, 40, 3, 6, False),
    ("Robinet d'arrêt laiton", "3/4\"", "pce", ("Robinetterie", "Robinets"), ("Boîte", 10), 3500, 5000, 30, 3, 3, False),
    ("Vanne à boisseau sphérique", "1\"", "pce", ("Robinetterie", "Vannes"), ("Boîte", 10), 6500, 9000, 15, 3, 1.5, False),
    ("Mitigeur lavabo chromé", "", "pce", ("Robinetterie", "Mitigeurs"), None, 18000, 25000, 5, 3, 0.5, False),
    ("Flexible inox", "40 cm", "pce", ("Robinetterie", "Flexibles"), ("Carton", 50), 1200, 2000, 60, 3, 5, False),
    ("WC à poser complet", "blanc", "pce", ("Sanitaire", "WC"), None, 45000, 60000, 6, 3, 0.6, True),
    ("Lavabo sur colonne", "blanc", "pce", ("Sanitaire", "Lavabos et éviers"), None, 32000, 43000, 4, 3, 0.4, True),
    ("Évier inox 1 bac", "100 × 50", "pce", ("Sanitaire", "Lavabos et éviers"), None, 22000, 30000, 4, 3, 0.4, True),
    ("Colle PVC", "pot 250 g", "pce", ("Colles et étanchéité", "Colles"), ("Carton", 24), 1300, 2000, 48, 0, 8, False),
    ("Colle PVC", "pot 1 kg", "pce", ("Colles et étanchéité", "Colles"), ("Carton", 12), 4200, 6000, 24, 0, 3, False),
    ("Ruban téflon", "12 mm", "pce", ("Colles et étanchéité", "Téflon et filasse"), ("Boîte", 10), 150, 300, 100, 4, 25, False),
    ("Silicone sanitaire blanc", "280 ml", "pce", ("Colles et étanchéité", "Silicone et mastic"), ("Carton", 24), 1800, 2800, 24, 4, 3, False),
    ("Ciment CPJ 35", "sac 50 kg", "sac", ("Ciment et liants", "Ciment"), None, 4600, 5200, 300, 1, 60, True),
    ("Ciment CPA 45", "sac 50 kg", "sac", ("Ciment et liants", "Ciment"), None, 5000, 5700, 150, 1, 20, True),
    ("Plâtre", "sac 25 kg", "sac", ("Ciment et liants", "Chaux et plâtre"), None, 3500, 4500, 30, 1, 2, True),
    ("Fer à béton HA", "Ø8 · 12 m", "barre", ("Fer et acier", "Fer à béton"), None, 2300, 2800, 200, 2, 30, True),
    ("Fer à béton HA", "Ø10 · 12 m", "barre", ("Fer et acier", "Fer à béton"), None, 3600, 4300, 150, 2, 22, True),
    ("Fer à béton HA", "Ø12 · 12 m", "barre", ("Fer et acier", "Fer à béton"), None, 5200, 6100, 100, 2, 14, True),
    ("Fil d'attache recuit", "", "kg", ("Fer et acier", "Fil d'attache"), None, 900, 1300, 50, 2, 6, True),
    ("Sable lagunaire", "", "m3", ("Agrégats", "Sable"), None, 9000, 12000, 20, 1, 3, True),
    ("Gravier concassé", "5/15", "m3", ("Agrégats", "Gravier"), None, 18000, 23000, 15, 1, 2, True),
    ("Tôle bac aluminium", "3 m", "feuille", ("Toiture", "Tôles"), None, 5500, 7000, 80, 2, 8, True),
    ("Tôle ondulée galvanisée", "2 m", "feuille", ("Toiture", "Tôles"), None, 3000, 3900, 80, 2, 6, True),
    ("Pointes", "70 mm", "kg", ("Quincaillerie", "Visserie et pointes"), None, 900, 1300, 30, 4, 4, False),
    ("Truelle", "", "pce", ("Quincaillerie", "Outillage"), None, 1500, 2500, 0, 4, 0, False),
    ("Niveau à bulle", "60 cm", "pce", ("Quincaillerie", "Outillage"), None, 3500, 5500, 0, 4, 0, False),
    ("Peinture à eau blanche", "seau 20 l", "seau", ("Peinture", None), None, 18000, 24000, 10, 4, 0.8, False),
]
CHANTIERS = ["Chantier Résidence Les Palmiers", "Chantier École de Togba", "Entreprise BTP Lagune", "Chantier Villa Fidjrossè",
             "Chantier Marché de Glo", "Promotion immobilière Cocotiers", "Chantier Centre de santé Pahou"]
CLIENTS = ["Client comptoir", "Plombier M. A.", "Maçon M. K.", "Client comptoir", "Électricien M. S.", "Client comptoir"]


def dossier_demo():
    return os.path.join(os.path.expanduser("~"), NOM_DOSSIER)


def creer(chemin, jours=92, graine=2026):
    """Crée la base de démonstration (le fichier ne doit pas exister). Retourne la Base ouverte (sans utilisateur connecté)."""
    if os.path.exists(chemin):
        raise ValueError("La base de démonstration existe déjà.")
    r = random.Random(graine)
    b = db.Base(chemin)
    b.cx.execute("PRAGMA synchronous=OFF")  # création en quelques secondes (base jetable) ; remis à FULL à la fin
    b.creer_premier_directeur(UTILISATEURS[0][0], UTILISATEURS[0][1], MOT_DE_PASSE)
    for login, nom, role in UTILISATEURS[1:]:
        b.creer_utilisateur(login, nom, role, MOT_DE_PASSE)
    users = {role: {"id": u["id"], "login": u["login"], "nom": u["nom"], "role": u["role"]}
             for u in b._q("SELECT * FROM utilisateurs") for role in [u["role"]]}
    b.configuration_initiale("QUINCAILLERIE DÉMO", 5, 5, activite="Matériaux de construction et plomberie")
    b.enregistrer_parametres({"adresse": "Abomey-Calavi, Bénin (entreprise fictive)", "telephone": "+229 01 00 00 00 00"})
    ids = {}
    for d in b.liste_depots():
        code, nom, genre = next(e for e in EMPLACEMENTS if e[0] == d["code"])
        b.modifier_depot(d["id"], nom, genre, code)
        ids[code] = d["id"]
    magasins = [ids[c] for c in ("M1", "M2", "M3", "M4", "M5")]
    depots = [ids[c] for c in ("D1", "D2", "D3", "D4", "D5")]
    fourn = [b.ajouter_fournisseur(n, telephone=t, adresse="Cotonou (fictif)") for n, t in FOURNISSEURS]
    familles = {}
    for f in b.liste_familles():
        familles[f["chemin"]] = f["id"]
    unites = {u["code"]: u["id"] for u in b._q("SELECT id, code FROM unites")}

    debut = datetime.date.today() - datetime.timedelta(days=jours)
    arts = []  # (id, données)
    for i, (des, dim, u, (fam, sous), colis, pa, pv, seuil, f, conso, vrac) in enumerate(ARTICLES):
        chemin_f = f"{fam} › {sous}" if sous else fam
        aid = b.ajouter_article(des, unites[u], famille_id=familles.get(chemin_f), dimension=dim, colis_nom=colis[0] if colis else "",
                                colis_qte=colis[1] if colis else 0, seuil=seuil, prix_achat=pa, prix_vente=pv, fournisseur_id=fourn[f],
                                code_barres=f"61{r.randint(10 ** 10, 10 ** 11 - 1)}" if not vrac else "")
        arts.append((aid, {"pa": pa, "conso": conso, "vrac": vrac, "u": u, "seuil": seuil, "f": f, "colis": colis}))

    def qte(a, x):
        return round(x, 1) if a[1]["u"] in ("m3", "kg") else max(1, int(round(x)))

    def le(user):
        b.user = users[user]

    # 1. reprise du stock initial : le vrac surtout dans les dépôts, le détail dans les magasins
    le("gestionnaire")
    jour0 = debut.isoformat()
    for d in magasins + depots:
        lignes = []
        for a in arts:
            if a[1]["conso"] == 0:  # outillage : un peu au Magasin Calavi seulement (articles dormants)
                if d == magasins[0]:
                    lignes.append({"article_id": a[0], "quantite": 12, "prix_unitaire": a[1]["pa"]})
                continue
            if d in depots and not a[1]["vrac"]:
                if d != depots[0]:
                    continue
            if d in depots and a[1]["vrac"] and r.random() < 0.35:
                continue
            base = a[1]["conso"] * (9 if d in depots else 3) * r.uniform(0.7, 1.4)
            if a[1]["vrac"] and d in magasins:
                base *= 0.6
            q = qte(a, base)
            if q > 0:
                lignes.append({"article_id": a[0], "quantite": q, "prix_unitaire": a[1]["pa"]})
        if lignes:
            b.creer_bon("entree", "stock_initial", d, lignes, date=jour0, note="Reprise du stock à l'installation")

    def stock(aid, d):
        return b._stock_depot(aid, d)

    # 2. trois mois d'activité
    annuler = None
    a_surveiller = {arts[i][0] for i in (2, 11, 21, 30, 40)}
    for n in range(1, jours + 1):
        jour = debut + datetime.timedelta(days=n)
        if jour.weekday() == 6:  # dimanche : fermé
            continue
        date = jour.isoformat()
        # ventes au comptoir dans chaque magasin
        le("magasinier")
        for m in magasins:
            for _ in range(r.randint(1, 3)):
                lignes = []
                for a in r.sample(arts, r.randint(1, 4)):
                    if a[1]["conso"] == 0 or (a[1]["u"] == "pce" and a[1]["pa"] > 15000 and r.random() < 0.7):
                        continue
                    q = qte(a, a[1]["conso"] / 5 * r.uniform(0.3, 1.6))
                    if q > 0 and stock(a[0], m) >= q:
                        lignes.append({"article_id": a[0], "quantite": q, "depot_id": m})
                if lignes:
                    bid = b.creer_bon("sortie", "vente", m, lignes, date=date, tiers=r.choice(CLIENTS))
                    if annuler is None and n > jours - 20:
                        annuler = bid
        # livraisons de chantier : un seul bon qui puise dans un magasin ET dans un dépôt
        if r.random() < 0.55:
            le("gestionnaire")
            m, d = r.choice(magasins), r.choice(depots)
            lignes = []
            for a in r.sample([a for a in arts if a[1]["vrac"]], 3):
                q = qte(a, a[1]["conso"] * r.uniform(0.8, 2.5))
                ou = d if stock(a[0], d) >= q else next((x for x in depots if stock(a[0], x) >= q), None)
                if ou and q > 0:
                    lignes.append({"article_id": a[0], "quantite": q, "depot_id": ou})
            for a in r.sample([a for a in arts if not a[1]["vrac"] and a[1]["conso"] > 0], 2):
                q = qte(a, a[1]["conso"] * r.uniform(0.3, 1.0))
                if q > 0 and stock(a[0], m) >= q:
                    lignes.append({"article_id": a[0], "quantite": q, "depot_id": m})
            if lignes:
                b.creer_bon("sortie", "livraison", m, lignes, date=date, tiers=r.choice(CHANTIERS), reference_externe=f"BL-{n:03d}")
        # réapprovisionnement des magasins depuis les dépôts
        if n % 2 == 0:
            le("magasinier")
            for m in r.sample(magasins, 2):
                lignes, depart = [], r.choice(depots)
                for a in arts:
                    if a[1]["conso"] == 0:
                        continue
                    if stock(a[0], m) < a[1]["conso"] * 1.5:
                        q = qte(a, a[1]["conso"] * 3)
                        if stock(a[0], depart) >= q:
                            lignes.append({"article_id": a[0], "quantite": q})
                if lignes:
                    b.creer_bon("transfert", "transfert", depart, lignes[:8], date=date, depot_dest_id=m)
        # achats fournisseurs : une réception par semaine et par fournisseur, rangée dans plusieurs emplacements
        if jour.weekday() == (n % 5) and n < jours - 3:
            le("gestionnaire")
            for fi, fid in enumerate(fourn):
                lignes = []
                for a in arts:
                    if a[1]["f"] != fi or a[1]["conso"] == 0 or a[1]["conso"] < 1 and r.random() < 0.6:
                        continue
                    if a[0] == arts[25][0]:  # le mitigeur reste en rupture (alerte de la démo)
                        continue
                    if a[0] in a_surveiller and n > jours - 40:  # pas encore recommandés : ils passent sous le minimum
                        continue
                    total = sum(stock(a[0], x) for x in magasins + depots)
                    if total < a[1]["conso"] * 25:
                        q = qte(a, a[1]["conso"] * 18 * r.uniform(0.8, 1.2))
                        if a[1]["colis"]:
                            q = max(a[1]["colis"][1], round(q / a[1]["colis"][1]) * a[1]["colis"][1])
                        prix = round(a[1]["pa"] * r.uniform(0.97, 1.06) / 5) * 5
                        if a[1]["vrac"]:
                            moitie = qte(a, q / 2)
                            d1, d2 = r.sample(depots, 2)
                            lignes += [{"article_id": a[0], "quantite": moitie, "prix_unitaire": prix, "depot_id": d1},
                                       {"article_id": a[0], "quantite": qte(a, q - moitie), "prix_unitaire": prix, "depot_id": d2}]
                        else:
                            lignes.append({"article_id": a[0], "quantite": q, "prix_unitaire": prix, "depot_id": depots[0]})
                if lignes:
                    b.creer_bon("entree", "achat", depots[0], [l for l in lignes if l["quantite"] > 0], date=date,
                                fournisseur_id=fid, reference_externe=f"FAC-{fi + 1}{n:03d}")
        # casse de temps en temps
        if n % 17 == 0:
            le("magasinier")
            a = r.choice([a for a in arts if a[1]["u"] in ("pce", "feuille") and a[1]["conso"] > 0])
            m = r.choice(magasins)
            if stock(a[0], m) >= 2:
                b.creer_bon("sortie", "casse", m, [{"article_id": a[0], "quantite": 2, "depot_id": m}], date=date,
                            note="Cassé à la manutention")

    # quelques articles sous leur minimum : de quoi montrer « Alertes et commandes »
    le("gestionnaire")
    for aid in a_surveiller:
        total = sum(stock(aid, x) for x in magasins + depots)
        b.modifier_article(aid, seuil=max(10, int(round(total * 1.25 / 10)) * 10))
    # 3. une saisie erronée annulée par le directeur (traçabilité)
    if annuler:
        le("directeur")
        b.annuler_bon(annuler, "Erreur de quantité : bon ressaisi par le magasinier")
    def le_mieux_fourni(famille_id, parmi):
        """L'emplacement (parmi ceux proposés) qui a le plus d'articles de la famille : jamais un inventaire vide."""
        nb = {d: len(b.preparer_inventaire(d, famille_id)["presents"]) for d in parmi}
        d = max(parmi, key=lambda x: nb[x])
        return d if nb[d] else None

    # 4. inventaire tournant d'un magasin (tuyauterie PVC), compté et validé, avec quelques écarts
    le("magasinier")
    pvc = familles["Tuyauterie PVC"]
    m = le_mieux_fourni(pvc, magasins)
    if m:
        inv = b.creer_inventaire(m, pvc, "Inventaire tournant")
        for i, l in enumerate(b.lignes_inventaire(inv, avec_theorique=True)):
            ecart = [0, 0, -2, 0, 1, 0, -1, 0, 0, 0][i % 10]
            b.saisir_comptage(inv, l["article_id"], max(0, l["theorique"] + ecart))
        le("gestionnaire")
        b.valider_inventaire(inv)
    # 5. un inventaire en cours dans un dépôt (ciment et liants), à moitié compté
    le("magasinier")
    ciment = familles["Ciment et liants"]
    d = le_mieux_fourni(ciment, depots)
    if d:
        inv = b.creer_inventaire(d, ciment, "Comptage du ciment")
        for l in b.lignes_inventaire(inv, avec_theorique=True)[:1]:
            b.saisir_comptage(inv, l["article_id"], l["theorique"])
    b.user = None
    b.cx.execute("PRAGMA synchronous=FULL")
    return b
