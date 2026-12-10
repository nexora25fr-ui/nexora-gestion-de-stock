"""Tests de lecture/écriture Excel et CSV : python -m unittest test_tableur"""
import os
import shutil
import tempfile
import unittest
import zipfile

import db
import tableur


class TestTableur(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dossier)

    def chemin(self, nom):
        return os.path.join(self.dossier, nom)

    def test_aller_retour_xlsx(self):
        c = self.chemin("export.xlsx")
        tableur.ecrire_xlsx(c, [{"nom": "Stock", "titres": ["Quincaillerie Test", "État du stock au 29/11/2026"],
                                 "entetes": ["Référence", "Désignation", "Quantité", "Valeur"],
                                 "lignes": [["PVC-32", "Tube <PVC> & co", 12, 30000.0], ["SAB", "Sable", 2.5, 22500.4],
                                            ["X", "  espaces  ", None, ""]],
                                 "formats": {2: "quantite"}},
                                {"nom": "Stock", "entetes": ["A"], "lignes": [["b"]]}])
        table = tableur.lire_xlsx(c)
        self.assertEqual(table[0], ["Quincaillerie Test"])
        lignes, colonnes, n = tableur.reconnaitre(table, {"reference": "reference", "designation": "designation",
                                                          "quantite": "stock"})
        self.assertEqual(n, 4)  # l'en-tête est sous les titres
        self.assertEqual(lignes[0], {"reference": "PVC-32", "designation": "Tube <PVC> & co", "stock": "12"})
        self.assertEqual(lignes[1]["stock"], "2.5")
        self.assertEqual(lignes[2], {"reference": "X", "designation": "espaces"})

    def test_modele_vide_puis_rempli(self):
        """Le modèle à remplir n'importe jamais ses exemples : la 1re feuille est vide, les exemples sont à part."""
        c = self.chemin("modele_vide.xlsx")
        tableur.ecrire_modele(c, "article")
        table = tableur.lire_tableau(c)
        self.assertEqual(table, [tableur.COLONNES_MODELE_ARTICLES])
        with zipfile.ZipFile(c) as z:
            classeur = z.read("xl/workbook.xml").decode("utf-8")
        self.assertIn("Mode d&apos;emploi", classeur.replace("'", "&apos;"))
        self.assertIn('name="Exemples"', classeur)
        with zipfile.ZipFile(c) as z:  # Référence, Dimension (3/4 ne devient pas une date) et Code-barres au format Texte
            feuille = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
        self.assertEqual(feuille.count('style="7"'), 3)
        for genre, colonnes in (("article", tableur.COLONNES_MODELE_ARTICLES), ("fournisseur", tableur.COLONNES_MODELE_FOURNISSEURS)):
            v = self.chemin(f"vide_{genre}.csv")
            tableur.ecrire_modele(v, genre)
            self.assertEqual(tableur.lire_tableau(v), [colonnes])

    def test_modele_reimportable(self):
        # le client remplit la feuille du modèle (ici avec les exemples) : tout est importé
        c = self.chemin("modele.xlsx")
        tableur.ecrire_xlsx(c, {"nom": "Articles", "entetes": tableur.COLONNES_MODELE_ARTICLES, "lignes": tableur.EXEMPLES_ARTICLES,
                                "formats": {j: "texte" for j in range(len(tableur.COLONNES_MODELE_ARTICLES))}})
        lignes, colonnes, _ = tableur.reconnaitre(tableur.lire_tableau(c), tableur.MAP_ARTICLES)
        self.assertEqual(len(lignes), len(tableur.EXEMPLES_ARTICLES))
        self.assertEqual(lignes[1]["colis_qte"], "50")
        b = db.Base(":memory:")
        b.configuration_initiale("Test", 1, 1)
        r = b.importer_articles(lignes, depot_id=b.liste_depots()[0]["id"])
        self.assertEqual((r["ok"], r["erreurs"]), (5, []))
        sable = b.trouver_article("SABLE-LAG")
        self.assertEqual((sable["total"], sable["unite"]), (35.5, "m3"))
        coude = b.trouver_article("CPVC-90-32")
        self.assertEqual((coude["colis_nom"], coude["colis_qte"], coude["famille"]), ("carton", 50, "Tuyauterie PVC › Raccords PVC"))
        b.fermer()

    def test_csv_windows_point_virgule_et_entetes_variees(self):
        c = self.chemin("liste.csv")
        with open(c, "w", encoding="cp1252") as f:
            f.write("LISTE DES ARTICLES;;;\nDésignation;Unité;Qté;Prix d'achat (FCFA);PU\nCoude PVC 32;pièce;150;150;250\n"
                    "Tôle bac 0,35;feuille;40;6 500;7 500\n")
        lignes, colonnes, _ = tableur.reconnaitre(tableur.lire_tableau(c), tableur.MAP_ARTICLES)
        self.assertEqual(lignes[1], {"designation": "Tôle bac 0,35", "unite": "feuille", "stock": "40", "prix_achat": "6 500",
                                     "prix_vente": "7 500"})

    def test_colonnes_par_emplacement(self):
        table = [["Article", "Magasin 1", "Dépôt Akpakpa"], ["Ciment", "10", "200"]]
        lignes, _, _ = tableur.reconnaitre(table, tableur.MAP_ARTICLES, extra={"Magasin 1": "stock@1", "Dépôt Akpakpa": "stock@7"})
        self.assertEqual(lignes, [{"designation": "Ciment", "stock@1": "10", "stock@7": "200"}])

    def test_fichiers_refuses(self):
        c = self.chemin("ancien.xls")
        with open(c, "wb") as f:
            f.write(b"\xd0\xcf\x11\xe0rest")
        with self.assertRaises(ValueError) as e:
            tableur.lire_tableau(c)
        self.assertIn(".xlsx", str(e.exception))
        with self.assertRaises(ValueError):
            tableur.reconnaitre([["truc", "machin"], ["1", "2"]], tableur.MAP_ARTICLES)

    def test_simple_liste(self):
        texte = "1) Ciment CPJ 45 ; 200\n- Coude PVC 32\t150\n\n• Robinet 1/2\nFer de 12 : 35\nTube 3/4 ; abc"
        self.assertEqual(tableur.lire_liste_texte(texte), [
            {"designation": "Ciment CPJ 45", "stock": "200"}, {"designation": "Coude PVC 32", "stock": "150"},
            {"designation": "Robinet 1/2"}, {"designation": "Fer de 12", "stock": "35"}, {"designation": "Tube 3/4 ; abc"}])


if __name__ == "__main__":
    unittest.main()
