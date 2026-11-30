"""Tests de la couche données de NEXORA Stock : python -m unittest"""
import datetime
import os
import shutil
import tempfile
import unittest

import db
from db import Base, DroitRefuse


def base_test():
    b = Base(":memory:")
    b.configuration_initiale("Quincaillerie Test", 5, 5)
    return b


def unite(b, code):
    return b.trouver_unite(code)["id"]


class TestConfiguration(unittest.TestCase):
    def test_magasins_depots_et_pack(self):
        b = base_test()
        depots = b.liste_depots()
        self.assertEqual([d["code"] for d in depots], ["M1", "M2", "M3", "M4", "M5", "D1", "D2", "D3", "D4", "D5"])
        self.assertEqual(sum(1 for d in depots if d["genre"] == "magasin"), 5)
        chemins = [f["chemin"] for f in b.liste_familles()]
        self.assertIn("Tuyauterie PVC › Raccords PVC", chemins)
        self.assertTrue(b.premiere_configuration_faite())
        self.assertEqual(b.parametres()["nom"], "Quincaillerie Test")
        self.assertEqual(b.devise(), "FCFA")

    def test_unites_par_defaut_et_synonymes(self):
        b = base_test()
        self.assertEqual(b.trouver_unite("Sacs")["code"], "sac")
        self.assertEqual(b.trouver_unite("tonnes")["code"], "t")
        self.assertEqual(b.trouver_unite("m³")["code"], "m3")
        self.assertEqual(b.trouver_unite("Pièces")["code"], "pce")
        self.assertEqual(b.trouver_unite("rouleaux")["code"], "rouleau")
        self.assertIsNone(b.trouver_unite("bouteille"))
        self.assertTrue(b.trouver_unite("t")["decimale"])
        self.assertFalse(b.trouver_unite("barre")["decimale"])

    def test_emplacement_doublon_et_code_auto(self):
        b = base_test()
        did = b.ajouter_depot("Magasin Akpakpa", "magasin")
        self.assertEqual(b.depot(did)["code"], "M6")
        with self.assertRaises(ValueError):
            b.ajouter_depot("magasin akpakpa", "magasin")


class TestArticles(unittest.TestCase):
    def setUp(self):
        self.b = base_test()

    def test_reference_automatique_et_recherche_sans_accents(self):
        b = self.b
        a1 = b.ajouter_article("Tube PVC pression", unite(b, "barre"), dimension="Ø 32 PN10", prix_achat=2500, prix_vente=3000)
        b.ajouter_article("Coude PVC 90°", unite(b, "pce"), dimension="Ø 32", reference="cpvc32")
        self.assertEqual(b.article(a1)["reference"], "ART-00001")
        self.assertEqual(b.article(a1)["cump"], 2500)
        self.assertEqual([a["reference"] for a in b.liste_articles("pvc 32")], ["CPVC32", "ART-00001"])
        self.assertEqual(len(b.liste_articles("coude")), 1)
        self.assertEqual(len(b.liste_articles("PRESSION")), 1)
        b.ajouter_article("Évier inox", unite(b, "pce"))
        self.assertEqual(len(b.liste_articles("evier")), 1)
        self.assertEqual(b.trouver_article("cpvc32")["designation"], "Coude PVC 90°")

    def test_controles(self):
        b = self.b
        with self.assertRaises(ValueError):
            b.ajouter_article("", unite(b, "pce"))
        with self.assertRaises(ValueError):
            b.ajouter_article("Tube", unite(b, "barre"), colis_qte=2.5)
        b.ajouter_article("Robinet", unite(b, "pce"), reference="ROB1", code_barres="123")
        with self.assertRaises(ValueError):
            b.ajouter_article("Robinet 2", unite(b, "pce"), reference="rob1")
        with self.assertRaises(ValueError):
            b.ajouter_article("Robinet 2", unite(b, "pce"), code_barres="123")
        self.assertEqual(b.trouver_article("123")["reference"], "ROB1")

    def test_stock_de_depart_a_la_creation(self):
        b = self.b
        d = b.liste_depots()[0]["id"]
        aid = b.ajouter_article("PVC de 100", unite(b, "barre"), dimension="4 m", prix_achat=6500, seuil=200,
                                colis_nom="", colis_qte="", stock_initial="2 000", depot_initial=d)
        a = b.article(aid)
        self.assertEqual((a["total"], a["colis_qte"], a["cump"]), (2000, 0, 6500))
        bon = b.liste_bons("entree")[0]
        self.assertEqual((bon["motif"], bon["valeur"]), ("stock_initial", 2000 * 6500))
        with self.assertRaises(ValueError):  # quantité à virgule pour des barres : rien n'est créé
            b.ajouter_article("Tube galva", unite(b, "barre"), stock_initial="2,5", depot_initial=d)
        self.assertEqual(b.liste_articles("galva"), [])
        with self.assertRaises(ValueError):  # emplacement obligatoire
            b.ajouter_article("Tube galva", unite(b, "barre"), stock_initial=10)

    def test_stock_de_depart_dans_la_modification_et_nom_du_colis(self):
        b = self.b
        d = b.liste_depots()[0]["id"]
        aid = b.ajouter_article("PVC DE 110", unite(b, "barre"), prix_achat=2350)
        with self.assertRaises(ValueError):  # 2000 tapé dans « Nom du colis » : refusé, avec la bonne case indiquée
            b.modifier_article(aid, colis_nom="2000", colis_qte="2000")
        b.modifier_article(aid, designation="PVC DE 110 pression", stock_initial="2 000", depot_initial=d)
        self.assertEqual(b.article(aid)["total"], 2000)
        with self.assertRaises(ValueError):  # ensuite : une Entrée (F2)
            b.modifier_article(aid, stock_initial=10, depot_initial=d)

    def test_unite_figee_apres_mouvement_et_suppression(self):
        b = self.b
        aid = b.ajouter_article("Ciment CPJ 35", unite(b, "sac"), prix_achat=4800)
        d = b.liste_depots()[5]["id"]
        b.creer_bon("entree", "stock_initial", d, [{"article_id": aid, "quantite": 10}])
        b.modifier_article(aid, unite_id=unite(b, "pce"))  # erreur d'unité corrigée après coup : les quantités restent
        self.assertEqual((b.article(aid)["unite"], b.article(aid)["total"]), ("pce", 10))
        self.assertIn("unité corrigée : sac → pce", b.liste_journal()[0]["detail"])
        sable = b.ajouter_article("Sable", unite(b, "m3"), stock_initial="2,5", depot_initial=d)
        with self.assertRaises(ValueError):  # 2,5 « barres » n'a pas de sens
            b.modifier_article(sable, unite_id=unite(b, "barre"))
        with self.assertRaises(ValueError):
            b.supprimer_article(aid)
        with self.assertRaises(ValueError):
            b.activer_article(aid, False)  # encore du stock
        b.modifier_article(aid, designation="Ciment CPJ 35 (50 kg)", seuil=20)
        self.assertEqual(b.article(aid)["seuil"], 20)
        autre = b.ajouter_article("Erreur de saisie", unite(b, "pce"))
        b.supprimer_article(autre)
        with self.assertRaises(ValueError):
            b.article(autre)


