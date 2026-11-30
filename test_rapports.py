"""Contrôle croisé de TOUS les rapports, quel que soit le nombre de magasins et de dépôts.

Un modèle indépendant (de simples dictionnaires Python, sans la base) rejoue des centaines d'opérations tirées au hasard :
entrées réparties sur plusieurs emplacements, sorties qui puisent dans plusieurs emplacements, transferts, inventaires,
annulations, fermeture d'un emplacement. Après chaque série d'opérations, chaque rapport du logiciel est comparé au modèle,
emplacement par emplacement et pour « tous les emplacements ». Plusieurs configurations sont jouées (1 + 1, 5 + 5,
10 + 10, 3 magasins + 12 dépôts, 20 + 20) : aucun nombre d'emplacements n'est écrit en dur dans le logiciel.

Lancer : python -m unittest test_rapports
"""
import datetime
import random
import unittest

from db import MOTIFS, Base

EPS = 1e-6
AUJ = datetime.date.today()
MOTIFS_SORTIE = [m for m in MOTIFS["sortie"] if m != "retour_fournisseur"]


class Modele:
    """Ce que le stock DOIT être, calculé sans le logiciel."""

    def __init__(self):
        self.stock = {}  # (article, emplacement) -> quantité
        self.bons = {}   # id -> {genre, date, effets [(article, emplacement, q)], touches {emplacements}, annule}

    def q(self, a, d):
        return self.stock.get((a, d), 0.0)

    def appliquer(self, bon_id, genre, date, effets, touches):
        for a, d, q in effets:
            self.stock[(a, d)] = round(self.q(a, d) + q, 6)
        self.bons[bon_id] = {"genre": genre, "date": date, "effets": effets, "touches": set(touches), "annule": False}

    def annulation_possible(self, bon_id):
        apres = dict(self.stock)
        for a, d, q in self.bons[bon_id]["effets"]:
            apres[(a, d)] = apres.get((a, d), 0.0) - q
        return all(v > -EPS for v in apres.values())

    def annuler(self, bon_id):
        for a, d, q in self.bons[bon_id]["effets"]:
            self.stock[(a, d)] = round(self.q(a, d) - q, 6)
        self.bons[bon_id]["annule"] = True

    def actifs(self):
        return [b for b in self.bons.values() if not b["annule"]]

    def a_date(self, a, d, date):
        return sum(q for b in self.actifs() if b["date"] <= date for x, y, q in b["effets"] if x == a and (d is None or y == d))

    def sorties(self, a, d, depuis=None):
        return sum(-q for b in self.actifs() if b["genre"] == "sortie" and (depuis is None or b["date"] >= depuis)
                   for x, y, q in b["effets"] if x == a and (d is None or y == d))

    def derniere_sortie(self, a, d):
        dates = [b["date"] for b in self.actifs() if b["genre"] == "sortie" for x, y, _q in b["effets"] if x == a and y == d]
        return max(dates) if dates else None


