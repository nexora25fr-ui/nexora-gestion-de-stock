"""La base de démonstration se crée sans erreur et montre toutes les fonctions du logiciel."""
import os
import shutil
import tempfile
import unittest

import demo


class TestDemo(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.mkdtemp()
        self.b = demo.creer(os.path.join(self.dossier, "stock.db"))
        self.b.user = {"id": 1, "login": "directeur", "nom": "Directeur (démo)", "role": "directeur"}

    def tearDown(self):
        self.b.fermer()
        shutil.rmtree(self.dossier, ignore_errors=True)

    def test_base_de_demonstration_complete_et_saine(self):
        b = self.b
        self.assertTrue(b.verifier_integrite()["ok"])
        self.assertEqual(b._un("SELECT COUNT(*) c FROM stocks WHERE quantite < 0")["c"], 0)
        tb = b.tableau_de_bord()
        self.assertEqual(len(tb["par_depot"]), 10)
        self.assertTrue(all(d["nb_articles"] > 0 for d in tb["par_depot"]))  # chaque magasin et dépôt a du stock
        self.assertGreaterEqual(tb["alertes"] + tb["ruptures"], 3)
        bons = b.liste_bons()
        self.assertEqual({x["genre"] for x in bons}, {"entree", "sortie", "transfert", "ajustement"})
        self.assertTrue(any(x["annule"] for x in bons))
        self.assertTrue(any(b.bon(x["id"])["multi"] for x in bons if x["genre"] == "sortie" and x["motif"] == "livraison"))
        self.assertTrue(b.articles_dormants(90))
        self.assertTrue(b.reapprovisionnement())
        self.assertEqual({i["statut"] for i in b.liste_inventaires()}, {"valide", "en_cours"})
        self.assertEqual(len(b._q("SELECT * FROM utilisateurs")), 4)
        self.assertEqual(b.connecter("magasin", demo.MOT_DE_PASSE)["role"], "magasinier")

    def test_toutes_les_durees_et_tirages(self):
        """Le générateur ne doit jamais échouer, quelle que soit la durée ou le tirage (le vérificateur utilise 10 jours)."""
        for jours, graine in ((3, 1), (10, 2026), (30, 7), (60, 11)):
            with self.subTest(jours=jours, graine=graine):
                chemin = os.path.join(self.dossier, f"d{jours}.db")
                b = demo.creer(chemin, jours=jours, graine=graine)
                b.user = {"id": 1, "login": "directeur", "nom": "Directeur (démo)", "role": "directeur"}
                self.assertTrue(b.verifier_integrite()["ok"])
                self.assertEqual(b._un("SELECT COUNT(*) c FROM stocks WHERE quantite < 0")["c"], 0)
                b.fermer()

    def test_jamais_par_dessus_une_base_existante(self):
        with self.assertRaises(ValueError):
            demo.creer(os.path.join(self.dossier, "stock.db"))


if __name__ == "__main__":
    unittest.main()