class TestMouvements(unittest.TestCase):
    def setUp(self):
        self.b = base_test()
        self.d = {d["code"]: d["id"] for d in self.b.liste_depots()}
        self.f = self.b.ajouter_fournisseur("SOBEMAP Matériaux", telephone="97000000")
        self.tube = self.b.ajouter_article("Tube PVC 110 évacuation", unite(self.b, "barre"), prix_achat=0, seuil=10)
        self.sable = self.b.ajouter_article("Sable lagunaire", unite(self.b, "m3"))

    def entree(self, depot, q, prix, article=None):
        return self.b.creer_bon("entree", "achat", self.d[depot], [{"article_id": article or self.tube, "quantite": q, "prix_unitaire": prix}],
                                fournisseur_id=self.f, reference_externe="BL-77")

    def test_entree_et_cump(self):
        b = self.b
        self.entree("D1", 100, 4000)
        self.assertEqual(b.article(self.tube)["cump"], 4000)
        self.entree("M1", 50, 5500)
        a = b.article(self.tube)
        self.assertAlmostEqual(a["cump"], (100 * 4000 + 50 * 5500) / 150, places=3)
        self.assertEqual(a["prix_achat"], 5500)
        self.assertEqual(a["total"], 150)
        self.assertEqual({s["code"]: s["quantite"] for s in a["stocks"]}["D1"], 100)

    def test_achat_sans_fournisseur_refuse(self):
        with self.assertRaises(ValueError):
            self.b.creer_bon("entree", "achat", self.d["D1"], [{"article_id": self.tube, "quantite": 1, "prix_unitaire": 1}])

    def test_sortie_stock_insuffisant_et_valeur(self):
        b = self.b
        self.entree("M1", 20, 4000)
        with self.assertRaises(ValueError) as e:
            b.creer_bon("sortie", "vente", self.d["M1"], [{"article_id": self.tube, "quantite": 15}, {"article_id": self.tube, "quantite": 10}])
        self.assertIn("Stock insuffisant", str(e.exception))
        with self.assertRaises(ValueError):  # rien dans ce magasin
            b.creer_bon("sortie", "vente", self.d["M2"], [{"article_id": self.tube, "quantite": 1}])
        bid = b.creer_bon("sortie", "livraison", self.d["M1"], [{"article_id": self.tube, "quantite": 8}], tiers="Chantier Fidjrossè")
        bon = b.bon(bid)
        self.assertEqual(bon["numero"][:3], "BS-")
        self.assertEqual(bon["valeur"], 8 * 4000)
        self.assertEqual(bon["tiers"], "Chantier Fidjrossè")
        self.assertEqual(b.article(self.tube)["total"], 12)
        self.assertEqual(b.article(self.tube)["cump"], 4000)

    def test_bon_de_sortie_pris_dans_plusieurs_emplacements(self):
        b = self.b
        m1, d1 = self.d["M1"], self.d["D1"]
        pvc = b.ajouter_article("PVC DE 110", unite(b, "barre"), prix_achat=2350, stock_initial=1000, depot_initial=m1)
        pression = b.ajouter_article("PRESSION DE 20", unite(b, "barre"), prix_achat=1000, stock_initial=800, depot_initial=d1)
        # un seul bon pour le client, chaque ligne prise là où se trouve la marchandise
        lignes = [{"article_id": pvc, "quantite": 30, "depot_id": m1}, {"article_id": pression, "quantite": 500, "depot_id": d1}]
        bid = b.creer_bon("sortie", "vente", m1, lignes, tiers="ALEXE")
        self.assertEqual(b.article(pvc)["total"], 970)
        self.assertEqual({s["code"]: s["quantite"] for s in b.article(pression)["stocks"]}["D1"], 300)
        bon = b.bon(bid)
        self.assertTrue(bon["multi"])
        self.assertEqual([l["depot_ligne_code"] for l in bon["lignes"]], ["M1", "D1"])
        self.assertEqual(bon["emplacements"], ["Magasin 1", "Dépôt 1"])
        self.assertEqual(bon["valeur"], 30 * 2350 + 500 * 1000)
        # le stock est contrôlé emplacement par emplacement
        with self.assertRaises(ValueError) as e:
            b.creer_bon("sortie", "vente", m1, [{"article_id": pression, "quantite": 10, "depot_id": m1}])
        self.assertIn("Magasin 1", str(e.exception))
        # le bon apparaît dans la liste de chacun des emplacements, et les rapports donnent la bonne provenance
        self.assertIn(bid, [x["id"] for x in b.liste_bons(depot_id=d1)])
        self.assertEqual(sorted(x["emplacements"] for x in b.liste_bons("sortie"))[0], "Magasin 1,Dépôt 1")
        mvts = b.rapport_mouvements("2000-01-01", "2100-01-01", depot_id=d1, genre="sortie")
        self.assertEqual([(m["designation"], m["depot"]) for m in mvts], [("PRESSION DE 20", "Dépôt 1")])
        self.assertEqual(b.rapport_sorties_par_article("2000-01-01", "2100-01-01", depot_id=d1)[0]["quantite"], 500)
        # l'annulation remet chaque quantité dans son emplacement
        b.annuler_bon(bid, "Erreur de client")
        self.assertEqual({s["code"]: s["quantite"] for s in b.article(pression)["stocks"]}["D1"], 800)
        self.assertEqual(b.article(pvc)["total"], 1000)
        # une entrée peut aussi être rangée à plusieurs endroits
        b.creer_bon("entree", "achat", m1, [{"article_id": pvc, "quantite": 50, "prix_unitaire": 2350, "depot_id": m1},
                                            {"article_id": pvc, "quantite": 150, "prix_unitaire": 2350, "depot_id": d1}],
                    fournisseur_id=self.f)
        self.assertEqual({s["code"]: s["quantite"] for s in b.article(pvc)["stocks"]}["D1"], 150)

    def test_bon_sur_n_emplacements_a_la_fois(self):
        """Un seul bon de sortie qui puise dans les 10 emplacements (5 magasins + 5 dépôts), puis dans 15 après ajout."""
        b = self.b
        codes = [f"M{i}" for i in range(1, 6)] + [f"D{i}" for i in range(1, 6)]
        pvc = b.ajouter_article("PVC DE 110", unite(b, "barre"), prix_achat=2350)
        # une livraison fournisseur répartie sur les 10 emplacements : 100, 200, … 1000 barres
        b.creer_bon("entree", "achat", self.d["M1"],
                    [{"article_id": pvc, "quantite": 100 * (i + 1), "prix_unitaire": 2350, "depot_id": self.d[c]} for i, c in enumerate(codes)],
                    fournisseur_id=self.f)
        self.assertEqual(b.article(pvc)["total"], 5500)
        # une sortie qui prend 10 barres dans CHACUN des 10 emplacements, plus un 2e article et le même article deux fois au D5
        coude = b.ajouter_article("Coude PVC 110", unite(b, "pce"), prix_achat=900, stock_initial=40, depot_initial=self.d["D3"])
        lignes = [{"article_id": pvc, "quantite": 10, "depot_id": self.d[c]} for c in codes]
        lignes += [{"article_id": coude, "quantite": 25, "depot_id": self.d["D3"]}, {"article_id": pvc, "quantite": 990, "depot_id": self.d["D5"]}]
        bid = b.creer_bon("sortie", "livraison", self.d["M1"], lignes, tiers="Chantier Calavi")
        stocks = {s["code"]: s["quantite"] for s in b.article(pvc)["stocks"]}
        self.assertEqual([stocks[c] for c in codes], [90, 190, 290, 390, 490, 590, 690, 790, 890, 0])
        self.assertEqual({s["code"]: s["quantite"] for s in b.article(coude)["stocks"]}["D3"], 15)
        bon = b.bon(bid)
        self.assertTrue(bon["multi"])
        self.assertEqual(len(bon["emplacements"]), 10)
        self.assertEqual([l["depot_ligne_code"] for l in bon["lignes"]], codes + ["D3", "D5"])
        for c in codes:
            self.assertIn(bid, [x["id"] for x in b.liste_bons(depot_id=self.d[c])])
        # le contrôle se fait sur le CUMUL par emplacement : 10 + 990 au D5 = 1000, une barre de plus est refusée
        with self.assertRaises(ValueError) as e:
            b.creer_bon("sortie", "vente", self.d["M1"], [{"article_id": pvc, "quantite": 1, "depot_id": self.d["D5"]}])
        self.assertIn("Dépôt 5", str(e.exception))
        # annulation : chaque quantité retourne dans SON emplacement
        b.annuler_bon(bid, "Chantier reporté")
        stocks = {s["code"]: s["quantite"] for s in b.article(pvc)["stocks"]}
        self.assertEqual([stocks[c] for c in codes], [100 * (i + 1) for i in range(10)])
        # au-delà de 5 + 5 : on ajoute 5 dépôts, un bon peut puiser dans les 15
        nouveaux = [b.ajouter_depot(f"Dépôt {i}", "depot") for i in range(6, 11)]
        b.creer_bon("entree", "achat", self.d["M1"], [{"article_id": pvc, "quantite": 7, "prix_unitaire": 2350, "depot_id": d} for d in nouveaux],
                    fournisseur_id=self.f)
        tous = [self.d[c] for c in codes] + nouveaux
        bid = b.creer_bon("sortie", "vente", self.d["M1"], [{"article_id": pvc, "quantite": 1, "depot_id": d} for d in tous])
        self.assertEqual(len(b.bon(bid)["emplacements"]), 15)
        self.assertEqual(b.article(pvc)["total"], 5500 + 35 - 15)

    def test_stock_par_magasin_et_depot_montre_tous_les_emplacements(self):
        """Rapport croisé : un article qui n'est QU'au dépôt doit apparaître, avec sa quantité dans la colonne du dépôt."""
        b = self.b
        pvc = b.ajouter_article("PVC DE 110", unite(b, "barre"), prix_achat=3600, stock_initial=950, depot_initial=self.d["M1"])
        fam = b.ajouter_famille("Tubes PVC pression")
        pression = b.ajouter_article("PRESSION DE 20", unite(b, "barre"), famille_id=fam, prix_achat=1000, stock_initial=300,
                                     depot_initial=self.d["D1"])
        r = b.stock_par_emplacement()
        codes = [d["code"] for d in r["depots"]]
        self.assertEqual(len(codes), 10)
        lignes = {a["designation"]: dict(zip(codes, a["par_depot"])) for a in r["lignes"]}
        self.assertEqual(lignes["PVC DE 110"]["M1"], 950)
        self.assertEqual(lignes["PRESSION DE 20"]["D1"], 300)
        # filtré sur une famille : seulement ses articles (le rapport imprimé l'indique en tête)
        self.assertEqual([a["id"] for a in b.stock_par_emplacement(famille_id=fam)["lignes"]], [pression])
        self.assertNotIn(pvc, [a["id"] for a in b.stock_par_emplacement(famille_id=fam)["lignes"]])

    def test_stock_saisi_sans_prix_prend_le_cout_plus_tard(self):
        """PVC DE 100 créé avec 2000 barres sans prix d'achat (coût 0) : saisir le prix ensuite donne enfin un coût au stock."""
        b = self.b
        pvc = b.ajouter_article("PVC DE 100", unite(b, "barre"), stock_initial=2000, depot_initial=self.d["M1"])
        self.assertEqual(b.article(pvc)["cump"], 0)
        b.modifier_article(pvc, prix_achat=2000)
        self.assertEqual(b.article(pvc)["cump"], 2000)
        bid = b.creer_bon("sortie", "vente", self.d["M1"], [{"article_id": pvc, "quantite": 300}])
        self.assertEqual(b.bon(bid)["valeur"], 600000)
        # un coût déjà connu n'est jamais écrasé par un nouveau prix d'achat (il évolue par les entrées)
        b.modifier_article(pvc, prix_achat=2500)
        self.assertEqual(b.article(pvc)["cump"], 2000)

    def test_liste_des_bons_montre_articles_et_quantites(self):
        """La liste des transferts (et des autres bons) dit ce qui a bougé et combien, sans ouvrir le bon."""
        b = self.b
        pvc75 = b.ajouter_article("PVC DE 75", unite(b, "pce"), dimension="4M", prix_achat=1800, stock_initial=800, depot_initial=self.d["M1"])
        coude = b.ajouter_article("Coude PVC 75", unite(b, "pce"), prix_achat=300, stock_initial=100, depot_initial=self.d["M1"])
        b.creer_bon("transfert", "transfert", self.d["M1"], [{"article_id": pvc75, "quantite": 500}], depot_dest_id=self.d["D1"])
        t = b.liste_bons("transfert")[0]
        self.assertEqual((t["depot"], t["depot_dest"], t["articles"], t["quantites"], t["valeur"]),
                         ("Magasin 1", "Dépôt 1", "PVC DE 75 4M × 500 pce", "500 pce", 900000))
        b.creer_bon("sortie", "vente", self.d["M1"], [{"article_id": pvc75, "quantite": 20}, {"article_id": coude, "quantite": 15},
                                                      {"article_id": pvc75, "quantite": 5}])
        s = b.liste_bons("sortie")[0]
        self.assertEqual(s["articles"], "PVC DE 75 4M × 25 pce ; Coude PVC 75 × 15 pce")
        self.assertEqual(s["quantites"], "40 pce")
        # la recherche trouve un bon par le nom d'un de ses articles
        self.assertEqual(len(b.liste_bons("transfert", recherche="pvc 75")), 1)
        self.assertEqual(len(b.liste_bons("transfert", recherche="robinet")), 0)

    def test_quantites_entieres_ou_decimales_selon_unite(self):
        b = self.b
        with self.assertRaises(ValueError):
            self.entree("D1", 2.5, 4000)
        self.entree("D2", 3.5, 15000, article=self.sable)
        self.assertEqual(b.article(self.sable)["total"], 3.5)
        b.creer_bon("sortie", "vente", self.d["D2"], [{"article_id": self.sable, "quantite": "1,25"}])
        self.assertAlmostEqual(b.article(self.sable)["total"], 2.25)

    def test_transfert(self):
        b = self.b
        self.entree("D1", 60, 4000)
        with self.assertRaises(ValueError):
            b.creer_bon("transfert", "transfert", self.d["D1"], [{"article_id": self.tube, "quantite": 5}], depot_dest_id=self.d["D1"])
        bid = b.creer_bon("transfert", "transfert", self.d["D1"], [{"article_id": self.tube, "quantite": 25}], depot_dest_id=self.d["M3"])
        stocks = {s["code"]: s["quantite"] for s in b.article(self.tube)["stocks"]}
        self.assertEqual((stocks["D1"], stocks["M3"]), (35, 25))
        self.assertEqual(b.article(self.tube)["cump"], 4000)
        self.assertEqual(b.bon(bid)["depot_dest"], "Magasin 3")

    def test_annulation(self):
        b = self.b
        be = self.entree("D1", 30, 4000)
        self.entree("D1", 10, 6000)
        b.creer_bon("sortie", "vente", self.d["D1"], [{"article_id": self.tube, "quantite": 15}])
        with self.assertRaises(ValueError):
            b.annuler_bon(be, "")  # motif obligatoire
        with self.assertRaises(ValueError) as e:
            b.annuler_bon(be, "Doublon de saisie")  # 30 à retirer, il en reste 25
        self.assertIn("déjà sortie", str(e.exception))
        bs = b.liste_bons(genre="sortie")[0]["id"]
        b.annuler_bon(bs, "Vente annulée par le client")
        self.assertEqual(b.article(self.tube)["total"], 40)
        b.annuler_bon(be, "Doublon de saisie")
        a = b.article(self.tube)
        self.assertEqual(a["total"], 10)
        self.assertAlmostEqual(a["cump"], 6000, places=2)
        with self.assertRaises(ValueError):
            b.annuler_bon(be, "encore")
        self.assertTrue(b.bon(be)["annule"])
        hist = b.historique_article(self.tube)
        self.assertEqual(sum(h["quantite"] for h in hist), 10)

    def test_annulation_transfert_verifie_arrivee(self):
        b = self.b
        self.entree("D1", 20, 4000)
        bt = b.creer_bon("transfert", "transfert", self.d["D1"], [{"article_id": self.tube, "quantite": 20}], depot_dest_id=self.d["M1"])
        b.creer_bon("sortie", "vente", self.d["M1"], [{"article_id": self.tube, "quantite": 5}])
        with self.assertRaises(ValueError):
            b.annuler_bon(bt, "erreur d'emplacement")
        b.creer_bon("entree", "retour_client", self.d["M1"], [{"article_id": self.tube, "quantite": 5}])
        b.annuler_bon(bt, "erreur d'emplacement")
        stocks = {s["code"]: s["quantite"] for s in b.article(self.tube)["stocks"]}
        self.assertEqual((stocks["D1"], stocks["M1"]), (20, 0))

    def test_date_future_refusee_et_numerotation(self):
        b = self.b
        demain = (datetime.date.today() + datetime.timedelta(days=1)).strftime("%d/%m/%Y")
        with self.assertRaises(ValueError):
            b.creer_bon("entree", "stock_initial", self.d["M1"], [{"article_id": self.tube, "quantite": 1}], date=demain)
        b1 = b.creer_bon("entree", "stock_initial", self.d["M1"], [{"article_id": self.tube, "quantite": 1}])
        b2 = b.creer_bon("entree", "stock_initial", self.d["M1"], [{"article_id": self.tube, "quantite": 1}], date="02/01/2025")
        an = datetime.date.today().year
        self.assertEqual(b.bon(b1)["numero"], f"BE-{an}-00001")
        self.assertEqual(b.bon(b2)["numero"], "BE-2025-00001")

    def test_stock_negatif_autorise_en_option(self):
        b = self.b
        b.enregistrer_parametres({"stock_negatif": "1"})
        b.creer_bon("sortie", "vente", self.d["M1"], [{"article_id": self.tube, "quantite": 3}])
        self.assertEqual(b.article(self.tube)["total"], -3)


