"""Écrans de NEXORA Stock : tableau de bord, articles, bons (entrées, sorties, transferts), inventaires, alertes,
rapports, fournisseurs, emplacements, familles et unités, utilisateurs, journal, sauvegardes, paramètres, licence."""
import datetime
import os
import sys
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk

import db
import documents
import droits
import tableur
import theme
from db import GENRES, GENRES_DEPOT, MOTIFS, date_fr, date_iso, fmt, fmt_qte, nombre_import
from ui import (Defilant, SelecteurArticle, Tableau, action, carte_kpi, centrer, debut_mois, demander, elargir_liste, lire_periode,
                message_copiable, periode_defaut, px, titre_ecran)

VERSION = "1.1.1"
TOUS = "— Tous —"


# ================================================================ outils communs
def ouvrir_fichier(chemin):
    try:
        if sys.platform == "win32":
            os.startfile(chemin)  # noqa: S606 - ouvre avec Excel / l'explorateur
        else:
            webbrowser.open("file://" + chemin)
    except OSError:
        pass


def exporter_excel(parent, nom, feuilles):
    """Demande où enregistrer, écrit le fichier .xlsx et propose de l'ouvrir."""
    defaut = "".join(c if c.isalnum() or c in " -_" else "_" for c in nom).strip() + f"_{datetime.date.today():%Y-%m-%d}.xlsx"
    chemin = filedialog.asksaveasfilename(parent=parent, title="Exporter vers Excel", defaultextension=".xlsx",
                                          initialfile=defaut, filetypes=[("Classeur Excel", "*.xlsx")])
    if not chemin:
        return None
    tableur.ecrire_xlsx(chemin, feuilles)
    if messagebox.askyesno("Export Excel", f"Fichier enregistré :\n{chemin}\n\nL'ouvrir maintenant ?", parent=parent):
        ouvrir_fichier(chemin)
    return chemin


def choix_depots(base, avec_tous=False, actifs=True):
    """actifs=False (filtres des listes et des rapports) : les emplacements désactivés restent consultables (historique)."""
    res = [(None, TOUS)] if avec_tous else []
    return res + [(d["id"], f"{d['code']} — {d['nom']}" + ("" if d["actif"] else " (désactivé)")) for d in base.liste_depots(actifs)]


def choix_familles(base, vide="— Aucune —"):
    return [(None, vide)] + [(f["id"], ("   " if f["parent_id"] else "") + f["chemin"]) for f in base.liste_familles()]


def choix_fournisseurs(base, vide="— Aucun —"):
    return [(None, vide)] + [(f["id"], f["nom"]) for f in base.liste_fournisseurs()]


class Choix(ttk.Combobox):
    """Liste déroulante qui rend une valeur (id) à partir de paires (valeur, libellé)."""

    def __init__(self, parent, paires, valeur=None, largeur=28, sur_changement=None, **kw):
        self.var = tk.StringVar()
        super().__init__(parent, textvariable=self.var, state="readonly", width=largeur, **kw)
        self.definir(paires, valeur)
        if sur_changement:
            self.bind("<<ComboboxSelected>>", lambda e: sur_changement())

    def definir(self, paires, valeur=None):
        self.paires = list(paires)
        self.configure(values=[l for _v, l in self.paires])
        elargir_liste(self, [l for _v, l in self.paires])
        if self.paires:
            lib = next((l for v, l in self.paires if v == valeur), self.paires[0][1])
            self.var.set(lib)

    def valeur(self):
        lib = self.var.get()
        return next((v for v, l in self.paires if l == lib), None)

    def choisir(self, valeur):
        lib = next((l for v, l in self.paires if v == valeur), None)
        if lib is not None:
            self.var.set(lib)


class Ecran(ttk.Frame):
    titre, sous_titre = "", ""

    def __init__(self, parent, app):
        super().__init__(parent, padding=(18, 12, 18, 10))
        self.app, self.base = app, app.base
        titre_ecran(self, self.titre, self.sous_titre).pack(fill="x", pady=(0, 8))

    def barre(self):
        b = ttk.Frame(self)
        b.pack(fill="x", pady=(0, 6))
        return b

    def bouton(self, barre, texte, commande, droit=None, style=None, cote="left"):
        if droit and not self.base.a_droit(droit):
            return None
        w = ttk.Button(barre, text=texte, command=commande, style=style or "TButton")
        w.pack(side=cote, padx=(0, 6))
        return w

    def entreprise(self):
        return self.base.parametres()

    def nom_utilisateur(self):
        return self.base.user["nom"] if self.base.user else ""

    def actualiser(self):
        pass


def ouvrir_bon(parent, base, bon_id):
    try:
        b = base.bon(bon_id)
        documents.ouvrir(b["numero"], documents.html_bon(b, base.parametres(), base.devise(), base.user["nom"] if base.user else ""))
    except ValueError as e:
        messagebox.showerror("Bon", str(e), parent=parent)


# ================================================================ tableau de bord
class EcranAccueil(Ecran):
    titre = "Tableau de bord"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.sous = ttk.Label(self, style="SousTitre.TLabel")
        self.sous.pack(anchor="w", pady=(0, 8))
        actions = self.barre()
        self.bouton(actions, "＋ Nouvelle entrée", lambda: app.nouveau_bon("entree"), "entrees.saisir", "Accent.TButton")
        self.bouton(actions, "－ Nouvelle sortie", lambda: app.nouveau_bon("sortie"), "sorties.saisir", "Accent.TButton")
        self.bouton(actions, "⇄ Nouveau transfert", lambda: app.nouveau_bon("transfert"), "transferts.saisir", "Accent.TButton")
        self.bouton(actions, "⟳ Actualiser", self.actualiser)
        self.cartes = ttk.Frame(self)
        self.cartes.pack(fill="x", pady=(4, 10))
        bas = ttk.Frame(self)
        bas.pack(fill="both", expand=True)
        g = ttk.LabelFrame(bas, text=" Stock par magasin et dépôt ", padding=6)
        g.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.t_depots = Tableau(g, [("code", "Code", 60, "w"), ("nom", "Emplacement", 170, "w"), ("genre", "Type", 80, "w"),
                                    ("nb", "Articles", 80, "e"), ("valeur", "Valeur", 120, "e")], hauteur=10)
        self.t_depots.pack(fill="both", expand=True)
        d = ttk.LabelFrame(bas, text=" Meilleures sorties du mois ", padding=6)
        d.grid(row=0, column=1, sticky="nsew")
        self.t_top = Tableau(d, [("art", "Article", 230, "w"), ("q", "Quantité", 90, "e"), ("v", "Valeur", 110, "e")], hauteur=10)
        self.t_top.pack(fill="both", expand=True)
        b = ttk.LabelFrame(bas, text=" Derniers bons ", padding=6)
        b.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(8, 0))
        self.t_bons = Tableau(b, [("date", "Date", 90, "w"), ("num", "N°", 120, "w"), ("type", "Type", 90, "w"),
                                  ("motif", "Motif", 190, "w"), ("emp", "Emplacement", 200, "w"), ("val", "Valeur", 110, "e"),
                                  ("par", "Saisi par", 130, "w")], hauteur=7,
                              sur_double_clic=lambda: self.t_bons.selection_id() and ouvrir_bon(self, self.base, self.t_bons.selection_id()))
        self.t_bons.pack(fill="both", expand=True)
        bas.columnconfigure(0, weight=3)
        bas.columnconfigure(1, weight=2)
        bas.rowconfigure(0, weight=1)
        bas.rowconfigure(1, weight=1)
        self.actualiser()

    @action
    def actualiser(self):
        t = self.base.tableau_de_bord()
        dev = self.base.devise()
        self.sous.config(text=f"{self.base.parametres()['nom']} — situation au {datetime.date.today():%d/%m/%Y}"
                              + (f" · {t['inventaires_en_cours']} inventaire(s) en cours" if t["inventaires_en_cours"] else ""))
        for w in self.cartes.winfo_children():
            w.destroy()
        cartes = []
        if t["valeur_stock"] is not None:
            cartes.append(("Valeur du stock", f"{fmt(t['valeur_stock'])}", f"{dev} au coût moyen\n{fmt(t['valeur_vente'])} au prix de vente", False))
        cartes += [
            ("Articles", fmt(t["nb_articles"]), "actifs au catalogue", False),
            ("En alerte", fmt(t["alertes"]), "au minimum ou en dessous", t["alertes"] > 0),
            ("En rupture", fmt(t["ruptures"]), "articles suivis à zéro", t["ruptures"] > 0),
            ("Entrées du mois", fmt(t["entrees_mois"]["nb"]),
             f"bon(s) · {fmt(t['entrees_mois']['valeur'])} {dev}" if t["entrees_mois"]["valeur"] is not None else "bon(s)", False),
            ("Sorties du mois", fmt(t["sorties_mois"]["nb"]),
             f"bon(s) · {fmt(t['sorties_mois']['valeur'])} {dev}" if t["sorties_mois"]["valeur"] is not None else "bon(s)", False),
        ]
        for i, (ti, v, n, al) in enumerate(cartes):
            carte_kpi(self.cartes, ti, v, n, al).grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0))
            self.cartes.columnconfigure(i, weight=1, uniform="kpi")
        self.t_depots.remplir([(d["id"], [d["code"], d["nom"], GENRES_DEPOT[d["genre"]], fmt(d["nb_articles"]),
                                          "" if d["valeur"] is None else fmt(d["valeur"])], ()) for d in t["par_depot"]])
        self.t_top.remplir([(a["id"], [f"{a['designation']} {a['dimension']}".strip(), f"{fmt_qte(a['quantite'])} {a['unite']}",
                                       "" if a["valeur"] is None else fmt(a["valeur"])], ()) for a in t["top_sorties"]])
        self.t_bons.remplir([(b["id"], [date_fr(b["date"]), b["numero"], GENRES[b["genre"]], b["motif_libelle"],
                                        (b["depot"] + f" → {b['depot_dest']}") if b["depot_dest"] else (b["emplacements"] or b["depot"]).replace(",", ", "),
                                        "" if b["valeur"] is None else fmt(b["valeur"]), b["utilisateur"]],
                              ("annule",) if b["annule"] else ()) for b in t["derniers_bons"]])


# ================================================================ articles
COLONNES_ARTICLES = [("ref", "Référence", 100, "w"), ("des", "Désignation", 185, "w"), ("dim", "Dimension", 90, "w"),
                     ("fam", "Famille", 160, "w"), ("u", "Unité", 55, "center"), ("q", "Quantité", 80, "e"),
                     ("tot", "Total", 75, "e"), ("min", "Minimum", 78, "e"), ("cump", "Coût moyen", 92, "e"),
                     ("val", "Valeur", 100, "e"), ("pv", "Prix vente", 85, "e")]


class EcranArticles(Ecran):
    titre = "Articles et stock"
    sous_titre = "Recherchez par référence, désignation, diamètre, marque ou code-barres. Double-clic : fiche complète et stock par emplacement."

    def __init__(self, parent, app):
        super().__init__(parent, app)
        f = self.barre()
        ttk.Label(f, text="Rechercher").pack(side="left")
        self.recherche = tk.StringVar()
        e = ttk.Entry(f, textvariable=self.recherche, width=22)
        e.pack(side="left", padx=(6, 10))
        e.focus_set()
        self._apres = None
        self.recherche.trace_add("write", lambda *a: self._planifier())
        ttk.Label(f, text="Famille").pack(side="left")
        self.famille = Choix(f, choix_familles(self.base, TOUS), largeur=20, sur_changement=self.actualiser)
        self.famille.pack(side="left", padx=(6, 10))
        ttk.Label(f, text="Emplacement").pack(side="left")
        self.depot = Choix(f, choix_depots(self.base, avec_tous=True, actifs=False), largeur=16, sur_changement=self.actualiser)
        self.depot.pack(side="left", padx=(6, 10))
        self.filtre = Choix(f, [("", "Tous les articles"), ("en_stock", "En stock"), ("alerte", "En alerte (≤ minimum)"),
                                ("rupture", "En rupture (0)")], largeur=17, sur_changement=self.actualiser)
        self.filtre.pack(side="left", padx=(0, 10))
        self.inactifs = tk.BooleanVar()
        ttk.Checkbutton(f, text="Inactifs", variable=self.inactifs, command=self.actualiser).pack(side="left")
        b = self.barre()
        self.bouton(b, "＋ Nouvel article", self.nouveau, "articles.ecrire", "Accent.TButton")
        self.bouton(b, "Modifier", self.modifier, "articles.ecrire")
        self.bouton(b, "Fiche et historique", self.fiche)
        self.bouton(b, "Désactiver / réactiver", self.basculer, "articles.ecrire")
        excel = [(lib, cmd) for lib, cmd, droit in (
            ("Importer un fichier Excel…", self.importer, "import.faire"),
            ("Coller une liste d'articles…", self.coller_liste, "import.faire"),
            ("Télécharger le modèle Excel…", lambda: proposer_modele(self, "article"), "import.faire"),
            ("Exporter la liste vers Excel…", self.exporter, "rapports.voir")) if self.base.a_droit(droit)]
        if excel:
            mb = ttk.Menubutton(b, text="Excel ▾")
            menu = tk.Menu(mb, tearoff=False, font=(theme.POLICE, 10))
            for lib, cmd in excel:
                menu.add_command(label=lib, command=cmd)
            mb["menu"] = menu
            mb.pack(side="right")
        self.bouton(b, "Imprimer", self.imprimer, "rapports.voir", cote="right")
        self.voir_prix = self.base.a_droit("prix.voir")
        cols = COLONNES_ARTICLES if self.voir_prix else [c for c in COLONNES_ARTICLES if c[0] not in ("cump", "val")]
        self.tableau = Tableau(self, cols, hauteur=12, sur_double_clic=self.fiche)
        self.tableau.pack(fill="both", expand=True)
        self.pied = ttk.Label(self, style="Info.TLabel")
        self.pied.pack(anchor="w", pady=(6, 0))
        self.lignes = []
        self.actualiser()

    def _planifier(self):
        if self._apres:
            self.after_cancel(self._apres)
        self._apres = self.after(250, self.actualiser)

    @action
    def actualiser(self):
        self._apres = None
        self.lignes = self.base.liste_articles(self.recherche.get(), self.famille.valeur(), self.depot.valeur(), self.filtre.valeur(),
                                               self.inactifs.get())
        res, valeur = [], 0
        for a in self.lignes:
            tag = () if a["actif"] else ("inactif",)
            if a["statut"] == "rupture" and (a["seuil"] or a["total"] < 0):
                tag += ("rupture",)
            elif a["statut"] == "alerte":
                tag += ("alerte",)
            v = [a["reference"], a["designation"], a["dimension"], a["famille"], a["unite"], fmt_qte(a["quantite"]),
                 fmt_qte(a["total"]), fmt_qte(a["seuil"]) if a["seuil"] else ""]
            if self.voir_prix:
                v += [fmt(a["cump"]), fmt(a["valeur"])]
                valeur += a["valeur"] or 0
            v.append(fmt(a["prix_vente"]) if a["prix_vente"] else "")
            res.append((a["id"], v, tag))
        self.tableau.remplir(res)
        dep = self.depot.valeur()
        visibles = [c[0] for c in self.tableau.colonnes if dep or c[0] != "tot"]
        self.tableau.tree["displaycolumns"] = visibles
        texte = f"{len(res)} article(s)" + (f" — quantités dans « {self.depot.get().split(' — ', 1)[-1]} »" if dep else " — quantités tous emplacements")
        if self.voir_prix:
            texte += f" — valeur : {fmt(valeur)} {self.base.devise()}"
        self.pied.config(text=texte)

    def _champs(self, a=None):
        """Champs de la fiche article. Création : stock de départ possible. Modification : le stock se change par les bons."""
        champs = [("reference", "Référence (vide = automatique)", "texte"), ("designation", "Désignation *", "texte"),
                  ("famille_id", "Famille", "choix", choix_familles(self.base)),
                  ("dimension", "Dimension / diamètre", "texte"), ("marque", "Marque", "texte"),
                  ("unite_id", "Unité de stock *", "choix", [(u["id"], f"{u['nom']} ({u['code']})") for u in self.base.liste_unites()])]
        if self.base.a_droit("prix.ecrire"):
            champs += [("prix_achat", "Prix d'achat (par unité)", "nombre"), ("prix_vente", "Prix de vente (par unité)", "nombre")]
        champs += [("seuil", "Stock minimum (alerte)", "nombre"),
                   ("fournisseur_id", "Fournisseur habituel", "choix", choix_fournisseurs(self.base))]
        champs.append(("col2", "", "colonne"))
        sans_stock = a is None or not self.base.article_a_des_mouvements(a["id"])
        if sans_stock and self.base.a_droit("entrees.saisir"):
            champs += [("info", "STOCK DE DÉPART — la quantité que vous avez déjà (facultatif)" if a is None else
                        "STOCK DE DÉPART — cet article n'a encore aucun stock : indiquez la quantité que vous avez déjà", "info"),
                       ("stock_initial", "Quantité en stock aujourd'hui", "nombre"),
                       ("depot_initial", "Elle se trouve dans", "choix", choix_depots(self.base))]
        elif a is not None:
            champs += [("info", f"Stock actuel : {fmt_qte(a['total'])} {a['unite']}. Pour le changer : Entrée (F2), Sortie (F3), "
                                "Transfert (F4) ou Inventaire.", "info")]
        champs += [("info", "CONDITIONNEMENT (facultatif) — seulement si l'article arrive en cartons, paquets… "
                            "Ce n'est PAS la quantité en stock.", "info"),
                   ("colis_nom", "Nom du colis (ex. carton)", "texte"),
                   ("colis_qte", "Nombre d'unités dans un colis", "nombre"),
                   ("code_barres", "Code-barres", "texte"), ("note", "Note", "texte")]
        return champs

    @action
    def nouveau(self):
        pce = self.base.trouver_unite("pce")
        depots = self.base.liste_depots()
        valeurs = {"unite_id": pce["id"] if pce else None, "famille_id": self.famille.valeur(),
                   "depot_initial": self.depot.valeur() or (depots[0]["id"] if depots else None)}

        def valider(v):
            return self.base.ajouter_article(**v)

        aid = demander(self, "Nouvel article", self._champs(), valeurs, valider, largeur=32)
        if aid:
            self.actualiser()
            self.tableau.selectionner(aid)

    @action
    def modifier(self):
        aid = self.tableau.selection_id()
        if not aid:
            raise ValueError("Choisissez d'abord un article dans la liste.")
        a = self.base.article(aid)
        valeurs = {k: a[k] for k in ("reference", "designation", "famille_id", "dimension", "marque", "unite_id", "colis_nom",
                                     "code_barres", "fournisseur_id", "note")}
        for k in ("colis_qte", "seuil", "prix_achat", "prix_vente"):
            valeurs[k] = fmt_qte(a[k]) if a.get(k) else ""

        def valider(v):
            self.base.modifier_article(aid, **v)
            return aid

        depots = self.base.liste_depots()
        valeurs["depot_initial"] = self.depot.valeur() or (depots[0]["id"] if depots else None)
        if demander(self, f"Modifier « {a['designation']} »", self._champs(a), valeurs, valider, largeur=32):
            self.actualiser()

    @action
    def basculer(self):
        aid = self.tableau.selection_id()
        if not aid:
            raise ValueError("Choisissez d'abord un article.")
        a = self.base.article(aid)
        if a["actif"] and not messagebox.askyesno("Désactiver", f"Désactiver « {a['designation']} » ?\nIl n'apparaîtra plus dans les "
                                                  "listes ni dans les bons (son historique est conservé).", parent=self):
            return
        self.base.activer_article(aid, not a["actif"])
        self.actualiser()

    def fiche(self):
        aid = self.tableau.selection_id()
        if aid:
            FicheArticle(self, aid)

    @action
    def importer(self):
        importer_articles(self)
        self.actualiser()

    @action
    def coller_liste(self):
        CollerListe(self)

    def _rapport(self):
        dev = self.base.devise()
        colonnes = [("Référence", "t"), ("Désignation", "t"), ("Dimension", "t"), ("Famille", "t"), ("Unité", "c"),
                    ("Quantité", "q"), ("Minimum", "q")]
        if self.voir_prix:
            colonnes += [("Coût moyen", "m"), (f"Valeur ({dev})", "m")]
        colonnes.append(("Prix de vente", "m"))
        lignes, total = [], 0
        for a in self.lignes:
            l = [a["reference"], a["designation"], a["dimension"], a["famille"], a["unite"], a["quantite"], a["seuil"] or None]
            if self.voir_prix:
                l += [a["cump"], a["valeur"]]
                total += a["valeur"] or 0
            l.append(a["prix_vente"] or None)
            lignes.append(l)
        totaux = None
        if self.voir_prix:
            totaux = [f"{len(lignes)} article(s)"] + [None] * (len(colonnes) - 3) + [total, None]
        dep = self.depot.get() if self.depot.valeur() else "Tous les emplacements"
        return {"titre": "LISTE DES ARTICLES", "sous_titre": f"{dep} · {self.famille.get() if self.famille.valeur() else 'Toutes familles'}"
                f" · au {datetime.date.today():%d/%m/%Y}", "colonnes": colonnes, "lignes": lignes, "totaux": totaux, "paysage": True}

    @action
    def imprimer(self):
        sortir_rapport(self, self._rapport(), "html")

    @action
    def exporter(self):
        sortir_rapport(self, self._rapport(), "excel")