class Scenario:
    def __init__(self, test, graine, nb_magasins, nb_depots, nb_operations):
        self.t, self.r = test, random.Random(graine)
        self.b = b = Base(":memory:")
        b.configuration_initiale(f"Essai {graine}", nb_magasins, nb_depots)
        self.depots = [d["id"] for d in b.liste_depots()]
        self.tous = list(self.depots)
        self.t.assertEqual(len(self.depots), nb_magasins + nb_depots)
        self.ouverts = list(self.depots)
        self.m = Modele()
        self.f = b.ajouter_fournisseur("Fournisseur test")
        unites = [b.trouver_unite(c)["id"] for c in ("barre", "pce", "rouleau", "sac")]
        familles = [b.ajouter_famille(f"Famille {i}") for i in range(3)]
        sous = [b.ajouter_famille(f"Sous-famille {i}", familles[i % 2]) for i in range(3)]
        self.familles = familles + sous
        self.contenu_famille = {f: {f} | {x for j, x in enumerate(sous) if familles[j % 2] == f} for f in familles}
        self.contenu_famille.update({x: {x} for x in sous})
        self.famille_de = {}
        self.articles = []
        for i in range(14):
            f = self.familles[i % len(self.familles)]  # chaque famille et sous-famille a des articles
            a = b.ajouter_article(f"Article {i:02d}", self.r.choice(unites), famille_id=f,
                                  prix_achat=self.r.randint(5, 50) * 100, seuil=self.r.choice([0, 0, 50, 400]))
            self.articles.append(a)
            self.famille_de[a] = f
        self.date = AUJ - datetime.timedelta(days=150)
        self.ferme = None
        self.nb_operations = nb_operations

    # ------------------------------------------------------------------ opérations
    def jour(self):
        self.date = min(self.date + datetime.timedelta(days=self.r.choice([0, 0, 1, 1, 2])), AUJ)
        return self.date.isoformat()

    def entree(self):
        lignes, effets = [], []
        for _ in range(self.r.randint(1, 4)):
            a, d, q = self.r.choice(self.articles), self.r.choice(self.ouverts), self.r.randint(1, 300)
            lignes.append({"article_id": a, "quantite": q, "prix_unitaire": self.r.randint(5, 60) * 100, "depot_id": d})
            effets.append((a, d, q))
        tete, date = self.r.choice(self.ouverts), self.jour()
        bid = self.b.creer_bon("entree", "achat", tete, lignes, date=date, fournisseur_id=self.f)
        self.m.appliquer(bid, "entree", date, effets, {tete} | {e[1] for e in effets})

    def sortie(self):
        dispo = {k: v for k, v in self.m.stock.items() if v > EPS and k[1] in self.ouverts}
        if not dispo:
            return
        lignes, effets = [], []
        for _ in range(self.r.randint(1, 5)):  # le même article peut venir de plusieurs endroits
            cles = [k for k, v in dispo.items() if v >= 1]
            if not cles:
                break
            a, d = self.r.choice(cles)
            q = self.r.randint(1, int(dispo[(a, d)]))
            dispo[(a, d)] -= q
            lignes.append({"article_id": a, "quantite": q, "depot_id": d})
            effets.append((a, d, -q))
        if not lignes:
            return
        tete, date = self.r.choice(self.ouverts), self.jour()
        bid = self.b.creer_bon("sortie", self.r.choice(MOTIFS_SORTIE), tete, lignes, date=date, tiers="Client")
        self.m.appliquer(bid, "sortie", date, effets, {tete} | {e[1] for e in effets})

    def transfert(self, depart=None, arrivee=None, tout=False):
        depart = depart or self.r.choice(self.ouverts)
        dispo = {a: self.m.q(a, depart) for a in self.articles if self.m.q(a, depart) >= 1}
        arrivees = [d for d in self.ouverts if d != depart]
        if not dispo or not arrivees:
            return
        arrivee = arrivee or self.r.choice(arrivees)
        choisis = list(dispo) if tout else self.r.sample(list(dispo), min(len(dispo), self.r.randint(1, 3)))
        lignes = [{"article_id": a, "quantite": dispo[a] if tout else self.r.randint(1, int(dispo[a]))} for a in choisis]
        date = self.jour()
        bid = self.b.creer_bon("transfert", "transfert", depart, lignes, date=date, depot_dest_id=arrivee)
        effets = [(l["article_id"], depart, -l["quantite"]) for l in lignes] + [(l["article_id"], arrivee, l["quantite"]) for l in lignes]
        self.m.appliquer(bid, "transfert", date, effets, {depart, arrivee})

    def inventaire(self):
        d = self.r.choice(self.ouverts)
        presents = sorted(a for a in self.articles if abs(self.m.q(a, d)) > EPS)
        if not presents:
            with self.t.assertRaises(ValueError):
                self.b.creer_inventaire(d)
            return
        inv = self.b.creer_inventaire(d)
        # seuls les articles présents dans CET emplacement sont à compter
        self.t.assertEqual(sorted(l["article_id"] for l in self.b.lignes_inventaire(inv)), presents)
        comptes = {a: max(0, int(self.m.q(a, d)) + self.r.randint(-5, 5)) for a in self.r.sample(presents, self.r.randint(1, len(presents)))}
        for a, c in comptes.items():
            self.b.saisir_comptage(inv, a, c)
        bid = self.b.valider_inventaire(inv)
        effets = [(a, d, c - self.m.q(a, d)) for a, c in comptes.items() if abs(c - self.m.q(a, d)) > EPS]
        if effets:
            self.m.appliquer(bid, "ajustement", AUJ.isoformat(), effets, {d})
        else:
            self.t.assertIsNone(bid)

    def annulation(self):
        candidats = [i for i, x in self.m.bons.items() if not x["annule"]]
        if not candidats:
            return
        bid = self.r.choice(candidats)
        if self.ferme and self.ferme in self.m.bons[bid]["touches"] and any(
                d == self.ferme for _a, d, _q in self.m.bons[bid]["effets"]):
            with self.t.assertRaises(ValueError) as e:  # jamais de stock remis dans un emplacement fermé
                self.b.annuler_bon(bid, "Essai sur emplacement fermé")
            self.t.assertIn("désactivé", str(e.exception))
        elif self.m.annulation_possible(bid):
            self.b.annuler_bon(bid, "Erreur de saisie")
            self.m.annuler(bid)
        else:
            with self.t.assertRaises(ValueError):
                self.b.annuler_bon(bid, "Marchandise déjà ressortie")

    def fermer_un_emplacement(self):
        d = self.r.choice(self.ouverts[1:])
        autre = next(x for x in self.ouverts if x != d)
        self.transfert(depart=d, arrivee=autre, tout=True)
        self.b.activer_depot(d, False)
        self.ouverts.remove(d)
        self.ferme = d
        # un bon qui a fait sortir de la marchandise de cet emplacement ne peut plus être annulé (elle y reviendrait)
        for bid, x in self.m.bons.items():
            if not x["annule"] and any(e[1] == d and e[2] < 0 for e in x["effets"]):
                with self.t.assertRaises(ValueError) as e:
                    self.b.annuler_bon(bid, "Essai sur emplacement fermé")
                self.t.assertIn("désactivé", str(e.exception))
                break

    def jouer(self):
        operations = [self.entree] * 6 + [self.sortie] * 6 + [self.transfert] * 3 + [self.annulation] * 2 + [self.inventaire]
        for i in range(self.nb_operations):
            if i == self.nb_operations // 2 and len(self.ouverts) > 2:
                self.fermer_un_emplacement()
            self.r.choice(operations)()
            if i % 60 == 59:
                self.verifier()
        self.verifier()

    # ------------------------------------------------------------------ vérifications
    def verifier(self):
        t, b, m = self.t, self.b, self.m
        noms = {d["id"]: d["nom"] for d in b.liste_depots(False)}
        d_debut, d_fin = "2000-01-01", AUJ.isoformat()

        # 1. Stock par magasin et dépôt : une colonne pour CHAQUE emplacement ouvert, chaque case = le modèle
        r = b.stock_par_emplacement(seulement_en_stock=False)
        t.assertEqual([d["id"] for d in r["depots"]], self.ouverts)
        cump = {}
        for a in r["lignes"]:
            cump[a["id"]] = a["cump"]
            for d, q in zip(r["depots"], a["par_depot"]):
                t.assertAlmostEqual(q, m.q(a["id"], d["id"]), places=4, msg=f"{a['designation']} / {d['code']}")
            t.assertAlmostEqual(sum(a["par_depot"]), a["total"], places=4)
        en_stock = {a["id"] for a in b.stock_par_emplacement()["lignes"]}
        t.assertEqual(en_stock, {a for a in self.articles if any(abs(m.q(a, d)) > EPS for d in self.tous)})

        # 2. État du stock, pour chaque emplacement (fermé compris) et pour tous
        for d in self.tous + [None]:
            for a in b.liste_articles(depot_id=d):
                attendu = m.q(a["id"], d) if d else sum(m.q(a["id"], x) for x in self.tous)
                t.assertAlmostEqual(a["quantite"], attendu, places=4)

        # 3. Tableau de bord et « Valeur par emplacement » : chaque emplacement ouvert, nombre d'articles et valeur
        tb = b.tableau_de_bord()
        t.assertEqual([d["id"] for d in tb["par_depot"]], self.ouverts)
        for d in tb["par_depot"]:
            presents = [a for a in self.articles if m.q(a, d["id"]) > 1e-9]
            t.assertEqual(d["nb_articles"], len(presents))
            t.assertAlmostEqual(d["valeur"], sum(m.q(a, d["id"]) * cump[a] for a in presents), delta=0.5)
        t.assertAlmostEqual(sum(d["valeur"] for d in tb["par_depot"]), tb["valeur_stock"], delta=0.5)
        t.assertAlmostEqual(sum(a["valeur"] for a in r["lignes"]), tb["valeur_stock"], delta=0.5)

        # 4. Stock à une date : aujourd'hui et dans le passé, pour chaque emplacement et pour tous
        for jours in (0, 20, 75, 140):
            date = (AUJ - datetime.timedelta(days=jours)).isoformat()
            for d in self.tous + [None]:
                vu = {a["id"]: a["quantite"] for a in b.stock_a_date(date, d)}
                for a in self.articles:
                    t.assertAlmostEqual(vu.get(a, 0.0), m.a_date(a, d, date), places=4, msg=f"au {date}, emplacement {d}")

        # 5. Mouvements de la période : refaire le stock de chaque emplacement à partir des seules lignes du rapport
        for d in self.tous + [None]:
            net = {}
            for l in b.rapport_mouvements(d_debut, d_fin, depot_id=d):
                cle = (l["reference"])
                if l["genre"] == "transfert":
                    if d is None:
                        continue  # un transfert ne change pas le stock total
                    sens = (-1 if l["depot"] == noms[d] else 0) + (1 if l["depot_dest"] == noms[d] else 0)
                else:
                    sens = -1 if l["genre"] == "sortie" else 1
                net[cle] = net.get(cle, 0.0) + sens * l["quantite"]
            for a in self.articles:
                ref = b.article(a)["reference"]
                attendu = m.q(a, d) if d else sum(m.q(a, x) for x in self.tous)
                t.assertAlmostEqual(net.get(ref, 0.0), attendu, places=4, msg=f"mouvements {ref} / {d}")

        # 6. Sorties par article : par emplacement, et la somme des emplacements = « tous les emplacements »
        cumul = {}
        for d in self.tous:
            for x in b.rapport_sorties_par_article(d_debut, d_fin, depot_id=d):
                t.assertAlmostEqual(x["quantite"], m.sorties(x["id"], d), places=4)
                cumul[x["id"]] = cumul.get(x["id"], 0) + x["quantite"]
        tous = {x["id"]: x["quantite"] for x in b.rapport_sorties_par_article(d_debut, d_fin)}
        t.assertEqual(set(tous), {a for a in self.articles if m.sorties(a, None) > EPS})
        for a, q in tous.items():
            t.assertAlmostEqual(q, cumul[a], places=4)

        # 7. Listes des bons filtrées par emplacement : tout bon qui touche l'emplacement, et lui seul
        for d in self.tous:
            vu = {x["id"] for x in b.liste_bons(depot_id=d)}
            t.assertEqual(vu, {i for i, x in m.bons.items() if d in x["touches"]}, msg=f"bons de {noms[d]}")

        # 8. Articles dormants de chaque emplacement
        limite = (AUJ - datetime.timedelta(days=90)).isoformat()
        for d in self.tous:
            vu = {a["id"] for a in b.articles_dormants(90, d)}
            attendu = {a for a in self.articles if m.q(a, d) > EPS
                       and (m.derniere_sortie(a, d) is None or m.derniere_sortie(a, d) < limite)}
            t.assertEqual(vu, attendu, msg=f"dormants de {noms[d]}")

        # 9. À commander : la consommation compte les sorties de TOUS les emplacements
        depuis = (AUJ - datetime.timedelta(days=90)).isoformat()
        for a in b.reapprovisionnement():
            t.assertAlmostEqual(a["conso_mensuelle"], round(m.sorties(a["id"], None, depuis) * 30 / 90, 2), places=2)

        # 10. Filtre famille : une famille comprend ses sous-familles (contenu connu du modèle, pas demandé au logiciel)
        for f in self.familles:
            attendu = {a for a in self.articles if self.famille_de[a] in self.contenu_famille[f]}
            t.assertEqual({a["id"] for a in b.stock_par_emplacement(famille_id=f, seulement_en_stock=False)["lignes"]}, attendu)
            t.assertEqual({a["id"] for a in b.liste_articles(famille_id=f)}, attendu)
            t.assertEqual({a["id"] for a in b.stock_a_date(AUJ.isoformat(), None, f)},
                          {a for a in attendu if abs(sum(m.q(a, d) for d in self.tous)) > EPS})


class TestRapportsTousEmplacements(unittest.TestCase):
    def jouer(self, graine, magasins, depots, operations=240):
        Scenario(self, graine, magasins, depots, operations).jouer()

    def test_1_magasin_1_depot(self):
        self.jouer(1, 1, 1)

    def test_5_magasins_5_depots(self):
        self.jouer(2, 5, 5)

    def test_10_magasins_10_depots(self):
        for graine in (3, 4, 5):
            with self.subTest(graine=graine):
                self.jouer(graine, 10, 10)

    def test_3_magasins_12_depots(self):
        self.jouer(6, 3, 12)

    def test_20_magasins_20_depots(self):
        self.jouer(7, 20, 20, 300)


if __name__ == "__main__":
    unittest.main()