class TestInventaire(unittest.TestCase):
    def setUp(self):
        self.b = base_test()
        b = self.b
        self.d = {d["code"]: d["id"] for d in b.liste_depots()}
        self.a = b.ajouter_article("Robinet laiton 1/2", unite(b, "pce"), prix_achat=1500)
        self.c = b.ajouter_article("Colle PVC 250 g", unite(b, "pce"), prix_achat=1200)
        self.z = b.ajouter_article("Téflon", unite(b, "pce"), prix_achat=100)
        b.creer_bon("entree", "stock_initial", self.d["M1"], [{"article_id": self.a, "quantite": 40}, {"article_id": self.c, "quantite": 10},
                                                              {"article_id": self.z, "quantite": 5}])

    def test_ecarts_et_ventes_pendant_le_comptage(self):
        b = self.b
        inv = b.creer_inventaire(self.d["M1"])
        with self.assertRaises(ValueError):
            b.creer_inventaire(self.d["M1"])
        b.saisir_comptage(inv, self.a, 37)  # 3 manquants
        b.saisir_comptage(inv, self.c, "12")  # 2 en trop
        with self.assertRaises(ValueError):
            b.saisir_comptage(inv, self.c, 1.5)
        # une vente pendant le comptage, après le relevé du théorique
        b.creer_bon("sortie", "vente", self.d["M1"], [{"article_id": self.a, "quantite": 4}])
        r = b.resume_inventaire(inv)
        self.assertEqual((r["comptes"], r["a_compter"], r["manquants"], r["surplus"]), (2, 1, 1, 1))
        self.assertEqual(r["valeur_manquants"], -4500)
        bon = b.valider_inventaire(inv)
        self.assertIsNotNone(bon)
        self.assertEqual(b.article(self.a)["total"], 40 - 4 - 3)
        self.assertEqual(b.article(self.c)["total"], 12)
        self.assertEqual(b.article(self.z)["total"], 5)  # non compté : inchangé
        self.assertEqual(b.inventaire(inv)["statut"], "valide")
        with self.assertRaises(ValueError):
            b.saisir_comptage(inv, self.a, 1)

    def test_non_comptes_a_zero_et_famille(self):
        b = self.b
        inv = b.creer_inventaire(self.d["M1"])
        b.saisir_comptage(inv, self.a, 40)
        b.valider_inventaire(inv, non_comptes_a_zero=True)
        self.assertEqual(b.article(self.c)["total"], 0)
        self.assertEqual(b.article(self.z)["total"], 0)

    def test_seuls_les_articles_presents_dans_l_emplacement(self):
        """Cas réel : PRESSION DE 20 est au Dépôt 1 ; un inventaire du Magasin 1 ne doit pas la proposer."""
        b = self.b
        fam = b.ajouter_famille("Tubes PVC pression")
        pression = b.ajouter_article("PRESSION DE 20", unite(b, "barre"), dimension="6M", famille_id=fam, stock_initial=300,
                                     depot_initial=self.d["D1"])
        with self.assertRaises(ValueError) as e:
            b.creer_inventaire(self.d["M1"], fam)
        self.assertIn("Magasin 1", str(e.exception))
        self.assertIn("PRESSION DE 20 6M → Dépôt 1 : 300 barre", str(e.exception))
        # au Dépôt 1 : il y est
        inv = b.creer_inventaire(self.d["D1"], fam)
        self.assertEqual([l["article_id"] for l in b.lignes_inventaire(inv)], [pression])
        b.abandonner_inventaire(inv)
        # inventaire complet du Magasin 1 : les 3 articles du magasin, pas la PRESSION DE 20
        inv = b.creer_inventaire(self.d["M1"])
        self.assertNotIn(pression, [l["article_id"] for l in b.lignes_inventaire(inv)])
        self.assertEqual(len(b.lignes_inventaire(inv)), 3)
        # trouvée physiquement au Magasin 1 (déposée sans bon) : ajoutée au comptage, puis l'écart crée le stock
        b.ajouter_a_inventaire(inv, pression)
        b.saisir_comptage(inv, pression, 20)
        b.valider_inventaire(inv)
        stocks = {s["code"]: s["quantite"] for s in b.article(pression)["stocks"]}
        self.assertEqual((stocks["M1"], stocks["D1"]), (20, 300))
        # l'option « articles absents compris » reste possible
        inv = b.creer_inventaire(self.d["M2"], fam, avec_absents=True)
        self.assertEqual(len(b.lignes_inventaire(inv)), 1)
        self.assertEqual(b.ou_se_trouve(pression), "Magasin 1 : 20 barre, Dépôt 1 : 300 barre")

    def test_abandon(self):
        b = self.b
        inv = b.creer_inventaire(self.d["M1"])
        b.abandonner_inventaire(inv)
        self.assertEqual(b.inventaire(inv)["statut"], "abandonne")
        b.creer_inventaire(self.d["M1"])  # un nouvel inventaire est possible