class FicheArticle(tk.Toplevel):
    """Fiche d'un article : informations, stock par emplacement, historique des mouvements."""

    def __init__(self, ecran, article_id):
        super().__init__(ecran)
        self.ecran, self.base, self.aid = ecran, ecran.base, article_id
        a = self.base.article(article_id)
        self.title(f"{a['reference']} — {a['designation']}")
        self.configure(background=theme.BLEU_PALE)
        self.transient(ecran.winfo_toplevel())
        c = ttk.Frame(self, padding=16)
        c.pack(fill="both", expand=True)
        ttk.Label(c, text=f"{a['designation']}  {a['dimension']}".strip(), style="Titre.TLabel").pack(anchor="w")
        infos = [f"Référence : {a['reference']}", f"Unité : {a['unite_nom']}", f"Famille : {a['famille'] or '—'}"]
        if a["marque"]:
            infos.append(f"Marque : {a['marque']}")
        if a["colis_qte"]:
            infos.append(f"{a['colis_nom']} de {fmt_qte(a['colis_qte'])} {a['unite']}")
        if a["code_barres"]:
            infos.append(f"Code-barres : {a['code_barres']}")
        ttk.Label(c, text="   ·   ".join(infos), style="SousTitre.TLabel").pack(anchor="w")
        ligne2 = [f"Stock total : {fmt_qte(a['total'])} {a['unite']}", f"Minimum : {fmt_qte(a['seuil'])}"]
        if a["cump"] is not None:
            ligne2 += [f"Coût moyen : {fmt(a['cump'])}", f"Dernier prix d'achat : {fmt(a['prix_achat'])}", f"Valeur : {fmt(a['valeur'])} {self.base.devise()}"]
        if a["prix_vente"]:
            ligne2.append(f"Prix de vente : {fmt(a['prix_vente'])}")
        if a["fournisseur"]:
            ligne2.append(f"Fournisseur : {a['fournisseur']}")
        ttk.Label(c, text="   ·   ".join(ligne2), style="Info.TLabel").pack(anchor="w", pady=(2, 10))
        corps = ttk.Frame(c)
        corps.pack(fill="both", expand=True)
        g = ttk.LabelFrame(corps, text=" Stock par emplacement ", padding=6)
        g.pack(side="left", fill="y", padx=(0, 10))
        t = Tableau(g, [("e", "Emplacement", 170, "w"), ("q", "Quantité", 90, "e")], hauteur=14)
        t.pack(fill="both", expand=True)
        t.remplir([(s["depot_id"], [f"{s['code']} — {s['nom']}", fmt_qte(s["quantite"])],
                    ("rupture",) if s["quantite"] < 0 else (("gras",) if s["quantite"] > 0 else ())) for s in a["stocks"]])
        d = ttk.LabelFrame(corps, text=" Historique des mouvements (du plus récent) ", padding=6)
        d.pack(side="left", fill="both", expand=True)
        self.hist = Tableau(d, [("date", "Date", 85, "w"), ("bon", "Bon", 120, "w"), ("motif", "Motif", 170, "w"),
                                ("emp", "Emplacement", 150, "w"), ("q", "Mouvement", 85, "e"), ("apres", "Stock après", 85, "e"),
                                ("tiers", "Fournisseur / client", 150, "w"), ("par", "Par", 110, "w")], hauteur=14,
                            sur_double_clic=self._ouvrir_bon)
        self.hist.pack(fill="both", expand=True)
        self._bons = {}
        lignes = []
        if self.base.a_droit("bons.voir"):
            for h in self.base.historique_article(article_id, limite=500):
                motif = MOTIFS.get(h["genre"], {}).get(h["motif"], h["motif"]) + (" (annulation)" if h["annulation"] else "")
                tags = ("annule",) if h["annule"] else (("positif",) if h["quantite"] > 0 else ())
                self._bons[h["id"]] = h["bon_id"]
                lignes.append((h["id"], [date_fr(h["date"]), h["numero"], motif, h["depot"],
                                         ("+" if h["quantite"] > 0 else "") + fmt_qte(h["quantite"]), fmt_qte(h["stock_apres"]),
                                         h["fournisseur"] or h["tiers"] or "", h["utilisateur"]], tags))
        self.hist.remplir(lignes)
        ttk.Button(c, text="Fermer", command=self.destroy).pack(anchor="e", pady=(10, 0))
        self.bind("<Escape>", lambda e: self.destroy())
        centrer(self, ecran.winfo_toplevel(), px(1150), px(560))

    def _ouvrir_bon(self):
        mid = self.hist.selection_id()
        if mid in self._bons:
            ouvrir_bon(self, self.base, self._bons[mid])


def proposer_modele(parent, genre):
    nom = "modele_articles.xlsx" if genre == "article" else "modele_fournisseurs.xlsx"
    chemin = filedialog.asksaveasfilename(parent=parent, title="Enregistrer le modèle Excel", defaultextension=".xlsx",
                                          initialfile=nom, filetypes=[("Classeur Excel", "*.xlsx"), ("Fichier CSV", "*.csv")])
    if not chemin:
        return
    try:
        tableur.ecrire_modele(chemin, genre)
    except OSError as e:
        messagebox.showerror("Modèle", str(e), parent=parent)
        return
    if messagebox.askyesno("Modèle enregistré", f"Modèle enregistré :\n{chemin}\n\nRemplissez-le dans Excel (une ligne par article), "
                           "enregistrez-le, puis utilisez « Importer Excel ».\n\nL'ouvrir maintenant ?", parent=parent):
        ouvrir_fichier(chemin)


def _resume_import(parent, r, quoi="article(s)"):
    msg = f"{r['ok']} {quoi} créé(s)."
    if r.get("maj"):
        msg += f"\n{r['maj']} mis à jour."
    if r.get("ignores"):
        msg += f"\n{r['ignores']} déjà présent(s), ignoré(s)."
    if r.get("bons"):
        msg += f"\n{len(r['bons'])} bon(s) de stock initial enregistré(s)."
    if r["erreurs"]:
        apercu = "\n".join(f"ligne {n} : {m}" for n, m in r["erreurs"][:15])
        msg += f"\n\n{len(r['erreurs'])} ligne(s) non importée(s) :\n{apercu}" + ("\n…" if len(r["erreurs"]) > 15 else "")
    (messagebox.showwarning if r["erreurs"] else messagebox.showinfo)("Import terminé", msg, parent=parent)


def importer_articles(ecran):
    base = ecran.base
    chemin = filedialog.askopenfilename(parent=ecran, title="Choisir le fichier Excel des articles",
                                        filetypes=[("Excel ou CSV", "*.xlsx *.xlsm *.csv *.txt"), ("Tous les fichiers", "*.*")])
    if not chemin:
        return
    depots = base.liste_depots()
    extra = {}
    for d in depots:
        extra[d["nom"]] = f"stock@{d['id']}"
        extra[d["code"]] = f"stock@{d['id']}"
        extra[f"stock {d['nom']}"] = f"stock@{d['id']}"
        extra[f"stock {d['code']}"] = f"stock@{d['id']}"
    try:
        lignes, colonnes, ligne_entete = tableur.reconnaitre(tableur.lire_tableau(chemin), tableur.MAP_ARTICLES, extra)
    except ValueError as e:
        messagebox.showerror("Import", f"Impossible de lire ce fichier : {e}.\n\nUtilisez le bouton « Modèle Excel » pour voir les "
                             "colonnes attendues.", parent=ecran)
        return
    if "designation" not in colonnes:
        messagebox.showerror("Import", "La colonne « Désignation » (nom de l'article) est introuvable dans ce fichier.", parent=ecran)
        return
    libelles = {"reference": "Référence", "designation": "Désignation", "famille": "Famille", "sous_famille": "Sous-famille",
                "marque": "Marque", "dimension": "Dimension", "unite": "Unité", "colis_nom": "Colis", "colis_qte": "Qté par colis",
                "code_barres": "Code-barres", "seuil": "Minimum", "prix_achat": "Prix d'achat", "prix_vente": "Prix de vente",
                "fournisseur": "Fournisseur", "stock": "Stock initial", "note": "Note"}
    noms_depots = {f"stock@{d['id']}": d["nom"] for d in depots}
    reconnues = ", ".join(f"« {orig} » → {libelles.get(cle) or 'stock ' + noms_depots.get(cle, cle)}" for cle, orig in colonnes.items())
    champs = [("info", f"{len(lignes)} ligne(s) trouvée(s) sous l'en-tête (ligne {ligne_entete}).\nColonnes reconnues : {reconnues}", "info")]
    if "stock" in colonnes:
        champs.append(("depot", "Le « Stock initial » va dans", "choix", choix_depots(base)))
    champs.append(("maj", "Mettre à jour les articles déjà présents (même référence) au lieu de les ignorer", "case"))
    rep = demander(ecran, "Importer des articles", champs, {}, bouton="Importer")
    if not rep:
        return
    r = base.importer_articles(lignes, depot_id=rep.get("depot") if isinstance(rep, dict) else None,
                               mettre_a_jour=bool(rep.get("maj")) if isinstance(rep, dict) else False)
    _resume_import(ecran, r)


