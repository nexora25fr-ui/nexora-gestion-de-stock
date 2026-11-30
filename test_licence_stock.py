"""Tests de la licence NEXORA Stock et de l'outil de l'éditeur : python -m unittest test_licence_stock"""
import os
import shutil
import tempfile
import unittest

import db
import ed25519
import emetteur_licences_stock as emetteur
import licence


class Memoire:
    def __init__(self):
        self.v = None

    def lire(self):
        return self.v

    def ecrire(self, t):
        self.v = t


class TestLicenceStock(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.mkdtemp()
        self.secret = os.urandom(32)
        self.pub = ed25519.cle_publique(self.secret)
        self.t = [2_000_000.0]
        self.memoires = [Memoire(), Memoire(), Memoire()]

    def tearDown(self):
        shutil.rmtree(self.dossier)

    def lic(self, pc="pc-client"):
        return licence.Licence(stockages=self.memoires, maintenant=lambda: self.t[0], identifiant_machine=pc, publique=self.pub)

    def test_lecture_de_la_cle_privee(self):
        chemin = os.path.join(self.dossier, "cle_privee_EDITEUR.txt")
        for contenu in (self.secret.hex(), f"# NEXORA\nCLE_PRIVEE = '{self.secret.hex().upper()}'\n",
                        "publique: " + self.pub.hex() + "\nprivee: " + self.secret.hex(), (self.secret + self.pub).hex()):
            with open(chemin, "w") as f:
                f.write(contenu)
            self.assertEqual(emetteur.lire_cle_privee(chemin, self.pub.hex()), self.secret)
        with open(chemin, "w") as f:
            f.write(os.urandom(32).hex())
        with self.assertRaises(ValueError):
            emetteur.lire_cle_privee(chemin, self.pub.hex())

    def test_licence_emise_active_le_logiciel(self):
        lic = self.lic()
        self.assertEqual(lic.etat()["mode"], "essai")
        cle = emetteur.emettre_licence(self.secret, "Quincaillerie La Bénédiction", lic.code, noter=False)
        autre_pc = self.lic("autre-pc")
        with self.assertRaises(ValueError):
            autre_pc.activer(cle)
        self.t[0] += 400 * 86400  # bien après l'essai
        self.assertEqual(lic.etat(forcer=True)["mode"], "expire")  # pas encore activée : lecture seule
        etat = lic.activer(cle)
        self.assertEqual((etat["mode"], etat["client"]), ("licence", "Quincaillerie La Bénédiction"))

    def test_essai_puis_lecture_seule_et_horloge_reculee(self):
        lic = self.lic()
        self.assertEqual(lic.etat()["jours"], 14)
        self.t[0] += 10 * 86400
        self.assertEqual(lic.etat(forcer=True)["jours"], 4)
        self.t[0] -= 3 * 86400  # date du PC reculée
        self.assertEqual(lic.etat(forcer=True)["raison"], "horloge")
        self.t[0] += 3 * 86400 + 5 * 86400
        self.assertEqual(lic.etat(forcer=True)["raison"], "fin")
        self.assertTrue(licence.est_lecture("articles.voir") and licence.est_lecture("sauvegarde.faire"))
        self.assertFalse(licence.est_lecture("sorties.saisir"))

    def test_effacer_une_memoire_ne_relance_pas_l_essai(self):
        lic = self.lic()
        lic.etat()
        self.t[0] += 15 * 86400
        self.memoires[0].v = None
        self.memoires[1].v = None
        self.assertEqual(lic.etat(forcer=True)["mode"], "expire")

    def test_code_de_reinitialisation_du_directeur(self):
        lic = self.lic()
        b = db.Base(":memory:", exiger_connexion=True, licence=lic)
        b.creer_premier_directeur("patron", "Patron", "secret1")
        b.deconnecter()
        code = emetteur.emettre_reset(self.secret, lic.code, noter=False)
        nouveau_code_secours = b.reinitialiser_par_code_editeur(code, "patron", "nouveau1")
        self.assertTrue(nouveau_code_secours)
        b.connecter("patron", "nouveau1")
        with self.assertRaises(ValueError):  # usage unique
            b.reinitialiser_par_code_editeur(code, "patron", "encore1")
        b.fermer()

    def test_offres_et_limite_des_emplacements(self):
        lic = self.lic()
        b = db.Base(":memory:", licence=lic)
        b.configuration_initiale("Test", 2, 1)  # 3 emplacements pendant l'essai : pas de limite
        self.assertIsNone(b.limite_emplacements())
        boutique = emetteur.emettre_licence(self.secret, "Client", lic.code, "B", noter=False)
        with self.assertRaises(ValueError) as e:  # 3 emplacements utilisés > 2 de l'offre Boutique
            b.activer_licence(boutique)
        self.assertIn("Boutique", str(e.exception))
        pro = emetteur.emettre_licence(self.secret, "Client", lic.code, "P", noter=False)
        etat = b.activer_licence(pro)
        self.assertEqual((etat["offre_nom"], etat["emplacements"]), ("Pro", 5))
        self.assertEqual(b.limite_emplacements(), 5)
        b.ajouter_depot("Magasin 3", "magasin")
        b.ajouter_depot("Dépôt 2", "depot")
        with self.assertRaises(ValueError) as e:  # 6e emplacement refusé
            b.ajouter_depot("Magasin 4", "magasin")
        self.assertIn("offre supérieure", str(e.exception))
        d = b.liste_depots()[-1]["id"]
        b.activer_depot(d, False)
        b.ajouter_depot("Magasin 4", "magasin")
        with self.assertRaises(ValueError):  # réactiver dépasserait la limite
            b.activer_depot(d, True)
        multi = emetteur.emettre_licence(self.secret, "Client", lic.code, "M", 14, noter=False)
        self.assertEqual(b.activer_licence(multi)["emplacements"], 14)
        b.activer_depot(d, True)
        b.fermer()

    def test_offres_invalides_et_anciennes_cles(self):
        for offre, nb in (("X", None), ("P", 6), ("B", 3), ("M", 11), ("M", 51)):
            with self.assertRaises(ValueError):
                licence.verifier_offre(offre, nb)
        lic = self.lic()
        # une clé NS1 (premiers essais de l'éditeur, sans offre) reste valable, tous emplacements
        import base64
        nom = "Ancien".encode()
        charge = b"NS1" + lic.octets_pc + (20000).to_bytes(3, "big") + bytes([len(nom)]) + nom
        brut = charge + ed25519.signer(self.secret, charge)
        ancienne = base64.b32encode(brut).decode().rstrip("=")
        self.assertEqual(lic.activer(ancienne)["emplacements"], licence.EMPLACEMENTS_MAX)

    def test_separation_avec_la_gestion_commerciale(self):
        noms = [getattr(s, "chemin", getattr(s, "CLE", "")) for s in licence.stockages_par_defaut(self.dossier)]
        self.assertTrue(any(n.endswith("nexora_stock_essai.dat") for n in noms))
        self.assertFalse(any(n.endswith(os.sep + "nexora_essai.dat") or n.endswith(os.sep + "essai.dat") for n in noms))
        self.assertEqual(licence.StockageRegistre.CLE, r"Software\NEXORA\Stock")
        self.assertEqual(licence.MAGIE, b"NS2")
        self.assertEqual(licence.CLE_PUBLIQUE_HEX, "3c65106232522cb4309ffac35a5cf39dee0c59d9b54cb418a69c4679ada460ed")


if __name__ == "__main__":
    unittest.main()