class TestDroits(unittest.TestCase):
    def setUp(self):
        self.b = Base(":memory:", exiger_connexion=True)
        self.code = self.b.creer_premier_directeur("patron", "Le Patron", "secret1")
        self.b.configuration_initiale("Quincaillerie", 1, 1)
        self.d = self.b.liste_depots()[0]["id"]
        self.a = self.b.ajouter_article("Vanne 3/4", unite(self.b, "pce"), prix_achat=3000, prix_vente=4000)
        self.b.creer_bon("entree", "stock_initial", self.d, [{"article_id": self.a, "quantite": 10}])
        self.b.creer_utilisateur("mag", "Magasinier", "magasinier", "secret2")
        self.b.creer_utilisateur("vue", "Associé", "consultation", "secret3")
        self.b.creer_utilisateur("gest", "Gestionnaire", "gestionnaire", "secret4")
        self.b.deconnecter()

    def test_sans_connexion(self):
        with self.assertRaises(DroitRefuse):
            self.b.liste_articles()

    def test_magasinier(self):
        b = self.b
        b.connecter("mag", "secret2")
        a = b.liste_articles()[0]
        self.assertIsNone(a["cump"])
        self.assertIsNone(a["valeur"])
        bid = b.creer_bon("sortie", "vente", self.d, [{"article_id": self.a, "quantite": 2}])
        self.assertIsNone(b.bon(bid)["valeur"])
        with self.assertRaises(DroitRefuse):
            b.creer_bon("entree", "retour_client", self.d, [{"article_id": self.a, "quantite": 1, "prix_unitaire": 999}])
        with self.assertRaises(DroitRefuse):
            b.annuler_bon(bid, "test")
        with self.assertRaises(DroitRefuse):
            b.ajouter_article("X", unite(b, "pce"))
        with self.assertRaises(DroitRefuse):
            b.tableau_de_bord()
        inv = b.creer_inventaire(self.d)
        lignes = b.lignes_inventaire(inv)
        self.assertIsNone(lignes[0]["theorique"])  # comptage à l'aveugle
        with self.assertRaises(DroitRefuse):
            b.valider_inventaire(inv)

    def test_consultation_et_gestionnaire(self):
        b = self.b
        b.connecter("vue", "secret3")
        self.assertEqual(b.tableau_de_bord()["valeur_stock"], 30000)
        with self.assertRaises(DroitRefuse):
            b.creer_bon("sortie", "vente", self.d, [{"article_id": self.a, "quantite": 1}])
        b.deconnecter()
        b.connecter("gest", "secret4")
        b.modifier_article(self.a, prix_vente=4500)
        with self.assertRaises(DroitRefuse):
            b.annuler_bon(b.liste_bons()[0]["id"], "test")
        with self.assertRaises(DroitRefuse):
            b.ajouter_depot("Nouveau", "magasin")

    def test_mot_de_passe_et_code_de_secours(self):
        b = self.b
        with self.assertRaises(ValueError):
            b.connecter("patron", "mauvais")
        nouveau = b.reinitialiser_avec_code(self.code, "patron", "neuf123")
        self.assertNotEqual(nouveau, self.code)
        b.connecter("patron", "neuf123")
        with self.assertRaises(ValueError):
            b.modifier_utilisateur(b.user["id"], role="magasinier")  # dernier directeur


