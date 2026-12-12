"""NEXORA - Gestion de stock : programme principal (Windows, Python 3.10+, Tkinter, SQLite — bibliothèque standard seulement).

Lancement : python app.py   (variable NEXORA_STOCK_DOSSIER pour utiliser un autre dossier de données)."""
import datetime
import os
import shutil
import sys
import tkinter as tk
import traceback
from tkinter import messagebox, ttk

import db
import demo
import documents
import droits
import ecrans
import ed25519
import licence
import tableur
import theme
import ui
from db import DroitRefuse

VERSION = "1.1.0"
SAUVEGARDE_MINUTES = 30  # sauvegarde automatique pendant le travail
MODULES = (db, demo, documents, droits, ecrans, ed25519, licence, tableur, theme, ui)

MENU = [
    (None, [("accueil", "⌂   Tableau de bord", ("tableau.voir",))]),
    ("STOCK", [("articles", "▦   Articles et stock", ("articles.voir",)),
               ("entrees", "↓   Entrées", ("bons.voir",)),
               ("sorties", "↑   Sorties", ("bons.voir",)),
               ("transferts", "⇄   Transferts", ("bons.voir",)),
               ("inventaires", "☑   Inventaires", ("inventaire.compter", "rapports.voir"))]),
    ("ANALYSE", [("alertes", "⚠   Alertes et commandes", ("rapports.voir",)),
                 ("rapports", "▤   Rapports", ("rapports.voir",))]),
    ("RÉFÉRENTIEL", [("fournisseurs", "☏   Fournisseurs", ("fournisseurs.voir",)),
                     ("depots", "▣   Magasins et dépôts", ("articles.voir",)),
                     ("referentiel", "≡   Familles et unités", ("articles.ecrire",))]),
    ("ADMINISTRATION", [("utilisateurs", "☺   Utilisateurs", ("utilisateurs.gerer",)),
                        ("journal", "✎   Journal", ("journal.voir",)),
                        ("sauvegardes", "◉   Sauvegardes", ("sauvegarde.faire",)),
                        ("parametres", "⚙   Paramètres", ("parametres.ecrire",)),
                        ("licence", "✦   Licence", ())]),
]
FABRIQUES = {
    "accueil": ecrans.EcranAccueil,
    "articles": ecrans.EcranArticles,
    "entrees": lambda p, a: ecrans.EcranBons(p, a, "entree"),
    "sorties": lambda p, a: ecrans.EcranBons(p, a, "sortie"),
    "transferts": lambda p, a: ecrans.EcranBons(p, a, "transfert"),
    "inventaires": ecrans.EcranInventaires,
    "alertes": ecrans.EcranAlertes,
    "rapports": ecrans.EcranRapports,
    "fournisseurs": ecrans.EcranFournisseurs,
    "depots": ecrans.EcranDepots,
    "referentiel": ecrans.EcranReferentiel,
    "utilisateurs": ecrans.EcranUtilisateurs,
    "journal": ecrans.EcranJournal,
    "sauvegardes": ecrans.EcranSauvegardes,
    "parametres": ecrans.EcranParametres,
    "licence": ecrans.EcranLicence,
}


def chemin_ressource(nom):
    """Fichier livré avec le programme (dans le .exe fabriqué par PyInstaller, ou à côté de app.py)."""
    return os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), nom)


def echelle_affichage(racine):
    """Agrandissement de l'affichage : celui de Windows (125 %, 150 %…), réduit si l'écran est trop petit pour que tout
    tienne (le logiciel est dessiné pour 1366 × 768 au minimum). NEXORA_ECHELLE=1.2 force une valeur."""
    force = os.environ.get("NEXORA_ECHELLE")
    if force:
        try:
            return max(0.8, min(3.0, float(force.replace(",", "."))))
        except ValueError:
            pass
    try:
        dpi = racine.winfo_fpixels("1i")
    except tk.TclError:
        dpi = 96
    echelle = max(1.0, dpi / 96)
    largeur, hauteur = racine.winfo_screenwidth(), racine.winfo_screenheight()
    tient = min(largeur / 1366, (hauteur - 40) / 728)  # place pour la barre des tâches
    return round(max(1.0, min(echelle, tient)) if echelle > 1 else 1.0, 3)


