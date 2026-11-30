"""Tests du sceau (détection des modifications hors du logiciel) et des brouillons : python -m unittest test_integrite"""
import os
import shutil
import sqlite3
import tempfile
import unittest

from db import Base


class TestSceau(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.mkdtemp()
        self.chemin = os.path.join(self.dossier, "stock.db")
        b = Base(self.chemin)
        b.configuration_initiale("Quincaillerie", 1, 1)
        d = b.liste_depots()
        self.a = b.ajouter_article("Ciment CPJ 45", b.trouver_unite("sac")["id"], prix_achat=4800)
        b.creer_bon("entree", "stock_initial", d[0]["id"], [{"article_id": self.a, "quantite": 100}])
        b.creer_bon("sortie", "vente", d[0]["id"], [{"article_id": self.a, "quantite": 30}])
        b.creer_bon("transfert", "transfert", d[0]["id"], [{"article_id": self.a, "quantite": 20}], depot_dest_id=d[1]["id"])
        self.assertTrue(b.verifier_integrite()["ok"])
        b.fermer()

    def tearDown(self):
        shutil.rmtree(self.dossier)

    def fraude(self, sql, args=()):
        """Ce que ferait un fraudeur avec un éditeur de base de données : modification directe du fichier."""
        cx = sqlite3.connect(self.chemin)
        cx.execute(sql, args)
        cx.commit()
        cx.close()

    def controle(self):
        b = Base(self.chemin)
        r = b.verifier_integrite()
        b.fermer()
        return r

    def test_base_intacte(self):
        r = self.controle()
        self.assertTrue(r["ok"])
        self.assertGreater(r["lignes"], 5)

    def test_quantite_d_un_mouvement_modifiee(self):
        self.fraude("UPDATE mouvements SET quantite=-3 WHERE id=(SELECT MIN(id) FROM mouvements WHERE quantite<0)")
        r = self.controle()
        self.assertFalse(r["ok"])
        self.assertIn("Historique des mouvements", r["problemes"][0])

    def test_ligne_du_journal_supprimee_au_milieu_ou_a_la_fin(self):
        self.fraude("DELETE FROM journal WHERE id=2")
        self.assertIn("Journal des actions", self.controle()["problemes"][0])

    def test_derniere_ligne_supprimee(self):
        self.fraude("DELETE FROM mouvements WHERE id=(SELECT MAX(id) FROM mouvements)")
        r = self.controle()
        self.assertFalse(r["ok"])
        self.assertTrue(any("supprimées à la fin" in p for p in r["problemes"]))

    def test_stock_modifie_directement_puis_rescellement(self):
        self.fraude("UPDATE stocks SET quantite=quantite+500")
        r = self.controle()
        self.assertFalse(r["ok"])
        self.assertIn("Quantités en stock modifiées", r["problemes"][-1])
        b = Base(self.chemin)
        with self.assertRaises(ValueError):
            b.resceller("")
        b.resceller("Vérifié avec NEXORA")
        self.assertTrue(b.verifier_integrite()["ok"])
        self.assertEqual(b.article(self.a)["total"], 70)  # quantités remises d'après l'historique
        self.assertEqual(b.liste_journal()[0]["action"], "Données rescellées après une alerte d'intégrité")
        b.fermer()

    def test_ligne_ajoutee_a_la_main(self):
        self.fraude("INSERT INTO journal(horodatage, utilisateur, action, detail) VALUES ('2026-11-30 10:00:00', 'X', 'Faux', '')")
        self.assertFalse(self.controle()["ok"])

    def test_base_ancienne_scellee_a_la_premiere_ouverture(self):
        self.fraude("UPDATE journal SET sceau=''")
        self.fraude("UPDATE mouvements SET sceau=''")
        self.fraude("DELETE FROM parametres WHERE cle='integrite_depuis'")
        self.assertTrue(self.controle()["ok"])  # scellée à l'ouverture, comme une base d'avant le sceau

    def test_sauvegarde_restauree_reste_valide(self):
        b = Base(self.chemin)
        copie = b.sauvegarder(self.dossier, "copie.db")
        b.fermer()
        b2 = Base(copie)
        self.assertTrue(b2.verifier_integrite()["ok"])
        b2.fermer()


class TestSauvegardeAutomatique(unittest.TestCase):
    def test_mise_a_jour_et_copie_vers_un_second_dossier(self):
        racine = tempfile.mkdtemp()
        try:
            b = Base(os.path.join(racine, "stock.db"))
            b.configuration_initiale("Test", 1, 0)
            principal, usb = os.path.join(racine, "sauvegardes"), os.path.join(racine, "USB")
            os.makedirs(usb)
            b.enregistrer_parametres({"dossier_sauvegarde_2": usb})
            self.assertTrue(b.sauvegarde_automatique(principal))
            a = b.ajouter_article("Coude PVC 32", b.trouver_unite("pce")["id"])
            self.assertTrue(b.sauvegarde_automatique(principal, forcer=True))  # remise à jour du jour
            fichiers = os.listdir(principal)
            self.assertEqual(len(fichiers), 1)
            copie = os.path.join(usb, "NEXORA Stock - sauvegardes", fichiers[0])
            b2 = Base(copie)
            self.assertEqual(len(b2.liste_articles()), 1)  # la copie contient le dernier article
            b2.fermer()
            shutil.rmtree(usb)  # clé USB débranchée : la sauvegarde principale continue, l'échec est noté
            self.assertTrue(b.sauvegarde_automatique(principal, forcer=True))
            self.assertTrue(b.etat_sauvegardes()["echec_copie_2"])
            with self.assertRaises(ValueError):
                b.enregistrer_parametres({"dossier_sauvegarde_2": usb})
            b.fermer()
            self.assertTrue(a)
        finally:
            shutil.rmtree(racine)


class TestBrouillons(unittest.TestCase):
    def test_brouillon_par_utilisateur_et_par_type(self):
        b = Base(":memory:", exiger_connexion=True)
        b.creer_premier_directeur("dir", "Directeur", "secret1")
        b.creer_utilisateur("mag", "Magasinier", "magasinier", "secret2")
        contenu = {"motif": "vente", "lignes": [{"article_id": 1, "quantite": 3, "prix": 0}], "tiers": "Chantier"}
        b.enregistrer_brouillon("sortie", contenu)
        self.assertEqual(b.lire_brouillon("sortie")["tiers"], "Chantier")
        self.assertEqual([g for g, n, _d in b.brouillons_en_attente()], ["sortie"])
        b.deconnecter()
        b.connecter("mag", "secret2")
        self.assertIsNone(b.lire_brouillon("sortie"))  # chacun ses brouillons
        b.deconnecter()
        b.connecter("dir", "secret1")
        b.enregistrer_brouillon("sortie", {"lignes": []})  # plus de lignes : brouillon effacé
        self.assertIsNone(b.lire_brouillon("sortie"))
        b.enregistrer_brouillon("entree", contenu)
        b.supprimer_brouillon("entree")
        self.assertEqual(b.brouillons_en_attente(), [])


if __name__ == "__main__":
    unittest.main()