class TestLicence(unittest.TestCase):
    def test_essai_termine_lecture_seule(self):
        import ed25519
        import licence

        class Memoire:
            def __init__(self):
                self.v = None

            def lire(self):
                return self.v

            def ecrire(self, t):
                self.v = t

        t = [1_000_000.0]
        secret = os.urandom(32)
        lic = licence.Licence(stockages=[Memoire(), Memoire()], maintenant=lambda: t[0], identifiant_machine="pc-test",
                              publique=ed25519.cle_publique(secret))
        b = Base(":memory:", licence=lic)
        b.configuration_initiale("Test", 1, 0)
        d = b.liste_depots()[0]["id"]
        aid = b.ajouter_article("Tôle bac", unite(b, "feuille"))
        self.assertEqual(lic.etat()["mode"], "essai")
        t[0] += 15 * 86400
        lic.etat(forcer=True)
        with self.assertRaises(DroitRefuse):
            b.creer_bon("entree", "stock_initial", d, [{"article_id": aid, "quantite": 1}])
        self.assertEqual(len(b.liste_articles()), 1)  # la consultation reste possible
        dossier = tempfile.mkdtemp()
        try:
            self.assertTrue(os.path.exists(b.sauvegarder(dossier)))  # la sauvegarde aussi
        finally:
            shutil.rmtree(dossier)
        # une licence de la Gestion commerciale (préfixe NX1) est refusée avec un message clair
        cle_gc = licence.fabriquer_cle(secret, lic.octets_pc, "Client")
        import base64
        brut = base64.b32decode(cle_gc.replace("-", "") + "=" * (-len(cle_gc.replace("-", "")) % 8))
        charge = b"NX1" + brut[3:-64]
        faux = base64.b32encode(charge + ed25519.signer(secret, charge)).decode().rstrip("=")
        with self.assertRaises(ValueError) as e:
            b.activer_licence(faux)
        self.assertIn("Gestion commerciale", str(e.exception))
        b.activer_licence(cle_gc)  # la vraie licence NEXORA Stock (NS1)
        self.assertEqual(lic.etat(forcer=True)["mode"], "licence")
        b.creer_bon("entree", "stock_initial", d, [{"article_id": aid, "quantite": 1}])