def dossier_donnees():
    d = os.environ.get("NEXORA_STOCK_DOSSIER") or os.path.join(os.path.expanduser("~"), "NEXORA Stock")
    os.makedirs(d, exist_ok=True)
    return d


def verifier_fichiers():
    """Tous les fichiers du programme doivent être de la même version (une mise à jour incomplète est refusée)."""
    autres = [f"{m.__name__}.py ({getattr(m, 'VERSION', '?')})" for m in MODULES if getattr(m, "VERSION", None) != VERSION]
    if autres:
        racine = tk.Tk()
        racine.withdraw()
        messagebox.showerror("NEXORA Stock", f"Installation incomplète : ces fichiers ne sont pas en version {VERSION} :\n"
                             + "\n".join(autres) + "\n\nRéinstallez le logiciel.")
        racine.destroy()
        sys.exit(1)


class Application(tk.Tk):
    def __init__(self, dossier=None, avec_licence=True, demo=False):
        super().__init__()
        self.withdraw()
        self.demo = demo
        self.title("NEXORA - Gestion de stock" + ("  —  DÉMONSTRATION (données fictives, recréées à chaque lancement)" if demo else ""))
        try:
            self.iconbitmap(default=chemin_ressource("nexora_stock.ico"))
        except tk.TclError:
            pass  # hors Windows
        self.echelle = echelle_affichage(self)
        ui.ECHELLE = theme.ECHELLE = self.echelle
        self.tk.call("tk", "scaling", self.echelle * 96 / 72)  # police et largeurs grandissent ensemble
        theme.appliquer(self, self.echelle)
        self.dossier = dossier or dossier_donnees()
        self.chemin = os.path.join(self.dossier, "stock.db")
        self.dossier_sauvegardes = os.path.join(self.dossier, "sauvegardes")
        self.lic = licence.Licence(dossier_base=self.dossier, fichier_donnees=self.chemin) if avec_licence else None
        self.base = db.Base(self.chemin, exiger_connexion=True, licence=self.lic)
        self.base.sauvegarde_automatique(self.dossier_sauvegardes)
        self._modifs_sauvees = self.base.cx.total_changes
        self.after(SAUVEGARDE_MINUTES * 60 * 1000, self._sauvegarde_periodique)
        self.dernier_depot = {}
        self.ecran, self.cle = None, None
        self.items_menu = {}
        self._msg_apres = None
        largeur, hauteur = min(ui.px(1366), self.winfo_screenwidth()), min(ui.px(800), self.winfo_screenheight() - 60)
        self.geometry(f"{largeur}x{hauteur}+0+0")
        self.minsize(1100, 650)
        if sys.platform == "win32":
            try:
                self.state("zoomed")
            except tk.TclError:
                pass
        self.protocol("WM_DELETE_WINDOW", self.quitter)
        self.ecran_connexion()
        self.deiconify()

    # ------------------------------------------------------------ erreurs imprévues : message clair + fichier pour NEXORA
    def report_callback_exception(self, exc, val, tb):
        if isinstance(val, DroitRefuse):
            messagebox.showwarning("Action impossible", str(val), parent=self)
            return
        if isinstance(val, ValueError):
            messagebox.showerror("Attention", str(val), parent=self)
            return
        texte = "".join(traceback.format_exception(exc, val, tb))
        try:
            with open(os.path.join(self.dossier, "erreurs.log"), "a", encoding="utf-8") as f:
                f.write(f"\n=== {datetime.datetime.now():%Y-%m-%d %H:%M:%S} — version {VERSION}\n{texte}")
        except OSError:
            pass
        messagebox.showerror("Erreur inattendue", f"Une erreur inattendue s'est produite :\n{val}\n\nVos données ne sont pas perdues. "
                             f"Le détail est enregistré dans « erreurs.log » ({self.dossier}) : transmettez-le à NEXORA.", parent=self)

    def vider(self):
        for w in self.winfo_children():
            if not isinstance(w, tk.Toplevel):
                w.destroy()
        for k in ("<F2>", "<F3>", "<F4>"):
            self.unbind(k)

    # ------------------------------------------------------------ connexion
    def ecran_connexion(self):
        self.vider()
        e = self.base.etat_licence()
        lic = dict(licence_texte=e["message"] or None, licence_alerte=e["mode"] == "expire",
                   licence_cb=self.fenetre_licence if e["mode"] in ("essai", "expire") else None)
        if self.base.aucun_utilisateur():
            champs = [("nom", "Votre nom (directeur)", "texte"), ("login", "Identifiant de connexion", "texte"),
                      ("mdp", f"Mot de passe ({droits.LONGUEUR_MIN_MDP} caractères minimum)", "secret"),
                      ("mdp2", "Confirmez le mot de passe", "secret")]
            ecran = theme.EcranConnexion(self, self.base.identite_publique(), "Bienvenue dans NEXORA Stock",
                                         "Premier lancement : créez le compte du directeur (le responsable du logiciel).",
                                         champs, "Créer le compte", self._creer_directeur, **lic)
        else:
            champs = [("login", "Identifiant", "texte"), ("mdp", "Mot de passe", "secret")]
            texte = "Identifiez-vous pour accéder au stock."
            if self.demo:
                texte = (f"DÉMONSTRATION : identifiant « directeur » (ou « gestion », « magasin », « compta »), "
                         f"mot de passe « {demo.MOT_DE_PASSE} ». Données fictives, recréées à chaque lancement.")
            ecran = theme.EcranConnexion(self, self.base.identite_publique(), "Connexion", texte,
                                         champs, "Se connecter", self._connecter, oublie=self.mot_de_passe_oublie, **lic,
                                         liens=[("Espace NEXORA (maintenance)", self.espace_nexora)])
        ecran.pack(fill="both", expand=True)

    def _connecter(self, v):
        try:
            self.base.connecter(v["login"], v["mdp"])
        except ValueError as e:
            return str(e)
        self.after(10, self.interface)
        return None

    def _creer_directeur(self, v):
        if v["mdp"] != v["mdp2"]:
            return "Les deux mots de passe ne sont pas identiques."
        try:
            code = self.base.creer_premier_directeur(v["login"], v["nom"], v["mdp"])
        except ValueError as e:
            return str(e)
        self.after(10, lambda: self._apres_creation(code))
        return None

    def _apres_creation(self, code):
        ui.message_copiable(self, "Code de secours", "Votre compte directeur est créé.\n\nVoici votre CODE DE SECOURS :", code,
                            "Notez-le sur papier et rangez-le en lieu sûr. Il permet de retrouver l'accès si vous oubliez votre "
                            "mot de passe. Il ne sera plus jamais affiché.")
        self.configuration_initiale()
        self.interface()

    def configuration_initiale(self):
        if self.base.premiere_configuration_faite():
            return

        def valider(v):
            nb_m = db.nombre_import(v["magasins"], -1)
            nb_d = db.nombre_import(v["depots"], -1)
            if nb_m != int(nb_m) or nb_d != int(nb_d):
                raise ValueError("Indiquez des nombres entiers de magasins et de dépôts.")
            self.base.configuration_initiale(v["nom"], int(nb_m), int(nb_d), v["pack"], v["activite"])
            return True

        while not demander_config(self, valider):
            if messagebox.askyesno("Configuration", "La configuration est nécessaire pour commencer. Quitter le logiciel ?", parent=self):
                self.quitter()
                return

    def mot_de_passe_oublie(self):
        a_code = messagebox.askyesnocancel("Mot de passe oublié",
                                           "Avez-vous le CODE DE SECOURS du directeur (remis à la création du compte) ?\n\n"
                                           "Oui : je le saisis.\nNon : je demande un code de réinitialisation à NEXORA.", parent=self)
        if a_code is None:
            return
        if a_code:
            champs = [("login", "Identifiant du directeur", "texte"), ("code", "Code de secours", "texte"),
                      ("mdp", "Nouveau mot de passe", "secret")]
            r = ui.demander(self, "Réinitialiser le mot de passe", champs,
                            valider=lambda v: self.base.reinitialiser_avec_code(v["code"], v["login"], v["mdp"]), bouton="Valider")
        else:
            code_pc = self.base.etat_licence().get("code") or "—"
            champs = [("info", f"Communiquez à NEXORA le code de ce PC : {code_pc}\nNEXORA vous enverra un code de réinitialisation "
                               "(usage unique). Vos données ne sont pas touchées.", "info"),
                      ("login", "Identifiant du directeur", "texte"), ("code", "Code de réinitialisation NEXORA", "texte"),
                      ("mdp", "Nouveau mot de passe", "secret")]
            r = ui.demander(self, "Code de réinitialisation", champs,
                            valider=lambda v: self.base.reinitialiser_par_code_editeur(v["code"], v["login"], v["mdp"]), bouton="Valider")
        if isinstance(r, str):
            ui.message_copiable(self, "Nouveau code de secours", "Mot de passe modifié. Votre NOUVEAU code de secours :", r,
                                "L'ancien code ne fonctionne plus. Notez celui-ci et rangez-le en lieu sûr.")

    def espace_nexora(self):
        """Espace réservé à NEXORA (maintenance) : s'ouvre avec le code d'accès du jour, fabriqué par l'outil de NEXORA pour le
        code de CE PC et valable ce jour-là seulement. Aucun compte n'est nécessaire."""
        code_pc = self.base.etat_licence().get("code") or ""
        if not code_pc:
            return messagebox.showinfo("Espace NEXORA", "L'espace NEXORA n'est disponible que sur le logiciel installé.", parent=self)
        v = ui.demander(self, "Espace NEXORA — réservé à NEXORA", [
            ("info", f"Code de ce PC (à donner à NEXORA) : {code_pc}", "info"),
            ("code", "Code d'accès du jour (fourni par NEXORA)", "texte")], bouton="Ouvrir", largeur=60,
            valider=lambda v: (v["code"], self.base.admin_ouvrir(v["code"])))
        if v:
            ecrans.FenetreNexora(self, self.base, *v)

    def fenetre_licence(self):
        e = self.base.etat_licence()
        r = ui.demander(self, "Activer une licence", [
            ("info", f"{e['message']}\n\nCode de ce PC : {e['code']}\nCommuniquez-le à NEXORA pour recevoir votre clé.", "info"),
            ("cle", "Clé de licence", "texte")], bouton="Activer", largeur=60,
            valider=lambda v: self.base.activer_licence(v["cle"]))
        if r:
            messagebox.showinfo("Licence", f"Licence activée — {r['client']}. Merci !", parent=self)
            self.ecran_connexion()

    # ------------------------------------------------------------ fenêtre principale
    def interface(self):
        if not self.base.user:
            return self.ecran_connexion()
        if not self.base.premiere_configuration_faite() and self.base.a_droit("parametres.ecrire"):
            self.configuration_initiale()
            if not self.winfo_exists():
                return
        self.vider()
        self.bandeau = theme.Bandeau(self)
        self.bandeau.pack(fill="x")
        self.bandeau.maj(self.base.identite_publique())
        self.banniere = tk.Label(self, text="", bg=theme.ROUGE, fg=theme.BLANC, font=(theme.POLICE, 10, "bold"), pady=4)
        barre = ttk.Frame(self, style="Barre.TFrame", padding=(10, 3))
        barre.pack(fill="x", side="bottom")
        corps = ttk.Frame(self)
        corps.pack(fill="both", expand=True)
        self.menu = tk.Frame(corps, bg=theme.MENU_FOND, width=ui.px(220))
        self.menu.pack(side="left", fill="y")
        self.menu.pack_propagate(False)
        self.zone = ttk.Frame(corps)
        self.zone.pack(side="left", fill="both", expand=True)
        u = self.base.user
        ttk.Label(barre, text=f"{u['nom']} — {self.base.libelle_role(u['role'])}", style="Barre.TLabel").pack(side="left")
        self.lbl_message = ttk.Label(barre, text="", style="Barre.TLabel", foreground=theme.BLEU)
        self.lbl_message.pack(side="left", padx=20)
        ttk.Button(barre, text="Se déconnecter", command=self.se_deconnecter).pack(side="right")
        ttk.Button(barre, text="Mon mot de passe", command=self.changer_mot_de_passe).pack(side="right", padx=6)
        self.lbl_licence = ttk.Label(barre, text="", style="Barre.TLabel")
        self.lbl_licence.pack(side="right", padx=12)
        self.construire_menu()
        self.actualiser_statut()
        for touche, genre in (("<F2>", "entree"), ("<F3>", "sortie"), ("<F4>", "transfert")):
            self.bind(touche, lambda e, g=genre: self.nouveau_bon(g))
        premier = next((cle for _s, items in MENU for cle, _l, d in items if self._autorise(d)), "licence")
        self.aller(premier)
        self.after(300, self._controles_apres_connexion)

    def _controles_apres_connexion(self):
        """Après la connexion : alerte si les données ont été modifiées hors du logiciel ; rappel des bons non terminés."""
        if not self.base.user:
            return
        if self.base.a_droit("journal.voir"):
            try:
                r = self.base.verifier_integrite()
            except Exception:  # un contrôle qui échoue ne doit jamais empêcher de travailler
                r = {"ok": True}
            if not r["ok"]:
                ecrans.alerte_integrite(self, r)
        attente = self.base.brouillons_en_attente()
        if attente:
            noms = {"entree": "entrée (F2)", "sortie": "sortie (F3)", "transfert": "transfert (F4)"}
            self.notifier("Bon non terminé à reprendre : " + ", ".join(noms.get(g, g) for g, _n, _d in attente))

    def _autorise(self, droits_requis):
        return not droits_requis or any(self.base.a_droit(d) for d in droits_requis)

    def construire_menu(self):
        for w in self.menu.winfo_children():
            w.destroy()
        self.items_menu = {}
        tk.Frame(self.menu, bg=theme.MENU_FOND, height=4).pack(fill="x")
        for section, items in MENU:
            visibles = [(c, l) for c, l, d in items if self._autorise(d)]
            if not visibles:
                continue
            if section:
                tk.Label(self.menu, text=section, bg=theme.MENU_FOND, fg=theme.MENU_SECTION, font=(theme.POLICE, 8, "bold"),
                         anchor="w", padx=18).pack(fill="x", pady=(8, 1))
            for cle, libelle in visibles:
                item = tk.Label(self.menu, text=libelle, bg=theme.MENU_FOND, fg=theme.MENU_TEXTE, font=(theme.POLICE, 10),
                                anchor="w", padx=18, pady=4, cursor="hand2")
                item.pack(fill="x")
                item.bind("<Button-1>", lambda e, c=cle: self.aller(c))
                item.bind("<Enter>", lambda e, c=cle: self._survol(c, True))
                item.bind("<Leave>", lambda e, c=cle: self._survol(c, False))
                self.items_menu[cle] = item
        tk.Label(self.menu, text=f"Version {VERSION}\nF2 entrée · F3 sortie · F4 transfert", bg=theme.MENU_FOND,
                 fg=theme.MENU_SECTION, font=(theme.POLICE, 7), anchor="w", justify="left", padx=14).pack(side="bottom", fill="x", pady=4)
        if self.cle in self.items_menu:
            self._marquer(self.cle)

    def reconstruire_menu(self):
        self.construire_menu()

    def _survol(self, cle, dedans):
        if cle != self.cle and cle in self.items_menu:
            self.items_menu[cle].configure(bg=theme.MENU_SURVOL if dedans else theme.MENU_FOND)

    def _marquer(self, cle):
        for c, w in self.items_menu.items():
            actif = c == cle
            w.configure(bg=theme.MENU_ACTIF if actif else theme.MENU_FOND, fg=theme.BLANC if actif else theme.MENU_TEXTE,
                        font=(theme.POLICE, 10, "bold" if actif else "normal"))

    def aller(self, cle):
        if cle not in self.items_menu:
            return
        for w in self.zone.winfo_children():
            w.destroy()
        try:
            self.ecran = FABRIQUES[cle](self.zone, self)
        except DroitRefuse as e:
            messagebox.showwarning("Accès", str(e), parent=self)
            return
        self.ecran.pack(fill="both", expand=True)
        self.cle = cle
        self._marquer(cle)

    def rafraichir_ecran(self):
        if self.ecran is not None and self.ecran.winfo_exists():
            try:
                self.ecran.actualiser()
            except (ValueError, tk.TclError):
                pass
        self.actualiser_statut()

    def nouveau_bon(self, genre):
        if not self.base.user or not self.base.a_droit(db.DROIT_GENRE[genre]):
            return
        if self.base.lecture_seule():
            messagebox.showwarning("Essai terminé", self.base.etat_licence()["message"], parent=self)
            return
        if not self.base.liste_depots():
            messagebox.showwarning("Emplacements", "Créez d'abord au moins un magasin ou un dépôt.", parent=self)
            return
        if genre == "transfert" and len(self.base.liste_depots()) < 2:
            messagebox.showwarning("Transfert", "Il faut au moins deux emplacements pour faire un transfert.", parent=self)
            return
        ecrans.SaisieBon(self, genre, apres=self.rafraichir_ecran)

    def notifier(self, texte):
        if not hasattr(self, "lbl_message") or not self.lbl_message.winfo_exists():
            return
        self.lbl_message.config(text="✔ " + texte)
        if self._msg_apres:
            self.after_cancel(self._msg_apres)
        self._msg_apres = self.after(8000, lambda: self.lbl_message.winfo_exists() and self.lbl_message.config(text=""))

    def actualiser_statut(self):
        if not hasattr(self, "lbl_licence") or not self.lbl_licence.winfo_exists():
            return
        e = self.base.etat_licence()
        if e["mode"] == "licence":
            self.lbl_licence.config(text=f"Licence {e['offre_nom']} : {e['client']}", foreground=theme.BLEU)
        elif e["mode"] == "essai":
            self.lbl_licence.config(text=e["message"], foreground="#a65e00")
        elif e["mode"] == "expire":
            self.lbl_licence.config(text="Essai terminé — lecture seule", foreground=theme.ROUGE)
        else:
            self.lbl_licence.config(text="")
        if e["mode"] == "expire":
            self.banniere.config(text=e["message"] + "   →   Menu « Licence » pour activer.")
            self.banniere.pack(fill="x", after=self.bandeau)
        elif e["mode"] == "essai" and (e["jours"] or 99) <= 3:
            self.banniere.config(text=f"{e['message']} — pensez à activer votre licence (menu « Licence »).", bg="#a65e00")
            self.banniere.pack(fill="x", after=self.bandeau)
        else:
            self.banniere.pack_forget()

    def changer_mot_de_passe(self):
        def valider(v):
            if v["nouveau"] != v["confirmation"]:
                raise ValueError("Les deux nouveaux mots de passe ne sont pas identiques.")
            self.base.changer_mon_mot_de_passe(v["ancien"], v["nouveau"])
            return True

        if ui.demander(self, "Changer mon mot de passe", [("ancien", "Mot de passe actuel", "secret"),
                                                          ("nouveau", "Nouveau mot de passe", "secret"),
                                                          ("confirmation", "Confirmer le nouveau", "secret")], valider=valider):
            messagebox.showinfo("Mot de passe", "Mot de passe modifié.", parent=self)

    def se_deconnecter(self):
        if messagebox.askyesno("Se déconnecter", "Fermer votre session ? (Vos données sont enregistrées.)", parent=self):
            for w in self.winfo_children():
                if isinstance(w, tk.Toplevel):
                    w.destroy()
            self.base.deconnecter()
            self.ecran, self.cle = None, None
            self.ecran_connexion()

    # ------------------------------------------------------------ restauration et fermeture
    def restaurer(self, chemin):
        db.verifier_sauvegarde(chemin)
        horodatage = datetime.datetime.now().strftime("%Y-%m-%d_%Hh%M%S")
        self.base._copier_base(self.dossier_sauvegardes, f"avant_restauration_{horodatage}.db")
        with self.base.cx:
            self.base._journal("Restauration d'une sauvegarde", chemin)
        self.base.fermer()
        provisoire = self.chemin + ".restauration"
        try:
            shutil.copyfile(chemin, provisoire)
            db.verifier_sauvegarde(provisoire)
            os.replace(provisoire, self.chemin)
        finally:
            if os.path.exists(provisoire):
                os.remove(provisoire)
            self.base = db.Base(self.chemin, exiger_connexion=True, licence=self.lic)
            self._modifs_sauvees = self.base.cx.total_changes
        self.ecran, self.cle = None, None
        messagebox.showinfo("Restauration", "Sauvegarde restaurée. Reconnectez-vous.", parent=self)
        self.ecran_connexion()

    def _sauvegarde_periodique(self):
        """Toutes les 30 minutes : si des données ont changé, la sauvegarde du jour est remise à jour (et copiée au 2e dossier)."""
        try:
            if self.base.cx.total_changes != self._modifs_sauvees:
                self.base.sauvegarde_automatique(self.dossier_sauvegardes, forcer=True)
                self._modifs_sauvees = self.base.cx.total_changes
        except Exception:
            pass
        self.after(SAUVEGARDE_MINUTES * 60 * 1000, self._sauvegarde_periodique)

    def quitter(self):
        try:
            if self.base.user:
                self.base.deconnecter()
            if self.base.cx.total_changes != self._modifs_sauvees:
                self.base.sauvegarde_automatique(self.dossier_sauvegardes, forcer=True)
            self.base.fermer()
        except Exception:
            pass
        self.destroy()