class CollerListe(tk.Toplevel):
    """« Simple liste » : le client a ses articles sur papier ou dans un message — on colle ou on tape la liste."""

    def __init__(self, ecran):
        super().__init__(ecran)
        self.ecran, self.base = ecran, ecran.base
        self.title("Saisie rapide d'une liste d'articles")
        self.configure(background=theme.BLEU_PALE)
        self.transient(ecran.winfo_toplevel())
        c = ttk.Frame(self, padding=16)
        c.pack(fill="both", expand=True)
        ttk.Label(c, text="Une ligne par article. Pour indiquer la quantité en stock, terminez la ligne par « ; quantité ».\n"
                          "Exemple :  Ciment CPJ 45 ; 200   ·   Coude PVC 32 ; 150   ·   Robinet laiton 1/2",
                  wraplength=px(640), justify="left").pack(anchor="w")
        self.texte = tk.Text(c, width=80, height=16, font=(theme.POLICE, 10), relief="solid", bd=1)
        self.texte.pack(fill="both", expand=True, pady=8)
        g = ttk.Frame(c)
        g.pack(fill="x")
        ttk.Label(g, text="Unité").grid(row=0, column=0, sticky="w")
        self.unite = Choix(g, [(u["id"], f"{u['nom']} ({u['code']})") for u in self.base.liste_unites()],
                           (self.base.trouver_unite("pce") or {}).get("id"), largeur=24)
        self.unite.grid(row=0, column=1, sticky="w", padx=(6, 16))
        ttk.Label(g, text="Famille").grid(row=0, column=2, sticky="w")
        self.famille = Choix(g, choix_familles(self.base), largeur=28)
        self.famille.grid(row=0, column=3, sticky="w", padx=(6, 16))
        ttk.Label(g, text="Quantités dans").grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.depot = Choix(g, choix_depots(self.base), largeur=24)
        self.depot.grid(row=1, column=1, sticky="w", padx=(6, 16), pady=(6, 0))
        b = ttk.Frame(c)
        b.pack(fill="x", pady=(10, 0))
        ttk.Button(b, text="Fermer", command=self.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(b, text="Créer les articles", style="Accent.TButton", command=self.creer).pack(side="right")
        centrer(self, ecran.winfo_toplevel())
        self.grab_set()
        self.texte.focus_set()

    @action
    def creer(self):
        lignes = tableur.lire_liste_texte(self.texte.get("1.0", "end"))
        if not lignes:
            raise ValueError("La liste est vide.")
        u = next((x for x in self.base.liste_unites() if x["id"] == self.unite.valeur()), None)
        fam = next((f for f in self.base.liste_familles() if f["id"] == self.famille.valeur()), None)
        for l in lignes:
            l["unite"] = u["code"] if u else "pce"
            if fam:
                if fam["parent_id"]:
                    parent = next(f for f in self.base.liste_familles() if f["id"] == fam["parent_id"])
                    l["famille"], l["sous_famille"] = parent["nom"], fam["nom"]
                else:
                    l["famille"] = fam["nom"]
        if not messagebox.askyesno("Créer les articles", f"Créer {len(lignes)} article(s) ?", parent=self):
            return
        r = self.base.importer_articles(lignes, depot_id=self.depot.valeur())
        _resume_import(self, r)
        if r["ok"]:
            self.texte.delete("1.0", "end")
            self.ecran.actualiser()


# ================================================================ bons
TEXTES_GENRE = {
    "entree": ("Entrées de stock", "Réceptions fournisseurs, retours clients, reprise du stock initial.", "＋ Nouvelle entrée"),
    "sortie": ("Sorties de stock", "Ventes au comptoir, livraisons sur chantier, casse, pertes, usage interne, retours fournisseurs.", "－ Nouvelle sortie"),
    "transfert": ("Transferts", "Marchandise déplacée d'un magasin ou d'un dépôt vers un autre (le stock total ne change pas).", "⇄ Nouveau transfert"),
    "ajustement": ("Ajustements d'inventaire", "Corrections de stock issues des inventaires validés.", None),
}


class EcranBons(Ecran):
    def __init__(self, parent, app, genre):
        self.genre = genre
        self.titre, self.sous_titre, nouveau = TEXTES_GENRE[genre]
        super().__init__(parent, app)
        f = self.barre()
        du, au = periode_defaut(30)
        ttk.Label(f, text="Du").pack(side="left")
        self.du = tk.StringVar(value=du)
        ttk.Entry(f, textvariable=self.du, width=11).pack(side="left", padx=(4, 8))
        ttk.Label(f, text="au").pack(side="left")
        self.au = tk.StringVar(value=au)
        ttk.Entry(f, textvariable=self.au, width=11).pack(side="left", padx=(4, 12))
        ttk.Label(f, text="Emplacement").pack(side="left")
        self.depot = Choix(f, choix_depots(self.base, avec_tous=True, actifs=False), largeur=22, sur_changement=self.actualiser)
        self.depot.pack(side="left", padx=(6, 12))
        ttk.Label(f, text="Rechercher").pack(side="left")
        self.recherche = tk.StringVar()
        e = ttk.Entry(f, textvariable=self.recherche, width=22)
        e.pack(side="left", padx=(6, 8))
        e.bind("<Return>", lambda ev: self.actualiser())
        ttk.Button(f, text="Afficher", command=self.actualiser).pack(side="left")
        b = self.barre()
        if nouveau:
            self.bouton(b, nouveau, lambda: app.nouveau_bon(genre), db.DROIT_GENRE[genre], "Accent.TButton")
        self.bouton(b, "Voir / imprimer", self.imprimer)
        self.bouton(b, "Annuler le bon…", self.annuler, "bons.annuler", "Danger.TButton")
        self.bouton(b, "Exporter Excel", self.exporter, "rapports.voir", cote="right")
        self.voir_prix = self.base.a_droit("prix.voir")
        # l'essentiel d'abord : d'où, vers où / pour qui, QUOI et COMBIEN
        cols = [("date", "Date", 82, "w"), ("num", "N°", 112, "w")]
        if genre == "transfert":
            cols += [("dep", "Départ", 110, "w"), ("arr", "Arrivée", 110, "w")]
        else:
            cols += [("motif", "Motif", 150, "w"), ("dep", "Emplacement(s)", 130, "w"), ("tiers", "Fournisseur / client", 150, "w")]
        cols += [("art", "Articles", 300, "w"), ("qte", "Quantité", 110, "e")]
        if self.voir_prix:
            cols += [("val", "Valeur", 100, "e")]
        cols += [("piece", "Pièce", 90, "w"), ("nb", "Lignes", 55, "e"), ("par", "Saisi par", 120, "w"), ("etat", "État", 160, "w")]
        # bas de l'écran (placé avant la liste pour rester visible sur les petits écrans) : détail du bon choisi
        self.pied = ttk.Label(self, style="Info.TLabel")
        self.pied.pack(side="bottom", anchor="w", pady=(6, 0))
        self.cadre_detail = ttk.LabelFrame(self, text=" Détail du bon ", padding=(8, 4, 8, 6))
        self.cadre_detail.pack(side="bottom", fill="x", pady=(8, 0))
        self.lbl_detail = ttk.Label(self.cadre_detail, style="Info.TLabel", text="Cliquez sur un bon pour voir ses articles et ses quantités.")
        self.lbl_detail.pack(anchor="w", pady=(0, 4))
        cd = [("n", "N°", 40, "e"), ("ref", "Référence", 100, "w"), ("des", "Désignation", 300, "w")]
        if genre in ("entree", "sortie"):
            cd += [("emp", "Rangé dans" if genre == "entree" else "Pris dans", 150, "w")]
        cd += [("qte", "Quantité", 100, "e"), ("u", "Unité", 70, "center")]
        if self.voir_prix:
            cd += [("pu", "Coût unitaire", 110, "e"), ("mt", "Montant", 120, "e")]
        self.detail = Tableau(self.cadre_detail, cd, hauteur=4)
        self.detail.pack(fill="x")
        self.tableau = Tableau(self, cols, hauteur=8, sur_double_clic=self.imprimer, sur_selection=self._montrer_detail)
        self.tableau.pack(fill="both", expand=True)
        self.bons = []
        self.actualiser()

    @action
    def actualiser(self):
        debut, fin = lire_periode(self.du.get(), self.au.get())
        self.bons = self.base.liste_bons(self.genre, debut, fin, self.depot.valeur(), self.recherche.get())
        lignes, total = [], 0
        for b in self.bons:
            v = [date_fr(b["date"]), b["numero"]]
            if self.genre == "transfert":
                v += [b["depot"], b["depot_dest"] or ""]
            else:
                v += [b["motif_libelle"], (b["emplacements"] or b["depot"]).replace(",", ", "), b["fournisseur"] or b["tiers"] or ""]
            v += [b["articles"], b["quantites"]]
            if self.voir_prix:
                v.append("" if b["valeur"] is None else fmt(b["valeur"]))
            etat = f"ANNULÉ — {b['motif_annulation']}" if b["annule"] else "Validé"
            v += [b["reference_externe"], b["nb_lignes"], b["utilisateur"], etat]
            if not b["annule"] and b["valeur"] is not None:
                total += b["valeur"]
            lignes.append((b["id"], v, ("annule",) if b["annule"] else ()))
        self.tableau.remplir(lignes)
        if lignes and not self.tableau.selection_id():  # le bon le plus récent est détaillé d'office
            self.tableau.selectionner(self.tableau.tree.get_children()[0])
        self._montrer_detail()
        texte = f"{len(lignes)} bon(s) du {self.du.get()} au {self.au.get()}"
        if self.voir_prix:
            texte += f" — valeur (hors annulés) : {fmt(total)} {self.base.devise()}"
        self.pied.config(text=texte)

    def _montrer_detail(self):
        bid = self.tableau.selection_id()
        if not bid:
            self.cadre_detail.config(text=" Détail du bon ")
            self.lbl_detail.config(text="Cliquez sur un bon pour voir ses articles et ses quantités.")
            self.detail.remplir([])
            return
        try:
            b = self.base.bon(bid)
        except ValueError:
            return
        if b["genre"] == "transfert":
            ou = f"de « {b['depot']} » vers « {b['depot_dest'] or ''} »"
        else:
            ou = ("pris dans " if b["genre"] == "sortie" else "rangé dans " if b["genre"] == "entree" else "") + ", ".join(b["emplacements"])
        qui = b.get("fournisseur") or b.get("tiers") or ""
        self.cadre_detail.config(text=f" Détail du bon {b['numero']} ")
        resume = next((x["quantites"] for x in self.bons if x["id"] == b["id"]), "")
        self.lbl_detail.config(text=f"{b['motif_libelle']} — {ou}" + (f" — {qui}" if qui else "")
                               + f"   ·   {len(b['lignes'])} ligne(s), quantité totale : {resume}"
                               + ("   ·   ANNULÉ" if b["annule"] else ""))
        res = []
        for n, l in enumerate(b["lignes"], 1):
            q = l["quantite"]
            v = [n, l["reference"], f"{l['designation']} {l['dimension']}".strip()]
            if self.genre in ("entree", "sortie"):
                v.append(l["depot_ligne_nom"])
            v += [("+" if b["genre"] == "ajustement" and q > 0 else "") + fmt_qte(q), l["unite"]]
            if self.voir_prix:
                v += ["" if l["prix_unitaire"] is None else fmt(l["prix_unitaire"]), "" if l["montant"] is None else fmt(l["montant"])]
            res.append((f"{bid}-{n}", v, ("annule",) if b["annule"] else ()))
        self.detail.remplir(res, garder_selection=False)

    def imprimer(self):
        bid = self.tableau.selection_id()
        if bid:
            ouvrir_bon(self, self.base, bid)

    @action
    def annuler(self):
        bid = self.tableau.selection_id()
        if not bid:
            raise ValueError("Choisissez d'abord un bon.")
        b = self.base.bon(bid)
        if b["annule"]:
            raise ValueError("Ce bon est déjà annulé.")
        rep = demander(self, f"Annuler le bon {b['numero']}", [
            ("info", "L'annulation remet le stock dans l'état d'avant ce bon (mouvements inverses). Le bon reste visible, "
                     "marqué ANNULÉ, avec votre nom et le motif. Cette opération ne peut pas être défaite.", "info"),
            ("motif", "Motif de l'annulation *", "texte")], bouton="Annuler le bon",
            valider=lambda v: self.base.annuler_bon(bid, v["motif"]) or True)
        if rep:
            self.actualiser()

    @action
    def exporter(self):
        lignes = self.base.rapport_mouvements(*lire_periode(self.du.get(), self.au.get()), depot_id=self.depot.valeur(), genre=self.genre,
                                              inclure_annules=False)
        entetes = ["Date", "N°", "Motif", "Emplacement", "Arrivée", "Fournisseur / client", "Référence", "Désignation", "Dimension",
                   "Quantité", "Unité", "Prix / coût", "Montant", "Saisi par"]
        data = [[date_fr(l["date"]), l["numero"], l["motif_libelle"], l["depot"], l["depot_dest"] or "", l["fournisseur"] or l["tiers"] or "",
                 l["reference"], l["designation"], l["dimension"], l["quantite"], l["unite"], l["prix_unitaire"], l["montant"],
                 l["utilisateur"]] for l in lignes]
        exporter_excel(self, self.titre, {"nom": self.titre, "titres": [self.base.parametres()["nom"],
                                                                        f"{self.titre} du {self.du.get()} au {self.au.get()}"],
                                          "entetes": entetes, "lignes": data, "formats": {9: "quantite"}})


class SaisieBon(tk.Toplevel):
    """Saisie d'un bon d'entrée, de sortie ou de transfert : en-tête, recherche d'article, lignes, enregistrement."""

    def __init__(self, app, genre, apres=None):
        super().__init__(app)
        self.app, self.base, self.genre, self.apres = app, app.base, genre, apres
        self.withdraw()
        self.title({"entree": "Nouvelle entrée de stock", "sortie": "Nouvelle sortie de stock", "transfert": "Nouveau transfert"}[genre])
        self.configure(background=theme.BLEU_PALE)
        self.transient(app)
        self.lignes = []  # {article, quantite, prix}
        self.article = None
        self.voir_prix = self.base.a_droit("prix.voir")
        c = ttk.Frame(self, padding=(14, 10))
        c.pack(fill="both", expand=True)
        # ---- en-tête
        h = ttk.LabelFrame(c, text=" Informations du bon ", padding=8)
        h.pack(fill="x")
        ttk.Label(h, text="Motif").grid(row=0, column=0, sticky="w")
        self.motif = Choix(h, list(MOTIFS[genre].items()), largeur=30, sur_changement=self._motif_change)
        self.motif.grid(row=0, column=1, sticky="w", padx=(6, 18), pady=3)
        ttk.Label(h, text="Date").grid(row=0, column=2, sticky="w")
        self.date = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))
        ttk.Entry(h, textvariable=self.date, width=12).grid(row=0, column=3, sticky="w", padx=(6, 18))
        ttk.Label(h, text={"transfert": "Départ", "sortie": "Pris par défaut dans", "entree": "Rangé par défaut dans"}[genre]
                  ).grid(row=1, column=0, sticky="w")
        depots = choix_depots(self.base)
        self.depot = Choix(h, depots, app.dernier_depot.get(genre), largeur=30, sur_changement=self._depot_change)
        self.depot.grid(row=1, column=1, sticky="w", padx=(6, 18), pady=3)
        self.depot_dest = None
        if genre == "transfert":
            ttk.Label(h, text="Arrivée").grid(row=1, column=2, sticky="w")
            self.depot_dest = Choix(h, depots, depots[1][0] if len(depots) > 1 else None, largeur=30)
            self.depot_dest.grid(row=1, column=3, columnspan=2, sticky="w", padx=(6, 18))
        self.fournisseur, self.btn_fourn, self._fourn_visible = None, None, False
        self.lbl_fourn = ttk.Label(h, text="Fournisseur")
        if genre in ("entree", "sortie"):
            self.lbl_fourn.grid(row=2, column=0, sticky="w")
            self.fournisseur = Choix(h, choix_fournisseurs(self.base), largeur=30)
            self.fournisseur.grid(row=2, column=1, sticky="w", padx=(6, 4), pady=3)
            self.btn_fourn = None
            if self.base.a_droit("fournisseurs.ecrire"):
                self.btn_fourn = ttk.Button(h, text="＋", width=3, command=self._nouveau_fournisseur)
                self.btn_fourn.grid(row=2, column=1, sticky="e", padx=(0, 18))
            ttk.Label(h, text="Client / chantier" if genre == "sortie" else "Client (retour)").grid(row=1, column=2, sticky="w")
            self.tiers = tk.StringVar()
            ttk.Entry(h, textvariable=self.tiers, width=32).grid(row=1, column=3, columnspan=2, sticky="w", padx=(6, 18))
        else:
            self.tiers = tk.StringVar()
        ttk.Label(h, text="N° de pièce (BL, facture)").grid(row=2, column=2, sticky="w")
        self.piece = tk.StringVar()
        ttk.Entry(h, textvariable=self.piece, width=20).grid(row=2, column=3, sticky="w", padx=(6, 18))
        ttk.Label(h, text="Note").grid(row=3, column=0, sticky="w")
        self.note = tk.StringVar()
        ttk.Entry(h, textvariable=self.note, width=90).grid(row=3, column=1, columnspan=4, sticky="we", padx=(6, 0), pady=3)
        # ---- ajout d'article
        m = ttk.LabelFrame(c, text=" Ajouter un article ", padding=8)
        m.pack(fill="x", pady=(8, 0))
        # transfert : quantités du départ ; entrée et sortie : quantités tous emplacements (chaque ligne a son emplacement)
        self.selecteur = SelecteurArticle(m, self.base, self._choisir, depot_id=self.depot.valeur() if genre == "transfert" else None,
                                          hauteur=5, sur_saisie=self._aucun_article)
        self.selecteur.grid(row=0, column=0, rowspan=4, sticky="nsew", padx=(0, 14))
        m.columnconfigure(0, weight=1)
        d = ttk.Frame(m)
        d.grid(row=0, column=1, sticky="nw")
        self.lbl_article = ttk.Label(d, text="Aucun article choisi", font=(theme.POLICE, 11, "bold"), foreground=theme.MARINE, wraplength=px(360))
        self.lbl_article.grid(row=0, column=0, columnspan=3, sticky="w")
        self.lbl_stock = ttk.Label(d, text="", foreground="#35594b", wraplength=px(360), justify="left")
        self.lbl_stock.grid(row=1, column=0, columnspan=3, sticky="w", pady=(2, 6))
        self.depot_ligne = None
        if genre in ("entree", "sortie"):
            ttk.Label(d, text="Pris dans" if genre == "sortie" else "Rangé dans").grid(row=2, column=0, sticky="w", pady=(0, 6))
            self.depot_ligne = Choix(d, depots, self.depot.valeur(), largeur=34, sur_changement=self._maj_info)
            self.depot_ligne.grid(row=2, column=1, columnspan=2, sticky="we", padx=(6, 0), pady=(0, 6))
        ttk.Label(d, text="Quantité").grid(row=3, column=0, sticky="w")
        self.qte = tk.StringVar()
        self.e_qte = ttk.Entry(d, textvariable=self.qte, width=12, font=(theme.POLICE, 12, "bold"), justify="right")
        self.e_qte.grid(row=3, column=1, sticky="w", padx=6)
        self.e_qte.bind("<Return>", lambda e: self.ajouter())
        self.unite = Choix(d, [], largeur=22)
        self.unite.grid(row=3, column=2, sticky="w")
        self.prix = tk.StringVar()
        self.e_prix = None
        if genre == "entree" and self.voir_prix:
            self.lbl_prix = ttk.Label(d, text="Prix d'achat")
            self.lbl_prix.grid(row=4, column=0, sticky="w", pady=(6, 0))
            self.e_prix = ttk.Entry(d, textvariable=self.prix, width=12, justify="right")
            self.e_prix.grid(row=4, column=1, sticky="w", padx=6, pady=(6, 0))
            self.e_prix.bind("<Return>", lambda e: self.ajouter())
            ttk.Label(d, text="par unité choisie", foreground="#56756a").grid(row=4, column=2, sticky="w", pady=(6, 0))
        ttk.Button(d, text="Ajouter au bon  ↓", style="Accent.TButton", command=self.ajouter).grid(row=5, column=0, columnspan=3, sticky="we", pady=(10, 0))
        # ---- lignes
        cols = [("ref", "Référence", 110, "w"), ("des", "Désignation", 280, "w")]
        if genre in ("entree", "sortie"):
            cols.append(("emp", "Pris dans" if genre == "sortie" else "Rangé dans", 150, "w"))
        cols += [("q", "Quantité", 90, "e"), ("u", "Unité", 60, "center")]
        if self.voir_prix:
            cols += [("p", "Prix / coût", 100, "e"), ("m", "Montant", 110, "e")]
        if genre != "entree":
            cols += [("dispo", "Disponible", 90, "e")]
        b = ttk.Frame(c)
        b.pack(fill="x", pady=(6, 0), side="bottom")
        self.tableau = Tableau(c, cols, hauteur=6, sur_double_clic=self.modifier_ligne)
        self.tableau.pack(fill="both", expand=True, pady=(8, 0))
        ttk.Button(b, text="Retirer la ligne", command=self.retirer).pack(side="left")
        ttk.Button(b, text="Modifier la quantité", command=self.modifier_ligne).pack(side="left", padx=6)
        self.total = ttk.Label(b, style="Total.TLabel")
        self.total.pack(side="left", padx=20)
        ttk.Button(b, text="Fermer", command=self.fermer).pack(side="right")
        ttk.Button(b, text="Enregistrer et imprimer", command=lambda: self.enregistrer(True)).pack(side="right", padx=6)
        ttk.Button(b, text="✔ Enregistrer le bon", style="Accent.TButton", command=self.enregistrer).pack(side="right")
        self.protocol("WM_DELETE_WINDOW", self.fermer)
        self.bind("<Escape>", lambda e: self.fermer())
        self._brouillon_pret, self._apres_brouillon = False, None
        if self.depot_dest is not None:
            self.depot_dest.bind("<<ComboboxSelected>>", self._planifier_brouillon, add="+")
        if self.fournisseur is not None:
            self.fournisseur.bind("<<ComboboxSelected>>", self._planifier_brouillon, add="+")
        self._motif_change()
        self._maj_total()
        centrer(self, app, px(1200), px(800))  # réduite automatiquement à la zone utile de l'écran
        self.deiconify()
        self.grab_set()
        self.after(150, self._proposer_reprise)

    # -- brouillon : le bon en cours est enregistré à chaque changement (coupure de courant, fermeture par erreur)
    def _contenu(self):
        return {"motif": self.motif.valeur(), "date": self.date.get(), "depot": self.depot.valeur(),
                "depot_dest": self.depot_dest.valeur() if self.depot_dest is not None else None,
                "fournisseur": self.fournisseur.valeur() if self.fournisseur is not None else None,
                "tiers": self.tiers.get(), "piece": self.piece.get(), "note": self.note.get(),
                "lignes": [{"article_id": l["article"]["id"], "quantite": l["quantite"], "prix": l["prix"], "depot_id": l["depot_id"]}
                           for l in self.lignes]}

    def _sauver_brouillon(self, *_):
        if not self._brouillon_pret:
            return
        if self._apres_brouillon:
            self.after_cancel(self._apres_brouillon)
            self._apres_brouillon = None
        try:
            self.base.enregistrer_brouillon(self.genre, self._contenu())
        except Exception:  # le brouillon ne doit jamais gêner la saisie
            pass

    def _planifier_brouillon(self, *_):
        if not self._brouillon_pret:
            return
        if self._apres_brouillon:
            self.after_cancel(self._apres_brouillon)
        self._apres_brouillon = self.after(600, self._sauver_brouillon)

    def _proposer_reprise(self):
        try:
            b = self.base.lire_brouillon(self.genre)
        except Exception:
            b = None
        if b and b.get("lignes"):
            quand = datetime.datetime.fromisoformat(b["maj"]).strftime("%d/%m/%Y à %H:%M") if b.get("maj") else ""
            if messagebox.askyesno("Bon non terminé", f"Un bon non terminé a été retrouvé : {len(b['lignes'])} ligne(s), "
                                   f"dernière modification le {quand}.\n\nLe reprendre ?", parent=self):
                self._restaurer(b)
            else:
                self.base.supprimer_brouillon(self.genre)
        self._brouillon_pret = True
        for v in (self.tiers, self.piece, self.note, self.date):
            v.trace_add("write", self._planifier_brouillon)
        self.selecteur.entree.focus_set()

    def _restaurer(self, b):
        if b.get("motif") in MOTIFS[self.genre]:
            self.motif.choisir(b["motif"])
            self._motif_change()
        if b.get("date"):
            self.date.set(b["date"])
        if b.get("depot"):
            self.depot.choisir(b["depot"])
            self.selecteur.depot_id = self.depot.valeur()
        if self.depot_dest is not None and b.get("depot_dest"):
            self.depot_dest.choisir(b["depot_dest"])
        if self.fournisseur is not None and b.get("fournisseur"):
            self.fournisseur.choisir(b["fournisseur"])
        for var, cle in ((self.tiers, "tiers"), (self.piece, "piece"), (self.note, "note")):
            var.set(b.get(cle) or "")
        retires = 0
        for l in b.get("lignes", []):
            try:
                a = self.base.article(l["article_id"])
            except ValueError:
                retires += 1
                continue
            if not a["actif"]:
                retires += 1
                continue
            self.lignes.append({"article": a, "quantite": l["quantite"], "prix": l.get("prix") or 0,
                                "depot_id": (l.get("depot_id") if self.depot_ligne is not None else None) or self.depot.valeur()})
        self._brouillon_pret = True
        self._afficher()
        if retires:
            messagebox.showinfo("Bon repris", f"{retires} article(s) n'existent plus ou ont été désactivés : ils ont été retirés du bon.", parent=self)

    # -- en-tête
    def _motif_change(self):
        if self.fournisseur is None:
            return
        motif = self.motif.valeur()
        # le fournisseur ne sert qu'aux entrées et au retour au fournisseur : ailleurs, la ligne disparaît
        self._fourn_visible = self.genre == "entree" or motif == "retour_fournisseur"
        for w in (self.lbl_fourn, self.fournisseur, self.btn_fourn):
            if w is not None:
                w.grid() if self._fourn_visible else w.grid_remove()
        self.lbl_fourn.configure(text="Fournisseur *" if motif == "achat" else "Fournisseur")
        self._planifier_brouillon()

    def _depot_change(self):
        if self.genre == "transfert":  # les lignes d'un transfert partent toutes du même emplacement
            for l in self.lignes:
                l["depot_id"] = self.depot.valeur()
            self.selecteur.depot_id = self.depot.valeur()
            self.selecteur.rechercher()
            self._afficher()
        else:
            self._planifier_brouillon()  # chaque ligne garde son propre emplacement
        if self.article:
            self._choisir(self.base.article(self.article["id"]), garder=True, focus=False)

    @action
    def _nouveau_fournisseur(self):
        fid = demander(self, "Nouveau fournisseur", [("nom", "Nom *", "texte"), ("telephone", "Téléphone", "texte"), ("adresse", "Adresse", "texte")],
                       valider=lambda v: self.base.ajouter_fournisseur(**v))
        if fid:
            self.fournisseur.definir(choix_fournisseurs(self.base), fid)

    # -- article
    def _depot_de_ligne(self):
        return self.depot_ligne.valeur() if self.depot_ligne is not None else self.depot.valeur()

    def _dispo(self, article, depot_id=None):
        did = depot_id or self._depot_de_ligne()
        return next((s["quantite"] for s in article["stocks"] if s["depot_id"] == did), 0.0)

    def _aucun_article(self):
        if self.article is not None:
            self.article = None
            self.lbl_article.config(text="Aucun article choisi")
            self.lbl_stock.config(text="", foreground="#35594b")

    def _choisir(self, a, garder=False, focus=True):
        self.article = a
        self.lbl_article.config(text=f"{a['reference']} — {a['designation']} {a['dimension']}".strip())
        if self.depot_ligne is not None:
            # la liste « Pris dans » montre le stock de l'article dans chaque emplacement
            actifs = [x for x in a["stocks"] if x["actif"]]
            paires = [(x["depot_id"], f"{x['code']} — {x['nom']}   ({fmt_qte(x['quantite'])} {a['unite']})") for x in actifs]
            choix = self._depot_de_ligne() if garder else self.depot.valeur()
            if self.genre == "sortie" and self._dispo(a, choix) <= 0:  # rien ici : on propose l'emplacement le mieux fourni
                mieux = max(actifs, key=lambda x: x["quantite"], default=None)
                if mieux and mieux["quantite"] > 0:
                    choix = mieux["depot_id"]
            self.depot_ligne.definir(paires, choix)
        unites = [(1.0, f"{a['unite_nom']} ({a['unite']})")]
        if a["colis_qte"]:
            unites.append((float(a["colis_qte"]), f"{a['colis_nom']} de {fmt_qte(a['colis_qte'])}"))
        self.unite.definir(unites, 1.0)
        if not garder:
            self.qte.set("")
            if self.e_prix is not None:
                self.prix.set(fmt_qte(a["prix_achat"]) if a["prix_achat"] else "")
        self._maj_info()
        if focus:
            self.e_qte.focus_set()
            self.e_qte.select_range(0, "end")

    def _maj_info(self):
        a = self.article
        if not a:
            return
        did = self._depot_de_ligne()
        dispo = self._dispo(a, did)
        nom = next((x["nom"] for x in a["stocks"] if x["depot_id"] == did), "")
        info = f"Dans « {nom} » : {fmt_qte(dispo)} {a['unite']}   ·   total tous emplacements : {fmt_qte(a['total'])} {a['unite']}"
        manque = self.genre != "entree" and dispo <= 0
        if manque:
            info = "RIEN EN STOCK DANS CET EMPLACEMENT — " + info
        if a["cump"] is not None:
            info += f"\nCoût moyen : {fmt(a['cump'])}   ·   dernier prix d'achat : {fmt(a['prix_achat'])}"
        deja = sum(l["quantite"] for l in self.lignes if l["article"]["id"] == a["id"] and l["depot_id"] == did)
        if deja:
            info += f"\nDéjà dans ce bon depuis cet emplacement : {fmt_qte(deja)} {a['unite']}"
        self.lbl_stock.config(text=info, foreground=theme.ROUGE if manque else "#35594b")

    @action
    def ajouter(self):
        a = self.article
        if not a:
            raise ValueError("Choisissez d'abord un article (recherche à gauche).")
        facteur = self.unite.valeur() or 1.0
        q = nombre_import(self.qte.get(), 0) * facteur
        if q <= 0:
            raise ValueError("Saisissez une quantité supérieure à zéro.")
        if not a["decimale"] and abs(q - round(q)) > 1e-9:
            raise ValueError(f"« {a['designation']} » se compte en {a['unite_nom'].lower()} : quantité entière obligatoire.")
        prix = 0.0
        if self.e_prix is not None and self.prix.get().strip():
            prix = nombre_import(self.prix.get(), 0) / facteur
            if prix < 0:
                raise ValueError("Le prix ne peut pas être négatif.")
        did = self._depot_de_ligne()
        if not did:
            raise ValueError("Choisissez l'emplacement de cette ligne.")
        if self.genre != "entree" and not self.base.stock_negatif_autorise():
            deja = sum(l["quantite"] for l in self.lignes if l["article"]["id"] == a["id"] and l["depot_id"] == did)
            dispo = self._dispo(a, did)
            if deja + q > dispo + 1e-9:
                emplacement = next((x["nom"] for x in a["stocks"] if x["depot_id"] == did), "")
                ailleurs = [f"{x['nom']} : {fmt_qte(x['quantite'])}" for x in a["stocks"] if x["actif"] and x["depot_id"] != did and x["quantite"] > 0]
                raise ValueError(f"Stock insuffisant pour « {a['designation']} {a['dimension']} » ({a['reference']}) : "
                                 f"{fmt_qte(dispo)} {a['unite']} disponible(s) dans « {emplacement} »"
                                 + (f", dont {fmt_qte(deja)} déjà dans ce bon." if deja else ".")
                                 + (f"\n\nDisponible ailleurs : {', '.join(ailleurs)}. Choisissez-le dans « Pris dans »." if ailleurs else ""))
        for l in self.lignes:
            if l["article"]["id"] == a["id"] and l["depot_id"] == did and abs(l["prix"] - prix) < 1e-9:
                l["quantite"] = round(l["quantite"] + q, 3)
                break
        else:
            self.lignes.append({"article": a, "quantite": round(q, 3), "prix": prix, "depot_id": did})
        self.article = None
        self.lbl_article.config(text="Aucun article choisi")
        self.lbl_stock.config(text="")
        self.qte.set("")
        self.prix.set("")
        self._afficher()
        self.selecteur.vider()

    def _code_depot(self, a, did):
        return next((f"{x['code']} — {x['nom']}" for x in a["stocks"] if x["depot_id"] == did), "")

    def _afficher(self):
        res = []
        for i, l in enumerate(self.lignes):
            a = l["article"]
            prix = l["prix"] if l["prix"] > 0 else (a["cump"] or 0)
            v = [a["reference"], f"{a['designation']} {a['dimension']}".strip()]
            if self.depot_ligne is not None:
                v.append(self._code_depot(a, l["depot_id"]))
            v += [fmt_qte(l["quantite"]), a["unite"]]
            if self.voir_prix:
                v += [fmt(prix), fmt(prix * l["quantite"])]
            tags = ()
            if self.genre != "entree":
                dispo = self._dispo(a, l["depot_id"])
                v.append(fmt_qte(dispo))
                if l["quantite"] > dispo + 1e-9:
                    tags = ("rupture",)
            res.append((i, v, tags))
        self.tableau.remplir(res, garder_selection=False)
        self._maj_total()
        self._sauver_brouillon()

    def _maj_total(self):
        n = len(self.lignes)
        texte = f"{n} ligne(s)"
        if self.voir_prix:
            total = sum((l["prix"] if l["prix"] > 0 else (l["article"]["cump"] or 0)) * l["quantite"] for l in self.lignes)
            texte += f"   ·   Valeur : {fmt(total)} {self.base.devise()}"
        self.total.config(text=texte)

    def retirer(self):
        i = self.tableau.selection_id()
        if i is not None and 0 <= i < len(self.lignes):
            del self.lignes[i]
            self._afficher()

    @action
    def modifier_ligne(self):
        i = self.tableau.selection_id()
        if i is None or not (0 <= i < len(self.lignes)):
            return
        l = self.lignes[i]
        champs = [("quantite", f"Quantité ({l['article']['unite']})", "nombre")]
        valeurs = {"quantite": fmt_qte(l["quantite"])}
        if self.e_prix is not None:
            champs.append(("prix", f"Prix d'achat par {l['article']['unite']}", "nombre"))
            valeurs["prix"] = fmt_qte(l["prix"]) if l["prix"] else ""

        def valider(v):
            q = nombre_import(v["quantite"], 0)
            if q <= 0:
                raise ValueError("Quantité invalide.")
            if not l["article"]["decimale"] and abs(q - round(q)) > 1e-9:
                raise ValueError("Quantité entière obligatoire pour cette unité.")
            return {"quantite": round(q, 3), "prix": nombre_import(v.get("prix"), 0) if "prix" in v else l["prix"]}

        r = demander(self, "Modifier la ligne", champs, valeurs, valider)
        if isinstance(r, dict):
            l.update(r)
            self._afficher()

    # -- enregistrement
    def fermer(self):
        if self.lignes:
            garder = messagebox.askyesnocancel("Bon non enregistré", "Ce bon n'est pas encore enregistré.\n\nOui : le garder en "
                                               "brouillon (il vous sera proposé à la prochaine ouverture).\nNon : l'abandonner.",
                                               parent=self)
            if garder is None:
                return
            if garder:
                self._sauver_brouillon()
            else:
                self.base.supprimer_brouillon(self.genre)
        self._brouillon_pret = False
        self.destroy()

    @action
    def enregistrer(self, imprimer=False):
        if not self.lignes:
            raise ValueError("Ajoutez au moins un article au bon.")
        lignes = [{"article_id": l["article"]["id"], "quantite": l["quantite"], "prix_unitaire": l["prix"], "depot_id": l["depot_id"]}
                  for l in self.lignes]
        fournisseur = self.fournisseur.valeur() if self.fournisseur is not None and self._fourn_visible else None
        bid = self.base.creer_bon(self.genre, self.motif.valeur(), self.depot.valeur(), lignes, date=self.date.get(),
                                  depot_dest_id=self.depot_dest.valeur() if self.depot_dest else None, fournisseur_id=fournisseur,
                                  tiers=self.tiers.get(), reference_externe=self.piece.get(), note=self.note.get())
        self.app.dernier_depot[self.genre] = self.depot.valeur()
        self._brouillon_pret = False
        self.base.supprimer_brouillon(self.genre)
        numero = self.base.bon(bid)["numero"]
        self.lignes = []
        self.destroy()
        if imprimer:
            ouvrir_bon(self.app, self.base, bid)
        else:
            self.app.notifier(f"Bon {numero} enregistré.")
        if self.apres:
            self.apres()


