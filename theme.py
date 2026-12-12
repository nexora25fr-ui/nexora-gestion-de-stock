"""Habillage visuel de NEXORA - GESTION DE STOCK (repris de la Gestion commerciale pour une gamme cohérente) : couleurs de la marque (vert émeraude + or, comme la carte de visite), reliefs, ombres, dégradés.

Tkinter ne sait pas faire de vraie 3D : l'effet « 3D » est obtenu avec des dégradés, des ombres portées, des
biseaux (bords clairs en haut/à gauche, sombres en bas/à droite) et un logo en cube dessiné en perspective."""
import tkinter as tk
from tkinter import ttk

VERSION = "1.1.0"
SOUS_TITRE = "G E S T I O N   D E   S T O C K"
ECHELLE = 1.0  # fixé au démarrage (écrans agrandis à 125 %, 150 %…)

MARINE = "#04251e"
BLEU = "#0b6b52"
BLEU_CLAIR = "#dcece5"
BLEU_PALE = "#eef5f1"
JAUNE = "#d9a73a"
JAUNE_CLAIR = "#f3d98b"
JAUNE_FONCE = "#9a6f1f"
TEXTE = "#14302a"
BLANC = "#ffffff"
ROUGE = "#b00020"
POLICE = "Segoe UI"


def _mix(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def appliquer(racine, echelle=1.0):
    """Thème commun : à appeler une fois sur la fenêtre principale."""
    st = ttk.Style(racine)
    st.theme_use("clam")
    racine.configure(background=BLEU_PALE)
    racine.option_add("*Toplevel.background", BLEU_PALE)
    racine.option_add("*Font", (POLICE, 10))
    racine.option_add("*TLabel.Font", "")  # les étiquettes ttk prennent la police de leur style (titres, chiffres clés)
    st.configure(".", background=BLEU_PALE, foreground=TEXTE, font=(POLICE, 10), bordercolor="#9cc2b4", lightcolor=BLANC, darkcolor="#86b0a0")
    st.configure("TFrame", background=BLEU_PALE)
    st.configure("TLabel", background=BLEU_PALE, foreground=TEXTE)
    st.configure("TCheckbutton", background=BLEU_PALE)
    st.configure("TRadiobutton", background=BLEU_PALE)
    # boutons : biseau en relief, qui s'enfonce au clic
    st.configure("TButton", background=BLEU_CLAIR, foreground=MARINE, relief="raised", borderwidth=2, padding=(10, 4),
                 bordercolor="#6fa391", lightcolor=BLANC, darkcolor="#86b0a0", focuscolor=BLEU_CLAIR)
    st.map("TButton", background=[("pressed", "#b9d7ca"), ("active", "#eaf5f0")], relief=[("pressed", "sunken")])
    st.configure("Accent.TButton", background=JAUNE, foreground=MARINE, font=(POLICE, 10, "bold"), padding=(16, 7),
                 bordercolor=JAUNE_FONCE, lightcolor=JAUNE_CLAIR, darkcolor=JAUNE_FONCE, focuscolor=JAUNE)
    st.map("Accent.TButton", background=[("pressed", "#c4952c"), ("active", JAUNE_CLAIR)], relief=[("pressed", "sunken")])
    st.configure("Lien.TButton", background=BLANC, foreground=BLEU, relief="flat", borderwidth=0, padding=2, font=(POLICE, 9, "underline"))
    st.map("Lien.TButton", foreground=[("active", MARINE)], background=[("active", BLANC)])
    # champs de saisie
    st.configure("TEntry", fieldbackground=BLANC, bordercolor="#6fa391", lightcolor="#c5ddd3", darkcolor="#86b0a0", padding=4)
    st.configure("TCombobox", fieldbackground=BLANC, bordercolor="#6fa391", padding=3)
    # onglets : l'onglet actif « sort » du cadre
    st.configure("TNotebook", background=BLEU_PALE, borderwidth=0, tabmargins=(2, 6, 2, 0))
    st.configure("TNotebook.Tab", background="#c5ddd3", foreground="#35594b", padding=(5, 5), bordercolor="#86b0a0",
                 lightcolor=BLANC, darkcolor="#86b0a0", font=(POLICE, 10))
    st.map("TNotebook.Tab", background=[("selected", BLANC), ("active", "#e2f0ea")], foreground=[("selected", BLEU)],
           padding=[("selected", (9, 7))], font=[("selected", (POLICE, 10, "bold"))])
    # tableaux : en-têtes bombés bleu marine
    st.configure("Treeview", rowheight=int(26 * echelle), background=BLANC, fieldbackground=BLANC, bordercolor="#9cc2b4")
    st.map("Treeview", background=[("selected", BLEU)], foreground=[("selected", BLANC)])
    st.configure("Treeview.Heading", background=BLEU, foreground=BLANC, relief="raised", borderwidth=2, padding=(6, 5),
                 font=(POLICE, 10, "bold"), lightcolor="#3f9a7c", darkcolor=MARINE, bordercolor=MARINE)
    st.map("Treeview.Heading", background=[("active", "#16805f")])
    # cartes (tableau de bord, cadres titrés) : relief + titre bleu
    st.configure("TLabelframe", background=BLEU_PALE, relief="raised", borderwidth=2, bordercolor="#9cc2b4",
                 lightcolor=BLANC, darkcolor="#9cc2b4")
    st.configure("TLabelframe.Label", background=BLEU_PALE, foreground=BLEU, font=(POLICE, 10, "bold"))
    st.configure("Barre.TFrame", background=BLEU_CLAIR, relief="raised", borderwidth=1)
    st.configure("Barre.TLabel", background=BLEU_CLAIR, foreground=MARINE)
    st.configure("Carte.TFrame", background=BLANC)
    st.configure("Carte.TLabel", background=BLANC, foreground=TEXTE)
    st.configure("Carte.TCheckbutton", background=BLANC, foreground=TEXTE)
    st.configure("Erreur.TLabel", background=BLANC, foreground=ROUGE, font=(POLICE, 9, "bold"))
    st.configure("TScrollbar", background=BLEU_CLAIR, bordercolor="#9cc2b4", troughcolor=BLEU_PALE, arrowcolor=BLEU)
    # --- NEXORA Stock : titres d'écran, cartes chiffrées, bouton danger
    st.configure("Titre.TLabel", background=BLEU_PALE, foreground=MARINE, font=(POLICE, 16, "bold"))
    st.configure("SousTitre.TLabel", background=BLEU_PALE, foreground="#56756a", font=(POLICE, 10))
    st.configure("Kpi.TFrame", background=BLANC, relief="raised", borderwidth=1)
    st.configure("KpiTitre.TLabel", background=BLANC, foreground="#56756a", font=(POLICE, 9, "bold"))
    st.configure("KpiValeur.TLabel", background=BLANC, foreground=MARINE, font=(POLICE, 18, "bold"))
    st.configure("KpiAlerte.TLabel", background=BLANC, foreground=ROUGE, font=(POLICE, 18, "bold"))
    st.configure("KpiNote.TLabel", background=BLANC, foreground="#56756a", font=(POLICE, 8))
    st.configure("Danger.TButton", background="#f6dcdc", foreground=ROUGE, bordercolor="#d79a9a", lightcolor=BLANC,
                 darkcolor="#d79a9a", focuscolor="#f6dcdc")
    st.map("Danger.TButton", background=[("pressed", "#eec4c4"), ("active", "#fbeaea")], relief=[("pressed", "sunken")])
    st.configure("Info.TLabel", background=BLEU_PALE, foreground=BLEU, font=(POLICE, 9, "bold"))
    st.configure("Total.TLabel", background=BLEU_PALE, foreground=MARINE, font=(POLICE, 12, "bold"))
    return st


MENU_FOND = "#063a2e"
MENU_ACTIF = "#0b6b52"
MENU_SURVOL = "#0a4d3d"
MENU_TEXTE = "#d8ede4"
MENU_SECTION = "#86b0a0"


def lignes_identite(infos):
    """Lignes d'information de l'établissement à afficher (celles qui sont renseignées)."""
    infos = infos or {}
    nom = (infos.get("nom") or "").strip()
    contacts = " · ".join(x for x in ((infos.get("telephone") or "").strip(), (infos.get("email") or "").strip()) if x)
    return {
        "nom": nom,
        "adresse": (infos.get("adresse") or "").strip(),
        "contacts": contacts,
        "mention": (infos.get("pied_page") or "").strip(),
    }


def degrade(canvas, w, h, haut, bas, balise="fond"):
    canvas.delete(balise)
    pas = 2
    for y in range(0, h, pas):
        canvas.create_rectangle(0, y, w, y + pas, outline="", fill=_mix(haut, bas, y / max(h - 1, 1)), tags=balise)
    canvas.tag_lower(balise)


def _faces(x, y, c):
    k = c * 0.5
    haut = [x, y - c, x + c, y - c + k, x, y - c + 2 * k, x - c, y - c + k]
    p0, p1, p2 = (x - c, y - c + k), (x, y - c + 2 * k), (x + c, y - c + k)
    gauche = [*p0, *p1, p1[0], p1[1] + c, p0[0], p0[1] + c]
    droite = [*p1, *p2, p2[0], p2[1] + c, p1[0], p1[1] + c]
    return haut, gauche, droite, p1


def cube(canvas, x, y, c, balise="logo"):
    """Logo : cube en perspective (trois faces d'éclairages différents) portant un « N »."""
    k = c * 0.5
    haut, gauche, droite, p1 = _faces(x, y, c)
    ombre = [x - c + 5, y + k + 6, x + 5, y + 2 * k + 8, x + c + 5, y + k + 6, x + 5, y + 8]
    canvas.create_polygon(ombre, fill=_mix(MARINE, "#000000", 0.4), outline="", tags=balise)
    canvas.create_polygon(gauche, fill=JAUNE, outline=JAUNE_FONCE, tags=balise)
    canvas.create_polygon(droite, fill=JAUNE_FONCE, outline="#6e4e12", tags=balise)
    canvas.create_polygon(haut, fill=JAUNE_CLAIR, outline=JAUNE_FONCE, tags=balise)
    canvas.create_text(x - c * 0.5, p1[1] + c * 0.32, text="N", fill=MARINE, font=(POLICE, int(c * 0.55), "bold"), tags=balise)


def texte_relief(canvas, x, y, texte, taille, ancre="w", couleur=BLANC, balise="titre", espace=False):
    """Lettrage en relief : ombre portée sombre + reflet clair + face blanche."""
    police = (POLICE, taille, "bold")
    t = " ".join(texte) if espace else texte
    for dx, dy, col in ((4, 4, "#021510"), (3, 3, "#03211a"), (2, 2, "#06302a"), (-1, -1, "#a8dcc8"), (0, 0, couleur)):
        canvas.create_text(x + dx, y + dy, text=t, anchor=ancre, fill=col, font=police, tags=balise)


class Bandeau(tk.Canvas):
    """Bandeau d'en-tête de la fenêtre principale : dégradé, logo cube, lettrage en relief, informations de l'établissement."""

    HAUTEUR = 84

    def __init__(self, parent, nom_logiciel="NEXORA"):
        self.HAUTEUR = int(84 * ECHELLE)
        super().__init__(parent, height=self.HAUTEUR, highlightthickness=0, bd=0, background=MARINE)
        self.infos = {}
        self.bind("<Configure>", lambda e: self.dessiner())

    def maj(self, infos):
        self.infos = lignes_identite(infos)
        self.dessiner()

    def dessiner(self):
        w, h = self.winfo_width(), self.HAUTEUR
        if w < 50:
            return
        self.delete("all")
        degrade(self, w, h, MARINE, BLEU)
        self.create_rectangle(0, h - 4, w, h, fill=JAUNE, outline="")
        self.create_line(0, h - 4, w, h - 4, fill=JAUNE_CLAIR)
        e = ECHELLE
        cube(self, 46 * e, 42 * e, 22 * e)
        texte_relief(self, 84 * e, 30 * e, "NEXORA", 24)
        self.create_text(86 * e, 58 * e, text=SOUS_TITRE, anchor="w", fill=JAUNE_CLAIR, font=(POLICE, 8, "bold"))
        i = self.infos or {}
        y = 16 * e
        if i.get("nom"):
            self.create_text(w - 18 + 1, y + 1, text=i["nom"], anchor="e", fill="#021510", font=(POLICE, 13, "bold"))
            self.create_text(w - 18, y, text=i["nom"], anchor="e", fill=BLANC, font=(POLICE, 13, "bold"))
            y += 22 * e
        for cle in ("adresse", "contacts", "mention"):
            if i.get(cle):
                self.create_text(w - 18, y, text=i[cle], anchor="e", fill="#cfe8dd", font=(POLICE, 9))
                y += 16 * e


class EcranConnexion(tk.Canvas):
    """Écran d'accueil plein fenêtre : décor dégradé, identité de l'établissement à gauche, carte de connexion ombrée à droite.

    champs : [(cle, libelle, 'texte'|'secret')] ; au clic sur le bouton, rappelle valider(valeurs) qui retourne
    None (accepté) ou un message d'erreur à afficher dans la carte."""

    def __init__(self, parent, infos, titre, sous_titre, champs, bouton, valider, oublie=None, licence_texte=None, licence_alerte=False, licence_cb=None, liens=()):
        super().__init__(parent, highlightthickness=0, bd=0, background=MARINE)
        self.infos = lignes_identite(infos)
        self.titre, self.sous_titre, self.valider = titre, sous_titre, valider
        self.carte = tk.Frame(self, background=BLANC, bd=0, highlightthickness=1, highlightbackground="#9cc2b4")
        tk.Frame(self.carte, background=JAUNE, height=5).pack(fill="x")
        corps = ttk.Frame(self.carte, style="Carte.TFrame")
        corps.pack(fill="both", expand=True, padx=26, pady=(14, 20))
        ttk.Label(corps, text=titre, style="Carte.TLabel", font=(POLICE, 16, "bold"), foreground=BLEU).pack(anchor="w")
        ttk.Label(corps, text=sous_titre, style="Carte.TLabel", foreground="#56756a", wraplength=int(300 * ECHELLE), justify="left").pack(anchor="w", pady=(2, 12))
        self.vars, self.entrees = {}, {}
        for cle, libelle, genre in champs:
            ttk.Label(corps, text=libelle, style="Carte.TLabel").pack(anchor="w", pady=(6, 1))
            self.vars[cle] = tk.StringVar()
            e = ttk.Entry(corps, textvariable=self.vars[cle], width=34, show="•" if genre == "secret" else "")
            e.pack(fill="x")
            e.bind("<Return>", lambda _e: self.soumettre())
            self.entrees[cle] = e
            if genre == "secret":
                voir = tk.BooleanVar(value=False)
                ttk.Checkbutton(corps, text="Afficher le mot de passe", style="Carte.TCheckbutton", variable=voir,
                                command=lambda e=e, v=voir: e.configure(show="" if v.get() else "•")).pack(anchor="w", pady=(3, 0))
        self.erreur = ttk.Label(corps, text="", style="Erreur.TLabel", wraplength=int(300 * ECHELLE), justify="left")
        self.erreur.pack(anchor="w", pady=(10, 0))
        self.bouton = ttk.Button(corps, text=bouton, style="Accent.TButton", command=self.soumettre)
        self.bouton.pack(fill="x", pady=(8, 0))
        if oublie:
            ttk.Button(corps, text="Mot de passe oublié ?", style="Lien.TButton", command=oublie).pack(pady=(10, 0))
        if licence_texte:
            tk.Frame(corps, background="#c5ddd3", height=1).pack(fill="x", pady=(12, 6))
            ttk.Label(corps, text=licence_texte, style="Erreur.TLabel" if licence_alerte else "Carte.TLabel", wraplength=int(300 * ECHELLE), justify="left").pack(anchor="w")
            if licence_cb:
                ttk.Button(corps, text="Activer une licence", style="Lien.TButton", command=licence_cb).pack(anchor="w", pady=(2, 0))
        for texte, commande in liens:  # ex. « Espace NEXORA (maintenance) », discret, en bas de la carte
            ttk.Button(corps, text=texte, style="Lien.TButton", command=commande).pack(anchor="e", pady=(8, 0))
        self.bind("<Configure>", lambda e: self.dessiner())
        premier = champs[0][0] if champs else None
        if premier:
            self.after(150, lambda: self.entrees[premier].focus_force())

    def soumettre(self):
        message = self.valider({cle: v.get() for cle, v in self.vars.items()})
        if message or self.winfo_exists():  # l'écran est détruit quand la connexion réussit
            self.montrer_erreur(message or "")

    def montrer_erreur(self, message):
        try:
            self.erreur.config(text=message)
        except tk.TclError:
            pass

    def dessiner(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 200 or h < 200:
            return
        self.delete("all")
        degrade(self, w, h, MARINE, BLEU)
        # décor : grands cubes translucides (simulés par des tons proches du fond)
        for x, y, c in ((w * 0.06, h * 0.86, 70), (w * 0.47, h * 0.14, 46), (w * 0.94, h * 0.84, 60)):
            haut, gauche, droite, _ = _faces(x, y, c)
            self.create_polygon(haut, fill=_mix(BLEU, BLANC, 0.12), outline="")
            self.create_polygon(gauche, fill=_mix(BLEU, BLANC, 0.05), outline="")
            self.create_polygon(droite, fill=_mix(BLEU, "#000000", 0.12), outline="")
        # panneau d'identité (gauche)
        gauche = w * 0.30 if w > 900 else w * 0.5
        cube(self, gauche, h * 0.24, 38)
        texte_relief(self, gauche, h * 0.24 + 76, "NEXORA", 40, ancre="center")
        self.create_text(gauche, h * 0.24 + 128, text=SOUS_TITRE, fill=JAUNE_CLAIR, font=(POLICE, 11, "bold"))
        self.create_line(gauche - 110, h * 0.24 + 152, gauche + 110, h * 0.24 + 152, fill=JAUNE, width=3)
        y = h * 0.24 + 182
        i = self.infos
        if i["nom"]:
            self.create_text(gauche + 1, y + 1, text=i["nom"], fill="#021510", font=(POLICE, 16, "bold"), width=w * 0.38 if w > 900 else w * 0.8)
            self.create_text(gauche, y, text=i["nom"], fill=BLANC, font=(POLICE, 16, "bold"), width=w * 0.38 if w > 900 else w * 0.8)
            y += 34
        for cle, couleur in (("adresse", "#d8ede4"), ("contacts", "#d8ede4"), ("mention", JAUNE_CLAIR)):
            if i[cle]:
                self.create_text(gauche, y, text=i[cle], fill=couleur, font=(POLICE, 10), width=w * 0.38 if w > 900 else w * 0.8)
                y += 22
        # carte (droite) avec ombre portée en plusieurs couches
        self.update_idletasks()
        cw, ch = max(self.carte.winfo_reqwidth(), 340), self.carte.winfo_reqheight()
        cx = w * 0.70 if w > 900 else w * 0.5
        cy = h * 0.5 if w > 900 else h * 0.74
        x0, y0 = cx - cw / 2, cy - ch / 2
        for d in range(14, 0, -2):
            self.create_rectangle(x0 - d + 8, y0 - d + 12, x0 + cw + d + 8, y0 + ch + d + 12, outline="", fill=_mix(BLEU, "#000000", 0.5 - d * 0.025))
        self.create_window(x0, y0, window=self.carte, anchor="nw", width=cw, height=ch)