def demander_config(app, valider):
    return ui.demander(app, "Configuration de votre entreprise", [
        ("info", "Quelques informations pour démarrer. Tout pourra être modifié ensuite (Paramètres, Magasins et dépôts).", "info"),
        ("nom", "Nom de l'entreprise *", "texte"),
        ("activite", "Activité", "texte"),
        ("magasins", "Nombre de magasins (points de vente)", "texte"),
        ("depots", "Nombre de dépôts (entrepôts)", "texte"),
        ("pack", "Créer les familles d'articles « Matériaux de construction et plomberie »", "case"),
    ], {"magasins": "1", "depots": "1", "pack": True, "activite": "Matériaux de construction et plomberie"}, valider, bouton="Commencer")


def verifier_installation():
    """« NEXORA-Stock.exe --verifier » : contrôle sans fenêtre que le programme fabriqué est complet et fonctionne
    (base, bons, rapports, Excel, licence). Code de sortie 0 = tout va bien. Utilisé après chaque fabrication."""
    import tempfile
    dossier = tempfile.mkdtemp(prefix="nexora_verif_")
    try:
        lic = licence.Licence(stockages=[], identifiant_machine="verification")
        b = db.Base(os.path.join(dossier, "verif.db"), licence=None)
        b.configuration_initiale("Vérification", 5, 5)
        a = b.ajouter_article("Tube PVC", b.trouver_unite("barre")["id"], prix_achat=2500)
        d = b.liste_depots()
        b.creer_bon("entree", "stock_initial", d[0]["id"], [{"article_id": a, "quantite": 10}])
        b.creer_bon("transfert", "transfert", d[0]["id"], [{"article_id": a, "quantite": 4}], depot_dest_id=d[5]["id"])
        assert b.article(a)["total"] == 10
        documents.html_bon(b.bon(1), b.parametres())
        tableur.ecrire_xlsx(os.path.join(dossier, "t.xlsx"), {"nom": "T", "entetes": ["a"], "lignes": [[1]]})
        assert tableur.lire_xlsx(os.path.join(dossier, "t.xlsx"))[1] == ["1"]
        assert ed25519.verifier(ed25519.cle_publique(b"\x01" * 32), b"x", ed25519.signer(b"\x01" * 32, b"x"))
        assert len(lic.code) == 19
        essai = b"\x01" * 32  # espace NEXORA : code du jour (clé d'essai, jamais la vraie) et fiche d'intervention
        assert licence.lire_code_admin(licence.fabriquer_code_admin(essai, lic.octets_pc), lic.octets_pc, ed25519.cle_publique(essai))
        assert b._q("SELECT COUNT(*) c FROM journal_technique")[0]["c"] >= 1
        documents.html_fiche_intervention({"intervention": {"id": 1, "date": db.aujourdhui(), "nature": "Visite sur place",
                                                            "intervenant": "NEXORA", "actions": "Contrôle", "prochaine": ""},
                                           "entreprise": b.parametres(), "version": VERSION, "licence": "", "code_pc": lic.code})
        b.fermer()
        demo.creer(os.path.join(dossier, "demo.db"), jours=10).fermer()  # le mode démonstration est bien embarqué
        resultat, code = f"NEXORA Stock {VERSION} : installation vérifiée le {datetime.datetime.now():%d/%m/%Y %H:%M}\n", 0
    except Exception:  # le programme fenêtré n'a pas de console : le détail va dans le fichier
        resultat, code = f"NEXORA Stock {VERSION} : ÉCHEC de la vérification\n{traceback.format_exc()}", 1
    finally:
        shutil.rmtree(dossier, ignore_errors=True)
    try:
        with open(os.path.join(dossier_donnees(), "verification.txt"), "w", encoding="utf-8") as f:
            f.write(resultat)
    except OSError:
        pass
    return code


