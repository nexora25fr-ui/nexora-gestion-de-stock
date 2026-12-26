"""1.1.0 : code d'accès du jour et espace NEXORA de NEXORA Stock (rôles réglés par NEXORA, rôles personnalisés,
identité verrouillée, nouvelle clé, journal technique, carnet de maintenance) et outil de l'éditeur.
python -m unittest test_espace_nexora"""
import base64
import datetime
import inspect
import os
import shutil
import tempfile
import unittest

import db
import documents
import droits
import ed25519
import emetteur_licences_stock as outil
import licence
from db import Base, DroitRefuse

SECRET = bytes(range(32))
PUBLIQUE = ed25519.cle_publique(SECRET)
PC_A = licence.octets_machine("pc-A")


class Mem:
    def __init__(self):
        self.t = None

    def lire(self):
        return self.t

    def ecrire(self, t):
        self.t = t


class Horloge:
    def __init__(self, t=1_800_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


def fabrique(h=None, machine="pc-A"):
    h = h or Horloge()
    return licence.Licence(stockages=[Mem(), Mem(), Mem()], maintenant=h, identifiant_machine=machine, publique=PUBLIQUE), h


def date_de(h):
    return datetime.date.fromtimestamp(h.t)


class TestCodeDuJour(unittest.TestCase):
    def test_valable_ce_jour_ce_pc_seulement(self):
        jour = datetime.date(2027, 3, 10)
        code = licence.fabriquer_code_admin(SECRET, PC_A, jour)
        self.assertEqual(licence.lire_code_admin(code, PC_A, PUBLIQUE, licence.jour_local(jour))["date"], "2027-03-10")
        with self.assertRaisesRegex(ValueError, "10/03/2027"):
            licence.lire_code_admin(code, PC_A, PUBLIQUE, licence.jour_local(jour) + 1)  # le lendemain : refusé
        with self.assertRaisesRegex(ValueError, "autre PC"):
            licence.lire_code_admin(code, licence.octets_machine("pc-B"), PUBLIQUE, licence.jour_local(jour))
        with self.assertRaisesRegex(ValueError, "signature"):
            licence.lire_code_admin(licence.fabriquer_code_admin(bytes(32), PC_A, jour), PC_A, PUBLIQUE, licence.jour_local(jour))

    def test_ni_un_code_maitre_ni_une_licence_n_ouvrent_l_espace(self):
        for autre in (licence.fabriquer_reset(SECRET, PC_A), licence.fabriquer_cle(SECRET, PC_A, "X", "B")):
            with self.assertRaises(ValueError):
                licence.lire_code_admin(autre, PC_A, PUBLIQUE)
        with self.assertRaises(ValueError):
            licence.lire_reset(licence.fabriquer_code_admin(SECRET, PC_A), PC_A, PUBLIQUE)
        with self.assertRaisesRegex(ValueError, "pas une clé de licence"):
            licence.lire_cle(licence.fabriquer_code_admin(SECRET, PC_A), PC_A, PUBLIQUE)

    def test_le_code_de_la_gestion_commerciale_n_ouvre_pas_stock(self):
        """Même PC, même clé de l'éditeur : un code « NXA » (Gestion commerciale) est refusé avec un message clair."""
        charge = b"NXA" + PC_A + licence.jour_local().to_bytes(3, "big")
        brut = charge + ed25519.signer(SECRET, charge)
        code_gc = base64.b32encode(brut).decode("ascii").rstrip("=")
        with self.assertRaisesRegex(ValueError, "Gestion commerciale"):
            licence.lire_code_admin(code_gc, PC_A, PUBLIQUE)

    def test_le_logiciel_ne_contient_aucun_secret(self):
        source = inspect.getsource(licence)
        self.assertNotIn("cle_privee", source.replace("cle_privee_EDITEUR", ""))


class TestEspaceNexora(unittest.TestCase):
    def setUp(self):
        self.lic, self.h = fabrique()
        self.lic.activer(licence.fabriquer_cle(SECRET, PC_A, "Quincaillerie Test", "P"))
        self.b = Base(":memory:", exiger_connexion=True, licence=self.lic)
        self.b.creer_premier_directeur("dir", "Directeur", "secret1")
        self.b.configuration_initiale("Quincaillerie Test", 1, 1, False)
        self.b.creer_utilisateur("mag", "Magasinier", "magasinier", "secret2")
        self.b.deconnecter()  # le technicien n'a pas le mot de passe du directeur
        self.code = licence.fabriquer_code_admin(SECRET, PC_A, date_de(self.h))

    def journal_technique(self):
        return [r["evenement"] for r in self.b.admin_journal_technique(self.code)]

    def test_ouverture_notee_dans_les_deux_journaux(self):
        etat = self.b.admin_ouvrir(self.code)
        self.assertEqual((etat["licence"]["offre"], etat["licence"]["client"], etat["version"]), ("P", "Quincaillerie Test", db.VERSION))
        self.assertEqual((etat["chiffres"]["emplacements_actifs"], etat["chiffres"]["emplacements_permis"]), (2, 5))
        self.assertTrue(etat["integrite"]["ok"])
        self.assertIn("Espace NEXORA ouvert", self.journal_technique())
        dernier = self.b.cx.execute("SELECT utilisateur, action FROM journal ORDER BY id DESC LIMIT 1").fetchone()
        self.assertEqual(tuple(dernier), ("NEXORA", "Visite NEXORA"))
        self.assertTrue(self.b.verifier_integrite()["ok"])  # les visites NEXORA sont scellées comme le reste

    def test_code_refuse_note_et_aucun_acces(self):
        hier = licence.fabriquer_code_admin(SECRET, PC_A, date_de(self.h) - datetime.timedelta(days=1))
        autre_pc = licence.fabriquer_code_admin(SECRET, licence.octets_machine("pc-B"), date_de(self.h))
        for mauvais in (hier, "n'importe quoi", autre_pc):
            with self.assertRaises(ValueError):
                self.b.admin_enregistrer_role(mauvais, "magasinier", "", [])
        self.assertEqual(self.journal_technique().count("Code d'accès NEXORA refusé"), 3)
        self.b.connecter("mag", "secret2")
        self.assertTrue(self.b.a_droit("sorties.saisir"))  # rien n'a changé

    def test_sans_licence_installee_pas_d_espace(self):
        with self.assertRaisesRegex(ValueError, "logiciel installé"):
            Base(":memory:").admin_ouvrir(self.code)

    def test_roles_regles_par_nexora(self):
        sans_sorties = sorted(set(droits.DROITS["magasinier"]) - {"sorties.saisir"})
        self.b.admin_enregistrer_role(self.code, "magasinier", "", sans_sorties)
        self.b.connecter("mag", "secret2")
        self.assertFalse(self.b.a_droit("sorties.saisir"))
        self.assertTrue(self.b.a_droit("entrees.saisir"))
        with self.assertRaisesRegex(DroitRefuse, "Magasinier"):
            self.b.creer_bon("sortie", "vente", 1, [(1, 1)])
        self.b.deconnecter()
        self.b.admin_retablir_role(self.code, "magasinier")
        self.b.connecter("mag", "secret2")
        self.assertTrue(self.b.a_droit("sorties.saisir"))
        self.b.deconnecter()
        with self.assertRaisesRegex(ValueError, "directeur"):
            self.b.admin_enregistrer_role(self.code, "directeur", "", [])
        with self.assertRaisesRegex(ValueError, "origine"):
            self.b.admin_retablir_role(self.code, "magasinier")

    def test_role_personnalise(self):
        role = self.b.admin_enregistrer_role(self.code, "", "Chef de dépôt", ["articles.voir", "bons.voir", "transferts.saisir"])
        self.assertEqual(role, "perso_chef_de_depot")
        with self.assertRaisesRegex(ValueError, "déjà ce nom"):
            self.b.admin_enregistrer_role(self.code, "", "chef de dépôt", [])
        self.b.connecter("dir", "secret1")
        self.assertEqual(self.b.roles()[role], "Chef de dépôt")
        self.b.creer_utilisateur("kofi", "Kofi", role, "secret3")  # le directeur l'attribue lui-même
        tableau = dict(self.b.tableau_des_droits())
        self.assertTrue(tableau[droits.PERMISSIONS["transferts.saisir"]][role])
        self.b.deconnecter()
        u = self.b.connecter("kofi", "secret3")
        self.assertEqual(u["role_libelle"], "Chef de dépôt")
        self.assertTrue(self.b.a_droit("transferts.saisir"))
        self.assertFalse(self.b.a_droit("prix.voir"))
        self.b.deconnecter()
        with self.assertRaisesRegex(ValueError, "encore ce rôle"):
            self.b.admin_supprimer_role(self.code, role)
        roles = {r["code"]: r for r in self.b.admin_roles(self.code)}
        self.assertEqual((roles[role]["utilisateurs"], roles[role]["perso"], roles["directeur"]["modifiable"]), (1, True, False))
        with self.assertRaisesRegex(ValueError, "Droit inconnu"):
            self.b.admin_enregistrer_role(self.code, role, "Chef de dépôt", ["pirater.tout"])
        with self.assertRaisesRegex(ValueError, "personnalisés"):
            self.b.admin_supprimer_role(self.code, "magasinier")

    def test_role_supprime_bloque_la_connexion_du_compte(self):
        role = self.b.admin_enregistrer_role(self.code, "", "Saisonnier", ["articles.voir"])
        self.b.connecter("dir", "secret1")
        uid = self.b.creer_utilisateur("tempo", "Tempo", role, "secret4")
        self.b.modifier_utilisateur(uid, role="consultation")
        self.b.deconnecter()
        self.b.admin_supprimer_role(self.code, role)
        self.assertNotIn(role, self.b.roles())
        # cas d'une base où le rôle a disparu alors qu'un compte l'avait encore : connexion refusée avec un message clair
        self.b.cx.execute("UPDATE utilisateurs SET role='perso_disparu' WHERE id=?", (uid,))
        with self.assertRaisesRegex(ValueError, "n'existe plus"):
            self.b.connecter("tempo", "secret4")

    def test_le_directeur_garde_toujours_tout(self):
        self.b.connecter("dir", "secret1")
        self.assertTrue(all(self.b.a_droit(d) for d in droits.PERMISSIONS))

    def test_identite_verrouillee_apres_licence(self):
        self.b.connecter("dir", "secret1")
        self.b.enregistrer_parametres({"ifu": "3201234567890", "adresse": "Calavi"})  # champ vide : se remplit une fois
        with self.assertRaisesRegex(DroitRefuse, "verrouillé"):
            self.b.enregistrer_parametres({"nom": "Autre nom"})
        with self.assertRaisesRegex(DroitRefuse, "IFU"):
            self.b.enregistrer_parametres({"ifu": "999"})
        self.b.enregistrer_parametres({"nom": "Quincaillerie Test", "telephone": "0197000000"})  # inchangé : accepté
        self.b.deconnecter()
        self.b.admin_identite(self.code, {"nom": "Quincaillerie Test & Fils"})
        self.assertEqual(self.b.parametres()["nom"], "Quincaillerie Test & Fils")
        self.assertIn("Identité de l'entreprise modifiée", self.journal_technique())
        with self.assertRaisesRegex(ValueError, "vide"):
            self.b.admin_identite(self.code, {"nom": " "})

    def test_pendant_l_essai_l_identite_reste_libre(self):
        lic, _ = fabrique()
        b = Base(":memory:", licence=lic)
        b.enregistrer_parametres({"nom": "A"})
        b.enregistrer_parametres({"nom": "B"})
        self.assertFalse(b.identite_verrouillee())
        self.assertEqual(b.parametres()["nom"], "B")

    def test_nouvelle_cle_change_d_offre(self):
        self.b.connecter("dir", "secret1")
        self.b.ajouter_depot("Dépôt 2", "depot")  # 3 magasins et dépôts : l'offre Boutique (2) ne suffit plus
        self.b.deconnecter()
        with self.assertRaisesRegex(ValueError, "2 emplacements"):
            self.b.admin_nouvelle_cle(self.code, licence.fabriquer_cle(SECRET, PC_A, "Quincaillerie Test", "B"))
        b = Base(":memory:", licence=self.lic)
        b.configuration_initiale("X", 1, 2, False)  # 3 emplacements
        etat = b.admin_nouvelle_cle(self.code, licence.fabriquer_cle(SECRET, PC_A, "Quincaillerie Test", "M", 14))
        self.assertEqual((etat["offre"], etat["emplacements"]), ("M", 14))
        self.assertEqual(b.limite_emplacements(), 14)
        self.assertIn("Licence activée", [r["evenement"] for r in b.admin_journal_technique(self.code)])
        self.assertEqual(b.cx.execute("SELECT utilisateur FROM journal WHERE action='Licence activée'").fetchone()[0], "NEXORA")

    def test_carnet_de_maintenance_et_fiche(self):
        jour = date_de(self.h).isoformat()
        mid = self.b.admin_noter_maintenance(self.code, jour, "Visite sur place", "Technicien NEXORA",
                                             "Sauvegarde vérifiée\nMise à jour 1.1.0", "2099-01-15")
        carnet = self.b.admin_maintenances(self.code)
        self.assertEqual((carnet[0]["intervenant"], carnet[0]["prochaine"]), ("Technicien NEXORA", "2099-01-15"))
        etat = self.b.admin_etat(self.code)
        self.assertEqual((etat["prochaine_maintenance"], etat["derniere_maintenance"]["id"]), ("2099-01-15", mid))
        fiche = documents.html_fiche_intervention(self.b.admin_intervention(self.code, mid))
        self.assertIn("Sauvegarde vérifiée<br>Mise à jour 1.1.0", fiche)
        self.assertIn("Quincaillerie Test", fiche)
        self.assertIn("15/01/2099", fiche)
        with self.assertRaisesRegex(ValueError, "après la date"):
            self.b.admin_noter_maintenance(self.code, jour, "Visite sur place", "X", "Y", jour)
        with self.assertRaisesRegex(ValueError, "intervenant"):
            self.b.admin_noter_maintenance(self.code, jour, "Visite sur place", "", "Y")
        with self.assertRaisesRegex(ValueError, "Date invalide"):
            self.b.admin_noter_maintenance(self.code, "15/01/2027", "Visite sur place", "X", "Y")
        with self.assertRaisesRegex(ValueError, "introuvable"):
            self.b.admin_intervention(self.code, 999)

    def test_version_notee_au_journal_technique(self):
        self.assertIn("Base créée", self.journal_technique())
        chemin = os.path.join(tempfile.mkdtemp(), "stock.db")
        try:
            b = Base(chemin)
            b.cx.execute("UPDATE parametres SET valeur='1.0.0' WHERE cle='version'")
            b.cx.commit()
            b.fermer()
            b = Base(chemin, licence=self.lic)
            dernier = b.admin_journal_technique(self.code)[0]
            self.assertEqual((dernier["evenement"], dernier["detail"]), ("Mise à jour du logiciel", f"1.0.0 → {db.VERSION}"))
            b.fermer()
        finally:
            shutil.rmtree(os.path.dirname(chemin))

    def test_les_methodes_admin_exigent_toutes_le_code(self):
        self.assertTrue(all(m.startswith("admin_") and hasattr(Base, m) for m in db.METHODES_ADMIN))
        self.assertEqual({m for m in dir(Base) if m.startswith("admin_")}, db.METHODES_ADMIN)
        for nom in db.METHODES_ADMIN:
            self.assertIn("self._verifier_admin(code)", inspect.getsource(getattr(Base, nom)), nom)


class TestOutilEditeur(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dossier)

    def test_registre_et_tournee(self):
        code_pc = licence.code_machine("pc-A")
        outil.emettre_licence(SECRET, "Quincaillerie Edou Test", code_pc, "M", 12, publique=PUBLIQUE, dossier=self.dossier)
        outil.emettre_licence(SECRET, "Boutique Awa", licence.code_machine("pc-B"), "B", publique=PUBLIQUE, dossier=self.dossier)
        clients = outil.clients_du_registre(self.dossier)
        self.assertEqual([n for n, _c in clients], ["Boutique Awa", "Quincaillerie Edou Test"])
        demain = datetime.date.today() + datetime.timedelta(days=1)
        chemin = outil.preparer_tournee(SECRET, clients, demain, dossier=self.dossier)
        self.assertTrue(os.path.basename(chemin).startswith("codes_du_jour_stock_"))
        with open(chemin, encoding="utf-8") as f:
            lignes = f.read().splitlines()
        code = lignes[lignes.index(f"Quincaillerie Edou Test — PC {code_pc}") + 1]
        self.assertEqual(licence.lire_code_admin(code, PC_A, PUBLIQUE, licence.jour_local(demain))["date"], demain.isoformat())
        self.assertTrue(os.path.exists(os.path.join(self.dossier, "codes_admin_emis_stock.csv")))

    def test_code_du_jour_un_client(self):
        jour = datetime.date(2027, 5, 4)
        code = outil.emettre_code_admin(SECRET, licence.code_machine("pc-A"), jour, "Client", publique=PUBLIQUE, dossier=self.dossier)
        self.assertEqual(licence.lire_code_admin(code, PC_A, PUBLIQUE, licence.jour_local(jour))["jour"], licence.jour_local(jour))

    def test_dates(self):
        self.assertEqual(outil.lire_date("25/12/2026"), datetime.date(2026, 12, 25))
        self.assertEqual(outil.lire_date("D"), datetime.date.today() + datetime.timedelta(days=1))
        self.assertEqual(outil.lire_date(""), datetime.date.today())
        with self.assertRaises(ValueError):
            outil.lire_date("2026-12-25")

    def test_outil_jamais_importe_par_le_logiciel(self):
        for nom in ("app.py", "db.py", "ecrans.py", "licence.py", "demo.py"):
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), nom), encoding="utf-8") as f:
                self.assertNotIn("import emetteur_licences", f.read())