# ================================================================ inventaires
STATUTS_INV = {"en_cours": "En cours", "valide": "Validé", "abandonne": "Abandonné"}


class EcranInventaires(Ecran):
    titre = "Inventaires"
    sous_titre = ("1. Ouvrez un inventaire sur un emplacement (tout, ou une famille)  ·  2. Imprimez la fiche de comptage  ·  "
                  "3. Comptez et saisissez les quantités  ·  4. Le responsable contrôle les écarts et valide : le stock est ajusté.")

    def __init__(self, parent, app):
        super().__init__(parent, app)
        b = self.barre()
        self.bouton(b, "＋ Nouvel inventaire", self.nouveau, "inventaire.compter", "Accent.TButton")
        self.bouton(b, "Saisir le comptage", self.saisir, "inventaire.compter")
        self.bouton(b, "Fiche de comptage", self.fiche, "inventaire.compter")
        self.bouton(b, "Écarts (imprimer)", self.ecarts, "inventaire.valider")
        self.bouton(b, "Exporter les écarts", self.exporter, "inventaire.valider")
        self.bouton(b, "Abandonner", self.abandonner, "inventaire.valider", "Danger.TButton", cote="right")
        self.tableau = Tableau(self, [("num", "N°", 120, "w"), ("date", "Ouvert le", 90, "w"), ("emp", "Emplacement", 190, "w"),
                                      ("fam", "Famille", 170, "w"), ("av", "Comptés", 100, "e"), ("statut", "État", 90, "w"),
                                      ("par", "Ouvert par", 130, "w"), ("val", "Terminé par", 200, "w")], hauteur=12,
                               sur_double_clic=self.saisir)
        self.tableau.pack(fill="both", expand=True)
        self.actualiser()

    @action
    def actualiser(self):
        lignes = []
        for i in self.base.liste_inventaires():
            fin = f"{i['valide_par']} le {date_fr(i['valide_le'])}" if i["valide_le"] else ""
            lignes.append((i["id"], [i["numero"], date_fr(i["date"]), i["depot"], i["famille"] or "Toutes", f"{i['nb_comptes']} / {i['nb']}",
                                     STATUTS_INV[i["statut"]], i["utilisateur"], fin],
                           ("gras",) if i["statut"] == "en_cours" else (("annule",) if i["statut"] == "abandonne" else ())))
        self.tableau.remplir(lignes)

    @action
    def nouveau(self):
        rep = demander(self, "Nouvel inventaire", [
            ("info", "La quantité théorique de chaque article est relevée maintenant : commencez le comptage juste après. "
                     "Les ventes faites pendant le comptage sont prises en compte à la validation.", "info"),
            ("depot", "Emplacement à compter", "choix", choix_depots(self.base)),
            ("famille", "Famille (facultatif)", "choix", choix_familles(self.base, "— Toutes les familles —")),
            ("absents", "Compter aussi les articles absents de cet emplacement (pour retrouver de la marchandise "
                        "déposée sans bon). Sinon, seuls les articles qui y sont en stock sont sur la fiche.", "case"),
            ("note", "Note", "texte")], bouton="Ouvrir l'inventaire", valider=self._ouvrir)
        if rep:
            self.actualiser()
            self.tableau.selectionner(rep["inv"])
            texte = f"Inventaire ouvert : {rep['nb']} article(s) à compter dans « {rep['depot']} »."
            if rep["absents"] and not rep["avec_absents"]:
                texte += (f"\n\n{len(rep['absents'])} article(s) choisi(s) ne sont pas dans cet emplacement et ne sont pas sur la fiche :\n"
                          + self.base._texte_absents(rep["absents"], 6))
            texte += "\n\nImprimer la fiche de comptage maintenant ?"
            if messagebox.askyesno("Inventaire ouvert", texte, parent=self):
                self.fiche()

    def _ouvrir(self, v):
        prep = self.base.preparer_inventaire(v["depot"], v["famille"])
        inv = self.base.creer_inventaire(v["depot"], v["famille"], v["note"], bool(v.get("absents")))
        i = self.base.inventaire(inv)
        nb = len(self.base.lignes_inventaire(inv, avec_theorique=False))
        return {"inv": inv, "nb": nb, "depot": i["depot"], "absents": prep["absents"], "avec_absents": bool(v.get("absents"))}

    def _choisi(self):
        iid = self.tableau.selection_id()
        if not iid:
            raise ValueError("Choisissez d'abord un inventaire dans la liste.")
        return iid

    @action
    def saisir(self):
        SaisieInventaire(self, self._choisi())

    @action
    def fiche(self):
        iid = self._choisi()
        inv = self.base.inventaire(iid)
        lignes = self.base.lignes_inventaire(iid, avec_theorique=False)
        documents.ouvrir(inv["numero"] + "_fiche", documents.html_fiche_comptage(inv, lignes, self.entreprise(), self.nom_utilisateur()))

    def _rapport_ecarts(self, iid):
        inv = self.base.inventaire(iid)
        lignes = [l for l in self.base.lignes_inventaire(iid, avec_theorique=True) if l["compte"] is not None]
        r = self.base.resume_inventaire(iid)
        dev = self.base.devise()
        colonnes = [("Référence", "t"), ("Désignation", "t"), ("Dimension", "t"), ("Unité", "c"), ("Théorique", "q"), ("Compté", "q"),
                    ("Écart", "q"), ("Coût", "m"), (f"Valeur de l'écart ({dev})", "m")]
        data = [[l["reference"], l["designation"], l["dimension"], l["unite"], l["theorique"], l["compte"], l["ecart"], l["cout"],
                 l["valeur_ecart"]] for l in sorted(lignes, key=lambda x: (x["valeur_ecart"] or 0))]
        total = sum(l["valeur_ecart"] or 0 for l in lignes)
        resume = [("Articles comptés", f"{r['comptes']} / {r['nb']}"), ("Écarts", r["ecarts"]), ("Manquants", r["manquants"]),
                  ("Surplus", r["surplus"])]
        if r["valeur_manquants"] is not None:
            resume += [("Valeur des manquants", f"{fmt(r['valeur_manquants'])} {dev}"), ("Valeur des surplus", f"{fmt(r['valeur_surplus'])} {dev}")]
        return {"titre": "ÉCARTS D'INVENTAIRE", "sous_titre": f"{inv['numero']} · {inv['depot']} · {STATUTS_INV[inv['statut']]}"
                f" · ouvert le {date_fr(inv['date'])}", "colonnes": colonnes, "lignes": data,
                "totaux": ["Total"] + [None] * 7 + [total], "resume": resume, "paysage": True}

    @action
    def ecarts(self):
        sortir_rapport(self, self._rapport_ecarts(self._choisi()), "html")

    @action
    def exporter(self):
        sortir_rapport(self, self._rapport_ecarts(self._choisi()), "excel")

    @action
    def abandonner(self):
        iid = self._choisi()
        if messagebox.askyesno("Abandonner", "Abandonner cet inventaire ? Les comptages saisis seront ignorés et le stock ne changera pas.", parent=self):
            self.base.abandonner_inventaire(iid)
            self.actualiser()


