"""Composants d'interface communs de NEXORA Stock (Tkinter / ttk, inclus avec Python sous Windows)."""
import datetime
import functools
import tkinter as tk
from tkinter import messagebox, ttk

import theme
from db import DroitRefuse, date_fr, date_iso, fmt_qte, sans_accents

VERSION = "1.1.1"
POLICE = theme.POLICE


def installer_minuteries_sures():
    """Corrige un défaut de tkinter. Quand une fenêtre est détruite, tkinter efface la commande de ses minuteries (after)
    mais pas les minuteries elles-mêmes : si un autre élément reçoit ensuite le même nom de commande, la minuterie
    l'appelle par erreur (« Erreur inattendue … missing 1 required positional argument »).
    Ici, la commande vit jusqu'à l'échéance, et une minuterie dont la fenêtre n'existe plus ne fait rien."""
    if getattr(tk.Misc.after, "_nexora", False):
        return

    def after(self, ms, func=None, *args):
        if func is None:
            self.tk.call("after", ms)
            return None

        def callit():
            try:
                try:
                    vivant = bool(self.winfo_exists())
                except tk.TclError:
                    vivant = False
                if vivant:
                    func(*args)
            finally:
                try:
                    self.tk.deletecommand(name)
                except tk.TclError:
                    pass

        callit.__name__ = getattr(func, "__name__", type(func).__name__)
        name = self._register(callit, needcleanup=0)
        return self.tk.call("after", ms, name)

    after._nexora = True
    tk.Misc.after = after


installer_minuteries_sures()
ECHELLE = 1.0  # agrandissement de l'affichage (écran à 125 %, 150 %…) ; fixé au démarrage par app.py


def px(n):
    """Taille en pixels adaptée à l'écran : les largeurs grandissent avec le texte."""
    return int(round(n * ECHELLE))


def _fenetre(objet):
    try:
        return objet.winfo_toplevel()
    except Exception:
        return None


def action(f):
    """Affiche proprement les erreurs métier (ValueError, droit refusé) au lieu de planter."""

    @functools.wraps(f)
    def enveloppe(self, *a, **k):
        try:
            return f(self, *a, **k)
        except DroitRefuse as e:
            messagebox.showwarning("Action impossible", str(e), parent=_fenetre(self))
        except ValueError as e:
            messagebox.showerror("Attention", str(e), parent=_fenetre(self))
        except OSError as e:
            messagebox.showerror("Fichier", f"Opération impossible sur le fichier :\n{e}", parent=_fenetre(self))

    return enveloppe


def zone_travail(widget):
    """(x, y, largeur, hauteur) de la partie utile de l'écran : sous Windows, l'écran SANS la barre des tâches."""
    try:
        import ctypes
        from ctypes import wintypes
        r = wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(r), 0):  # SPI_GETWORKAREA
            return r.left, r.top, r.right - r.left, r.bottom - r.top
    except Exception:
        pass
    return 0, 0, widget.winfo_screenwidth(), widget.winfo_screenheight() - 60  # hors Windows : on garde une marge