class TestImportEtRapports(unittest.TestCase):
    def setUp(self):
        self.b = base_test()
        self.d = {d["code"]: d["id"] for d in self.b.liste_depots()}

    def test_import(self):
        b = self.b
        lignes = [
            {"designation": "Tube PPR 20", "famille": "Tuyauterie PPR", "sous_famille": "Tubes PPR", "unite": "Barres",
             "prix_achat": "1 200", "prix_vente": "1500", "stock": "40", f"stock@{self.d['D2']}": "100", "fournisseur": "Grossiste Dantokpa"},
            {"reference": "CIM-CPJ", "designation": "Ciment CPJ 45", "famille": "Ciment et liants", "unite": "sacs", "stock": "200",
             "prix_achat": "4800", "seuil": "50"},
            {"designation": ""},  # erreur : pas de désignation
            {"designation": "Fer de 10", "unite": "barre", "stock": "2,5"},  # erreur : barre à virgule
            {"designation": "Gravier 5/15", "unite": "m³", "stock": "12,5", "famille": "Nouvelle famille"},
            {"reference": "CIM-CPJ", "designation": "doublon"},
        ]
        r = b.importer_articles(lignes, depot_id=self.d["M1"])
        self.assertEqual((r["ok"], r["ignores"], len(r["erreurs"])), (3, 1, 2))
        self.assertEqual([n for n, _ in r["erreurs"]], [4, 5])
        self.assertEqual(len(r["bons"]), 2)  # M1 et D2
        tube = b.liste_articles("ppr 20")[0]
        self.assertEqual(tube["total"], 140)
        self.assertEqual(tube["famille"], "Tuyauterie PPR › Tubes PPR")
        self.assertEqual(tube["fournisseur"], "Grossiste Dantokpa")
        self.assertEqual(b.liste_articles("fer de 10"), [])  # ligne en erreur : rien n'est resté
        self.assertIn("Nouvelle famille", [f["nom"] for f in b.liste_familles()])
        self.assertEqual(b.article(b.trouver_article("cim-cpj")["id"])["cump"], 4800)
        r2 = b.importer_articles([{"reference": "CIM-CPJ", "designation": "Ciment CPJ 45 (50 kg)", "prix_vente": "5500"}], mettre_a_jour=True)
        self.assertEqual(r2["maj"], 1)
        a = b.trouver_article("CIM-CPJ")
        self.assertEqual((a["designation"], a["prix_vente"], a["seuil"], a["unite"]), ("Ciment CPJ 45 (50 kg)", 5500, 50, "sac"))

    def test_tableau_de_bord_reappro_dormants(self):
        b = self.b
        f = b.ajouter_fournisseur("CIMBENIN")
        cim = b.ajouter_article("Ciment", unite(b, "sac"), seuil=50, fournisseur_id=f, colis_nom="Palette", colis_qte=40)
        tube = b.ajouter_article("Tube galva 1/2", unite(b, "barre"))
        b.creer_bon("entree", "achat", self.d["D1"], [{"article_id": cim, "quantite": 120, "prix_unitaire": 4800},
                                                       {"article_id": tube, "quantite": 10, "prix_unitaire": 6000}], fournisseur_id=f)
        b.creer_bon("sortie", "vente", self.d["D1"], [{"article_id": cim, "quantite": 90}])
        t = b.tableau_de_bord()
        self.assertEqual(t["valeur_stock"], 30 * 4800 + 10 * 6000)
        self.assertEqual((t["alertes"], t["ruptures"]), (1, 0))
        self.assertEqual(t["sorties_mois"]["valeur"], 90 * 4800)
        self.assertEqual(t["top_sorties"][0]["designation"], "Ciment")
        depot = next(x for x in t["par_depot"] if x["code"] == "D1")
        self.assertEqual(depot["nb_articles"], 2)
        r = b.reapprovisionnement()
        self.assertEqual(len(r), 1)
        # un mois de sorties (90 sur 90 jours -> 30/mois) contre 2 × minimum (100) : 100 - 30 = 70 -> 2 palettes de 40
        self.assertEqual(r[0]["suggestion"], 80)
        self.assertEqual(r[0]["fournisseur"], "CIMBENIN")
        dormants = b.articles_dormants(jours=30)
        self.assertEqual([a["designation"] for a in dormants], ["Tube galva 1/2"])
        hier = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
        self.assertEqual(b.stock_a_date(hier), [])
        self.assertEqual(len(b.stock_a_date(datetime.date.today().isoformat())), 2)
        croise = b.stock_par_emplacement()
        self.assertEqual(len(croise["depots"]), 10)
        self.assertEqual(croise["lignes"][0]["par_depot"][5], 30)  # D1 est la 6e colonne
        sorties = b.rapport_sorties_par_article("2000-01-01", "2100-01-01")
        self.assertEqual(sorties[0]["quantite"], 90)
        self.assertEqual(b.rapport_entrees_par_fournisseur("2000-01-01", "2100-01-01")[0]["valeur"], 120 * 4800 + 60000)
        self.assertEqual(len(b.rapport_mouvements("2000-01-01", "2100-01-01")), 3)

    def test_sauvegarde_et_verification(self):
        b = self.b
        b.ajouter_article("Pointes 70", unite(b, "kg"))
        dossier = tempfile.mkdtemp()
        try:
            chemin = b.sauvegarder(dossier)
            info = db.verifier_sauvegarde(chemin)
            self.assertEqual((info["entreprise"], info["articles"]), ("Quincaillerie Test", 1))
            faux = os.path.join(dossier, "faux.db")
            with open(faux, "wb") as f:
                f.write(b"pas une base")
            with self.assertRaises(ValueError):
                db.verifier_sauvegarde(faux)
            self.assertTrue(b.sauvegarde_automatique(dossier))
            self.assertTrue(b.sauvegarde_automatique(dossier))  # une seule par jour
            self.assertEqual(sum(1 for f in os.listdir(dossier) if f.startswith("auto_")), 1)
        finally:
            shutil.rmtree(dossier)


class TestOutils(unittest.TestCase):
    def test_nombres_et_formats(self):
        self.assertEqual(db.nombre_import("1 500"), 1500)
        self.assertEqual(db.nombre_import("2,5"), 2.5)
        self.assertEqual(db.nombre_import("1.500.000"), 1500000)
        self.assertEqual(db.nombre_import("1.500"), 1500)
        self.assertEqual(db.nombre_import("0.500"), 0.5)
        self.assertEqual(db.nombre_import("35.5"), 35.5)
        self.assertEqual(db.nombre_import("1.500,50"), 1500.5)
        self.assertEqual(db.nombre_import("4 800 FCFA"), 4800)
        self.assertEqual(db.fmt(1234567.4), "1 234 567")
        self.assertEqual(db.fmt_qte(2.5), "2,5")
        self.assertEqual(db.fmt_qte(1250), "1 250")
        self.assertEqual(db.date_iso("29/11/2026"), "2026-11-29")
        self.assertEqual(db.date_fr("2026-11-29"), "29/11/2026")
        with self.assertRaises(ValueError):
            db.date_iso("31/02/2026")


if __name__ == "__main__":
    unittest.main()