class SaisieInventaire(tk.Toplevel):
    def __init__(self, ecran, inv_id):
        super().__init__(ecran)
        self.ecran, self.base, self.inv_id = ecran, ecran.base, inv_id
        self.inv = self.base.inventaire(inv_id)
        self.withdraw()
        self.title(f"Comptage — {self.inv['numero']} — {self.inv['depot']}")
        self.configure(background=theme.BLEU_PALE)
        self.transient(ecran.winfo_toplevel())
        self.valider_ok = self.base.a_droit("inventaire.valider")
        self.voir_prix = self.base.a_droit("prix.voir")
        c = ttk.Frame(self, padding=14)
        c.pack(fill="both", expand=True)
        ttk.Label(c, text=f"Inventaire {self.inv['numero']} — {self.inv['depot']}" + (f" — {self.inv['famille']}" if self.inv["famille"] else ""),
                  style="Titre.TLabel").pack(anchor="w")
        f = ttk.Frame(c)
        f.pack(fill="x", pady=(6, 6))
        ttk.Label(f, text="Rechercher / scanner").pack(side="left")
        self.recherche = tk.StringVar()
        self.e_rech = ttk.Entry(f, textvariable=self.recherche, width=30)
        self.e_rech.pack(side="left", padx=(6, 12))
        self.e_rech.bind("<Return>", self._scanner)
        self._apres = None
        self.recherche.trace_add("write", lambda *a: self._planifier())
        filtres = [("", "Tous les articles"), ("a_compter", "Restant à compter"), ("comptes", "Déjà comptés")]
        if self.valider_ok:
            filtres.append(("ecarts", "Avec un écart"))
        self.filtre = Choix(f, filtres, "", largeur=20, sur_changement=self.actualiser)
        self.filtre.pack(side="left")
        self.resume = ttk.Label(f, style="Info.TLabel")
        self.resume.pack(side="right")
        cols = [("ref", "Référence", 110, "w"), ("des", "Désignation", 280, "w"), ("dim", "Dimension", 110, "w"), ("u", "Unité", 60, "center")]
        if self.valider_ok:
            cols += [("th", "Théorique", 90, "e")]
        cols += [("cpt", "Compté", 90, "e")]
        if self.valider_ok:
            cols += [("ec", "Écart", 80, "e")]
            if self.voir_prix:
                cols += [("vec", "Valeur écart", 110, "e")]
        cols += [("par", "Compté par", 120, "w")]
        self.tableau = Tableau(c, cols, hauteur=10, sur_selection=self._selection)
        b = ttk.Frame(c)
        b.pack(fill="x", pady=(8, 0), side="bottom")
        s = ttk.LabelFrame(c, text=" Saisie ", padding=8)
        s.pack(fill="x", pady=(8, 0), side="bottom")
        self.tableau.pack(fill="both", expand=True)
        self.lbl = ttk.Label(s, text="Choisissez un article dans la liste (ou scannez-le).", font=(theme.POLICE, 11, "bold"), foreground=theme.MARINE)
        self.lbl.pack(side="left")
        ttk.Button(s, text="Effacer le comptage", command=self.effacer).pack(side="right")
        ttk.Button(s, text="Enregistrer  ⏎", style="Accent.TButton", command=self.enregistrer).pack(side="right", padx=6)
        self.qte = tk.StringVar()
        self.e_qte = ttk.Entry(s, textvariable=self.qte, width=12, font=(theme.POLICE, 12, "bold"), justify="right")
        self.e_qte.pack(side="right")
        self.e_qte.bind("<Return>", lambda e: self.enregistrer())
        ttk.Label(s, text="Quantité comptée").pack(side="right", padx=6)
        ttk.Button(b, text="Fermer", command=self.destroy).pack(side="right")
        if self.valider_ok and self.inv["statut"] == "en_cours":
            ttk.Button(b, text="✔ Valider l'inventaire…", style="Accent.TButton", command=self.valider).pack(side="right", padx=6)
        ttk.Button(b, text="Fiche de comptage", command=self.ecran.fiche).pack(side="left")
        self.lignes = []
        self.bind("<Escape>", lambda e: self.destroy())
        self.actualiser()
        centrer(self, ecran.winfo_toplevel(), px(1150), px(720))
        self.deiconify()
        self.after(100, self.e_rech.focus_set)

    def _planifier(self):
        if self._apres:
            self.after_cancel(self._apres)
        self._apres = self.after(250, self.actualiser)

    @action
    def actualiser(self):
        self._apres = None
        self.lignes = self.base.lignes_inventaire(self.inv_id, self.recherche.get(), self.filtre.valeur())
        res = []
        for l in self.lignes:
            v = [l["reference"], l["designation"], l["dimension"], l["unite"]]
            if self.valider_ok:
                v.append(fmt_qte(l["theorique"]))
            v.append("" if l["compte"] is None else fmt_qte(l["compte"]))
            tags = ()
            if self.valider_ok:
                v.append("" if l["ecart"] is None else (("+" if l["ecart"] > 0 else "") + fmt_qte(l["ecart"])))
                if self.voir_prix:
                    v.append("" if l["valeur_ecart"] is None else fmt(l["valeur_ecart"]))
                if l["ecart"] is not None and abs(l["ecart"]) > 1e-9:
                    tags = ("rupture",) if l["ecart"] < 0 else ("positif",)
            v.append(l["compte_par"])
            res.append((l["article_id"], v, tags))
        self.tableau.remplir(res)
        tous = self.base.lignes_inventaire(self.inv_id, avec_theorique=False)
        faits = sum(1 for l in tous if l["compte"] is not None)
        self.resume.config(text=f"Comptés : {faits} / {len(tous)} — {STATUTS_INV[self.inv['statut']]}")

    def _selection(self):
        aid = self.tableau.selection_id()
        l = next((x for x in self.lignes if x["article_id"] == aid), None)
        if l:
            self.lbl.config(text=f"{l['reference']} — {l['designation']} {l['dimension']} ({l['unite']})".strip())
            self.qte.set("" if l["compte"] is None else fmt_qte(l["compte"]))

    @action
    def _scanner(self, _e=None):
        code = self.recherche.get().strip()
        if not code:
            return "break"
        try:
            a = self.base.trouver_article(code)
        except ValueError:
            a = None
        if a and not any(l["article_id"] == a["id"] for l in self.base.lignes_inventaire(self.inv_id, avec_theorique=False)):
            # article connu mais pas sur la fiche : selon le stock, il n'est pas dans cet emplacement
            nom = f"{a['reference']} — {a['designation']} {a['dimension']}".strip()
            if self.inv["statut"] != "en_cours" or not messagebox.askyesno(
                    "Article absent de cet emplacement",
                    f"« {nom} » n'est pas sur la fiche : selon le stock, il n'est pas dans « {self.inv['depot']} ».\n\n"
                    f"Il se trouve dans : {self.base.ou_se_trouve(a['id'])}.\n\n"
                    f"Est-il VRAIMENT ici, physiquement ? Oui = l'ajouter au comptage de « {self.inv['depot']} ».",
                    icon="warning", default="no", parent=self):
                self.recherche.set("")
                self.e_rech.focus_set()
                return "break"
            self.base.ajouter_a_inventaire(self.inv_id, a["id"])
        if a:
            self.recherche.set("")
            self.actualiser()
            self.tableau.selectionner(a["id"])
            self._selection()
        else:
            self.actualiser()  # recherche par nom : on prend le premier article trouvé, s'il y en a un
            if not self.lignes:
                raise ValueError(f"Aucun article de cette fiche ne correspond à « {code} ».")
            self.tableau.selectionner(self.lignes[0]["article_id"])
            self._selection()
        self.e_qte.focus_set()
        self.e_qte.select_range(0, "end")
        return "break"

    @action
    def enregistrer(self):
        aid = self.tableau.selection_id()
        if not aid:
            raise ValueError("Choisissez d'abord un article dans la liste.")
        if not self.qte.get().strip():
            raise ValueError("Saisissez la quantité comptée (0 si l'article est absent).")
        self.base.saisir_comptage(self.inv_id, aid, self.qte.get())
        ids = [l["article_id"] for l in self.lignes]
        suivant = ids[ids.index(aid) + 1] if aid in ids and ids.index(aid) + 1 < len(ids) else None
        self.actualiser()
        if suivant and self.tableau.tree.exists(str(suivant)):
            self.tableau.selectionner(suivant)
            self._selection()
        self.e_qte.focus_set()
        self.e_qte.select_range(0, "end")

    @action
    def effacer(self):
        aid = self.tableau.selection_id()
        if aid:
            self.base.saisir_comptage(self.inv_id, aid, None)
            self.qte.set("")
            self.actualiser()

    @action
    def valider(self):
        r = self.base.resume_inventaire(self.inv_id)
        dev = self.base.devise()
        texte = (f"Articles comptés : {r['comptes']} sur {r['nb']}\nÉcarts : {r['ecarts']} (manquants : {r['manquants']}, surplus : {r['surplus']})")
        if r["valeur_manquants"] is not None:
            texte += f"\nValeur des manquants : {fmt(r['valeur_manquants'])} {dev}\nValeur des surplus : {fmt(r['valeur_surplus'])} {dev}"
        texte += "\n\nLe stock de l'emplacement sera ajusté par un bon d'ajustement. Cette opération est définitive."
        champs = [("info", texte, "info")]
        if r["a_compter"]:
            champs.append(("zero", f"Considérer les {r['a_compter']} article(s) non compté(s) comme ABSENTS (stock mis à 0). "
                                   "Sinon, leur stock ne change pas.", "case"))
        rep = demander(self, "Valider l'inventaire", champs, bouton="Valider et ajuster le stock",
                       valider=lambda v: {"bon": self.base.valider_inventaire(self.inv_id, bool(v.get("zero")))})
        if rep:
            self.destroy()
            self.ecran.actualiser()
            bon = rep.get("bon") if isinstance(rep, dict) else None
            if bon and messagebox.askyesno("Inventaire validé", "Inventaire validé, stock ajusté.\nImprimer le bon d'ajustement ?", parent=self.ecran):
                ouvrir_bon(self.ecran, self.base, bon)
            elif not bon:
                messagebox.showinfo("Inventaire validé", "Inventaire validé : aucun écart, le stock n'a pas changé.", parent=self.ecran)


# ================================================================ rapports
def _cellule_html(v, genre):
    if v is None or v == "":
        return ""
    if genre == "q":
        return fmt_qte(v) if isinstance(v, (int, float)) else v
    if genre == "m":
        return fmt(v) if isinstance(v, (int, float)) else v
    return v


def sortir_rapport(parent, r, mode):
    """r : {titre, sous_titre, colonnes [(libellé, 't'|'q'|'m'|'c')], lignes, totaux?, resume?, paysage?, note?}.
    Les lignes de la forme ('groupe', libellé) sont des intertitres."""
    base = parent.base if hasattr(parent, "base") else parent.app.base
    entreprise = base.parametres()
    if mode == "html":
        colonnes = [(l, "d" if g in ("q", "m") else ("c" if g == "c" else "g")) for l, g in r["colonnes"]]
        lignes = []
        for l in r["lignes"]:
            if isinstance(l, tuple) and l and l[0] == "groupe":
                lignes.append(l)
            else:
                lignes.append([_cellule_html(v, g) for v, (_lib, g) in zip(l, r["colonnes"])])
        totaux = [_cellule_html(v, g) for v, (_l, g) in zip(r["totaux"], r["colonnes"])] if r.get("totaux") else None
        html = documents.html_tableau(r["titre"], colonnes, lignes, entreprise, base.user["nom"] if base.user else "",
                                      r.get("sous_titre", ""), totaux, r.get("resume"), r.get("paysage", False), r.get("note", ""))
        documents.ouvrir(r["titre"], html)
    else:
        formats = {i: ("quantite" if g == "q" else ("montant" if g == "m" else "texte")) for i, (_l, g) in enumerate(r["colonnes"])}
        lignes = []
        for l in r["lignes"]:
            if isinstance(l, tuple) and l and l[0] == "groupe":
                lignes.append([l[1]] + [None] * (len(r["colonnes"]) - 1))
            else:
                lignes.append(list(l))
        if r.get("totaux"):
            lignes.append(list(r["totaux"]))
        titres = [entreprise.get("nom") or "", f"{r['titre'].capitalize()} — {r.get('sous_titre', '')}".replace("<b>", "").replace("</b>", "")]
        exporter_excel(parent, r["titre"].capitalize(), {"nom": r["titre"].capitalize()[:31], "titres": titres,
                                                         "entetes": [l for l, _g in r["colonnes"]], "lignes": lignes, "formats": formats})


RAPPORTS = [
    ("etat", "État du stock valorisé", "Quantités, coût moyen et valeur de chaque article, pour un emplacement ou pour tout le stock.",
     ("depot", "famille", "en_stock")),
    ("croise", "Stock par magasin et dépôt", "Tableau croisé : une colonne par emplacement (idéal pour répartir la marchandise).",
     ("famille",)),
    ("date", "Stock à une date", "Quantités en stock à la fin d'une journée passée (d'après l'historique).", ("date", "depot", "famille")),
    ("mouvements", "Mouvements de la période", "Toutes les lignes des bons (entrées, sorties, transferts, ajustements).",
     ("periode", "depot", "genre")),
    ("sorties", "Sorties par article", "Ce qui sort le plus (quantités et valeurs) : ventes, livraisons, casse…", ("periode", "depot", "motif")),
    ("achats", "Achats par fournisseur", "Montant des réceptions fournisseurs sur la période.", ("periode",)),
    ("dormants", "Articles dormants", "Articles en stock qui ne sont pas sortis depuis longtemps (argent immobilisé).", ("jours", "depot")),
    ("commander", "Articles à commander", "Sous le minimum ou en rupture alors qu'ils se vendent, avec une quantité suggérée.", ()),
    ("emplacements", "Valeur par emplacement", "Nombre d'articles et valeur du stock de chaque magasin et dépôt.", ()),
]


def construire_rapport(base, cle, p):
    dev = base.devise()
    nom_depot = p.get("depot_lib") or "Tous les emplacements"
    # un rapport filtré doit le DIRE : la famille choisie est rappelée en tête du rapport
    famille = f"Famille : {p.get('famille_lib') or 'choisie'}" if p.get("famille") else "Toutes les familles"
    if cle == "etat":
        lignes = base.liste_articles(famille_id=p.get("famille"), depot_id=p.get("depot"), filtre="en_stock" if p.get("en_stock") else "")
        data = [[a["reference"], a["designation"], a["dimension"], a["famille"], a["unite"], a["quantite"], a["seuil"] or None,
                 a["cump"], a["valeur"], "Rupture" if a["statut"] == "rupture" else ("Alerte" if a["statut"] == "alerte" else "")] for a in lignes]
        total = sum(a["valeur"] or 0 for a in lignes)
        return {"titre": "ÉTAT DU STOCK VALORISÉ", "sous_titre": f"{nom_depot} · {famille}"
                + (" · articles en stock seulement" if p.get("en_stock") else "") + f" · au {datetime.date.today():%d/%m/%Y}",
                "colonnes": [("Référence", "t"), ("Désignation", "t"), ("Dimension", "t"), ("Famille", "t"), ("Unité", "c"),
                             ("Quantité", "q"), ("Minimum", "q"), ("Coût moyen", "m"), (f"Valeur ({dev})", "m"), ("État", "c")],
                "lignes": data, "totaux": [f"{len(data)} article(s)"] + [None] * 7 + [total, None], "paysage": True}
    if cle == "croise":
        r = base.stock_par_emplacement(famille_id=p.get("famille"))
        cols = [("Référence", "t"), ("Désignation", "t"), ("Unité", "c")] + [(d["code"], "q") for d in r["depots"]] + \
               [("Total", "q"), (f"Valeur ({dev})", "m")]
        data = [[a["reference"], f"{a['designation']} {a['dimension']}".strip(), a["unite"]] + [q or None for q in a["par_depot"]] +
                [a["total"], a["valeur"]] for a in r["lignes"]]
        legende = " · ".join(f"{d['code']} = {d['nom']}" for d in r["depots"])
        # ce que contient chaque magasin et dépôt : nombre d'articles et valeur
        resume = []
        for i, d in enumerate(r["depots"]):
            presents = [a for a in r["lignes"] if abs(a["par_depot"][i]) > 1e-9]
            if base.a_droit("prix.voir"):
                valeur = sum(max(a["par_depot"][i], 0) * (a["cump"] or 0) for a in presents)
                resume.append((f"{d['code']} — {d['nom']} · {len(presents)} article(s)", f"{fmt(valeur)} {dev}"))
            else:
                resume.append((f"{d['code']} — {d['nom']}", f"{len(presents)} article(s)"))
        return {"titre": "STOCK PAR MAGASIN ET DÉPÔT",
                "sous_titre": f"{famille} · {len(r['depots'])} emplacement(s) · au {datetime.date.today():%d/%m/%Y}",
                "colonnes": cols, "lignes": data, "resume": resume,
                "totaux": [f"{len(data)} article(s)"] + [None] * (len(cols) - 2) + [sum(a["valeur"] or 0 for a in r["lignes"])],
                "paysage": True, "note": legende}
    if cle == "date":
        d = date_iso(p["date"])
        lignes = base.stock_a_date(d, p.get("depot"), p.get("famille"))
        data = [[a["reference"], a["designation"], a["dimension"], a["unite"], a["quantite"], a["cump"], a["valeur"]] for a in lignes]
        return {"titre": "STOCK À UNE DATE", "sous_titre": f"{nom_depot} · {famille} · fin de journée du {date_fr(d)}",
                "colonnes": [("Référence", "t"), ("Désignation", "t"), ("Dimension", "t"), ("Unité", "c"), ("Quantité", "q"),
                             ("Coût moyen actuel", "m"), (f"Valeur ({dev})", "m")],
                "lignes": data, "totaux": [f"{len(data)} article(s)", None, None, None, None, None, sum(a["valeur"] or 0 for a in lignes)],
                "note": "Valeur calculée au coût moyen d'aujourd'hui."}
    if cle == "mouvements":
        debut, fin = p["periode"]
        lignes = base.rapport_mouvements(debut, fin, p.get("depot"), p.get("genre"))
        data = [[date_fr(l["date"]), l["numero"], GENRES[l["genre"]], l["motif_libelle"],
                 l["depot"] + (f" → {l['depot_dest']}" if l["depot_dest"] else ""), l["fournisseur"] or l["tiers"] or "",
                 l["reference"], f"{l['designation']} {l['dimension']}".strip(), l["quantite"], l["unite"], l["prix_unitaire"], l["montant"],
                 l["utilisateur"]] for l in lignes]
        return {"titre": "MOUVEMENTS DE STOCK", "sous_titre": f"{nom_depot} · du {date_fr(debut)} au {date_fr(fin)}",
                "colonnes": [("Date", "t"), ("N°", "t"), ("Type", "t"), ("Motif", "t"), ("Emplacement", "t"), ("Fournisseur / client", "t"),
                             ("Référence", "t"), ("Désignation", "t"), ("Quantité", "q"), ("Unité", "c"), ("Prix / coût", "m"),
                             ("Montant", "m"), ("Saisi par", "t")], "lignes": data, "paysage": True}
    if cle == "sorties":
        debut, fin = p["periode"]
        lignes = base.rapport_sorties_par_article(debut, fin, p.get("depot"), p.get("motif"))
        data = [[a["reference"], a["designation"], a["dimension"], a["unite"], a["nb_bons"], a["quantite"], a["valeur"], a["valeur_vente"]]
                for a in lignes]
        return {"titre": "SORTIES PAR ARTICLE", "sous_titre": f"{nom_depot} · du {date_fr(debut)} au {date_fr(fin)}",
                "colonnes": [("Référence", "t"), ("Désignation", "t"), ("Dimension", "t"), ("Unité", "c"), ("Bons", "q"), ("Quantité", "q"),
                             (f"Valeur au coût ({dev})", "m"), (f"Valeur au prix de vente ({dev})", "m")], "lignes": data,
                "totaux": [f"{len(data)} article(s)", None, None, None, None, None, sum(a["valeur"] or 0 for a in lignes),
                           sum(a["valeur_vente"] or 0 for a in lignes)]}
    if cle == "achats":
        debut, fin = p["periode"]
        lignes = base.rapport_entrees_par_fournisseur(debut, fin)
        return {"titre": "ACHATS PAR FOURNISSEUR", "sous_titre": f"du {date_fr(debut)} au {date_fr(fin)}",
                "colonnes": [("Fournisseur", "t"), ("Bons de réception", "q"), (f"Montant ({dev})", "m"), ("Dernière réception", "t")],
                "lignes": [[l["fournisseur"], l["nb_bons"], l["valeur"], date_fr(l["derniere"])] for l in lignes],
                "totaux": ["Total", sum(l["nb_bons"] for l in lignes), sum(l["valeur"] or 0 for l in lignes), None]}
    if cle == "dormants":
        jours = int(nombre_import(p.get("jours"), 90) or 90)
        lignes = base.articles_dormants(jours, p.get("depot"))
        data = [[a["reference"], a["designation"], a["dimension"], a["unite"], a["quantite"], a["valeur"],
                 date_fr(a["derniere_sortie"]) if a["derniere_sortie"] else "jamais", a["jours"]] for a in lignes]
        return {"titre": "ARTICLES DORMANTS", "sous_titre": f"{nom_depot} · sans sortie depuis plus de {jours} jours",
                "colonnes": [("Référence", "t"), ("Désignation", "t"), ("Dimension", "t"), ("Unité", "c"), ("En stock", "q"),
                             (f"Valeur ({dev})", "m"), ("Dernière sortie", "c"), ("Jours", "q")], "lignes": data,
                "totaux": [f"{len(data)} article(s)", None, None, None, None, sum(a["valeur"] or 0 for a in lignes), None, None]}
    if cle == "commander":
        lignes = base.reapprovisionnement()
        data, fournisseur = [], None
        for a in lignes:
            if a["fournisseur"] != fournisseur:
                fournisseur = a["fournisseur"]
                data.append(("groupe", fournisseur))
            data.append([a["reference"], f"{a['designation']} {a['dimension']}".strip(), a["unite"], a["total"], a["seuil"] or None,
                         a["conso_mensuelle"] or None, a["suggestion"], a["valeur_suggestion"]])
        return {"titre": "ARTICLES À COMMANDER", "sous_titre": f"au {datetime.date.today():%d/%m/%Y}",
                "colonnes": [("Référence", "t"), ("Désignation", "t"), ("Unité", "c"), ("Stock total", "q"), ("Minimum", "q"),
                             ("Sorties / mois", "q"), ("À commander", "q"), (f"Estimation ({dev})", "m")], "lignes": data,
                "totaux": [f"{len(lignes)} article(s)", None, None, None, None, None, None, sum(a["valeur_suggestion"] or 0 for a in lignes)],
                "note": "Quantité suggérée : de quoi tenir un mois de sorties (moyenne des 90 derniers jours) et au moins le double "
                        "du minimum, moins le stock actuel, arrondie au colis. À ajuster selon vos délais de livraison."}
    if cle == "emplacements":
        t = base.tableau_de_bord()
        return {"titre": "VALEUR PAR EMPLACEMENT", "sous_titre": f"au {datetime.date.today():%d/%m/%Y}",
                "colonnes": [("Code", "t"), ("Emplacement", "t"), ("Type", "t"), ("Articles en stock", "q"), (f"Valeur ({dev})", "m")],
                "lignes": [[d["code"], d["nom"], GENRES_DEPOT[d["genre"]], d["nb_articles"], d["valeur"]] for d in t["par_depot"]],
                "totaux": ["Total", None, None, None, sum(d["valeur"] or 0 for d in t["par_depot"])]}
    raise ValueError("Rapport inconnu.")