def centrer(fenetre, parent=None, largeur=None, hauteur=None):
    """Taille et place une fenêtre pour qu'elle tienne ENTIÈREMENT dans la zone utile de l'écran (barre de titre comprise,
    au-dessus de la barre des tâches) : les boutons du bas restent toujours visibles."""
    fenetre.update_idletasks()
    zx, zy, zl, zh = zone_travail(fenetre)
    barre = px(40)  # barre de titre et bords de la fenêtre
    w = min(largeur or fenetre.winfo_reqwidth(), zl - px(16))
    h = min(hauteur or fenetre.winfo_reqheight(), zh - barre)
    if parent is not None and parent.winfo_ismapped():
        x = parent.winfo_rootx() + max(0, (parent.winfo_width() - w) // 2)
        y = parent.winfo_rooty() + max(0, (parent.winfo_height() - h) // 3)
    else:
        x = zx + max(0, (zl - w) // 2)
        y = zy + max(0, (zh - h - barre) // 3)
    x = max(zx, min(x, zx + zl - w - px(8)))
    y = max(zy, min(y, zy + zh - h - barre))
    fenetre.geometry(f"{w}x{h}+{x}+{y}")


def elargir_liste(combo, libelles):
    """La liste qui se déroule est aussi large que son texte le plus long (même si le champ, lui, est plus étroit)."""
    import tkinter.font as tkfont
    try:
        police = tkfont.Font(family=POLICE, size=10)
        besoin = max((police.measure(str(l)) for l in libelles), default=0) + px(34)
        extra = besoin - combo.winfo_reqwidth()
    except tk.TclError:
        return
    if extra > 0:
        nom = f"Liste{extra}.TCombobox"
        ttk.Style(combo).configure(nom, postoffset=(0, 0, extra, 0))
        combo.configure(style=nom)


def nombre_ou_vide(valeur):
    """Pour l'affichage d'une cellule : None -> '', nombre -> formaté."""
    return "" if valeur is None else valeur


def periode_defaut(jours=30):
    fin = datetime.date.today()
    return (fin - datetime.timedelta(days=jours)).strftime("%d/%m/%Y"), fin.strftime("%d/%m/%Y")


def debut_mois():
    return datetime.date.today().replace(day=1).strftime("%d/%m/%Y")


def lire_periode(du, au):
    """Deux textes jj/mm/aaaa -> (iso, iso), dans l'ordre."""
    d, a = date_iso(du), date_iso(au)
    if d > a:
        raise ValueError("La date de début est après la date de fin.")
    return d, a


# ---------------------------------------------------------------- tableau triable
class Tableau(ttk.Frame):
    """Treeview avec défilement, lignes alternées, tri au clic sur un en-tête, couleurs d'état (tags).
    colonnes : [(clé, titre, largeur, ancre 'w'|'e'|'center')]."""

    def __init__(self, parent, colonnes, hauteur=15, selection="browse", sur_double_clic=None, sur_selection=None):
        super().__init__(parent)
        self.colonnes = colonnes
        self.tree = ttk.Treeview(self, columns=[c[0] for c in colonnes], show="headings", height=hauteur, selectmode=selection)
        for cle, titre, largeur, ancre in colonnes:
            self.tree.heading(cle, text=titre, anchor=ancre if ancre != "e" else "e", command=lambda c=cle: self.trier(c))
            self.tree.column(cle, width=px(largeur), minwidth=px(40), anchor=ancre, stretch=largeur >= 160)
        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.tree.tag_configure("pair", background="#f3f9f6")
        self.tree.tag_configure("rupture", foreground=theme.ROUGE)
        self.tree.tag_configure("alerte", foreground="#a65e00")
        self.tree.tag_configure("annule", foreground="#98aaa2")
        self.tree.tag_configure("inactif", foreground="#98aaa2")
        self.tree.tag_configure("positif", foreground=theme.BLEU)
        self.tree.tag_configure("groupe", background=theme.BLEU_CLAIR, font=(POLICE, 10, "bold"))
        self.tree.tag_configure("gras", font=(POLICE, 10, "bold"))
        self._donnees = []
        self._tri = (None, False)
        if sur_double_clic:
            self.tree.bind("<Double-1>", lambda e: self.tree.identify_row(e.y) and sur_double_clic())
            self.tree.bind("<Return>", lambda e: sur_double_clic())
        if sur_selection:
            self.tree.bind("<<TreeviewSelect>>", lambda e: sur_selection())

    def remplir(self, lignes, garder_selection=True):
        """lignes : [(iid, [valeurs], (tags…))]."""
        ancienne = self.selection() if garder_selection else None
        self._donnees = [(str(i), list(v), tuple(t or ())) for i, v, t in lignes]
        cle, inverse = self._tri
        if cle is not None:
            self._trier_donnees(cle, inverse)
        self._afficher()
        if ancienne and self.tree.exists(ancienne):
            self.tree.selection_set(ancienne)
            self.tree.see(ancienne)

    def _afficher(self):
        self.tree.delete(*self.tree.get_children())
        for n, (iid, valeurs, tags) in enumerate(self._donnees):
            t = tags + (("pair",) if n % 2 and "groupe" not in tags else ())
            self.tree.insert("", "end", iid=iid, values=["" if v is None else v for v in valeurs], tags=t)

    @staticmethod
    def _cle_tri(v):
        t = str(v or "").replace(" ", "").replace(" ", "")
        try:
            return (0, float(t.replace(",", ".")), "")
        except ValueError:
            pass
        try:  # dates jj/mm/aaaa
            return (0, float(datetime.datetime.strptime(t[:10], "%d/%m/%Y").toordinal()), "")
        except ValueError:
            return (1, 0.0, sans_accents(v))

    def _trier_donnees(self, cle, inverse):
        idx = [c[0] for c in self.colonnes].index(cle)
        self._donnees.sort(key=lambda d: self._cle_tri(d[1][idx] if idx < len(d[1]) else ""), reverse=inverse)

    def trier(self, cle):
        inverse = self._tri[0] == cle and not self._tri[1]
        self._tri = (cle, inverse)
        self._trier_donnees(cle, inverse)
        self._afficher()
        for c, titre, _l, _a in self.colonnes:
            self.tree.heading(c, text=titre + ((" ▼" if inverse else " ▲") if c == cle else ""))

    def selection(self):
        s = self.tree.selection()
        return s[0] if s else None

    def selection_id(self):
        s = self.selection()
        return int(s) if s and s.lstrip("-").isdigit() else None

    def selections_ids(self):
        return [int(s) for s in self.tree.selection() if s.lstrip("-").isdigit()]

    def selectionner(self, iid):
        iid = str(iid)
        if self.tree.exists(iid):
            self.tree.selection_set(iid)
            self.tree.focus(iid)
            self.tree.see(iid)

    def lignes_affichees(self):
        """[(valeurs)] dans l'ordre affiché (pour l'export)."""
        return [v for _i, v, _t in self._donnees]


# ---------------------------------------------------------------- formulaire modal
class Formulaire(tk.Toplevel):
    """Fenêtre de saisie modale. champs : [(clé, libellé, genre, options)] avec genre :
    'texte' | 'secret' | 'nombre' | 'date' | 'choix' (options = [(valeur, libellé)]) | 'case' | 'zone' | 'info'.
    valider(valeurs) est appelée au clic : si elle lève ValueError, le message s'affiche et la fenêtre reste ouverte ;
    sinon son résultat est rendu par demander()."""

    def __init__(self, parent, titre, champs, valeurs=None, valider=None, bouton="Enregistrer", intro="", largeur=44):
        super().__init__(parent)
        self.withdraw()
        self.title(titre)
        self.transient(parent)
        self.resizable(False, False)
        self.configure(background=theme.BLEU_PALE)
        self.resultat = None
        self.valider = valider
        self.widgets, self.vars, self.choix = {}, {}, {}
        self.secrets, zone_secret = [], None  # champs mot de passe : une case « Afficher » les montre en clair
        valeurs = valeurs or {}
        cadre = ttk.Frame(self, padding=(18, 14, 18, 10))
        cadre.pack(fill="both", expand=True)
        ligne = 0
        if intro:
            ttk.Label(cadre, text=intro, wraplength=px(460), justify="left", foreground="#35594b").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
            ligne = 1
        premier = None
        # Les champs peuvent être répartis en colonnes : un élément (clé, "", "colonne") commence une nouvelle colonne.
        multi = any(c[2] == "colonne" for c in champs)
        corps = ttk.Frame(cadre)
        corps.grid(row=ligne, column=0, columnspan=2, sticky="nsew")
        ligne_corps, n_col, ligne = ligne, 0, 0
        zone = ttk.Frame(corps)
        zone.grid(row=0, column=0, sticky="nw")
        zone.columnconfigure(1, weight=1)
        for cle, libelle, genre, *options in champs:
            options = options[0] if options else None
            if genre == "colonne":
                n_col += 1
                zone = ttk.Frame(corps)
                zone.grid(row=0, column=n_col, sticky="nw", padx=(px(28), 0))
                zone.columnconfigure(1, weight=1)
                ligne = 0
                continue
            if genre == "info":
                ttk.Label(zone, text=libelle, wraplength=px(400 if multi else 520), justify="left", style="Info.TLabel").grid(
                    row=ligne, column=0, columnspan=2, sticky="w", pady=(8 if ligne else 0, 2))
                ligne += 1
                continue
            if genre != "case":
                ttk.Label(zone, text=libelle).grid(row=ligne, column=0, sticky="nw", padx=(0, 12), pady=3)
            v = valeurs.get(cle)
            if genre == "case":
                var = tk.BooleanVar(value=bool(v))
                w = ttk.Checkbutton(zone, text=libelle, variable=var)
                w.grid(row=ligne, column=0, columnspan=2, sticky="w", pady=3)
            elif genre == "choix":
                var = tk.StringVar()
                paires = list(options or [])
                self.choix[cle] = paires
                w = ttk.Combobox(zone, textvariable=var, values=[l for _v, l in paires], state="readonly", width=largeur - 2)
                elargir_liste(w, [l for _v, l in paires])
                for val, lib in paires:
                    if val == v or (v is None and val in (None, "", 0)):
                        var.set(lib)
                        break
                w.grid(row=ligne, column=1, sticky="ew", pady=3)
            elif genre == "zone":
                var = None
                w = tk.Text(zone, width=largeur, height=4, font=(POLICE, 10), relief="solid", bd=1, wrap="word")
                w.insert("1.0", "" if v is None else str(v))
                w.grid(row=ligne, column=1, sticky="ew", pady=3)
            else:
                var = tk.StringVar(value="" if v is None else (date_fr(v) if genre == "date" and v else str(v)))
                w = ttk.Entry(zone, textvariable=var, width=largeur, show="•" if genre == "secret" else "")
                w.grid(row=ligne, column=1, sticky="ew", pady=3)
                w.bind("<Return>", lambda e: self.soumettre())
                if genre == "secret":
                    self.secrets.append(w)
                    zone_secret = zone
            if premier is None and genre not in ("case",):
                premier = w
            self.widgets[cle] = (genre, w)
            self.vars[cle] = var
            ligne += 1
        self.voir_secret = tk.BooleanVar(value=False)
        if self.secrets:
            texte = "Afficher le mot de passe" if len(self.secrets) == 1 else "Afficher les mots de passe"
            ttk.Checkbutton(zone_secret, text=texte, variable=self.voir_secret, command=self._montrer_secrets, takefocus=False).grid(
                row=zone_secret.grid_size()[1], column=1, sticky="w", pady=(0, 3))
        self.erreur = ttk.Label(cadre, text="", foreground=theme.ROUGE, wraplength=px(700 if multi else 460), justify="left")
        self.erreur.grid(row=ligne_corps + 1, column=0, columnspan=2, sticky="w", pady=(6, 0))
        boutons = ttk.Frame(cadre)
        boutons.grid(row=ligne_corps + 2, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(boutons, text="Annuler", command=self.destroy).pack(side="right", padx=(8, 0))
        ttk.Button(boutons, text=bouton, style="Accent.TButton", command=self.soumettre).pack(side="right")
        self.bind("<Escape>", lambda e: self.destroy())
        cadre.columnconfigure(1, weight=1)
        centrer(self, parent)
        self.deiconify()
        self.grab_set()
        if premier is not None:
            self.after(80, premier.focus_set)

    def _montrer_secrets(self):
        for w in self.secrets:
            w.configure(show="" if self.voir_secret.get() else "•")

    def valeurs(self):
        res = {}
        for cle, (genre, w) in self.widgets.items():
            if genre == "case":
                res[cle] = self.vars[cle].get()
            elif genre == "choix":
                lib = self.vars[cle].get()
                res[cle] = next((v for v, l in self.choix[cle] if l == lib), None)
            elif genre == "zone":
                res[cle] = w.get("1.0", "end").strip()
            else:
                res[cle] = self.vars[cle].get().strip()
        return res

    def soumettre(self):
        valeurs = self.valeurs()
        try:
            self.resultat = self.valider(valeurs) if self.valider else valeurs
            if self.resultat is None:
                self.resultat = True
        except DroitRefuse as e:
            self.erreur.config(text=str(e))
            return
        except ValueError as e:
            self.erreur.config(text=str(e))
            return
        self.destroy()


def demander(parent, titre, champs, valeurs=None, valider=None, bouton="Enregistrer", intro="", largeur=44):
    f = Formulaire(parent, titre, champs, valeurs, valider, bouton, intro, largeur)
    parent.wait_window(f)
    return f.resultat


def message_copiable(parent, titre, texte, valeur, consigne=""):
    """Affiche une valeur importante (code de secours, code PC) avec un bouton Copier."""
    f = tk.Toplevel(parent)
    f.withdraw()
    f.title(titre)
    f.transient(parent)
    f.configure(background=theme.BLEU_PALE)
    c = ttk.Frame(f, padding=20)
    c.pack(fill="both", expand=True)
    ttk.Label(c, text=texte, wraplength=px(440), justify="left").pack(anchor="w")
    e = ttk.Entry(c, font=(POLICE, 16, "bold"), justify="center", width=26)
    e.insert(0, valeur)
    e.configure(state="readonly")
    e.pack(fill="x", pady=12)

    def copier():
        f.clipboard_clear()
        f.clipboard_append(valeur)
        b.configure(text="Copié ✓")

    b = ttk.Button(c, text="Copier", command=copier)
    b.pack()
    if consigne:
        ttk.Label(c, text=consigne, wraplength=px(440), justify="left", foreground=theme.ROUGE).pack(anchor="w", pady=(12, 0))
    ttk.Button(c, text="J'ai bien noté", style="Accent.TButton", command=f.destroy).pack(pady=(14, 0))
    centrer(f, parent)
    f.deiconify()
    f.grab_set()
    parent.wait_window(f)


# ---------------------------------------------------------------- recherche d'article (avec douchette)
class SelecteurArticle(ttk.Frame):
    """Champ de recherche + liste de résultats. Taper une partie de la référence, de la désignation ou de la dimension ;
    une douchette (lecteur de codes-barres) tape le code puis « Entrée » : l'article est choisi directement.
    sur_choix(article) est appelée avec la fiche de l'article choisi."""

    def __init__(self, parent, base, sur_choix, depot_id=None, hauteur=7, filtre_ids=None, sur_saisie=None):
        super().__init__(parent)
        self.base, self.sur_choix = base, sur_choix
        self.depot_id = depot_id
        self.filtre_ids = filtre_ids
        self.var = tk.StringVar()
        self._apres = None
        self._resultats = []
        haut = ttk.Frame(self)
        haut.pack(fill="x")
        ttk.Label(haut, text="Rechercher").pack(side="left", padx=(0, 6))
        self.entree = ttk.Entry(haut, textvariable=self.var, font=(POLICE, 11))
        self.entree.pack(side="left", fill="x", expand=True)
        self.info = ttk.Label(self, text="Tapez une référence, un nom ou un diamètre — ou scannez le code-barres.", foreground="#56756a")
        self.info.pack(anchor="w", pady=(2, 2))
        cadre = ttk.Frame(self)
        cadre.pack(fill="both", expand=True)
        self.liste = tk.Listbox(cadre, height=hauteur, font=(POLICE, 10), activestyle="dotbox", selectbackground=theme.BLEU,
                                relief="solid", bd=1, highlightthickness=0, exportselection=False)
        sb = ttk.Scrollbar(cadre, orient="vertical", command=self.liste.yview)
        self.liste.configure(yscrollcommand=sb.set)
        self.liste.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        self.var.trace_add("write", lambda *a: self._planifier())
        self.entree.bind("<Return>", self._entree)
        self.entree.bind("<Down>", lambda e: self._descendre())
        self.liste.bind("<Return>", lambda e: self._choisir_liste())
        self.liste.bind("<Double-1>", lambda e: self._choisir_liste())
        # un clic (ou les flèches) choisit tout de suite l'article surligné : ce qui est surligné est toujours ce qui sera ajouté
        self.liste.bind("<<ListboxSelect>>", lambda e: self._apercu())
        self.sur_saisie = sur_saisie
        self.liste.bind("<Up>", lambda e: self._monter())

    def _planifier(self):
        if self.sur_saisie:
            self.sur_saisie()  # nouvelle recherche : l'article choisi avant ne compte plus
        if self._apres:
            self.after_cancel(self._apres)
        self._apres = self.after(180, self.rechercher)

    def _apercu(self):
        sel = self.liste.curselection()
        if sel and sel[0] < len(self._resultats):
            self._choisir(self._resultats[sel[0]]["id"], focus=False)

    def rechercher(self):
        self._apres = None
        texte = self.var.get().strip()
        self.liste.delete(0, "end")
        self._resultats = []
        if not texte:
            self.info.config(text="Tapez une référence, un nom ou un diamètre — ou scannez le code-barres.")
            return
        try:
            res = self.base.liste_articles(recherche=texte, depot_id=self.depot_id, limite=60)
        except ValueError as e:
            self.info.config(text=str(e))
            return
        if self.filtre_ids is not None:
            res = [a for a in res if a["id"] in self.filtre_ids]
        self._resultats = res
        for a in res:
            dim = f"  {a['dimension']}" if a["dimension"] else ""
            qte = f"   [{fmt_qte(a['quantite'])} {a['unite']}]"
            self.liste.insert("end", f"{a['reference']}  —  {a['designation']}{dim}{qte}")
            if a["quantite"] <= 0:
                self.liste.itemconfigure("end", foreground=theme.ROUGE)
        n = len(res)
        self.info.config(text=("Aucun article trouvé." if not n else f"{n}{'+' if n >= 60 else ''} article(s) — "
                               "↓ puis Entrée (ou double-clic) pour choisir."))
        if n:
            self.liste.selection_set(0)

    def _descendre(self):
        if self._resultats:
            self.liste.focus_set()
            if not self.liste.curselection():
                self.liste.selection_set(0)
            self.liste.activate(self.liste.curselection()[0])
        return "break"

    def _monter(self):
        sel = self.liste.curselection()
        if sel and sel[0] == 0:
            self.entree.focus_set()
            return "break"
        return None

    def _entree(self, _e=None):
        texte = self.var.get().strip()
        if not texte:
            return "break"
        try:
            exact = self.base.trouver_article(texte)
        except ValueError:
            exact = None
        if exact and (self.filtre_ids is None or exact["id"] in self.filtre_ids):
            self._choisir(exact["id"])
        elif self._apres:  # la recherche n'est pas encore partie : la lancer puis choisir s'il n'y a qu'un résultat
            self.after_cancel(self._apres)
            self.rechercher()
            if len(self._resultats) == 1:
                self._choisir(self._resultats[0]["id"])
        elif len(self._resultats) == 1:
            self._choisir(self._resultats[0]["id"])
        elif self._resultats:
            self._descendre()
        return "break"

    def _choisir_liste(self):
        sel = self.liste.curselection()
        if sel and sel[0] < len(self._resultats):
            self._choisir(self._resultats[sel[0]]["id"])
        return "break"

    def _choisir(self, article_id, focus=True):
        try:
            a = self.base.article(article_id)
        except ValueError as e:
            messagebox.showerror("Article", str(e), parent=_fenetre(self))
            return
        self.sur_choix(a, focus=focus)

    def vider(self):
        self.var.set("")
        self.liste.delete(0, "end")
        self._resultats = []
        self.entree.focus_set()


class Defilant(ttk.Frame):
    """Cadre avec barre de défilement verticale (pour les écrans longs) : la barre n'apparaît que si le contenu dépasse,
    par exemple sur un petit écran de portable ou avec un affichage agrandi."""

    def __init__(self, parent):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, highlightthickness=0, bd=0, background=theme.BLEU_PALE)
        self.sb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.interieur = ttk.Frame(self.canvas)
        self._fen = self.canvas.create_window((0, 0), window=self.interieur, anchor="nw")
        self.canvas.configure(yscrollcommand=self.sb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.interieur.bind("<Configure>", self._maj)
        self.canvas.bind("<Configure>", self._maj)
        self.canvas.bind("<Enter>", lambda e: self.canvas.bind_all("<MouseWheel>", self._molette))
        self.canvas.bind("<Leave>", lambda e: self.canvas.unbind_all("<MouseWheel>"))
        self.bind("<Destroy>", lambda e: self.canvas.unbind_all("<MouseWheel>") if e.widget is self else None)

    def _maj(self, _e=None):
        self.canvas.itemconfigure(self._fen, width=self.canvas.winfo_width())
        self.canvas.configure(scrollregion=(0, 0, self.canvas.winfo_width(), self.interieur.winfo_reqheight()))
        besoin = self.interieur.winfo_reqheight() > self.canvas.winfo_height() + 1
        if besoin and not self.sb.winfo_ismapped():
            self.sb.pack(side="right", fill="y", before=self.canvas)
        elif not besoin and self.sb.winfo_ismapped():
            self.sb.pack_forget()
            self.canvas.yview_moveto(0)

    def _molette(self, e):
        if not self.sb.winfo_ismapped():
            return
        try:
            self.canvas.yview_scroll(int(-e.delta / 120) or (-1 if e.delta > 0 else 1), "units")
        except tk.TclError:
            pass


def carte_kpi(parent, titre, valeur, note="", alerte=False):
    f = ttk.Frame(parent, style="Kpi.TFrame", padding=(12, 8))
    tk.Frame(f, background=theme.JAUNE if not alerte else theme.ROUGE, height=3).pack(fill="x", pady=(0, 6))
    ttk.Label(f, text=titre.upper(), style="KpiTitre.TLabel").pack(anchor="w")
    ttk.Label(f, text=valeur, style="KpiAlerte.TLabel" if alerte else "KpiValeur.TLabel").pack(anchor="w")
    if note:
        ttk.Label(f, text=note, style="KpiNote.TLabel", wraplength=px(170), justify="left").pack(anchor="w")
    return f


def titre_ecran(parent, titre, sous_titre=""):
    f = ttk.Frame(parent)
    ttk.Label(f, text=titre, style="Titre.TLabel").pack(anchor="w")
    if sous_titre:
        ttk.Label(f, text=sous_titre, style="SousTitre.TLabel", wraplength=px(900), justify="left").pack(anchor="w", pady=(0, 2))
    return f