class TestInterfaceEspaceNexora(unittest.TestCase):
    """Fenêtre de l'espace NEXORA construite pour de vrai (sautée s'il n'y a ni Tkinter ni écran)."""

    def setUp(self):
        try:
            import tkinter as tk
            self.racine = tk.Tk()
        except Exception as e:  # pas d'écran (serveur) ou pas de Tkinter
            self.skipTest(f"Tkinter indisponible : {e}")
        self.racine.withdraw()
        import theme
        theme.appliquer(self.racine)
        lic, self.h = fabrique()
        lic.activer(licence.fabriquer_cle(SECRET, PC_A, "Quincaillerie Test", "P"))
        self.b = Base(":memory:", exiger_connexion=True, licence=lic)
        self.b.creer_premier_directeur("dir", "Directeur", "secret1")
        self.b.deconnecter()
        self.code = licence.fabriquer_code_admin(SECRET, PC_A, date_de(self.h))

    def tearDown(self):
        self.racine.destroy()

    def test_fenetre_et_onglets(self):
        import ecrans
        self.b.admin_noter_maintenance(self.code, "", "Visite sur place", "Technicien", "Contrôle", "")
        f = ecrans.FenetreNexora(self.racine, self.b, self.code, self.b.admin_ouvrir(self.code))
        self.racine.update()
        self.assertEqual([f.onglets.tab(i, "text") for i in f.onglets.tabs()],
                         ["Licence et état", "Rôles et droits", "Identité de l'entreprise", "Carnet de maintenance", "Journal technique"])
        self.assertIn("Licence Pro activée", f.pages[0].info.cget("text"))
        self.assertIn("magasinier", f.pages[1].roles)
        self.assertEqual(f.pages[2].vars["nom"].get(), "")
        self.assertEqual(len(f.pages[3].table.lignes_affichees()), 1)
        self.assertTrue(f.pages[4].table.lignes_affichees())
        editeur = ecrans.EditeurRole(f.pages[1], f.pages[1].roles["magasinier"])
        self.assertEqual(len(editeur.vars), len(droits.PERMISSIONS))
        self.assertTrue(editeur.vars["sorties.saisir"].get())
        editeur.destroy()
        f.destroy()

    def test_parametres_boutons_visibles_sur_petit_ecran(self):
        """1.1.1 : sur un petit écran (portable, affichage agrandi), le bouton Enregistrer de Paramètres gardait sa place mais
        perdait sa hauteur (texte invisible). Les boutons passent en premier ; le reste défile."""
        import types
        from tkinter import ttk
        import ecrans
        self.b.connecter("dir", "secret1")
        self.racine.deiconify()
        self.racine.geometry("1000x340")
        e = ecrans.EcranParametres(self.racine, types.SimpleNamespace(base=self.b, changer_mot_de_passe=lambda: None))
        e.pack(fill="both", expand=True)
        for _ in range(5):
            self.racine.update()

        def boutons(w):
            for x in w.winfo_children():
                if isinstance(x, ttk.Button):
                    yield x
                yield from boutons(x)

        par_texte = {x.cget("text"): x for x in boutons(e)}
        for texte in ("Enregistrer", "Changer mon mot de passe"):
            w = par_texte[texte]
            self.assertTrue(w.winfo_ismapped(), texte)
            self.assertGreaterEqual(w.winfo_height(), w.winfo_reqheight(), texte)
            self.assertLessEqual(w.winfo_rooty() + w.winfo_height(), e.winfo_rooty() + e.winfo_height(), texte)
        e.destroy()

    def test_formulaire_case_afficher_le_mot_de_passe(self):
        """1.1.1 : toute fenêtre avec un mot de passe (nouvel utilisateur, réinitialisation…) a la case « Afficher »."""
        from tkinter import ttk
        import ui
        self.racine.deiconify()
        f = ui.Formulaire(self.racine, "Nouvel utilisateur", [("nom", "Nom complet *", "texte"), ("mdp", "Mot de passe", "secret"),
                                                             ("mdp2", "Confirmer le mot de passe", "secret")])
        self.racine.update()
        cases = []

        def chercher(w):
            for x in w.winfo_children():
                if isinstance(x, ttk.Checkbutton):
                    cases.append(x)
                chercher(x)

        chercher(f)
        self.assertEqual([c.cget("text") for c in cases], ["Afficher les mots de passe"])
        mdp, nom = f.widgets["mdp"][1], f.widgets["nom"][1]
        self.assertEqual(str(mdp.cget("show")), "•")
        cases[0].invoke()
        self.assertEqual((str(mdp.cget("show")), str(f.widgets["mdp2"][1].cget("show")), str(nom.cget("show"))), ("", "", ""))
        cases[0].invoke()
        self.assertEqual(str(mdp.cget("show")), "•")
        f.destroy()
        g = ui.Formulaire(self.racine, "Article", [("nom", "Désignation", "texte")])  # sans mot de passe : pas de case
        self.racine.update()
        cases.clear()
        chercher(g)
        self.assertEqual(cases, [])
        g.destroy()

    def test_lien_sur_l_ecran_de_connexion(self):
        import theme
        from tkinter import ttk
        appels = []
        e = theme.EcranConnexion(self.racine, {}, "Connexion", "", [("login", "Identifiant", "texte")], "Se connecter",
                                 lambda v: None, liens=[("Espace NEXORA (maintenance)", lambda: appels.append(1))])

        def boutons(w):
            for enfant in w.winfo_children():
                yield enfant
                yield from boutons(enfant)
        lien = next(w for w in boutons(e.carte) if isinstance(w, ttk.Button) and w.cget("text") == "Espace NEXORA (maintenance)")
        lien.invoke()
        self.assertEqual(appels, [1])


if __name__ == "__main__":
    unittest.main()