class EcranRapports(Ecran):
    titre = "Rapports"
    sous_titre = "Choisissez un rapport et ses critères, puis affichez-le (impression ou PDF) ou exportez-le vers Excel."

    def __init__(self, parent, app):
        super().__init__(parent, app)
        corps = ttk.Frame(self)
        corps.pack(fill="both", expand=True)
        g = ttk.LabelFrame(corps, text=" Rapports ", padding=8)
        g.pack(side="left", fill="y", padx=(0, 12))
        self.choix = tk.StringVar(value=RAPPORTS[0][0])
        for cle, nom, desc, _p in RAPPORTS:
            ttk.Radiobutton(g, text=nom, value=cle, variable=self.choix, command=self._parametres).pack(anchor="w", pady=3)
        self.d = ttk.LabelFrame(corps, text=" Critères ", padding=12)
        self.d.pack(side="left", fill="both", expand=True)
        self.desc = ttk.Label(self.d, wraplength=px(520), justify="left", style="Info.TLabel")
        self.desc.grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 10))
        du, au = debut_mois(), datetime.date.today().strftime("%d/%m/%Y")
        self.w = {}
        self.v_du, self.v_au = tk.StringVar(value=du), tk.StringVar(value=au)
        self.v_date = tk.StringVar(value=datetime.date.today().strftime("%d/%m/%Y"))
        self.v_jours = tk.StringVar(value=self.base.parametres().get("jours_dormant", "90"))
        self.v_en_stock = tk.BooleanVar(value=True)
        lignes = [
            ("periode", "Période du", lambda f: self._periode(f)),
            ("date", "Date", lambda f: ttk.Entry(f, textvariable=self.v_date, width=12)),
            ("depot", "Emplacement", lambda f: Choix(f, choix_depots(self.base, avec_tous=True, actifs=False), largeur=30)),
            ("famille", "Famille", lambda f: Choix(f, choix_familles(self.base, TOUS), largeur=30)),
            ("genre", "Type de bon", lambda f: Choix(f, [(None, TOUS)] + list(GENRES.items()), largeur=30)),
            ("motif", "Motif de sortie", lambda f: Choix(f, [(None, TOUS)] + list(MOTIFS["sortie"].items()), largeur=30)),
            ("jours", "Sans sortie depuis (jours)", lambda f: ttk.Entry(f, textvariable=self.v_jours, width=8)),
            ("en_stock", "", lambda f: ttk.Checkbutton(f, text="Seulement les articles en stock", variable=self.v_en_stock)),
        ]
        for i, (cle, lib, fabrique) in enumerate(lignes, start=1):
            l = ttk.Label(self.d, text=lib)
            w = fabrique(self.d)
            self.w[cle] = (l, w, i)
        b = ttk.Frame(self.d)
        b.grid(row=20, column=0, columnspan=4, sticky="w", pady=(16, 0))
        ttk.Button(b, text="Afficher / imprimer", style="Accent.TButton", command=lambda: self.sortir("html")).pack(side="left")
        ttk.Button(b, text="Exporter vers Excel", command=lambda: self.sortir("excel")).pack(side="left", padx=8)
        self._parametres()

    def _periode(self, parent):
        f = ttk.Frame(parent)
        ttk.Entry(f, textvariable=self.v_du, width=12).pack(side="left")
        ttk.Label(f, text="  au  ").pack(side="left")
        ttk.Entry(f, textvariable=self.v_au, width=12).pack(side="left")
        return f

    def _parametres(self):
        cle = self.choix.get()
        _c, nom, desc, params = next(r for r in RAPPORTS if r[0] == cle)
        self.desc.config(text=f"{nom} — {desc}")
        for k, (l, w, i) in self.w.items():
            if k in params:
                l.grid(row=i, column=0, sticky="w", pady=4, padx=(0, 10))
                w.grid(row=i, column=1, sticky="w", pady=4)
            else:
                l.grid_remove()
                w.grid_remove()

    @action
    def sortir(self, mode):
        cle = self.choix.get()
        params = next(r for r in RAPPORTS if r[0] == cle)[3]
        p = {}
        if "periode" in params:
            p["periode"] = lire_periode(self.v_du.get(), self.v_au.get())
        if "date" in params:
            p["date"] = self.v_date.get()
        for k in ("depot", "famille", "genre", "motif"):
            if k in params:
                p[k] = self.w[k][1].valeur()
        if p.get("depot"):
            p["depot_lib"] = self.w["depot"][1].get()
        if p.get("famille"):
            p["famille_lib"] = self.w["famille"][1].get().strip()
        if "jours" in params:
            p["jours"] = self.v_jours.get()
        if "en_stock" in params:
            p["en_stock"] = self.v_en_stock.get()
        sortir_rapport(self, construire_rapport(self.base, cle, p), mode)


# ================================================================ alertes
class EcranAlertes(Ecran):
    titre = "Alertes et commandes"
    sous_titre = "Articles à commander (regroupés par fournisseur), ruptures et articles qui dorment en stock."

    def __init__(self, parent, app):
        super().__init__(parent, app)
        b = self.barre()
        ttk.Button(b, text="⟳ Actualiser", command=self.actualiser).pack(side="left")
        ttk.Button(b, text="Imprimer l'onglet", command=lambda: self.sortir("html")).pack(side="right")
        ttk.Button(b, text="Exporter Excel", command=lambda: self.sortir("excel")).pack(side="right", padx=6)
        self.onglets = ttk.Notebook(self)
        self.onglets.pack(fill="both", expand=True)
        self.t_cmd = Tableau(self.onglets, [("four", "Fournisseur", 170, "w"), ("ref", "Référence", 110, "w"), ("des", "Désignation", 260, "w"),
                                            ("u", "Unité", 60, "center"), ("tot", "Stock total", 90, "e"), ("min", "Minimum", 80, "e"),
                                            ("conso", "Sorties / mois", 100, "e"), ("cmd", "À commander", 100, "e"),
                                            ("val", "Estimation", 110, "e")], hauteur=12)
        self.t_rup = Tableau(self.onglets, [("ref", "Référence", 110, "w"), ("des", "Désignation", 280, "w"), ("fam", "Famille", 200, "w"),
                                            ("u", "Unité", 60, "center"), ("tot", "Stock total", 90, "e"), ("min", "Minimum", 80, "e"),
                                            ("four", "Fournisseur", 170, "w")], hauteur=12)
        self.t_dor = Tableau(self.onglets, [("ref", "Référence", 110, "w"), ("des", "Désignation", 280, "w"), ("q", "En stock", 90, "e"),
                                            ("u", "Unité", 60, "center"), ("val", "Valeur", 110, "e"), ("der", "Dernière sortie", 110, "center"),
                                            ("j", "Jours", 70, "e")], hauteur=12)
        self.onglets.add(self.t_cmd, text="  À commander  ")
        self.onglets.add(self.t_rup, text="  En alerte / rupture  ")
        self.onglets.add(self.t_dor, text="  Dormants  ")
        self.actualiser()

    @action
    def actualiser(self):
        cmd = self.base.reapprovisionnement()
        self.t_cmd.remplir([(a["id"], [a["fournisseur"], a["reference"], f"{a['designation']} {a['dimension']}".strip(), a["unite"],
                                       fmt_qte(a["total"]), fmt_qte(a["seuil"]) if a["seuil"] else "",
                                       fmt_qte(a["conso_mensuelle"]) if a["conso_mensuelle"] else "", fmt_qte(a["suggestion"]),
                                       "" if a["valeur_suggestion"] is None else fmt(a["valeur_suggestion"])],
                             ("rupture",) if a["total"] <= 0 else ("alerte",)) for a in cmd])
        rup = [a for a in self.base.liste_articles(filtre="alerte") if a["seuil"] or a["total"] < 0]
        self.t_rup.remplir([(a["id"], [a["reference"], f"{a['designation']} {a['dimension']}".strip(), a["famille"], a["unite"],
                                       fmt_qte(a["total"]), fmt_qte(a["seuil"]) if a["seuil"] else "", a["fournisseur"] or ""],
                             ("rupture",) if a["total"] <= 0 else ("alerte",)) for a in rup])
        dor = self.base.articles_dormants()
        self.t_dor.remplir([(a["id"], [a["reference"], f"{a['designation']} {a['dimension']}".strip(), fmt_qte(a["quantite"]), a["unite"],
                                       "" if a["valeur"] is None else fmt(a["valeur"]),
                                       date_fr(a["derniere_sortie"]) if a["derniere_sortie"] else "jamais", a["jours"] or ""], ())
                            for a in dor])
        self.onglets.tab(0, text=f"  À commander ({len(cmd)})  ")
        self.onglets.tab(1, text=f"  En alerte / rupture ({len(rup)})  ")
        self.onglets.tab(2, text=f"  Dormants ({len(dor)})  ")

    @action
    def sortir(self, mode):
        i = self.onglets.index("current")
        if i == 0:
            r = construire_rapport(self.base, "commander", {})
        elif i == 2:
            r = construire_rapport(self.base, "dormants", {"jours": self.base.parametres().get("jours_dormant", "90")})
        else:
            rup = [a for a in self.base.liste_articles(filtre="alerte") if a["seuil"] or a["total"] < 0]
            r = {"titre": "ARTICLES EN ALERTE ET EN RUPTURE", "sous_titre": f"au {datetime.date.today():%d/%m/%Y}",
                 "colonnes": [("Référence", "t"), ("Désignation", "t"), ("Famille", "t"), ("Unité", "c"), ("Stock total", "q"),
                              ("Minimum", "q"), ("Fournisseur", "t")],
                 "lignes": [[a["reference"], f"{a['designation']} {a['dimension']}".strip(), a["famille"], a["unite"], a["total"],
                             a["seuil"] or None, a["fournisseur"] or ""] for a in rup]}
        sortir_rapport(self, r, mode)


# ================================================================ fournisseurs
class EcranFournisseurs(Ecran):
    titre = "Fournisseurs"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        f = self.barre()
        ttk.Label(f, text="Rechercher").pack(side="left")
        self.recherche = tk.StringVar()
        e = ttk.Entry(f, textvariable=self.recherche, width=30)
        e.pack(side="left", padx=6)
        self.recherche.trace_add("write", lambda *a: self.actualiser())
        self.inactifs = tk.BooleanVar()
        ttk.Checkbutton(f, text="Afficher les inactifs", variable=self.inactifs, command=self.actualiser).pack(side="left", padx=10)
        b = self.barre()
        self.bouton(b, "＋ Nouveau fournisseur", self.nouveau, "fournisseurs.ecrire", "Accent.TButton")
        self.bouton(b, "Modifier", self.modifier, "fournisseurs.ecrire")
        self.bouton(b, "Désactiver / réactiver", self.basculer, "fournisseurs.ecrire")
        self.bouton(b, "Exporter Excel", self.exporter, "rapports.voir", cote="right")
        self.bouton(b, "Modèle Excel", lambda: proposer_modele(self, "fournisseur"), "import.faire", cote="right")
        self.bouton(b, "Importer Excel", self.importer, "import.faire", cote="right")
        self.tableau = Tableau(self, [("nom", "Nom", 230, "w"), ("tel", "Téléphone", 150, "w"), ("mail", "E-mail", 190, "w"),
                                      ("adr", "Adresse", 220, "w"), ("ifu", "IFU", 120, "w"), ("note", "Note", 200, "w")], hauteur=12,
                               sur_double_clic=self.modifier)
        self.tableau.pack(fill="both", expand=True)
        self.actualiser()

    CHAMPS = [("nom", "Nom *", "texte"), ("telephone", "Téléphone", "texte"), ("email", "E-mail", "texte"), ("adresse", "Adresse", "texte"),
              ("ifu", "IFU", "texte"), ("note", "Note", "zone")]

    @action
    def actualiser(self):
        self.liste = self.base.liste_fournisseurs(self.recherche.get(), not self.inactifs.get())
        self.tableau.remplir([(f["id"], [f["nom"], f["telephone"], f["email"], f["adresse"], f["ifu"], f["note"]],
                               () if f["actif"] else ("inactif",)) for f in self.liste])

    @action
    def nouveau(self):
        if demander(self, "Nouveau fournisseur", self.CHAMPS, valider=lambda v: self.base.ajouter_fournisseur(**v)):
            self.actualiser()

    @action
    def modifier(self):
        fid = self.tableau.selection_id()
        if not fid or not self.base.a_droit("fournisseurs.ecrire"):
            return
        f = next(x for x in self.liste if x["id"] == fid)
        if demander(self, f"Modifier « {f['nom']} »", self.CHAMPS, dict(f), valider=lambda v: self.base.modifier_fournisseur(fid, **v) or True):
            self.actualiser()

    @action
    def basculer(self):
        fid = self.tableau.selection_id()
        if fid:
            f = next(x for x in self.liste if x["id"] == fid)
            self.base.activer_fournisseur(fid, not f["actif"])
            self.actualiser()

    @action
    def importer(self):
        chemin = filedialog.askopenfilename(parent=self, title="Choisir le fichier des fournisseurs",
                                            filetypes=[("Excel ou CSV", "*.xlsx *.xlsm *.csv *.txt"), ("Tous les fichiers", "*.*")])
        if not chemin:
            return
        lignes, colonnes, _n = tableur.reconnaitre(tableur.lire_tableau(chemin), tableur.MAP_FOURNISSEURS)
        if "nom" not in colonnes:
            raise ValueError("La colonne « Nom » est introuvable dans ce fichier.")
        _resume_import(self, self.base.importer_fournisseurs(lignes), "fournisseur(s)")
        self.actualiser()

    @action
    def exporter(self):
        exporter_excel(self, "Fournisseurs", {"nom": "Fournisseurs", "entetes": ["Nom", "Téléphone", "E-mail", "Adresse", "IFU", "Note"],
                                              "lignes": self.tableau.lignes_affichees(), "formats": {i: "texte" for i in range(6)}})


# ================================================================ magasins et dépôts
class EcranDepots(Ecran):
    titre = "Magasins et dépôts"
    sous_titre = "Chaque emplacement a son propre stock. Les transferts déplacent la marchandise de l'un à l'autre."

    def __init__(self, parent, app):
        super().__init__(parent, app)
        b = self.barre()
        self.bouton(b, "＋ Nouvel emplacement", self.nouveau, "depots.gerer", "Accent.TButton")
        self.bouton(b, "Modifier", self.modifier, "depots.gerer")
        self.bouton(b, "Désactiver / réactiver", self.basculer, "depots.gerer")
        self.limite = ttk.Label(b, style="Info.TLabel")
        self.limite.pack(side="right")
        self.tableau = Tableau(self, [("code", "Code", 70, "w"), ("nom", "Nom", 220, "w"), ("genre", "Type", 90, "w"),
                                      ("adr", "Adresse", 220, "w"), ("resp", "Responsable", 160, "w"), ("tel", "Téléphone", 130, "w"),
                                      ("nb", "Articles en stock", 120, "e"), ("val", "Valeur", 120, "e"), ("etat", "État", 80, "w")],
                               hauteur=12, sur_double_clic=self.modifier)
        self.tableau.pack(fill="both", expand=True)
        self.actualiser()

    @action
    def actualiser(self):
        stats = {d["id"]: d for d in self.base.tableau_de_bord()["par_depot"]} if self.base.a_droit("tableau.voir") else {}
        self.liste = self.base.liste_depots(actifs_seulement=False)
        lignes = []
        for d in self.liste:
            s = stats.get(d["id"], {})
            lignes.append((d["id"], [d["code"], d["nom"], GENRES_DEPOT[d["genre"]], d["adresse"], d["responsable"], d["telephone"],
                                     fmt(s.get("nb_articles", 0)) if s else "", fmt(s["valeur"]) if s.get("valeur") is not None else "",
                                     "Actif" if d["actif"] else "Désactivé"], () if d["actif"] else ("inactif",)))
        self.tableau.remplir(lignes)
        limite, actifs = self.base.limite_emplacements(), self.base._nb_emplacements_actifs()
        self.limite.config(text=f"{actifs} emplacement(s) actif(s)" + (f" sur {limite} permis par votre licence" if limite else ""))

    def _champs(self):
        return [("nom", "Nom *", "texte"), ("genre", "Type", "choix", list(GENRES_DEPOT.items())), ("code", "Code court (ex. M1, D2)", "texte"),
                ("adresse", "Adresse", "texte"), ("responsable", "Responsable", "texte"), ("telephone", "Téléphone", "texte")]

    @action
    def nouveau(self):
        if demander(self, "Nouvel emplacement", self._champs(), {"genre": "magasin"}, valider=lambda v: self.base.ajouter_depot(**v)):
            self.actualiser()
            self.app.reconstruire_menu()

    @action
    def modifier(self):
        did = self.tableau.selection_id()
        if not did or not self.base.a_droit("depots.gerer"):
            return
        d = dict(self.base.depot(did))
        if demander(self, f"Modifier « {d['nom']} »", self._champs(), d, valider=lambda v: self.base.modifier_depot(did, **v) or True):
            self.actualiser()

    @action
    def basculer(self):
        did = self.tableau.selection_id()
        if did:
            d = self.base.depot(did)
            self.base.activer_depot(did, not d["actif"])
            self.actualiser()