def preparer_demo():
    """« --demo » : recrée la base de démonstration dans son propre dossier (jamais celui des vraies données)."""
    dossier = demo.dossier_demo()
    reel = os.environ.get("NEXORA_STOCK_DOSSIER") or os.path.join(os.path.expanduser("~"), "NEXORA Stock")
    if os.path.normcase(os.path.abspath(dossier)) == os.path.normcase(os.path.abspath(reel)):
        raise RuntimeError("Le dossier de démonstration ne peut pas être celui des vraies données.")
    os.makedirs(dossier, exist_ok=True)
    chemin = os.path.join(dossier, "stock.db")
    for suffixe in ("", "-wal", "-shm", "-journal"):
        if os.path.exists(chemin + suffixe):
            os.remove(chemin + suffixe)
    demo.creer(chemin).fermer()
    return dossier


def main():
    if "--verifier" in sys.argv:
        sys.exit(verifier_installation())
    if sys.platform == "win32":
        try:  # écran net sur les PC à grande résolution
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    verifier_fichiers()
    try:
        app = Application(dossier=preparer_demo(), demo=True) if "--demo" in sys.argv else Application()
    except Exception as e:  # base illisible, disque plein…
        racine = tk.Tk()
        racine.withdraw()
        messagebox.showerror("NEXORA Stock", f"Le logiciel n'a pas pu démarrer :\n{e}")
        racine.destroy()
        raise
    app.mainloop()


if __name__ == "__main__":
    main()