# ================================================================ familles et unités
class EcranReferentiel(Ecran):
    titre = "Familles et unités"
    sous_titre = "Deux niveaux de familles (famille › sous-famille). Une unité « à décimales » accepte 2,5 (tonne, m³, kg…), sinon entier."

    def __init__(self, parent, app):
        super().__init__(parent, app)
        corps = ttk.Frame(self)
        corps.pack(fill="both", expand=True)
        g = ttk.LabelFrame(corps, text=" Familles ", padding=8)
        g.pack(side="left", fill="both", expand=True, padx=(0, 10))
        bg = ttk.Frame(g)
        bg.pack(fill="x", pady=(0, 6))
        ttk.Button(bg, text="＋ Famille", command=lambda: self.ajouter_famille(False)).pack(side="left")
        ttk.Button(bg, text="＋ Sous-famille", command=lambda: self.ajouter_famille(True)).pack(side="left", padx=6)
        ttk.Button(bg, text="Renommer", command=self.renommer).pack(side="left")
        ttk.Button(bg, text="Supprimer", command=self.supprimer_famille, style="Danger.TButton").pack(side="left", padx=6)
        self.arbre = ttk.Treeview(g, show="tree", height=20)
        self.arbre.pack(fill="both", expand=True)
        d = ttk.LabelFrame(corps, text=" Unités ", padding=8)
        d.pack(side="left", fill="both", expand=True)
        bd = ttk.Frame(d)
        bd.pack(fill="x", pady=(0, 6))
        ttk.Button(bd, text="＋ Unité", command=self.ajouter_unite).pack(side="left")
        ttk.Button(bd, text="Modifier", command=self.modifier_unite).pack(side="left", padx=6)
        ttk.Button(bd, text="Supprimer", command=self.supprimer_unite, style="Danger.TButton").pack(side="left")
        self.t_unites = Tableau(d, [("code", "Code", 80, "w"), ("nom", "Nom", 220, "w"), ("dec", "Décimales", 90, "center")], hauteur=20,
                                sur_double_clic=self.modifier_unite)
        self.t_unites.pack(fill="both", expand=True)
        self.actualiser()

    @action
    def actualiser(self):
        self.arbre.delete(*self.arbre.get_children())
        for f in self.base.liste_familles():
            parent = str(f["parent_id"]) if f["parent_id"] else ""
            self.arbre.insert(parent, "end", iid=str(f["id"]), text=f["nom"], open=False)
        self.unites = self.base.liste_unites()
        self.t_unites.remplir([(u["id"], [u["code"], u["nom"], "Oui" if u["decimale"] else "Non"], ()) for u in self.unites])

    def _famille_choisie(self):
        s = self.arbre.selection()
        return int(s[0]) if s else None

    @action
    def ajouter_famille(self, sous):
        parent = 0
        if sous:
            fid = self._famille_choisie()
            if not fid:
                raise ValueError("Choisissez d'abord la famille qui recevra la sous-famille.")
            f = next(x for x in self.base.liste_familles() if x["id"] == fid)
            parent = f["parent_id"] or f["id"]
        if demander(self, "Nouvelle sous-famille" if sous else "Nouvelle famille", [("nom", "Nom *", "texte")],
                    valider=lambda v: self.base.ajouter_famille(v["nom"], parent)):
            self.actualiser()

    @action
    def renommer(self):
        fid = self._famille_choisie()
        if fid:
            f = next(x for x in self.base.liste_familles() if x["id"] == fid)
            if demander(self, "Renommer", [("nom", "Nouveau nom", "texte")], {"nom": f["nom"]},
                        valider=lambda v: self.base.renommer_famille(fid, v["nom"]) or True):
                self.actualiser()

    @action
    def supprimer_famille(self):
        fid = self._famille_choisie()
        if fid and messagebox.askyesno("Supprimer", "Supprimer cette famille (et ses sous-familles) ?", parent=self):
            self.base.supprimer_famille(fid)
            self.actualiser()

    @action
    def ajouter_unite(self):
        if demander(self, "Nouvelle unité", [("code", "Code court (ex. bobine)", "texte"), ("nom", "Nom", "texte"),
                                             ("decimale", "Accepte les quantités à virgule (2,5)", "case")],
                    valider=lambda v: self.base.ajouter_unite(**v)):
            self.actualiser()

    @action
    def modifier_unite(self):
        uid = self.t_unites.selection_id()
        if uid:
            u = next(x for x in self.unites if x["id"] == uid)
            if demander(self, f"Unité « {u['code']} »", [("nom", "Nom", "texte"), ("decimale", "Accepte les quantités à virgule (2,5)", "case")],
                        {"nom": u["nom"], "decimale": u["decimale"]}, valider=lambda v: self.base.modifier_unite(uid, **v) or True):
                self.actualiser()

    @action
    def supprimer_unite(self):
        uid = self.t_unites.selection_id()
        if uid and messagebox.askyesno("Supprimer", "Supprimer cette unité ?", parent=self):
            self.base.supprimer_unite(uid)
            self.actualiser()


# ================================================================ utilisateurs
class EcranUtilisateurs(Ecran):
    titre = "Utilisateurs"
    sous_titre = "Chaque personne a son propre compte : toutes les opérations sont signées de son nom dans le journal."

    def __init__(self, parent, app):
        super().__init__(parent, app)
        b = self.barre()
        ttk.Button(b, text="＋ Nouvel utilisateur", style="Accent.TButton", command=self.nouveau).pack(side="left")
        ttk.Button(b, text="Modifier", command=self.modifier).pack(side="left", padx=6)
        ttk.Button(b, text="Réinitialiser le mot de passe", command=self.mdp).pack(side="left")
        ttk.Button(b, text="Nouveau code de secours", command=self.secours).pack(side="right")
        ttk.Button(b, text="Tableau des droits", command=self.droits).pack(side="right", padx=6)
        self.tableau = Tableau(self, [("login", "Identifiant", 140, "w"), ("nom", "Nom", 220, "w"), ("role", "Rôle", 200, "w"),
                                      ("etat", "État", 90, "w"), ("cree", "Créé le", 140, "w")], hauteur=12, sur_double_clic=self.modifier)
        self.tableau.pack(fill="both", expand=True)
        self.actualiser()

    @action
    def actualiser(self):
        self.liste = self.base.liste_utilisateurs()
        self.tableau.remplir([(u["id"], [u["login"], u["nom"], self.base.libelle_role(u["role"]), "Actif" if u["actif"] else "Désactivé",
                                         date_fr(u["cree_le"])], () if u["actif"] else ("inactif",)) for u in self.liste])

    @action
    def nouveau(self):
        def valider(v):
            if v["mdp"] != v["mdp2"]:
                raise ValueError("Les deux mots de passe ne sont pas identiques.")
            return self.base.creer_utilisateur(v["login"], v["nom"], v["role"], v["mdp"])

        if demander(self, "Nouvel utilisateur", [("nom", "Nom complet *", "texte"), ("login", "Identifiant de connexion *", "texte"),
                                                 ("role", "Rôle", "choix", list(self.base.roles().items())),
                                                 ("mdp", f"Mot de passe ({droits.LONGUEUR_MIN_MDP} caractères min.)", "secret"),
                                                 ("mdp2", "Confirmer le mot de passe", "secret")], {"role": "magasinier"}, valider):
            self.actualiser()

    @action
    def modifier(self):
        uid = self.tableau.selection_id()
        if not uid:
            return
        u = next(x for x in self.liste if x["id"] == uid)
        if demander(self, f"Modifier {u['login']}", [("nom", "Nom", "texte"), ("role", "Rôle", "choix", list(self.base.roles().items())),
                                                     ("actif", "Compte actif", "case")], dict(u),
                    valider=lambda v: self.base.modifier_utilisateur(uid, v["role"], v["actif"], v["nom"]) or True):
            self.actualiser()

    @action
    def mdp(self):
        uid = self.tableau.selection_id()
        if not uid:
            raise ValueError("Choisissez d'abord un utilisateur.")
        if demander(self, "Nouveau mot de passe", [("mdp", "Nouveau mot de passe", "secret")],
                    valider=lambda v: self.base.reinitialiser_mot_de_passe(uid, v["mdp"]) or True):
            messagebox.showinfo("Mot de passe", "Mot de passe modifié. Communiquez-le à l'utilisateur.", parent=self)

    @action
    def secours(self):
        if messagebox.askyesno("Code de secours", "Créer un nouveau code de secours ? L'ancien ne fonctionnera plus.", parent=self):
            code = self.base.renouveler_code_secours()
            message_copiable(self, "Code de secours", "Nouveau code de secours du directeur :", code,
                             "Notez-le et rangez-le en lieu sûr : il permet de retrouver l'accès si le mot de passe du directeur est perdu.")

    def droits(self):
        roles = self.base.roles()
        lignes = [[lib] + ["✔" if d[r] else "" for r in roles] for lib, d in self.base.tableau_des_droits()]
        sortir_rapport(self, {"titre": "DROITS PAR RÔLE", "colonnes": [("Droit", "t")] + [(n, "c") for n in roles.values()],
                              "lignes": lignes, "paysage": True}, "html")


# ================================================================ journal
class EcranJournal(Ecran):
    titre = "Journal des actions"
    sous_titre = "Qui a fait quoi, et quand. Le journal ne peut pas être modifié."

    def __init__(self, parent, app):
        super().__init__(parent, app)
        f = self.barre()
        ttk.Label(f, text="Rechercher").pack(side="left")
        self.recherche = tk.StringVar()
        e = ttk.Entry(f, textvariable=self.recherche, width=34)
        e.pack(side="left", padx=6)
        e.bind("<Return>", lambda ev: self.actualiser())
        ttk.Button(f, text="Afficher", command=self.actualiser).pack(side="left")
        ttk.Button(f, text="Exporter Excel", command=self.exporter).pack(side="right")
        ttk.Button(f, text="Vérifier l'intégrité des données", command=self.verifier).pack(side="right", padx=6)
        self.tableau = Tableau(self, [("h", "Date et heure", 150, "w"), ("u", "Utilisateur", 150, "w"), ("a", "Action", 230, "w"),
                                      ("d", "Détail", 520, "w")], hauteur=12)
        self.tableau.pack(fill="both", expand=True)
        self.actualiser()

    @action
    def actualiser(self):
        self.tableau.remplir([(j["id"], [datetime.datetime.fromisoformat(j["horodatage"]).strftime("%d/%m/%Y %H:%M:%S"), j["utilisateur"],
                                         j["action"], j["detail"]], ()) for j in self.base.liste_journal(self.recherche.get())])

    @action
    def verifier(self):
        r = self.base.verifier_integrite()
        if r["ok"]:
            messagebox.showinfo("Intégrité des données", f"Aucune modification faite en dehors du logiciel.\n\n{r['lignes']} lignes du "
                                "journal et de l'historique des mouvements contrôlées, et les quantités en stock correspondent à "
                                "l'historique.", parent=self)
        else:
            alerte_integrite(self, r)
            self.actualiser()

    @action
    def exporter(self):
        exporter_excel(self, "Journal", {"nom": "Journal", "entetes": ["Date et heure", "Utilisateur", "Action", "Détail"],
                                         "lignes": self.tableau.lignes_affichees(), "formats": {i: "texte" for i in range(4)}})


def alerte_integrite(parent, resultat):
    """Avertit que des données ont été modifiées en dehors du logiciel. Le directeur peut, après vérification, accepter
    l'état actuel (les quantités sont remises d'après l'historique) : c'est inscrit au journal."""
    base = parent.base if hasattr(parent, "base") else parent.app.base
    texte = ("ATTENTION : des données ont été modifiées EN DEHORS de NEXORA Stock (fichier de données ouvert avec un autre "
             "programme).\n\n" + "\n\n".join(resultat["problemes"]) +
             "\n\nSi personne ne l'a fait volontairement, ne travaillez pas sur ces chiffres : restaurez la dernière sauvegarde "
             "saine (menu Sauvegardes) ou contactez NEXORA.")
    if not base.a_droit("utilisateurs.gerer"):
        messagebox.showwarning("Intégrité des données", texte + "\n\nPrévenez le directeur.", parent=parent)
        return
    if messagebox.askyesno("Intégrité des données", texte + "\n\nVoulez-vous, après vérification, ACCEPTER l'état actuel ? Les "
                           "quantités seront remises d'après l'historique, et votre décision sera inscrite au journal.",
                           parent=parent, icon="warning"):
        demander(parent, "Accepter l'état actuel des données", [("motif", "Raison (obligatoire)", "texte")],
                 bouton="Accepter et resceller", valider=lambda v: base.resceller(v["motif"]) or True)


# ================================================================ sauvegardes
class EcranSauvegardes(Ecran):
    titre = "Sauvegardes"
    sous_titre = ("Chaque opération validée est enregistrée sur le disque immédiatement, et le bon en cours de saisie est gardé en "
                  "brouillon : une coupure de courant ne fait rien perdre. En plus, une copie complète est faite automatiquement à "
                  "l'ouverture, toutes les 30 minutes de travail et à la fermeture (30 jours conservés).")

    def __init__(self, parent, app):
        super().__init__(parent, app)
        b = self.barre()
        self.bouton(b, "Sauvegarder maintenant", self.maintenant, "sauvegarde.faire", "Accent.TButton")
        self.bouton(b, "Sauvegarder sur clé USB…", self.vers, "sauvegarde.faire")
        self.bouton(b, "Ouvrir le dossier", lambda: ouvrir_fichier(app.dossier_sauvegardes))
        self.bouton(b, "Restaurer une sauvegarde…", self.restaurer, "sauvegarde.restaurer", "Danger.TButton", cote="right")
        c = ttk.LabelFrame(self, text=" Copie automatique vers un 2e emplacement (conseillé) ", padding=8)
        c.pack(fill="x", pady=(0, 8))
        ttk.Label(c, text="Si le PC est volé ou tombe en panne, les sauvegardes qui sont dessus disparaissent avec lui. Choisissez une "
                          "clé USB laissée branchée, un autre disque, ou un dossier OneDrive / Google Drive : chaque sauvegarde "
                          "automatique y sera aussi copiée.", wraplength=px(950), justify="left").pack(anchor="w")
        l2 = ttk.Frame(c)
        l2.pack(fill="x", pady=(6, 0))
        self.copie = ttk.Label(l2, style="Info.TLabel")
        self.copie.pack(side="left")
        self.bouton(l2, "Retirer", self.retirer_copie, "parametres.ecrire", cote="right")
        self.bouton(l2, "Choisir le dossier…", self.choisir_copie, "parametres.ecrire", cote="right")
        self.info = ttk.Label(self, style="Info.TLabel")
        self.info.pack(anchor="w", pady=(0, 6))
        self.tableau = Tableau(self, [("nom", "Fichier", 320, "w"), ("date", "Date", 160, "w"), ("taille", "Taille", 100, "e")], hauteur=10)
        self.tableau.pack(fill="both", expand=True)
        self.actualiser()

    def actualiser(self):
        d = self.app.dossier_sauvegardes
        e = self.base.etat_sauvegardes()
        derniere = datetime.datetime.fromisoformat(e["derniere_sauvegarde_auto"]).strftime("%d/%m/%Y à %H:%M") if e["derniere_sauvegarde_auto"] else "—"
        self.info.config(text=f"Dernière sauvegarde automatique : {derniere}\nDossier des sauvegardes : {d}\nDonnées actuelles : {self.base.chemin}")
        if e["dossier_sauvegarde_2"]:
            texte = f"Copie vers : {e['dossier_sauvegarde_2']}"
            if e["echec_copie_2"]:
                texte += f"   —   ÉCHEC de la dernière copie ({e['echec_copie_2']}) : vérifiez que la clé ou le disque est branché."
            elif e["derniere_copie_2"]:
                texte += f"   —   dernière copie le {datetime.datetime.fromisoformat(e['derniere_copie_2']).strftime('%d/%m/%Y à %H:%M')}"
            self.copie.config(text=texte, foreground=theme.ROUGE if e["echec_copie_2"] else theme.BLEU)
        else:
            self.copie.config(text="Aucun 2e emplacement choisi.", foreground=theme.ROUGE)
        lignes = []
        try:
            for i, nom in enumerate(sorted((f for f in os.listdir(d) if f.endswith(".db")), key=lambda f: os.path.getmtime(os.path.join(d, f)), reverse=True)):
                p = os.path.join(d, nom)
                lignes.append((i, [nom, datetime.datetime.fromtimestamp(os.path.getmtime(p)).strftime("%d/%m/%Y %H:%M"),
                                   f"{os.path.getsize(p) / 1024:,.0f} Ko".replace(",", " ")], ()))
        except OSError:
            pass
        self.tableau.remplir(lignes)

    @action
    def choisir_copie(self):
        dossier = filedialog.askdirectory(parent=self, title="Choisir le 2e emplacement des sauvegardes (clé USB, autre disque…)")
        if dossier:
            self.base.enregistrer_parametres({"dossier_sauvegarde_2": dossier})
            ok = self.base.sauvegarde_automatique(self.app.dossier_sauvegardes, forcer=True)
            self.actualiser()
            e = self.base.etat_sauvegardes()
            if ok and not e["echec_copie_2"]:
                messagebox.showinfo("Copie automatique", f"Chaque sauvegarde automatique sera aussi copiée dans :\n{dossier}\n"
                                    "(sous-dossier « NEXORA Stock - sauvegardes »). Une première copie vient d'être faite.", parent=self)

    @action
    def retirer_copie(self):
        if messagebox.askyesno("Copie automatique", "Ne plus copier les sauvegardes vers le 2e emplacement ?", parent=self):
            self.base.enregistrer_parametres({"dossier_sauvegarde_2": ""})
            self.actualiser()

    @action
    def maintenant(self):
        chemin = self.base.sauvegarder(self.app.dossier_sauvegardes)
        self.actualiser()
        messagebox.showinfo("Sauvegarde", f"Sauvegarde réussie :\n{chemin}", parent=self)

    @action
    def vers(self):
        dossier = filedialog.askdirectory(parent=self, title="Choisir la clé USB (ou un dossier)")
        if dossier:
            chemin = self.base.sauvegarder(dossier)
            messagebox.showinfo("Sauvegarde", f"Sauvegarde réussie :\n{chemin}\n\nRetirez la clé USB proprement avant de la débrancher.", parent=self)

    @action
    def restaurer(self):
        chemin = filedialog.askopenfilename(parent=self, title="Choisir la sauvegarde à restaurer", initialdir=self.app.dossier_sauvegardes,
                                            filetypes=[("Sauvegarde NEXORA Stock", "*.db"), ("Tous les fichiers", "*.*")])
        if not chemin:
            return
        info = db.verifier_sauvegarde(chemin)
        if not messagebox.askyesno("Restaurer", f"Sauvegarde de « {info['entreprise']} » : {info['articles']} article(s), {info['bons']} bon(s)"
                                   f"{', dernier bon le ' + date_fr(info['dernier_bon']) if info['dernier_bon'] else ''}.\n\n"
                                   "Les données actuelles seront REMPLACÉES par cette sauvegarde (une copie de sécurité des données "
                                   "actuelles est faite avant). Continuer ?", parent=self, icon="warning"):
            return
        self.app.restaurer(chemin)


# ================================================================ paramètres
class EcranParametres(Ecran):
    titre = "Paramètres"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        p = self.base.parametres()
        # Boutons placés en premier, en bas : toujours visibles, même sur un petit écran (portable 1366 × 768, affichage agrandi).
        # Le reste de l'écran défile s'il ne tient pas.
        boutons = ttk.Frame(self)
        boutons.pack(side="bottom", fill="x", pady=(8, 0))
        self.bouton(boutons, "Enregistrer", self.enregistrer, "parametres.ecrire", "Accent.TButton")
        ttk.Button(boutons, text="Changer mon mot de passe", command=app.changer_mot_de_passe).pack(side="right")
        zone = Defilant(self)
        zone.pack(fill="both", expand=True)
        corps = zone.interieur
        g = ttk.LabelFrame(corps, text=" Entreprise (en-tête des documents) ", padding=(12, 8))
        g.pack(fill="x", padx=(0, 4))
        self.vars, self.champs = {}, {}
        verrou = self.base.identite_verrouillee()
        for i, (cle, lib) in enumerate(db.CHAMPS_ENTREPRISE):
            ttk.Label(g, text=lib).grid(row=i, column=0, sticky="w", pady=2, padx=(0, 12))
            v = tk.StringVar(value=p.get(cle, ""))
            champ = ttk.Entry(g, textvariable=v, width=70)
            champ.grid(row=i, column=1, sticky="we", pady=2)
            if verrou and cle in db.IDENTITE_VERROUILLEE and p.get(cle):
                champ.state(["readonly"])  # lié à la licence : seul NEXORA le modifie (espace NEXORA)
            self.vars[cle], self.champs[cle] = v, champ
        if verrou:
            ttk.Label(g, text=f"🔒 Le nom, l'IFU et le RCCM sont liés à votre licence : pour les modifier, contactez {droits.CONTACT_NEXORA}.",
                      style="SousTitre.TLabel", wraplength=px(760), justify="left").grid(
                row=len(db.CHAMPS_ENTREPRISE), column=0, columnspan=2, sticky="w", pady=(6, 0))
        o = ttk.LabelFrame(corps, text=" Options ", padding=(12, 8))
        o.pack(fill="x", pady=(8, 0), padx=(0, 4))
        ttk.Label(o, text="Devise").grid(row=0, column=0, sticky="w", padx=(0, 12))
        self.vars["devise"] = tk.StringVar(value=p.get("devise", "FCFA"))
        ttk.Entry(o, textvariable=self.vars["devise"], width=10).grid(row=0, column=1, sticky="w")
        ttk.Label(o, text="Article « dormant » après (jours sans sortie)").grid(row=1, column=0, sticky="w", padx=(0, 12), pady=6)
        self.vars["jours_dormant"] = tk.StringVar(value=p.get("jours_dormant", "90"))
        ttk.Entry(o, textvariable=self.vars["jours_dormant"], width=10).grid(row=1, column=1, sticky="w")
        self.negatif = tk.BooleanVar(value=p.get("stock_negatif") == "1")
        ttk.Checkbutton(o, text="Autoriser une sortie même si le stock affiché est insuffisant (déconseillé : le stock peut devenir négatif)",
                        variable=self.negatif).grid(row=2, column=0, columnspan=2, sticky="w")

    @action
    def enregistrer(self):
        valeurs = {k: v.get() for k, v in self.vars.items()}
        valeurs["stock_negatif"] = "1" if self.negatif.get() else "0"
        self.base.enregistrer_parametres(valeurs)
        self.app.bandeau.maj(self.base.identite_publique())
        messagebox.showinfo("Paramètres", "Paramètres enregistrés.", parent=self)


# ================================================================ licence
class EcranLicence(Ecran):
    titre = "Licence"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        e = self.base.etat_licence()
        couleur = theme.ROUGE if e["mode"] == "expire" else theme.BLEU
        ttk.Label(self, text=e["message"] or "Licence", font=(theme.POLICE, 13, "bold"), foreground=couleur).pack(anchor="w", pady=(0, 10))
        g = ttk.LabelFrame(self, text=" Code de ce PC ", padding=12)
        g.pack(fill="x")
        ttk.Label(g, text="Communiquez ce code à NEXORA pour recevoir votre clé de licence (WhatsApp, SMS, e-mail).", wraplength=px(700)).pack(anchor="w")
        f = ttk.Frame(g)
        f.pack(anchor="w", pady=8)
        code = ttk.Entry(f, font=(theme.POLICE, 16, "bold"), width=22, justify="center")
        code.insert(0, e["code"] or "—")
        code.configure(state="readonly")
        code.pack(side="left")

        def copier():
            self.clipboard_clear()
            self.clipboard_append(e["code"])
            bc.configure(text="Copié ✓")

        bc = ttk.Button(f, text="Copier", command=copier)
        bc.pack(side="left", padx=8)
        if e["mode"] != "licence":
            a = ttk.LabelFrame(self, text=" Activer la licence ", padding=12)
            a.pack(fill="x", pady=(10, 0))
            ttk.Label(a, text="Collez ici la clé de licence reçue de NEXORA :").pack(anchor="w")
            self.cle = tk.Text(a, height=3, width=80, font=("Consolas", 11), relief="solid", bd=1)
            self.cle.pack(fill="x", pady=6)
            ttk.Button(a, text="Activer", style="Accent.TButton", command=self.activer).pack(anchor="w")
        else:
            ttk.Label(self, text=f"Licence perpétuelle au nom de : {e['client']}", style="Info.TLabel").pack(anchor="w", pady=(10, 2))
            ttk.Label(self, text=f"Offre {e['offre_nom']} : {e['emplacements']} magasins et dépôts "
                                 f"({self.base._nb_emplacements_actifs()} utilisés actuellement).", style="Info.TLabel").pack(anchor="w")
        if e["mode"] == "essai":
            ttk.Label(self, text="Pendant l'essai, le nombre de magasins et dépôts n'est pas limité. La licence fixera ce nombre "
                                 "selon l'offre achetée : Boutique 2, Pro 5, Multi-sites 12 ou plus.", style="SousTitre.TLabel",
                      wraplength=px(800), justify="left").pack(anchor="w", pady=(10, 0))
        ttk.Label(self, text=f"NEXORA Gestion de stock — version {db.VERSION}", style="SousTitre.TLabel").pack(anchor="w", pady=(16, 0))

    @action
    def activer(self):
        etat = self.base.activer_licence(self.cle.get("1.0", "end").strip())
        messagebox.showinfo("Licence", f"Licence activée — merci !\n{etat['client']}", parent=self)
        self.app.actualiser_statut()
        self.app.aller("licence")


# ================================================================ espace NEXORA (maintenance, réservé à l'éditeur)
class FenetreNexora(tk.Toplevel):
    """ESPACE NEXORA — réservé à l'éditeur. Ouvert par le code d'accès du jour (gardé en mémoire le temps de la fenêtre et
    renvoyé à chaque opération : le logiciel le revérifie à chaque fois). Chaque ouverture et chaque réglage sont notés au
    journal des actions du client et au journal technique."""

    def __init__(self, parent, base, code, etat):
        super().__init__(parent)
        self.base, self.code = base, code
        self.title("Espace NEXORA — maintenance")
        self.configure(background=theme.BLEU_PALE)
        self.geometry(f"{min(px(1040), self.winfo_screenwidth() - 40)}x{min(px(660), self.winfo_screenheight() - 110)}")
        haut = ttk.Frame(self, padding=(12, 10, 12, 4))
        haut.pack(fill="x")
        ttk.Label(haut, text="Espace NEXORA", font=(theme.POLICE, 15, "bold"), foreground=theme.BLEU).pack(side="left")
        ttk.Label(haut, text="  réservé à NEXORA — chaque ouverture et chaque réglage sont notés au journal du client",
                  style="SousTitre.TLabel").pack(side="left")
        ttk.Button(haut, text="Fermer l'espace NEXORA", command=self.destroy).pack(side="right")
        self.onglets = ttk.Notebook(self)
        self.onglets.pack(fill="both", expand=True, padx=8, pady=(4, 8))
        self.pages = [PageNexoraLicence(self.onglets, self, etat), PageNexoraRoles(self.onglets, self),
                      PageNexoraIdentite(self.onglets, self), PageNexoraMaintenance(self.onglets, self),
                      PageNexoraJournal(self.onglets, self)]
        for page, titre in zip(self.pages, ("Licence et état", "Rôles et droits", "Identité de l'entreprise",
                                            "Carnet de maintenance", "Journal technique")):
            self.onglets.add(page, text=titre)
        for page in self.pages[1:]:
            page.rafraichir()
        centrer(self, parent)
        self.lift()
        self.focus_force()

    def appel(self, nom, *args):
        """Appelle base.admin_<nom>(code, ...)."""
        return getattr(self.base, "admin_" + nom)(self.code, *args)


class PageNexoraLicence(ttk.Frame):
    def __init__(self, parent, fenetre, etat):
        super().__init__(parent, padding=14)
        self.f = fenetre
        self.info = ttk.Label(self, text="", justify="left", font=(theme.POLICE, 10))
        self.info.pack(anchor="w", pady=(0, 8))
        self.integrite = ttk.Label(self, text="", justify="left", wraplength=px(900))
        self.integrite.pack(anchor="w", pady=(0, 10))
        ttk.Label(self, text="Offres : Boutique 2 emplacements, Pro 5, Multi-sites 12 ou plus. Pour changer d'offre, installez la "
                             "nouvelle clé fabriquée par l'outil de NEXORA pour le code de ce PC.", style="SousTitre.TLabel",
                  wraplength=px(900), justify="left").pack(anchor="w")
        b = ttk.Frame(self)
        b.pack(anchor="w", pady=10)
        ttk.Button(b, text="Installer une nouvelle clé de licence…", style="Accent.TButton", command=self.nouvelle_cle).pack(side="left")
        ttk.Button(b, text="Actualiser", command=self.rafraichir).pack(side="left", padx=8)
        self.afficher(etat)

    def afficher(self, etat):
        def quand(horodatage, defaut="aucune"):
            return f"{date_fr(horodatage)} à {horodatage[11:16]}" if horodatage else defaut
        lic, ch, sv = etat["licence"], etat["chiffres"], etat["sauvegardes"]
        derniere = etat.get("derniere_maintenance")
        permis = ch["emplacements_permis"]
        lignes = [
            f"Licence : {lic.get('message') or '—'}",
            f"Magasins et dépôts actifs : {ch['emplacements_actifs']}" + (f" sur {permis} permis par l'offre {lic.get('offre_nom')}"
                                                                          if permis else " (pas de limite pendant l'essai)"),
            f"Code du PC : {etat['code_pc']}      Version du logiciel : {etat['version']}",
            f"Données : {ch['articles']} articles actifs, {ch['bons']} bons, {ch['utilisateurs_actifs']} compte(s) actif(s) sur "
            f"{ch['utilisateurs']}, {ch['journal']} lignes au journal",
            "Dernière sauvegarde automatique : " + quand(sv.get("derniere_sauvegarde_auto")) +
            ("      2e copie : " + quand(sv.get("derniere_copie_2"), "jamais") if sv.get("dossier_sauvegarde_2") else "      2e copie : non réglée"),
            "Dernière intervention : " + (f"{date_fr(derniere['date'])} — {derniere['nature']} — {derniere['intervenant']}"
                                          if derniere else "aucune notée"),
            "Prochaine visite prévue : " + (date_fr(etat["prochaine_maintenance"]) if etat.get("prochaine_maintenance") else "—"),
        ]
        self.info.config(text="\n".join(lignes))
        integ = etat["integrite"]
        if integ["ok"]:
            self.integrite.config(text="✔ Intégrité des données : journal et historique des mouvements intacts.", foreground=theme.BLEU)
        else:
            self.integrite.config(text="⚠ Intégrité des données : " + " ".join(integ["problemes"])[:600] +
                                  "\n(Journal → « Vérifier l'intégrité des données » : le directeur rescelle après vérification.)",
                                  foreground=theme.ROUGE)

    def rafraichir(self):
        self.afficher(self.f.appel("etat"))

    @action
    def nouvelle_cle(self):
        etat = demander(self, "Nouvelle clé de licence", [("cle", "Clé de licence (changement d'offre, emplacements)", "texte")],
                        largeur=70, bouton="Installer", valider=lambda v: self.f.appel("nouvelle_cle", v["cle"]))
        if etat:
            self.rafraichir()
            messagebox.showinfo("Espace NEXORA", etat["message"], parent=self)


class PageNexoraRoles(ttk.Frame):
    def __init__(self, parent, fenetre):
        super().__init__(parent, padding=10)
        self.f = fenetre
        haut = ttk.Frame(self)
        haut.pack(fill="x", pady=(0, 4))
        ttk.Label(haut, text="Rôles et droits", font=(theme.POLICE, 12, "bold")).pack(side="left")
        for texte, cmd in (("Supprimer", self.supprimer), ("Rétablir d'origine", self.retablir),
                           ("Régler les droits…", self.regler), ("Nouveau rôle…", self.nouveau)):
            ttk.Button(haut, text=texte, command=cmd).pack(side="right", padx=3)
        ttk.Label(self, text="Le directeur crée, bloque et dépanne lui-même les comptes de ses employés. Ici, NEXORA règle ce que "
                             "chaque rôle peut faire et crée des rôles sur mesure (prestation). Le directeur garde toujours tous "
                             "les droits.", style="SousTitre.TLabel", wraplength=px(940), justify="left").pack(anchor="w")
        self.table = Tableau(self, [("role", "Rôle", 240, "w"), ("type", "Type", 260, "w"), ("droits", "Droits", 90, "center"),
                                    ("comptes", "Comptes", 90, "center")], hauteur=14, sur_double_clic=self.regler)
        self.table.pack(fill="both", expand=True, pady=8)
        self.roles = {}

    def rafraichir(self):
        roles = self.f.appel("roles")
        self.roles = {r["code"]: r for r in roles}
        self.table.remplir([(r["code"], [r["libelle"], "personnalisé" if r["perso"] else
                                         ("prévu — droits réglés par NEXORA" if r["modifie"] else "prévu"),
                                         len(r["droits"]), r["utilisateurs"]], ("positif",) if r["perso"] else ())
                            for r in roles])

    def _choisi(self):
        r = self.roles.get(self.table.selection())
        if r is None:
            messagebox.showinfo("Espace NEXORA", "Sélectionnez un rôle.", parent=self)
        return r

    def nouveau(self):
        EditeurRole(self, None)

    def regler(self):
        r = self._choisi()
        if r is None:
            return
        if not r["modifiable"]:
            messagebox.showinfo("Espace NEXORA", "Le directeur garde toujours tous les droits : son rôle ne se règle pas.", parent=self)
            return
        EditeurRole(self, r)

    @action
    def retablir(self):
        r = self._choisi()
        if r and messagebox.askyesno("Espace NEXORA", f"Rendre au rôle « {r['libelle']} » ses droits d'origine ?", parent=self):
            self.f.appel("retablir_role", r["code"])
            self.rafraichir()

    @action
    def supprimer(self):
        r = self._choisi()
        if r and messagebox.askyesno("Espace NEXORA", f"Supprimer le rôle « {r['libelle']} » ?", parent=self):
            self.f.appel("supprimer_role", r["code"])
            self.rafraichir()


class EditeurRole(tk.Toplevel):
    """Cases à cocher : un droit par ligne."""

    def __init__(self, page, role):
        super().__init__(page)
        self.page, self.role = page, role
        self.title("Nouveau rôle" if role is None else f"Droits du rôle « {role['libelle']} »")
        self.configure(background=theme.BLEU_PALE)
        cadre = ttk.Frame(self, padding=(14, 10))
        cadre.pack(fill="both", expand=True)
        haut = ttk.Frame(cadre)
        haut.pack(fill="x", pady=(0, 8))
        ttk.Label(haut, text="Nom du rôle").pack(side="left")
        self.nom = tk.StringVar(value=role["libelle"] if role else "")
        champ = ttk.Entry(haut, textvariable=self.nom, width=36)
        champ.pack(side="left", padx=8)
        if role and not role["perso"]:
            champ.state(["readonly"])  # les 4 rôles prévus gardent leur nom
        actuels = set(role["droits"]) if role else set()
        self.vars = {}
        liste = ttk.Frame(cadre)
        liste.pack(fill="both", expand=True)
        for i, (droit, libelle) in enumerate(droits.PERMISSIONS.items()):
            self.vars[droit] = tk.BooleanVar(value=droit in actuels)
            ttk.Checkbutton(liste, text=libelle, variable=self.vars[droit]).grid(row=i, column=0, sticky="w", pady=1)
        bas = ttk.Frame(cadre)
        bas.pack(fill="x", pady=(10, 0))
        ttk.Button(bas, text="Enregistrer", style="Accent.TButton", command=self.enregistrer).pack(side="left", padx=(0, 8))
        ttk.Button(bas, text="Annuler", command=self.destroy).pack(side="left")
        self.transient(page.winfo_toplevel())
        centrer(self, page.winfo_toplevel())
        self.grab_set()

    @action
    def enregistrer(self):
        choisis = [d for d, v in self.vars.items() if v.get()]
        self.page.f.appel("enregistrer_role", self.role["code"] if self.role else "", self.nom.get(), choisis)
        self.page.rafraichir()
        self.destroy()


class PageNexoraIdentite(ttk.Frame):
    def __init__(self, parent, fenetre):
        super().__init__(parent, padding=14)
        self.f = fenetre
        ttk.Label(self, text="Identité légale de l'entreprise", font=(theme.POLICE, 12, "bold")).grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(self, text="Liée à la licence. Une fois la licence activée, le directeur ne peut plus la modifier ; l'activité, "
                             "l'adresse, le téléphone, l'e-mail et la mention en bas des documents restent à lui.",
                  style="SousTitre.TLabel", wraplength=px(880), justify="left").grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 10))
        libelles = dict(db.CHAMPS_ENTREPRISE)
        self.vars = {}
        for i, cle in enumerate(db.IDENTITE_VERROUILLEE, start=2):
            ttk.Label(self, text=libelles[cle]).grid(row=i, column=0, sticky="w", pady=5, padx=(0, 12))
            self.vars[cle] = tk.StringVar()
            ttk.Entry(self, textvariable=self.vars[cle], width=60).grid(row=i, column=1, sticky="w", pady=5)
        ttk.Button(self, text="Enregistrer l'identité", style="Accent.TButton", command=self.enregistrer).grid(
            row=len(db.IDENTITE_VERROUILLEE) + 2, column=1, sticky="w", pady=12)

    def rafraichir(self):
        identite = self.f.appel("etat")["identite"]
        for cle, var in self.vars.items():
            var.set(identite.get(cle, ""))

    @action
    def enregistrer(self):
        self.f.appel("identite", {c: v.get() for c, v in self.vars.items()})
        self.rafraichir()
        app = self.f.master
        if getattr(app, "base", None) is not None and app.base.user and hasattr(app, "bandeau"):
            try:
                app.bandeau.maj(app.base.identite_publique())
            except tk.TclError:
                pass
        messagebox.showinfo("Espace NEXORA", "Identité enregistrée (notée au journal du client).", parent=self)


class PageNexoraMaintenance(ttk.Frame):
    def __init__(self, parent, fenetre):
        super().__init__(parent, padding=10)
        self.f = fenetre
        haut = ttk.Frame(self)
        haut.pack(fill="x", pady=(0, 6))
        ttk.Label(haut, text="Carnet de maintenance", font=(theme.POLICE, 12, "bold")).pack(side="left")
        ttk.Button(haut, text="Imprimer la fiche d'intervention", command=self.imprimer).pack(side="right", padx=3)
        ttk.Button(haut, text="Noter une intervention…", style="Accent.TButton", command=self.noter).pack(side="right", padx=3)
        self.table = Tableau(self, [("date", "Date", 95, "w"), ("nature", "Nature", 160, "w"), ("qui", "Intervenant", 140, "w"),
                                    ("actions", "Travaux effectués", 420, "w"), ("prochaine", "Prochaine visite", 115, "w")],
                             hauteur=16, sur_double_clic=self.imprimer)
        self.table.pack(fill="both", expand=True)

    def rafraichir(self):
        self.table.remplir([(m["id"], [date_fr(m["date"]), m["nature"], m["intervenant"], m["actions"].replace("\n", " · "),
                                       date_fr(m["prochaine"]) if m["prochaine"] else "—"], ()) for m in self.f.appel("maintenances")])

    @action
    def noter(self):
        def valider(v):
            return self.f.appel("noter_maintenance", date_iso(v["date"]) or "", v["nature"], v["intervenant"], v["actions"],
                                date_iso(v["prochaine"]) if v["prochaine"] else "")
        mid = demander(self, "Noter une intervention", [
            ("date", "Date (jj/mm/aaaa)", "texte"), ("nature", "Nature", "choix", [(n, n) for n in db.NATURES_MAINTENANCE]),
            ("intervenant", "Intervenant", "texte"), ("actions", "Travaux effectués", "zone"),
            ("prochaine", "Prochaine visite (jj/mm/aaaa, facultatif)", "texte")],
            {"date": datetime.date.today().strftime("%d/%m/%Y"), "nature": db.NATURES_MAINTENANCE[0]}, valider)
        if mid:
            self.rafraichir()
            self.table.selectionner(mid)

    @action
    def imprimer(self):
        mid = self.table.selection_id()
        if mid is None:
            raise ValueError("Sélectionnez une intervention.")
        documents.ouvrir(f"fiche_intervention_{mid}", documents.html_fiche_intervention(self.f.appel("intervention", mid)))


class PageNexoraJournal(ttk.Frame):
    def __init__(self, parent, fenetre):
        super().__init__(parent, padding=10)
        self.f = fenetre
        haut = ttk.Frame(self)
        haut.pack(fill="x", pady=(0, 6))
        ttk.Label(haut, text="Journal technique (500 derniers événements)", font=(theme.POLICE, 12, "bold")).pack(side="left")
        ttk.Button(haut, text="Actualiser", command=self.rafraichir).pack(side="right")
        self.table = Tableau(self, [("quand", "Date et heure", 150, "w"), ("evenement", "Événement", 260, "w"),
                                    ("detail", "Détail", 520, "w")], hauteur=18)
        self.table.pack(fill="both", expand=True)

    def rafraichir(self):
        self.table.remplir([(j["id"], [date_fr(j["horodatage"]) + " " + j["horodatage"][11:16], j["evenement"], j["detail"]],
                             ("alerte",) if "refusé" in j["evenement"] else ()) for j in self.f.appel("journal_technique")])
