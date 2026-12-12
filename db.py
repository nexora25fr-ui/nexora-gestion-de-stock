"""Couche données et logique métier — NEXORA Gestion de stock (SQLite, bibliothèque standard uniquement).

Principes :
- Le stock est suivi PAR EMPLACEMENT (magasins et dépôts). Le coût moyen pondéré (CUMP) est commun à l'article.
- Tout mouvement passe par un BON : entrée, sortie, transfert ou ajustement d'inventaire. Rien n'est modifié ni supprimé :
  une erreur se corrige en ANNULANT le bon (mouvements inverses, motif obligatoire, réservé au directeur).
- Chaque action est signée (utilisateur, date et heure) dans le journal.
- Les montants sont en francs (FCFA par défaut) ; les quantités acceptent des décimales seulement si l'unité le permet
  (tonne, m³, kg…), jamais pour une pièce, une barre ou un sac.
- Espace NEXORA (1.1.0) : réservé à l'éditeur, ouvert par le code d'accès du jour (signé pour CE PC et CE jour). On y règle
  les droits des rôles et les rôles personnalisés, l'identité légale (verrouillée pour le directeur une fois la licence
  activée), la clé de licence ; on y lit le journal technique et on tient le carnet de maintenance.
"""
import datetime
import hashlib
import hmac
import json
import math
import os
import re
import sqlite3
import time
import unicodedata

import droits
import licence as licence_module

VERSION = "1.1.0"
NOM_LOGICIEL = "NEXORA - GESTION DE STOCK"
CODE_LOGICIEL = "NEXORA-STOCK"
DEVISE_DEFAUT = "FCFA"
SEUIL_JOURNAL = 1000  # lignes affichées dans le journal
EPS = 1e-9

CHAMPS_ENTREPRISE = [
    ("nom", "Nom de l'entreprise"),
    ("activite", "Activité (ex. Matériaux de construction et plomberie)"),
    ("adresse", "Adresse"),
    ("telephone", "Téléphone"),
    ("email", "E-mail"),
    ("ifu", "IFU"),
    ("rccm", "RCCM"),
    ("pied_page", "Mention en bas des documents"),
]
OPTIONS_DEFAUT = {"devise": DEVISE_DEFAUT, "stock_negatif": "0", "jours_dormant": "90", "dossier_sauvegarde_2": ""}
# Identité légale : une fois la licence activée, seul NEXORA la modifie (espace NEXORA) ; le directeur peut seulement remplir
# un champ encore vide. Le reste (activité, adresse, téléphone, e-mail, mention en bas des documents) reste au directeur.
IDENTITE_VERROUILLEE = ("nom", "ifu", "rccm")
NATURES_MAINTENANCE = ("Visite sur place", "Intervention à distance", "Mise à jour", "Formation", "Autre")
# Méthodes de l'espace NEXORA : utilisables sans compte (le technicien n'a pas le mot de passe du directeur), mais chacune
# exige le code d'accès du jour, signé par NEXORA pour CE PC.
METHODES_ADMIN = {"admin_ouvrir", "admin_etat", "admin_roles", "admin_enregistrer_role", "admin_supprimer_role",
                  "admin_retablir_role", "admin_identite", "admin_nouvelle_cle", "admin_journal_technique", "admin_maintenances",
                  "admin_noter_maintenance", "admin_intervention"}

GENRES = {"entree": "Entrée", "sortie": "Sortie", "transfert": "Transfert", "ajustement": "Ajustement d'inventaire"}
MOTIFS = {
    "entree": {
        "achat": "Achat / réception fournisseur",
        "retour_client": "Retour client",
        "stock_initial": "Stock initial (reprise)",
        "autre_entree": "Autre entrée",
    },
    "sortie": {
        "vente": "Vente au comptoir",
        "livraison": "Livraison client / chantier",
        "casse": "Casse / détérioration",
        "perte": "Perte / manquant constaté",
        "usage_interne": "Usage interne",
        "retour_fournisseur": "Retour au fournisseur",
        "autre_sortie": "Autre sortie",
    },
    "transfert": {"transfert": "Transfert entre emplacements"},
    "ajustement": {"inventaire": "Ajustement d'inventaire"},
}
PREFIXES = {"entree": "BE", "sortie": "BS", "transfert": "BT", "ajustement": "AJ"}
TITRES_BON = {"entree": "BON D'ENTRÉE", "sortie": "BON DE SORTIE", "transfert": "BON DE TRANSFERT", "ajustement": "AJUSTEMENT D'INVENTAIRE"}
DROIT_GENRE = {"entree": "entrees.saisir", "sortie": "sorties.saisir", "transfert": "transferts.saisir", "ajustement": "inventaire.valider"}
GENRES_DEPOT = {"magasin": "Magasin", "depot": "Dépôt"}

# Unités livrées avec le logiciel : (code, nom, décimales autorisées)
UNITES_DEFAUT = [
    ("pce", "Pièce", 0), ("barre", "Barre", 0), ("rouleau", "Rouleau", 0), ("sac", "Sac", 0), ("carton", "Carton", 0),
    ("paquet", "Paquet", 0), ("boite", "Boîte", 0), ("lot", "Lot", 0), ("jeu", "Jeu", 0), ("seau", "Seau", 0),
    ("bidon", "Bidon", 0), ("tube", "Tube", 0), ("feuille", "Feuille (tôle, contreplaqué)", 0), ("palette", "Palette", 0),
    ("voyage", "Voyage (camion)", 0), ("t", "Tonne", 1), ("kg", "Kilogramme", 1), ("m3", "Mètre cube (m³)", 1),
    ("m", "Mètre", 1), ("m2", "Mètre carré (m²)", 1), ("l", "Litre", 1),
]
# Pack de départ « Matériaux de construction & plomberie » : famille -> sous-familles
PACK_MATERIAUX = {
    "Tuyauterie PVC": ["Tubes PVC pression", "Tubes PVC évacuation", "Raccords PVC"],
    "Tuyauterie PPR": ["Tubes PPR", "Raccords PPR"],
    "Polyéthylène (PEHD)": ["Rouleaux PEHD", "Raccords à compression"],
    "Galvanisé et acier": ["Tubes galvanisés", "Raccords galvanisés"],
    "Robinetterie": ["Robinets", "Vannes", "Mitigeurs", "Flexibles"],
    "Sanitaire": ["WC", "Lavabos et éviers", "Douches", "Accessoires sanitaires"],
    "Colles et étanchéité": ["Colles", "Téflon et filasse", "Silicone et mastic"],
    "Ciment et liants": ["Ciment", "Chaux et plâtre"],
    "Fer et acier": ["Fer à béton", "Fil d'attache", "Treillis"],
    "Agrégats": ["Sable", "Gravier"],
    "Toiture": ["Tôles", "Accessoires de toiture"],
    "Bois et coffrage": [],
    "Quincaillerie": ["Visserie et pointes", "Outillage"],
    "Peinture": [],
    "Divers": [],
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS parametres (cle TEXT PRIMARY KEY, valeur TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS utilisateurs (
    id INTEGER PRIMARY KEY, login TEXT NOT NULL UNIQUE, nom TEXT NOT NULL, role TEXT NOT NULL,
    sel TEXT NOT NULL, empreinte TEXT NOT NULL, actif INTEGER NOT NULL DEFAULT 1,
    echecs INTEGER NOT NULL DEFAULT 0, verrou_jusqua TEXT NOT NULL DEFAULT '',
    cree_le TEXT NOT NULL DEFAULT (datetime('now', 'localtime')));
CREATE TABLE IF NOT EXISTS journal (
    id INTEGER PRIMARY KEY, horodatage TEXT NOT NULL, utilisateur TEXT NOT NULL, action TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '', sceau TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS depots (
    id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE COLLATE NOCASE, nom TEXT NOT NULL UNIQUE COLLATE NOCASE,
    genre TEXT NOT NULL CHECK (genre IN ('magasin', 'depot')), adresse TEXT NOT NULL DEFAULT '',
    responsable TEXT NOT NULL DEFAULT '', telephone TEXT NOT NULL DEFAULT '', actif INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS familles (
    id INTEGER PRIMARY KEY, nom TEXT NOT NULL COLLATE NOCASE, parent_id INTEGER NOT NULL DEFAULT 0,
    UNIQUE (parent_id, nom));
CREATE TABLE IF NOT EXISTS unites (
    id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE COLLATE NOCASE, nom TEXT NOT NULL,
    decimale INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS fournisseurs (
    id INTEGER PRIMARY KEY, nom TEXT NOT NULL UNIQUE COLLATE NOCASE, telephone TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '', adresse TEXT NOT NULL DEFAULT '', ifu TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '', actif INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS articles (
    id INTEGER PRIMARY KEY, reference TEXT NOT NULL UNIQUE COLLATE NOCASE, designation TEXT NOT NULL,
    famille_id INTEGER REFERENCES familles(id), marque TEXT NOT NULL DEFAULT '', dimension TEXT NOT NULL DEFAULT '',
    unite_id INTEGER NOT NULL REFERENCES unites(id), colis_nom TEXT NOT NULL DEFAULT '',
    colis_qte REAL NOT NULL DEFAULT 0, code_barres TEXT NOT NULL DEFAULT '', seuil REAL NOT NULL DEFAULT 0,
    prix_achat REAL NOT NULL DEFAULT 0, cump REAL NOT NULL DEFAULT 0, prix_vente REAL NOT NULL DEFAULT 0,
    fournisseur_id INTEGER REFERENCES fournisseurs(id), note TEXT NOT NULL DEFAULT '',
    actif INTEGER NOT NULL DEFAULT 1, cree_le TEXT NOT NULL DEFAULT (datetime('now', 'localtime')));
CREATE INDEX IF NOT EXISTS ix_articles_code_barres ON articles(code_barres);
CREATE TABLE IF NOT EXISTS stocks (
    article_id INTEGER NOT NULL REFERENCES articles(id), depot_id INTEGER NOT NULL REFERENCES depots(id),
    quantite REAL NOT NULL DEFAULT 0, PRIMARY KEY (article_id, depot_id)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS inventaires (
    id INTEGER PRIMARY KEY, numero TEXT NOT NULL UNIQUE, depot_id INTEGER NOT NULL REFERENCES depots(id),
    famille_id INTEGER REFERENCES familles(id), date TEXT NOT NULL,
    statut TEXT NOT NULL DEFAULT 'en_cours' CHECK (statut IN ('en_cours', 'valide', 'abandonne')),
    note TEXT NOT NULL DEFAULT '', utilisateur TEXT NOT NULL DEFAULT '', cree_le TEXT NOT NULL,
    valide_par TEXT NOT NULL DEFAULT '', valide_le TEXT NOT NULL DEFAULT '', bon_id INTEGER);
CREATE TABLE IF NOT EXISTS lignes_inventaire (
    inventaire_id INTEGER NOT NULL REFERENCES inventaires(id), article_id INTEGER NOT NULL REFERENCES articles(id),
    theorique REAL NOT NULL, compte REAL, cout REAL NOT NULL DEFAULT 0, compte_par TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (inventaire_id, article_id)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS bons (
    id INTEGER PRIMARY KEY, numero TEXT NOT NULL UNIQUE,
    genre TEXT NOT NULL CHECK (genre IN ('entree', 'sortie', 'transfert', 'ajustement')),
    motif TEXT NOT NULL, date TEXT NOT NULL, depot_id INTEGER NOT NULL REFERENCES depots(id),
    depot_dest_id INTEGER REFERENCES depots(id), fournisseur_id INTEGER REFERENCES fournisseurs(id),
    tiers TEXT NOT NULL DEFAULT '', reference_externe TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '',
    valeur REAL NOT NULL DEFAULT 0, utilisateur TEXT NOT NULL DEFAULT '', cree_le TEXT NOT NULL,
    annule INTEGER NOT NULL DEFAULT 0, annule_par TEXT NOT NULL DEFAULT '', annule_le TEXT NOT NULL DEFAULT '',
    motif_annulation TEXT NOT NULL DEFAULT '', inventaire_id INTEGER REFERENCES inventaires(id));
CREATE INDEX IF NOT EXISTS ix_bons_genre_date ON bons(genre, date);
CREATE TABLE IF NOT EXISTS lignes_bon (
    id INTEGER PRIMARY KEY, bon_id INTEGER NOT NULL REFERENCES bons(id),
    article_id INTEGER NOT NULL REFERENCES articles(id), quantite REAL NOT NULL, prix_unitaire REAL NOT NULL DEFAULT 0,
    depot_id INTEGER REFERENCES depots(id));
CREATE INDEX IF NOT EXISTS ix_lignes_bon ON lignes_bon(bon_id);
CREATE TABLE IF NOT EXISTS mouvements (
    id INTEGER PRIMARY KEY, date TEXT NOT NULL, horodatage TEXT NOT NULL,
    article_id INTEGER NOT NULL REFERENCES articles(id), depot_id INTEGER NOT NULL REFERENCES depots(id),
    quantite REAL NOT NULL, cout_unitaire REAL NOT NULL DEFAULT 0, stock_apres REAL NOT NULL DEFAULT 0,
    bon_id INTEGER NOT NULL REFERENCES bons(id), annulation INTEGER NOT NULL DEFAULT 0,
    utilisateur TEXT NOT NULL DEFAULT '', sceau TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS ix_mvt_article ON mouvements(article_id, date);
CREATE INDEX IF NOT EXISTS ix_mvt_depot ON mouvements(depot_id, date);
CREATE INDEX IF NOT EXISTS ix_mvt_bon ON mouvements(bon_id);
CREATE TABLE IF NOT EXISTS brouillons (
    utilisateur TEXT NOT NULL, genre TEXT NOT NULL, contenu TEXT NOT NULL, maj TEXT NOT NULL,
    PRIMARY KEY (utilisateur, genre)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS journal_technique (
    id INTEGER PRIMARY KEY, horodatage TEXT NOT NULL, evenement TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS maintenance (
    id INTEGER PRIMARY KEY, date TEXT NOT NULL, nature TEXT NOT NULL DEFAULT '', intervenant TEXT NOT NULL DEFAULT '',
    actions TEXT NOT NULL DEFAULT '', prochaine TEXT NOT NULL DEFAULT '', saisi_le TEXT NOT NULL);
"""

# Sceau : chaque ligne du journal et de l'historique des mouvements est scellée (empreinte chaînée à la ligne précédente).
# Une ligne modifiée, ajoutée ou supprimée en dehors du logiciel (ex. avec un éditeur de base de données) est détectée.
CHAMPS_SCEAU = {
    "journal": ("id", "horodatage", "utilisateur", "action", "detail"),
    "mouvements": ("id", "date", "horodatage", "article_id", "depot_id", "quantite", "cout_unitaire", "stock_apres", "bon_id",
                   "annulation", "utilisateur"),
}


class DroitRefuse(ValueError):
    """L'utilisateur connecté n'a pas le droit d'effectuer cette action (ou l'essai est terminé)."""


# ---------------------------------------------------------------- outils
def arrondi(x):
    """Arrondi commercial au franc (0,5 → supérieur), sans l'arrondi « au pair » de Python."""
    return math.floor(x + 0.5 + 1e-9)


def sans_accents(texte):
    """« Élève » -> « eleve » : pour chercher sans se soucier des majuscules ni des accents."""
    return "".join(c for c in unicodedata.normalize("NFD", str(texte or "").lower()) if unicodedata.category(c) != "Mn")


def nombre_import(x, defaut=0):
    """Lit un nombre venu d'un fichier ou d'un champ : accepte « 1 500 », « 1.500 », « 1 500,50 », « 2,5 ». Vide = defaut."""
    if x is None:
        return defaut
    if isinstance(x, (int, float)):
        return float(x)
    t = str(x).strip().replace(" ", "").replace(" ", "").replace(" ", "")
    for suffixe in ("fcfa", "cfa", "f"):
        if t.lower().endswith(suffixe):
            t = t[: -len(suffixe)]
            break
    if not t:
        return defaut
    if "," in t and "." not in t:  # virgule décimale à la française
        t = t.replace(",", ".")
    elif "," in t and "." in t:  # 1.500,50 ou 1,500.50 : le dernier signe est la décimale
        if t.rfind(",") > t.rfind("."):
            t = t.replace(".", "").replace(",", ".")
        else:
            t = t.replace(",", "")
    elif re.fullmatch(r"-?[1-9]\d{0,2}(\.\d{3})+", t):  # 1.500 ou 1.500.000 : points des milliers (habitude locale)
        t = t.replace(".", "")
    try:
        return float(t)
    except ValueError:
        raise ValueError(f"« {x} » n'est pas un nombre valide.") from None


def aujourdhui():
    return datetime.date.today().isoformat()


def maintenant():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def date_fr(iso):
    """2026-11-29 -> 29/11/2026 (laisse tel quel ce qui n'est pas une date)."""
    try:
        return datetime.date.fromisoformat(str(iso)[:10]).strftime("%d/%m/%Y")
    except ValueError:
        return str(iso or "")


def date_iso(texte):
    """« 29/11/2026 », « 29-11-2026 », « 29/11/26 » ou « 2026-11-29 » -> « 2026-11-29 ». Lève ValueError sinon."""
    t = str(texte or "").strip()
    if not t:
        raise ValueError("Date obligatoire (jj/mm/aaaa).")
    for f in ("%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y-%m-%d", "%d/%m/%y"):
        try:
            return datetime.datetime.strptime(t, f).date().isoformat()
        except ValueError:
            pass
    raise ValueError(f"« {texte} » n'est pas une date valide (jj/mm/aaaa).")


def fmt(n):
    """Montant en francs : 1234567.4 -> « 1 234 567 »."""
    n = arrondi(n or 0)
    return ("-" if n < 0 else "") + f"{abs(n):,}".replace(",", " ")


def fmt_qte(q):
    """Quantité : 12 -> « 12 », 2.5 -> « 2,5 », 1250 -> « 1 250 »."""
    q = round(float(q or 0), 3)
    if abs(q - round(q)) < 1e-9:
        return fmt(round(q))
    return f"{q:,.3f}".rstrip("0").rstrip(".").replace(",", " ").replace(".", ",")


def _like(mot):
    return "%" + mot.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def _texte(valeur, maxi=200):
    return str(valeur or "").strip()[:maxi]


# ---------------------------------------------------------------- base
class Base:
    def __init__(self, chemin="stock.db", exiger_connexion=False, licence=None):
        """exiger_connexion=True : aucune action sans utilisateur connecté (mode de l'application).
        False : accès libre, utilisé par les tests et les scripts."""
        self.chemin = chemin
        self.user = None
        self.licence = licence  # None = pas de contrôle de licence (tests, scripts)
        self.exiger_connexion = exiger_connexion
        self._cache_droits, self._cache_droits_a = None, 0.0
        self.cx = sqlite3.connect(chemin)
        self.cx.row_factory = sqlite3.Row
        self.cx.create_function("sa", 1, sans_accents, deterministic=True)
        self.cx.execute("PRAGMA foreign_keys=ON")
        self.cx.execute("PRAGMA busy_timeout=5000")
        self.cx.execute("PRAGMA synchronous=FULL")  # chaque enregistrement est écrit sur le disque : une coupure ne perd rien
        nouvelle = not self._q("SELECT name FROM sqlite_master WHERE type='table' AND name='parametres'")
        self.cx.executescript(SCHEMA)
        with self.cx:
            for table in CHAMPS_SCEAU:  # bases créées avant le sceau
                if "sceau" not in {r["name"] for r in self._q(f"PRAGMA table_info({table})")}:
                    self.cx.execute(f"ALTER TABLE {table} ADD COLUMN sceau TEXT NOT NULL DEFAULT ''")
            if "depot_id" not in {r["name"] for r in self._q("PRAGMA table_info(lignes_bon)")}:  # avant les bons multi-emplacements
                self.cx.execute("ALTER TABLE lignes_bon ADD COLUMN depot_id INTEGER REFERENCES depots(id)")
            if nouvelle:
                self._poser("logiciel", CODE_LOGICIEL)
                self._poser("cree_le", maintenant())
            if not self._q("SELECT 1 FROM unites LIMIT 1"):
                self.cx.executemany("INSERT INTO unites(code, nom, decimale) VALUES (?,?,?)", UNITES_DEFAUT)
            ancienne = "" if nouvelle else self._lire("version")
            if ancienne != VERSION:  # installation ou mise à jour : notée au journal technique (espace NEXORA)
                self._journal_technique("Mise à jour du logiciel" if ancienne else "Base créée" if nouvelle else
                                        "Première ouverture en 1.1", f"{ancienne} → {VERSION}" if ancienne else f"version {VERSION}")
            self._poser("version", VERSION)
        self._cle_sceau = hashlib.sha256(b"NEXORA-STOCK-sceau-v1|" + self._lire("cree_le").encode("utf-8")).digest()
        if not self._lire("integrite_depuis"):
            with self.cx:
                self._sceller_tout()

    def fermer(self):
        self.cx.close()

    def _q(self, sql, args=()):
        return self.cx.execute(sql, args).fetchall()

    def _un(self, sql, args=()):
        r = self.cx.execute(sql, args).fetchone()
        return r

    def _poser(self, cle, valeur):
        self.cx.execute("INSERT INTO parametres(cle, valeur) VALUES (?,?) ON CONFLICT(cle) DO UPDATE SET valeur=excluded.valeur",
                        (cle, str(valeur)))

    def _lire(self, cle, defaut=""):
        r = self._un("SELECT valeur FROM parametres WHERE cle=?", (cle,))
        return r["valeur"] if r else defaut

    # ================================================================ rôles (réglables par NEXORA)
    def _param_json(self, cle, defaut):
        try:
            v = json.loads(self._lire(cle) or "null")
        except ValueError:
            return defaut
        return v if isinstance(v, type(defaut)) else defaut

    def _tables_roles(self):
        """(libellés, droits) de tous les rôles : les 4 rôles prévus (droits éventuellement réglés par NEXORA) et les rôles
        personnalisés créés par NEXORA. Le directeur garde toujours tous les droits (on ne peut pas s'enfermer dehors)."""
        cfg = self._param_json("roles_config", {})
        libelles = dict(droits.ROLES)
        par_role = {r: set(d) for r, d in droits.DROITS.items()}
        for r, liste in (cfg.get("modifies") or {}).items():
            if r in par_role and r != "directeur" and isinstance(liste, list):
                par_role[r] = set(liste) & set(droits.PERMISSIONS)
        for code, info in (cfg.get("perso") or {}).items():
            if code not in libelles and isinstance(info, dict):
                libelles[code] = str(info.get("libelle") or code)
                par_role[code] = set(info.get("droits") or ()) & set(droits.PERMISSIONS)
        return libelles, par_role

    def _contexte_droits(self):
        t = time.monotonic()
        if self._cache_droits is None or t - self._cache_droits_a > 30:
            libelles, par_role = self._tables_roles()
            self._cache_droits, self._cache_droits_a = {"libelles": libelles, "par_role": par_role}, t
        return self._cache_droits

    def _oublier_droits(self):
        self._cache_droits = None

    def roles(self):
        """{code: libellé} de tous les rôles (prévus et personnalisés)."""
        return dict(self._contexte_droits()["libelles"])

    def libelle_role(self, role):
        return self._contexte_droits()["libelles"].get(role, role)

    def droits_du_role(self, role):
        return set(self._contexte_droits()["par_role"].get(role, ()))

    def tableau_des_droits(self):
        """Tableau « ce que chaque rôle peut faire », tel qu'il s'applique sur CE logiciel (réglages NEXORA compris)."""
        ctx = self._contexte_droits()
        return droits.tableau_des_droits(ctx["libelles"], ctx["par_role"])

    # ================================================================ utilisateurs, droits, journal, licence
    def a_droit(self, droit):
        if self.user is None:
            return not self.exiger_connexion
        return droit in self._contexte_droits()["par_role"].get(self.user["role"], ())

    def etat_licence(self):
        """Essai / licence / essai terminé, pour l'affichage (visible dès l'écran de connexion)."""
        if self.licence is None:
            return {"mode": "libre", "jours": None, "client": "", "raison": "", "code": "", "message": ""}
        return self.licence.etat()

    def activer_licence(self, cle, qui=None):
        """Active la licence achetée (clé liée au code de CE PC). Refusée si l'offre compte moins d'emplacements que ceux déjà
        utilisés (le client doit alors recevoir l'offre qui convient)."""
        if self.licence is None:
            raise ValueError("Ce mode de fonctionnement n'utilise pas de licence.")
        info = licence_module.lire_cle(cle, self.licence.octets_pc, self.licence.publique)  # ValueError si invalide
        actifs = self._nb_emplacements_actifs()
        if actifs > info["emplacements"]:
            raise ValueError(f"Cette licence {info['offre_nom']} couvre {info['emplacements']} emplacements, mais {actifs} magasins et "
                             f"dépôts sont utilisés. Demandez à NEXORA une licence pour {actifs} emplacements (offre "
                             f"{'Pro' if actifs <= 5 else 'Multi-sites'}).")
        avant = self.licence.etat()
        etat = self.licence.activer(cle)
        detail = f"{etat['client']} — offre {etat.get('offre_nom', '')}, {etat.get('emplacements')} emplacements"
        with self.cx:
            if avant.get("mode") == "licence":
                detail = f"{avant.get('offre_nom', '?')} → {etat.get('offre_nom', '?')} ; " + detail
            self._journal("Licence activée", detail, qui=qui)
            self._journal_technique("Licence activée", detail)
        return etat

    def limite_emplacements(self):
        """Nombre de magasins et dépôts permis par la licence (None : pas de limite, pendant l'essai ou sans licence)."""
        if self.licence is None:
            return None
        e = self.licence.etat()
        return e.get("emplacements") if e["mode"] == "licence" else None

    def _nb_emplacements_actifs(self):
        return self._un("SELECT COUNT(*) c FROM depots WHERE actif=1")["c"]

    def _verifier_limite_emplacements(self, en_plus=1):
        limite = self.limite_emplacements()
        if limite is not None and self._nb_emplacements_actifs() + en_plus > limite:
            e = self.licence.etat()
            raise ValueError(f"Votre licence {e['offre_nom']} permet {limite} magasins et dépôts actifs. Pour en ajouter, passez à "
                             "l'offre supérieure : contactez NEXORA (vous ne payez que la différence).")

    def lecture_seule(self):
        """Vrai quand l'essai est terminé sans licence : consultation, impression, export et sauvegarde seulement."""
        return self.licence is not None and self.licence.bloque()

    def _exiger(self, droit):
        if not self.a_droit(droit):
            if self.user is None:
                raise DroitRefuse("Connectez-vous d'abord.")
            raise DroitRefuse(
                f"Action refusée : votre rôle ({self.libelle_role(self.user['role'])}) n'a pas le droit de "
                f"« {droits.PERMISSIONS.get(droit, droit)} »."
            )
        if self.licence is not None and not licence_module.est_lecture(droit):
            self.licence.exiger_ecriture()  # essai terminé : consultation seulement

    def _exiger_un(self, *droits_possibles):
        """Exige l'un des droits (le premier possédé est contrôlé, licence comprise)."""
        for d in droits_possibles:
            if self.a_droit(d):
                return self._exiger(d)
        return self._exiger(droits_possibles[0])

    def _nom_utilisateur(self):
        return self.user["nom"] if self.user else ""

    def _journal(self, action, detail="", qui=None):
        """À appeler à l'intérieur de la transaction de l'opération journalisée : tout ou rien."""
        rowid = self.cx.execute("INSERT INTO journal(horodatage, utilisateur, action, detail) VALUES (?,?,?,?)",
                                (maintenant(), qui or self._nom_utilisateur() or "—", action, str(detail)[:500])).lastrowid
        self._sceller("journal", rowid)

    def _journal_technique(self, evenement, detail=""):
        """Journal technique (réservé à NEXORA, visible dans l'espace NEXORA). À appeler dans une transaction."""
        self.cx.execute("INSERT INTO journal_technique(horodatage, evenement, detail) VALUES (?,?,?)",
                        (maintenant(), evenement, str(detail)[:1000]))

    def liste_journal(self, recherche="", limite=SEUIL_JOURNAL):
        self._exiger("journal.voir")
        if recherche.strip():
            mots = sans_accents(recherche).split()
            where = " AND ".join("sa(utilisateur||' '||action||' '||detail) LIKE ? ESCAPE '\\'" for _ in mots)
            return self._q(f"SELECT * FROM journal WHERE {where} ORDER BY id DESC LIMIT ?", [_like(m) for m in mots] + [limite])
        return self._q("SELECT * FROM journal ORDER BY id DESC LIMIT ?", (limite,))

    def aucun_utilisateur(self):
        return self._un("SELECT COUNT(*) c FROM utilisateurs")["c"] == 0

    @staticmethod
    def _verifier_mdp(mdp):
        if len(mdp or "") < droits.LONGUEUR_MIN_MDP:
            raise ValueError(f"Le mot de passe doit contenir au moins {droits.LONGUEUR_MIN_MDP} caractères.")

    def _poser_code_secours(self):
        """Génère un nouveau code de secours (dans une transaction). Retourne le code en clair, une seule fois."""
        code = droits.code_secours()
        sel, emp = droits.hacher(code)
        self._poser("secours_sel", sel)
        self._poser("secours_hash", emp)
        return code

    def creer_premier_directeur(self, login, nom, mdp):
        """Premier lancement : crée le compte directeur et retourne le code de secours (affiché une seule fois)."""
        if not self.aucun_utilisateur():
            raise ValueError("Des utilisateurs existent déjà.")
        login, nom = (login or "").strip().lower(), (nom or "").strip()
        if not login or not nom:
            raise ValueError("Nom et identifiant sont obligatoires.")
        self._verifier_mdp(mdp)
        sel, emp = droits.hacher(mdp)
        with self.cx:
            uid = self.cx.execute("INSERT INTO utilisateurs(login, nom, role, sel, empreinte) VALUES (?,?,?,?,?)",
                                  (login, nom, "directeur", sel, emp)).lastrowid
            code = self._poser_code_secours()
            self.user = {"id": uid, "login": login, "nom": nom, "role": "directeur", "role_libelle": droits.ROLES["directeur"]}
            self._journal("Création du compte directeur", login)
        return code

    def connecter(self, login, mdp):
        """Ouvre une session. 5 échecs consécutifs bloquent le compte 5 minutes."""
        login = (login or "").strip().lower()
        u = self._un("SELECT * FROM utilisateurs WHERE login=?", (login,))
        heure = datetime.datetime.now()
        if not u:
            raise ValueError("Identifiant ou mot de passe incorrect.")
        if u["verrou_jusqua"] and heure < datetime.datetime.fromisoformat(u["verrou_jusqua"]):
            raise ValueError("Compte bloqué après plusieurs erreurs. Réessayez dans quelques minutes.")
        if not u["actif"]:
            raise ValueError("Ce compte est désactivé. Adressez-vous au directeur.")
        if u["role"] != "directeur" and u["role"] not in self.roles():
            raise ValueError("Le rôle de ce compte n'existe plus. Le directeur doit lui en donner un autre (Utilisateurs).")
        if not droits.verifier(mdp or "", u["sel"], u["empreinte"]):
            echecs = u["echecs"] + 1
            verrou = (heure + datetime.timedelta(minutes=5)).isoformat() if echecs >= 5 else ""
            with self.cx:
                self.cx.execute("UPDATE utilisateurs SET echecs=?, verrou_jusqua=? WHERE id=?", (0 if verrou else echecs, verrou, u["id"]))
                self._journal("Échec de connexion", login)
            raise ValueError("Identifiant ou mot de passe incorrect.")
        with self.cx:
            self.cx.execute("UPDATE utilisateurs SET echecs=0, verrou_jusqua='' WHERE id=?", (u["id"],))
            self.user = {"id": u["id"], "login": u["login"], "nom": u["nom"], "role": u["role"],
                         "role_libelle": self.libelle_role(u["role"])}
            self._journal("Connexion", u["login"])
        return self.user

    def deconnecter(self):
        if self.user:
            with self.cx:
                self._journal("Déconnexion", self.user["login"])
        self.user = None

    def liste_utilisateurs(self):
        self._exiger("utilisateurs.gerer")
        return self._q("SELECT id, login, nom, role, actif, cree_le FROM utilisateurs ORDER BY nom")

    def creer_utilisateur(self, login, nom, role, mdp):
        self._exiger("utilisateurs.gerer")
        login, nom = (login or "").strip().lower(), (nom or "").strip()
        if not login or not nom:
            raise ValueError("Nom et identifiant sont obligatoires.")
        if role not in self.roles():
            raise ValueError("Rôle inconnu.")
        self._verifier_mdp(mdp)
        sel, emp = droits.hacher(mdp)
        try:
            with self.cx:
                uid = self.cx.execute("INSERT INTO utilisateurs(login, nom, role, sel, empreinte) VALUES (?,?,?,?,?)",
                                      (login, nom, role, sel, emp)).lastrowid
                self._journal("Création d'utilisateur", f"{login} ({self.libelle_role(role)})")
            return uid
        except sqlite3.IntegrityError:
            raise ValueError("Cet identifiant existe déjà.") from None

    def _dernier_directeur(self, uid):
        """Vrai si uid est le seul directeur actif (on ne doit jamais s'en priver)."""
        autres = self._q("SELECT 1 FROM utilisateurs WHERE role='directeur' AND actif=1 AND id<>?", (uid,))
        cible = self._un("SELECT role, actif FROM utilisateurs WHERE id=?", (uid,))
        return bool(cible) and cible["role"] == "directeur" and cible["actif"] == 1 and not autres

    def modifier_utilisateur(self, uid, role=None, actif=None, nom=None):
        self._exiger("utilisateurs.gerer")
        u = self._un("SELECT * FROM utilisateurs WHERE id=?", (uid,))
        if not u:
            raise ValueError("Utilisateur introuvable.")
        role = u["role"] if role is None else role
        actif = u["actif"] if actif is None else int(bool(actif))
        nom = u["nom"] if nom is None else nom.strip()
        if not nom:
            raise ValueError("Le nom est obligatoire.")
        if role not in self.roles():
            raise ValueError("Rôle inconnu.")
        if (role != "directeur" or not actif) and self._dernier_directeur(uid):
            raise ValueError("Il doit rester au moins un directeur actif.")
        if self.user and uid == self.user["id"] and not actif:
            raise ValueError("Vous ne pouvez pas désactiver votre propre compte.")
        with self.cx:
            self.cx.execute("UPDATE utilisateurs SET role=?, actif=?, nom=? WHERE id=?", (role, actif, nom, uid))
            self._journal("Modification d'utilisateur", f"{u['login']} : {self.libelle_role(role)}, {'actif' if actif else 'désactivé'}")

    def reinitialiser_mot_de_passe(self, uid, nouveau):
        """Par le directeur, pour un employé qui a oublié son mot de passe."""
        self._exiger("utilisateurs.gerer")
        self._verifier_mdp(nouveau)
        u = self._un("SELECT login FROM utilisateurs WHERE id=?", (uid,))
        if not u:
            raise ValueError("Utilisateur introuvable.")
        sel, emp = droits.hacher(nouveau)
        with self.cx:
            self.cx.execute("UPDATE utilisateurs SET sel=?, empreinte=?, echecs=0, verrou_jusqua='' WHERE id=?", (sel, emp, uid))
            self._journal("Réinitialisation de mot de passe", u["login"])

    def changer_mon_mot_de_passe(self, ancien, nouveau):
        if not self.user:
            raise DroitRefuse("Connectez-vous d'abord.")
        u = self._un("SELECT * FROM utilisateurs WHERE id=?", (self.user["id"],))
        if not droits.verifier(ancien or "", u["sel"], u["empreinte"]):
            raise ValueError("L'ancien mot de passe est incorrect.")
        self._verifier_mdp(nouveau)
        sel, emp = droits.hacher(nouveau)
        with self.cx:
            self.cx.execute("UPDATE utilisateurs SET sel=?, empreinte=? WHERE id=?", (sel, emp, u["id"]))
            self._journal("Changement de mot de passe", u["login"])

    def renouveler_code_secours(self):
        self._exiger("utilisateurs.gerer")
        with self.cx:
            code = self._poser_code_secours()
            self._journal("Nouveau code de secours")
        return code

    def reinitialiser_avec_code(self, code, login, nouveau):
        """Mot de passe de directeur oublié : le code de secours permet d'en définir un nouveau.
        Le code est à usage unique : un nouveau est retourné (à conserver)."""
        login = (login or "").strip().lower()
        sel_s, hash_s = self._lire("secours_sel"), self._lire("secours_hash")
        u = self._un("SELECT * FROM utilisateurs WHERE login=? AND role='directeur' AND actif=1", (login,))
        if not hash_s or not u or not droits.verifier((code or "").strip().upper(), sel_s, hash_s):
            raise ValueError("Code de secours ou identifiant du directeur incorrect.")
        self._verifier_mdp(nouveau)
        sel, emp = droits.hacher(nouveau)
        with self.cx:
            self.cx.execute("UPDATE utilisateurs SET sel=?, empreinte=?, echecs=0, verrou_jusqua='' WHERE id=?", (sel, emp, u["id"]))
            nouveau_code = self._poser_code_secours()
            self._journal("Mot de passe réinitialisé par code de secours", login)
        return nouveau_code

    def reinitialiser_par_code_editeur(self, code_reset, login, nouveau):
        """Dernier recours (mot de passe ET code de secours perdus) : code maître à usage unique fabriqué par NEXORA pour
        CE PC. Redonne la main au directeur sans toucher aux données, et retourne un nouveau code de secours."""
        if self.licence is None:
            raise ValueError("Cette fonction n'est disponible que sur le logiciel installé.")
        login = (login or "").strip().lower()
        info = self.licence.verifier_reset(code_reset)  # ValueError si invalide ou établi pour un autre PC
        marque = "reset_editeur_" + info["jeton"]
        if self._lire(marque):
            raise ValueError("Ce code de réinitialisation a déjà été utilisé. Demandez-en un nouveau à NEXORA.")
        u = self._un("SELECT * FROM utilisateurs WHERE login=? AND role='directeur'", (login,))
        if not u:
            raise ValueError("Aucun directeur ne porte cet identifiant sur ce logiciel.")
        self._verifier_mdp(nouveau)
        sel, emp = droits.hacher(nouveau)
        with self.cx:
            self.cx.execute("UPDATE utilisateurs SET sel=?, empreinte=?, actif=1, echecs=0, verrou_jusqua='' WHERE id=?", (sel, emp, u["id"]))
            self._poser(marque, "1")
            nouveau_code = self._poser_code_secours()
            self._journal("Réinitialisation par code maître de l'éditeur", login)
            self._journal_technique("Code maître de réinitialisation utilisé", login)
        return nouveau_code

    # ================================================================ espace NEXORA (maintenance, réservé à l'éditeur)
    def _verifier_admin(self, code):
        """Le code d'accès du jour, signé par NEXORA pour CE PC et pour la date du jour. Le logiciel ne garde aucun secret :
        il vérifie la signature avec la clé publique, il ne peut pas fabriquer de code."""
        if self.licence is None:
            raise ValueError("L'espace NEXORA n'est disponible que sur le logiciel installé.")
        try:
            return self.licence.verifier_code_admin(code)
        except ValueError as e:
            with self.cx:
                self._journal_technique("Code d'accès NEXORA refusé", str(e))
            raise

    def _etat_admin(self):
        e = self.etat_licence()
        p = self.parametres()

        def compte(sql):
            return self._un(sql)["c"]
        try:
            integrite = self.verifier_integrite()
        except Exception as exc:  # un contrôle qui échoue ne doit pas fermer l'espace NEXORA
            integrite = {"ok": False, "problemes": [f"Contrôle impossible : {exc}"]}
        derniere = self._un("SELECT * FROM maintenance ORDER BY date DESC, id DESC LIMIT 1")
        prochaine = self._un("SELECT prochaine FROM maintenance WHERE prochaine<>'' ORDER BY id DESC LIMIT 1")
        return {
            "version": VERSION, "code_pc": e.get("code", ""),
            "licence": {k: e.get(k) for k in ("mode", "message", "client", "offre", "offre_nom", "emplacements", "jours")},
            "identite": {c: p[c] for c in IDENTITE_VERROUILLEE},
            "chiffres": {
                "utilisateurs": compte("SELECT COUNT(*) c FROM utilisateurs"),
                "utilisateurs_actifs": compte("SELECT COUNT(*) c FROM utilisateurs WHERE actif=1"),
                "emplacements_actifs": self._nb_emplacements_actifs(),
                "emplacements_permis": self.limite_emplacements(),
                "articles": compte("SELECT COUNT(*) c FROM articles WHERE actif=1"),
                "bons": compte("SELECT COUNT(*) c FROM bons"),
                "journal": compte("SELECT COUNT(*) c FROM journal"),
            },
            "integrite": {"ok": integrite["ok"], "problemes": integrite["problemes"]},
            "sauvegardes": self.etat_sauvegardes(),
            "derniere_maintenance": dict(derniere) if derniere else None,
            "prochaine_maintenance": prochaine["prochaine"] if prochaine else "",
        }

    def admin_ouvrir(self, code):
        """Ouvre l'espace NEXORA. La visite est notée au journal technique ET au journal des actions du client (transparence)."""
        info = self._verifier_admin(code)
        with self.cx:
            self._journal_technique("Espace NEXORA ouvert", f"code du {date_fr(info['date'])}")
            self._journal("Visite NEXORA", "espace de maintenance ouvert", qui="NEXORA")
        return self._etat_admin()

    def admin_etat(self, code):
        self._verifier_admin(code)
        return self._etat_admin()

    def admin_roles(self, code):
        """Rôles et leurs droits : [{code, libelle, perso, modifiable, modifie, droits, utilisateurs}]."""
        self._verifier_admin(code)
        libelles, par_role = self._tables_roles()
        cfg = self._param_json("roles_config", {})
        nb = {r["role"]: r["n"] for r in self._q("SELECT role, COUNT(*) n FROM utilisateurs GROUP BY role")}
        return [{"code": r, "libelle": lib, "perso": r not in droits.ROLES, "modifiable": r != "directeur",
                 "modifie": r in (cfg.get("modifies") or {}), "droits": sorted(par_role[r]), "utilisateurs": nb.get(r, 0)}
                for r, lib in libelles.items()]

    def _poser_roles(self, modifies, perso):
        self._poser("roles_config", json.dumps({"modifies": modifies, "perso": perso}, ensure_ascii=False))

    def admin_enregistrer_role(self, code, role, libelle, liste_droits):
        """Règle les droits d'un rôle prévu (sauf directeur), ou crée / modifie un rôle personnalisé (role vide = nouveau).
        Retourne le code du rôle."""
        self._verifier_admin(code)
        liste = sorted(set(liste_droits or ()))
        inconnus = set(liste) - set(droits.PERMISSIONS)
        if inconnus:
            raise ValueError(f"Droit inconnu : {', '.join(sorted(inconnus))}.")
        role, libelle = (role or "").strip(), (libelle or "").strip()
        if role == "directeur":
            raise ValueError("Le directeur garde toujours tous les droits : son rôle ne se règle pas.")
        cfg = self._param_json("roles_config", {})
        modifies, perso = dict(cfg.get("modifies") or {}), dict(cfg.get("perso") or {})
        if role in droits.ROLES:
            modifies[role] = liste
            quoi = f"rôle {droits.ROLES[role]} : {len(liste)} droits"
        else:
            if not libelle:
                raise ValueError("Donnez un nom au rôle (ex. : Chef de dépôt).")
            existants = {lib.lower(): r for r, lib in self._tables_roles()[0].items()}
            if not role:
                if libelle.lower() in existants:
                    raise ValueError("Un rôle porte déjà ce nom.")
                base_code = "perso_" + "".join(c if c.isalnum() else "_" for c in sans_accents(libelle))[:30]
                role, n = base_code, 2
                while role in existants.values() or role in perso:
                    role, n = f"{base_code}_{n}", n + 1
            elif role not in perso:
                raise ValueError("Rôle introuvable.")
            elif existants.get(libelle.lower(), role) != role:
                raise ValueError("Un rôle porte déjà ce nom.")
            perso[role] = {"libelle": libelle, "droits": liste}
            quoi = f"rôle personnalisé {libelle} : {len(liste)} droits"
        with self.cx:
            self._poser_roles(modifies, perso)
            self._journal_technique("Rôle réglé", quoi)
            self._journal("NEXORA : droits d'un rôle réglés", quoi, qui="NEXORA")
        self._oublier_droits()
        return role

    def admin_supprimer_role(self, code, role):
        """Supprime un rôle personnalisé que plus aucun compte n'utilise."""
        self._verifier_admin(code)
        cfg = self._param_json("roles_config", {})
        perso = dict(cfg.get("perso") or {})
        if role not in perso:
            raise ValueError("Seuls les rôles personnalisés se suppriment (les 4 rôles prévus se règlent ou se rétablissent).")
        if self._q("SELECT 1 FROM utilisateurs WHERE role=?", (role,)):
            raise ValueError("Des comptes ont encore ce rôle : le directeur doit d'abord leur donner un autre rôle.")
        libelle = perso.pop(role).get("libelle", role)
        with self.cx:
            self._poser_roles(cfg.get("modifies") or {}, perso)
            self._journal_technique("Rôle supprimé", libelle)
            self._journal("NEXORA : rôle supprimé", libelle, qui="NEXORA")
        self._oublier_droits()

    def admin_retablir_role(self, code, role):
        """Rend à un rôle prévu ses droits d'origine."""
        self._verifier_admin(code)
        cfg = self._param_json("roles_config", {})
        modifies = dict(cfg.get("modifies") or {})
        if role not in modifies:
            raise ValueError("Ce rôle a déjà ses droits d'origine.")
        modifies.pop(role)
        with self.cx:
            self._poser_roles(modifies, cfg.get("perso") or {})
            self._journal_technique("Rôle rétabli", droits.ROLES.get(role, role))
            self._journal("NEXORA : droits d'origine rétablis", droits.ROLES.get(role, role), qui="NEXORA")
        self._oublier_droits()

    def admin_identite(self, code, valeurs):
        """Modifie l'identité légale (nom, IFU, RCCM), verrouillée pour le directeur une fois la licence activée."""
        self._verifier_admin(code)
        avant = self.parametres()
        nouveau = {c: _texte(valeurs.get(c, avant[c])) for c in IDENTITE_VERROUILLEE}
        if not nouveau["nom"]:
            raise ValueError("Le nom de l'entreprise ne peut pas être vide.")
        changes = [f"{c} : « {avant[c]} » → « {nouveau[c]} »" for c in IDENTITE_VERROUILLEE if nouveau[c] != avant[c]]
        if not changes:
            return self.parametres()
        with self.cx:
            for c, v in nouveau.items():
                self._poser(c, v)
            self._journal_technique("Identité de l'entreprise modifiée", " ; ".join(changes))
            self._journal("NEXORA : identité de l'entreprise modifiée", " ; ".join(changes), qui="NEXORA")
        return self.parametres()

    def admin_nouvelle_cle(self, code, cle):
        """Installe une nouvelle clé de licence (changement d'offre, emplacements supplémentaires)."""
        self._verifier_admin(code)
        return self.activer_licence(cle, qui="NEXORA")

    def admin_journal_technique(self, code, limite=500):
        self._verifier_admin(code)
        return [dict(r) for r in self._q("SELECT * FROM journal_technique ORDER BY id DESC LIMIT ?", (int(limite),))]

    def admin_maintenances(self, code):
        """Carnet de maintenance (de la plus récente à la plus ancienne)."""
        self._verifier_admin(code)
        return [dict(r) for r in self._q("SELECT * FROM maintenance ORDER BY date DESC, id DESC")]

    def admin_noter_maintenance(self, code, date, nature, intervenant, actions, prochaine=""):
        """Ajoute une ligne au carnet de maintenance (date au format AAAA-MM-JJ ; prochaine visite facultative)."""
        self._verifier_admin(code)

        def lire_date(texte, defaut=None):
            texte = (texte or "").strip()
            if not texte:
                return defaut
            try:
                return datetime.date.fromisoformat(texte).isoformat()
            except ValueError:
                raise ValueError(f"Date invalide : {texte} (format attendu : AAAA-MM-JJ).") from None
        date = lire_date(date, aujourdhui())
        prochaine = lire_date(prochaine, "")
        if prochaine and prochaine <= date:
            raise ValueError("La prochaine visite doit être après la date de cette intervention.")
        nature = _texte(nature, 60) or NATURES_MAINTENANCE[0]
        intervenant, actions = _texte(intervenant, 100), _texte(actions, 2000)
        if not intervenant or not actions:
            raise ValueError("Indiquez l'intervenant et ce qui a été fait.")
        with self.cx:
            mid = self.cx.execute("INSERT INTO maintenance(date, nature, intervenant, actions, prochaine, saisi_le) VALUES (?,?,?,?,?,?)",
                                  (date, nature, intervenant, actions, prochaine, maintenant())).lastrowid
            self._journal_technique("Maintenance notée", f"{date_fr(date)} — {nature} — {intervenant}")
            self._journal("NEXORA : maintenance", f"{nature} — {intervenant}" +
                          (f" — prochaine visite le {date_fr(prochaine)}" if prochaine else ""), qui="NEXORA")
        return mid

    def admin_intervention(self, code, maintenance_id):
        """Une intervention du carnet, avec l'entreprise et la licence : pour imprimer la fiche à laisser au client."""
        self._verifier_admin(code)
        m = self._un("SELECT * FROM maintenance WHERE id=?", (maintenance_id,))
        if not m:
            raise ValueError("Intervention introuvable.")
        e = self.etat_licence()
        return {"intervention": dict(m), "entreprise": self.parametres(), "version": VERSION,
                "licence": e.get("message", ""), "code_pc": e.get("code", "")}

    # ================================================================ intégrité (sceau)
    @staticmethod
    def _canon(v):
        if v is None:
            return ""
        if isinstance(v, float):
            return f"{v:.6f}"
        return str(v)

    def _calcul_sceau(self, precedent, row, table):
        msg = table + "|" + precedent + "|" + "|".join(self._canon(row[c]) for c in CHAMPS_SCEAU[table])
        return hmac.new(self._cle_sceau, msg.encode("utf-8"), hashlib.sha256).hexdigest()[:32]

    def _ancre(self, table, dernier_id, dernier_sceau):
        if not dernier_id:
            return "0:"
        return f"{dernier_id}:" + hmac.new(self._cle_sceau, f"ancre|{table}|{dernier_id}|{dernier_sceau}".encode("utf-8"),
                                            hashlib.sha256).hexdigest()[:32]

    def _sceller(self, table, rowid):
        """(Dans la transaction en cours) Scelle la ligne, chaînée à la précédente, et met à jour l'ancre de fin de table."""
        prec = self._un(f"SELECT sceau FROM {table} WHERE id<? ORDER BY id DESC LIMIT 1", (rowid,))
        row = self._un(f"SELECT * FROM {table} WHERE id=?", (rowid,))
        sceau = self._calcul_sceau(prec["sceau"] if prec else "", row, table)
        self.cx.execute(f"UPDATE {table} SET sceau=? WHERE id=?", (sceau, rowid))
        self._poser("ancre_" + table, self._ancre(table, rowid, sceau))

    def _sceller_tout(self):
        """(Dans une transaction) Scelle toutes les lignes existantes : première ouverture, ou rescellement par le directeur."""
        for table in CHAMPS_SCEAU:
            prec, dernier = "", None
            for row in self._q(f"SELECT * FROM {table} ORDER BY id"):
                prec = self._calcul_sceau(prec, row, table)
                self.cx.execute(f"UPDATE {table} SET sceau=? WHERE id=?", (prec, row["id"]))
                dernier = row["id"]
            self._poser("ancre_" + table, self._ancre(table, dernier, prec))
        self._poser("integrite_depuis", maintenant())

    def _ecarts_stock(self):
        """[(article_id, depot_id, quantité enregistrée, quantité d'après l'historique)] qui ne correspondent pas."""
        mvt = {(r["article_id"], r["depot_id"]): r["q"] for r in self._q(
            "SELECT article_id, depot_id, ROUND(SUM(quantite), 3) q FROM mouvements GROUP BY article_id, depot_id")}
        stk = {(r["article_id"], r["depot_id"]): r["quantite"] for r in self._q("SELECT * FROM stocks")}
        return [(a, d, stk.get((a, d), 0.0), mvt.get((a, d), 0.0)) for a, d in set(mvt) | set(stk)
                if abs(stk.get((a, d), 0.0) - mvt.get((a, d), 0.0)) > 0.0005]

    def verifier_integrite(self):
        """Contrôle que le journal et l'historique des mouvements n'ont pas été modifiés en dehors du logiciel, et que les
        quantités en stock correspondent à l'historique. Retourne {"ok", "problemes": [textes], "lignes": nombre contrôlé}."""
        problemes, n = [], 0
        for table, nom in (("journal", "Journal des actions"), ("mouvements", "Historique des mouvements de stock")):
            prec, dernier, casse = "", None, False
            for row in self._q(f"SELECT * FROM {table} ORDER BY id"):
                n += 1
                if row["sceau"] != self._calcul_sceau(prec, row, table):
                    problemes.append(f"{nom} : la ligne n° {row['id']} a été modifiée ou ajoutée, ou une ligne qui la précède a été "
                                     "supprimée, en dehors du logiciel.")
                    casse = True
                    break
                prec, dernier = row["sceau"], row["id"]
            if not casse and self._lire("ancre_" + table) != self._ancre(table, dernier, prec):
                problemes.append(f"{nom} : des lignes ont été supprimées à la fin, en dehors du logiciel.")
        ecarts = self._ecarts_stock()
        if ecarts:
            noms = []
            for a, d, q_stock, q_hist in ecarts[:5]:
                art = self._un("SELECT reference, designation FROM articles WHERE id=?", (a,))
                dep = self._un("SELECT nom FROM depots WHERE id=?", (d,))
                noms.append(f"{art['reference'] if art else a} {art['designation'] if art else ''} dans « {dep['nom'] if dep else d} » : "
                            f"{fmt_qte(q_stock)} enregistré(s), {fmt_qte(q_hist)} d'après l'historique")
            problemes.append(f"Quantités en stock modifiées en dehors du logiciel ({len(ecarts)} cas) :\n• " + "\n• ".join(noms))
        return {"ok": not problemes, "problemes": problemes, "lignes": n, "depuis": self._lire("integrite_depuis")}

    def resceller(self, motif):
        """Directeur seulement, après une alerte : remet les quantités d'après l'historique et scelle l'état actuel.
        L'opération est inscrite au journal avec son motif."""
        self._exiger("utilisateurs.gerer")
        motif = _texte(motif, 300)
        if len(motif) < 3:
            raise ValueError("Indiquez la raison (ex. « restauration après panne », « vérifié avec NEXORA »).")
        with self.cx:
            for a, d, _qs, qh in self._ecarts_stock():
                self.cx.execute("""INSERT INTO stocks(article_id, depot_id, quantite) VALUES (?,?,?)
                                   ON CONFLICT(article_id, depot_id) DO UPDATE SET quantite=excluded.quantite""", (a, d, qh))
            self._sceller_tout()
            self._journal("Données rescellées après une alerte d'intégrité", motif)

    # ================================================================ brouillons de bons (rien n'est perdu en cas de coupure)
    def enregistrer_brouillon(self, genre, contenu):
        """Enregistre tout de suite le bon en cours de saisie (en-tête et lignes) de l'utilisateur connecté."""
        if not self.user or genre not in DROIT_GENRE or not self.a_droit(DROIT_GENRE[genre]):
            return
        with self.cx:
            if not contenu or not contenu.get("lignes"):
                self.cx.execute("DELETE FROM brouillons WHERE utilisateur=? AND genre=?", (self.user["login"], genre))
            else:
                self.cx.execute("""INSERT INTO brouillons(utilisateur, genre, contenu, maj) VALUES (?,?,?,?)
                                   ON CONFLICT(utilisateur, genre) DO UPDATE SET contenu=excluded.contenu, maj=excluded.maj""",
                                (self.user["login"], genre, json.dumps(contenu, ensure_ascii=False), maintenant()))

    def lire_brouillon(self, genre):
        if not self.user:
            return None
        r = self._un("SELECT * FROM brouillons WHERE utilisateur=? AND genre=?", (self.user["login"], genre))
        if not r:
            return None
        try:
            contenu = json.loads(r["contenu"])
        except ValueError:
            return None
        contenu["maj"] = r["maj"]
        return contenu

    def supprimer_brouillon(self, genre):
        if self.user:
            with self.cx:
                self.cx.execute("DELETE FROM brouillons WHERE utilisateur=? AND genre=?", (self.user["login"], genre))

    def brouillons_en_attente(self):
        """[(genre, nombre de lignes, date)] des bons non terminés de l'utilisateur connecté."""
        if not self.user:
            return []
        res = []
        for r in self._q("SELECT * FROM brouillons WHERE utilisateur=? ORDER BY maj DESC", (self.user["login"],)):
            try:
                res.append((r["genre"], len(json.loads(r["contenu"]).get("lignes", [])), r["maj"]))
            except ValueError:
                pass
        return res

    # ================================================================ paramètres
    def parametres(self):
        valeurs = {cle: "" for cle, _ in CHAMPS_ENTREPRISE}
        valeurs.update(OPTIONS_DEFAUT)
        for r in self._q("SELECT cle, valeur FROM parametres"):
            if r["cle"] in valeurs:
                valeurs[r["cle"]] = r["valeur"]
        return valeurs

    def devise(self):
        return self.parametres()["devise"] or DEVISE_DEFAUT

    def identite_publique(self):
        """Ce qui s'affiche sur l'écran de connexion, avant toute identification."""
        p = self.parametres()
        return {cle: p[cle] for cle in ("nom", "adresse", "telephone", "email", "pied_page")}

    def identite_verrouillee(self):
        """Vrai quand la licence est activée : le nom, l'IFU et le RCCM ne se modifient plus que dans l'espace NEXORA."""
        return self.licence is not None and self.licence.etat().get("mode") == "licence"

    def enregistrer_parametres(self, valeurs):
        self._exiger("parametres.ecrire")
        if self.identite_verrouillee():
            actuel = self.parametres()
            libelles = dict(CHAMPS_ENTREPRISE)
            changes = [libelles[c] for c in IDENTITE_VERROUILLEE if c in valeurs and actuel[c] and str(valeurs[c]).strip() != actuel[c]]
            if changes:
                raise DroitRefuse(f"{', '.join(changes)} : verrouillé (lié à votre licence). Pour le modifier, contactez "
                                  f"{droits.CONTACT_NEXORA}.")
        cles = [c for c, _ in CHAMPS_ENTREPRISE] + list(OPTIONS_DEFAUT)
        if "stock_negatif" in valeurs and str(valeurs["stock_negatif"]) not in ("0", "1"):
            raise ValueError("Option « stock négatif » invalide.")
        if "jours_dormant" in valeurs:
            j = nombre_import(valeurs["jours_dormant"], 90)
            if j < 7 or j > 3650 or j != int(j):
                raise ValueError("Le délai « article dormant » doit être un nombre de jours entre 7 et 3650.")
            valeurs = dict(valeurs, jours_dormant=str(int(j)))
        if valeurs.get("dossier_sauvegarde_2") and not os.path.isdir(valeurs["dossier_sauvegarde_2"]):
            raise ValueError("Le dossier de la copie automatique est introuvable (clé USB débranchée ?).")
        with self.cx:
            for cle in cles:
                if cle in valeurs:
                    self._poser(cle, str(valeurs[cle]).strip())
            self._journal("Paramètres modifiés")

    def premiere_configuration_faite(self):
        return self._lire("configuration_initiale") == "1"

    def configuration_initiale(self, nom_entreprise, nb_magasins, nb_depots, pack_materiaux=True, activite=""):
        """Premier lancement : nom de l'entreprise, création des magasins et dépôts, pack de familles (facultatif)."""
        self._exiger("parametres.ecrire")
        nb_magasins, nb_depots = int(nb_magasins), int(nb_depots)
        if not (nom_entreprise or "").strip():
            raise ValueError("Le nom de l'entreprise est obligatoire.")
        if nb_magasins < 0 or nb_depots < 0 or nb_magasins + nb_depots < 1 or nb_magasins + nb_depots > 50:
            raise ValueError("Il faut au moins un magasin ou un dépôt (50 au maximum).")
        with self.cx:
            if not (self.identite_verrouillee() and self._lire("nom")):  # nom verrouillé par la licence : on le garde
                self._poser("nom", nom_entreprise.strip())
            if activite:
                self._poser("activite", activite.strip())
            existants = self._un("SELECT COUNT(*) c FROM depots")["c"]
            if not existants:
                self._verifier_limite_emplacements(nb_magasins + nb_depots)
                for i in range(1, nb_magasins + 1):
                    self.cx.execute("INSERT INTO depots(code, nom, genre) VALUES (?,?, 'magasin')", (f"M{i}", f"Magasin {i}"))
                for i in range(1, nb_depots + 1):
                    self.cx.execute("INSERT INTO depots(code, nom, genre) VALUES (?,?, 'depot')", (f"D{i}", f"Dépôt {i}"))
            if pack_materiaux:
                self._charger_pack(PACK_MATERIAUX)
            self._poser("configuration_initiale", "1")
            self._journal("Configuration initiale", f"{nb_magasins} magasin(s), {nb_depots} dépôt(s)")

    def _charger_pack(self, pack):
        for famille, sous in pack.items():
            fid = self._famille_id(famille, 0, creer=True)
            for s in sous:
                self._famille_id(s, fid, creer=True)

    # ================================================================ magasins et dépôts
    def liste_depots(self, actifs_seulement=True):
        sql = "SELECT * FROM depots" + (" WHERE actif=1" if actifs_seulement else "") + " ORDER BY genre DESC, length(code), code"
        return self._q(sql)  # magasins d'abord, puis dépôts

    def depots_rapport(self):
        """Emplacements à montrer dans les rapports : TOUS les magasins et dépôts actifs, quel que soit leur nombre, plus
        un emplacement désactivé qui aurait encore du stock (il ne doit jamais disparaître des chiffres)."""
        return self._q("""SELECT * FROM depots d WHERE d.actif=1
                          OR EXISTS (SELECT 1 FROM stocks s WHERE s.depot_id=d.id AND ABS(s.quantite) > 1e-9)
                          ORDER BY d.genre DESC, length(d.code), d.code""")

    def depot(self, depot_id):
        d = self._un("SELECT * FROM depots WHERE id=?", (depot_id,))
        if not d:
            raise ValueError("Magasin ou dépôt introuvable.")
        return d

    def _depot_actif(self, depot_id, role="L'emplacement"):
        d = self._un("SELECT * FROM depots WHERE id=?", (depot_id,))
        if not d:
            raise ValueError(f"{role} est obligatoire.")
        if not d["actif"]:
            raise ValueError(f"{role} « {d['nom']} » est désactivé.")
        return d

    def _code_depot_libre(self, genre):
        lettre = "M" if genre == "magasin" else "D"
        codes = {r["code"].upper() for r in self._q("SELECT code FROM depots")}
        i = 1
        while f"{lettre}{i}" in codes:
            i += 1
        return f"{lettre}{i}"

    def ajouter_depot(self, nom, genre, code="", adresse="", responsable="", telephone=""):
        self._exiger("depots.gerer")
        nom, code = _texte(nom, 80), _texte(code, 12).upper()
        if not nom:
            raise ValueError("Le nom est obligatoire.")
        if genre not in GENRES_DEPOT:
            raise ValueError("Choisissez « Magasin » ou « Dépôt ».")
        code = code or self._code_depot_libre(genre)
        self._verifier_limite_emplacements()
        try:
            with self.cx:
                did = self.cx.execute("INSERT INTO depots(code, nom, genre, adresse, responsable, telephone) VALUES (?,?,?,?,?,?)",
                                      (code, nom, genre, _texte(adresse), _texte(responsable, 80), _texte(telephone, 40))).lastrowid
                self._journal("Emplacement créé", f"{code} — {nom} ({GENRES_DEPOT[genre]})")
            return did
        except sqlite3.IntegrityError:
            raise ValueError("Ce nom ou ce code d'emplacement existe déjà.") from None

    def modifier_depot(self, depot_id, nom, genre, code, adresse="", responsable="", telephone=""):
        self._exiger("depots.gerer")
        self.depot(depot_id)
        nom, code = _texte(nom, 80), _texte(code, 12).upper()
        if not nom or not code:
            raise ValueError("Le nom et le code sont obligatoires.")
        if genre not in GENRES_DEPOT:
            raise ValueError("Choisissez « Magasin » ou « Dépôt ».")
        try:
            with self.cx:
                self.cx.execute("UPDATE depots SET nom=?, genre=?, code=?, adresse=?, responsable=?, telephone=? WHERE id=?",
                                (nom, genre, code, _texte(adresse), _texte(responsable, 80), _texte(telephone, 40), depot_id))
                self._journal("Emplacement modifié", f"{code} — {nom}")
        except sqlite3.IntegrityError:
            raise ValueError("Ce nom ou ce code d'emplacement existe déjà.") from None

    def activer_depot(self, depot_id, actif):
        self._exiger("depots.gerer")
        d = self.depot(depot_id)
        if not actif:
            reste = self._un("SELECT COUNT(*) c FROM stocks WHERE depot_id=? AND ABS(quantite) > ?", (depot_id, EPS))["c"]
            if reste:
                raise ValueError(f"« {d['nom']} » contient encore {reste} article(s) en stock : transférez-les avant de le désactiver.")
            if self._un("SELECT 1 FROM inventaires WHERE depot_id=? AND statut='en_cours'", (depot_id,)):
                raise ValueError("Un inventaire est en cours sur cet emplacement.")
        elif not d["actif"]:
            self._verifier_limite_emplacements()
        with self.cx:
            self.cx.execute("UPDATE depots SET actif=? WHERE id=?", (int(bool(actif)), depot_id))
            self._journal("Emplacement " + ("réactivé" if actif else "désactivé"), d["nom"])

    # ================================================================ familles et unités
    def liste_familles(self):
        """[{id, nom, parent_id, chemin}] trié : chaque famille suivie de ses sous-familles."""
        lignes = self._q("SELECT * FROM familles ORDER BY nom COLLATE NOCASE")
        racines = [l for l in lignes if l["parent_id"] == 0]
        res = []
        for r in racines:
            res.append({"id": r["id"], "nom": r["nom"], "parent_id": 0, "chemin": r["nom"]})
            for e in lignes:
                if e["parent_id"] == r["id"]:
                    res.append({"id": e["id"], "nom": e["nom"], "parent_id": r["id"], "chemin": f"{r['nom']} › {e['nom']}"})
        return res

    def _chemins_familles(self):
        return {f["id"]: f["chemin"] for f in self.liste_familles()}

    def _ids_famille(self, famille_id):
        """La famille et toutes ses sous-familles (à tous les niveaux, même si l'écran n'en crée que deux)."""
        ids, a_voir = [famille_id], [famille_id]
        while a_voir:
            enfants = [r["id"] for r in self._q(f"SELECT id FROM familles WHERE parent_id IN ({','.join('?' * len(a_voir))})", a_voir)
                       if r["id"] not in ids]
            ids += enfants
            a_voir = enfants
        return ids

    def _famille_id(self, nom, parent_id=0, creer=False):
        nom = _texte(nom, 80)
        if not nom:
            return None
        r = self._un("SELECT id FROM familles WHERE parent_id=? AND nom=? COLLATE NOCASE", (parent_id, nom))
        if r:
            return r["id"]
        cle = sans_accents(nom)
        for f in self._q("SELECT id, nom FROM familles WHERE parent_id=?", (parent_id,)):
            if sans_accents(f["nom"]) == cle:
                return f["id"]
        if not creer:
            return None
        return self.cx.execute("INSERT INTO familles(nom, parent_id) VALUES (?,?)", (nom, parent_id)).lastrowid

    def ajouter_famille(self, nom, parent_id=0):
        self._exiger("articles.ecrire")
        nom = _texte(nom, 80)
        if not nom:
            raise ValueError("Le nom de la famille est obligatoire.")
        if parent_id:
            p = self._un("SELECT parent_id FROM familles WHERE id=?", (parent_id,))
            if not p:
                raise ValueError("Famille parente introuvable.")
            if p["parent_id"]:
                raise ValueError("Deux niveaux seulement : famille, puis sous-famille.")
        if self._famille_id(nom, parent_id):
            raise ValueError("Cette famille existe déjà.")
        with self.cx:
            fid = self._famille_id(nom, parent_id, creer=True)
            self._journal("Famille créée", nom)
        return fid

    def renommer_famille(self, famille_id, nom):
        self._exiger("articles.ecrire")
        nom = _texte(nom, 80)
        f = self._un("SELECT * FROM familles WHERE id=?", (famille_id,))
        if not f or not nom:
            raise ValueError("Famille introuvable ou nom vide.")
        try:
            with self.cx:
                self.cx.execute("UPDATE familles SET nom=? WHERE id=?", (nom, famille_id))
                self._journal("Famille renommée", f"{f['nom']} → {nom}")
        except sqlite3.IntegrityError:
            raise ValueError("Une famille porte déjà ce nom.") from None

    def supprimer_famille(self, famille_id):
        self._exiger("articles.ecrire")
        ids = self._ids_famille(famille_id)
        n = self._un(f"SELECT COUNT(*) c FROM articles WHERE famille_id IN ({','.join('?' * len(ids))})", ids)["c"]
        if n:
            raise ValueError(f"Cette famille contient {n} article(s) : changez-les de famille avant de la supprimer.")
        f = self._un("SELECT nom FROM familles WHERE id=?", (famille_id,))
        with self.cx:
            self.cx.execute(f"DELETE FROM familles WHERE id IN ({','.join('?' * len(ids))})", ids)
            self._journal("Famille supprimée", f["nom"] if f else "")

    def liste_unites(self):
        return self._q("SELECT * FROM unites ORDER BY nom COLLATE NOCASE")

    def _unite(self, unite_id):
        u = self._un("SELECT * FROM unites WHERE id=?", (unite_id,))
        if not u:
            raise ValueError("Unité introuvable.")
        return u

    def trouver_unite(self, texte):
        """Retrouve une unité par son code ou son nom (« sac », « Sacs », « tonnes », « m³ »…). None si inconnue."""
        t = sans_accents(texte).strip().rstrip(".")
        if not t:
            return None
        t = t.replace("³", "3").replace("²", "2")
        synonymes = {"piece": "pce", "pieces": "pce", "pc": "pce", "pcs": "pce", "u": "pce", "unite": "pce", "tonne": "t",
                     "tonnes": "t", "ml": "m", "metre": "m", "metres": "m", "mtr": "m", "metre cube": "m3", "litre": "l",
                     "litres": "l", "kilo": "kg", "kilos": "kg", "kilogramme": "kg", "rouleaux": "rouleau", "rlx": "rouleau",
                     "rlx.": "rouleau", "sacs": "sac", "br": "barre", "ctn": "carton", "pqt": "paquet", "bte": "boite",
                     "m cube": "m3", "metre carre": "m2", "voyages": "voyage", "camion": "voyage"}
        t = synonymes.get(t, t)
        for u in self.liste_unites():
            if t in (sans_accents(u["code"]), sans_accents(u["nom"]), sans_accents(u["code"]) + "s", sans_accents(u["nom"]) + "s"):
                return u
        return None

    def ajouter_unite(self, code, nom, decimale=False):
        self._exiger("articles.ecrire")
        code, nom = _texte(code, 12).lower(), _texte(nom, 40)
        if not code or not nom:
            raise ValueError("Le code et le nom de l'unité sont obligatoires.")
        try:
            with self.cx:
                uid = self.cx.execute("INSERT INTO unites(code, nom, decimale) VALUES (?,?,?)", (code, nom, int(bool(decimale)))).lastrowid
                self._journal("Unité créée", f"{code} — {nom}")
            return uid
        except sqlite3.IntegrityError:
            raise ValueError("Ce code d'unité existe déjà.") from None

    def modifier_unite(self, unite_id, nom, decimale):
        self._exiger("articles.ecrire")
        u = self._unite(unite_id)
        nom = _texte(nom, 40)
        if not nom:
            raise ValueError("Le nom de l'unité est obligatoire.")
        if u["decimale"] and not decimale:
            frac = self._un("""SELECT COUNT(*) c FROM stocks s JOIN articles a ON a.id=s.article_id
                               WHERE a.unite_id=? AND ABS(s.quantite - ROUND(s.quantite)) > 1e-9""", (unite_id,))["c"]
            if frac:
                raise ValueError("Des articles de cette unité ont des quantités à virgule : impossible de refuser les décimales.")
        with self.cx:
            self.cx.execute("UPDATE unites SET nom=?, decimale=? WHERE id=?", (nom, int(bool(decimale)), unite_id))
            self._journal("Unité modifiée", f"{u['code']} — {nom}")

    def supprimer_unite(self, unite_id):
        self._exiger("articles.ecrire")
        u = self._unite(unite_id)
        if self._un("SELECT 1 FROM articles WHERE unite_id=? LIMIT 1", (unite_id,)):
            raise ValueError("Cette unité est utilisée par des articles.")
        with self.cx:
            self.cx.execute("DELETE FROM unites WHERE id=?", (unite_id,))
            self._journal("Unité supprimée", u["code"])

    # ================================================================ fournisseurs
    def liste_fournisseurs(self, recherche="", actifs_seulement=True):
        self._exiger("fournisseurs.voir")
        where, args = (["actif=1"] if actifs_seulement else []), []
        for mot in sans_accents(recherche).split():
            where.append("sa(nom||' '||telephone||' '||adresse) LIKE ? ESCAPE '\\'")
            args.append(_like(mot))
        sql = "SELECT * FROM fournisseurs" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY nom COLLATE NOCASE"
        return self._q(sql, args)

    def _valider_fournisseur(self, nom, telephone, email, adresse, ifu, note):
        nom = _texte(nom, 120)
        if not nom:
            raise ValueError("Le nom du fournisseur est obligatoire.")
        return (nom, _texte(telephone, 60), _texte(email, 120), _texte(adresse), _texte(ifu, 40), _texte(note, 500))

    def ajouter_fournisseur(self, nom, telephone="", email="", adresse="", ifu="", note=""):
        self._exiger("fournisseurs.ecrire")
        v = self._valider_fournisseur(nom, telephone, email, adresse, ifu, note)
        try:
            with self.cx:
                fid = self.cx.execute("INSERT INTO fournisseurs(nom, telephone, email, adresse, ifu, note) VALUES (?,?,?,?,?,?)", v).lastrowid
                self._journal("Fournisseur créé", v[0])
            return fid
        except sqlite3.IntegrityError:
            raise ValueError("Un fournisseur porte déjà ce nom.") from None

    def modifier_fournisseur(self, fid, nom, telephone="", email="", adresse="", ifu="", note=""):
        self._exiger("fournisseurs.ecrire")
        v = self._valider_fournisseur(nom, telephone, email, adresse, ifu, note)
        if not self._un("SELECT 1 FROM fournisseurs WHERE id=?", (fid,)):
            raise ValueError("Fournisseur introuvable.")
        try:
            with self.cx:
                self.cx.execute("UPDATE fournisseurs SET nom=?, telephone=?, email=?, adresse=?, ifu=?, note=? WHERE id=?", v + (fid,))
                self._journal("Fournisseur modifié", v[0])
        except sqlite3.IntegrityError:
            raise ValueError("Un fournisseur porte déjà ce nom.") from None

    def activer_fournisseur(self, fid, actif):
        self._exiger("fournisseurs.ecrire")
        f = self._un("SELECT nom FROM fournisseurs WHERE id=?", (fid,))
        if not f:
            raise ValueError("Fournisseur introuvable.")
        with self.cx:
            self.cx.execute("UPDATE fournisseurs SET actif=? WHERE id=?", (int(bool(actif)), fid))
            self._journal("Fournisseur " + ("réactivé" if actif else "désactivé"), f["nom"])

    def _fournisseur_id(self, nom, creer=False):
        nom = _texte(nom, 120)
        if not nom:
            return None
        r = self._un("SELECT id FROM fournisseurs WHERE nom=? COLLATE NOCASE", (nom,))
        if r:
            return r["id"]
        if not creer:
            return None
        return self.cx.execute("INSERT INTO fournisseurs(nom) VALUES (?)", (nom,)).lastrowid

    def importer_fournisseurs(self, lignes):
        """lignes : [{nom, telephone, email, adresse, ifu, note}]. Un nom déjà présent est ignoré."""
        self._exiger("import.faire")
        self._exiger("fournisseurs.ecrire")
        ok, ignores, erreurs = 0, 0, []
        with self.cx:
            for n, l in enumerate(lignes, start=2):
                try:
                    v = self._valider_fournisseur(l.get("nom"), l.get("telephone"), l.get("email"), l.get("adresse"), l.get("ifu"), l.get("note"))
                except ValueError as e:
                    erreurs.append((n, str(e)))
                    continue
                if self._fournisseur_id(v[0]):
                    ignores += 1
                    continue
                self.cx.execute("INSERT INTO fournisseurs(nom, telephone, email, adresse, ifu, note) VALUES (?,?,?,?,?,?)", v)
                ok += 1
            self._journal("Import de fournisseurs", f"{ok} importé(s), {ignores} déjà présent(s), {len(erreurs)} erreur(s)")
        return {"ok": ok, "ignores": ignores, "erreurs": erreurs}

    # ================================================================ articles
    def _reference_libre(self):
        r = self._un("SELECT reference FROM articles WHERE reference LIKE 'ART-%' ORDER BY reference DESC LIMIT 1")
        n = 0
        if r:
            try:
                n = int(r["reference"][4:])
            except ValueError:
                n = self._un("SELECT COUNT(*) c FROM articles")["c"]
        while True:
            n += 1
            ref = f"ART-{n:05d}"
            if not self._un("SELECT 1 FROM articles WHERE reference=?", (ref,)):
                return ref

    def _valider_article(self, champs, existant=None):
        """Contrôle et normalise les champs d'une fiche article. Retourne un dict prêt pour la base."""
        a = dict(existant) if existant else {
            "reference": "", "designation": "", "famille_id": None, "marque": "", "dimension": "", "unite_id": None,
            "colis_nom": "", "colis_qte": 0, "code_barres": "", "seuil": 0, "prix_achat": 0, "cump": 0, "prix_vente": 0,
            "fournisseur_id": None, "note": ""}
        for cle in ("reference", "designation", "marque", "dimension", "colis_nom", "code_barres", "note"):
            if cle in champs:
                a[cle] = _texte(champs[cle], 500 if cle == "note" else 160)
        if "reference" in a:
            a["reference"] = a["reference"].upper()
        if not a.get("designation"):
            raise ValueError("La désignation de l'article est obligatoire.")
        for cle in ("famille_id", "fournisseur_id"):
            if cle in champs:
                a[cle] = champs[cle] or None
        if a.get("famille_id") and not self._un("SELECT 1 FROM familles WHERE id=?", (a["famille_id"],)):
            raise ValueError("Famille introuvable.")
        if a.get("fournisseur_id") and not self._un("SELECT 1 FROM fournisseurs WHERE id=?", (a["fournisseur_id"],)):
            raise ValueError("Fournisseur introuvable.")
        if "unite_id" in champs:
            a["unite_id"] = champs["unite_id"]
        if not a.get("unite_id"):
            raise ValueError("L'unité de l'article est obligatoire.")
        unite = self._unite(a["unite_id"])
        for cle in ("colis_qte", "seuil", "prix_achat", "prix_vente"):
            if cle in champs:
                v = nombre_import(champs[cle], 0)
                if v < 0:
                    raise ValueError("Les quantités et les prix ne peuvent pas être négatifs.")
                a[cle] = v
        if a.get("colis_qte") and not unite["decimale"] and a["colis_qte"] != int(a["colis_qte"]):
            raise ValueError(f"Le conditionnement doit être un nombre entier de « {unite['nom']} ».")
        if a.get("colis_nom") and re.fullmatch(r"[\d\s.,]+", a["colis_nom"]):
            raise ValueError("« Nom du colis » attend un mot (carton, paquet, palette…), pas un nombre. Pour indiquer la quantité en "
                             "stock, utilisez « Quantité en stock aujourd'hui » (ou une Entrée, F2).")
        if a.get("colis_qte") and not a.get("colis_nom"):
            a["colis_nom"] = "Colis"
        if not a.get("colis_qte"):
            a["colis_qte"], a["colis_nom"] = 0, ""
        if a.get("seuil") and not unite["decimale"] and a["seuil"] != int(a["seuil"]):
            raise ValueError(f"Le stock minimum doit être un nombre entier de « {unite['nom']} ».")
        if a.get("code_barres"):
            autre = self._un("SELECT reference FROM articles WHERE code_barres=? AND id<>?", (a["code_barres"], a.get("id") or 0))
            if autre:
                raise ValueError(f"Ce code-barres est déjà celui de l'article {autre['reference']}.")
        return a

    def ajouter_article(self, designation, unite_id, reference="", famille_id=None, marque="", dimension="", colis_nom="",
                        colis_qte=0, code_barres="", seuil=0, prix_achat=0, prix_vente=0, fournisseur_id=None, note="",
                        stock_initial=0, depot_initial=None):
        """Crée la fiche. stock_initial (facultatif) : la quantité déjà en stock, rangée dans depot_initial ; elle est
        enregistrée par un bon d'entrée « Stock initial » DANS la même opération (article et stock créés ensemble ou pas du tout)."""
        self._exiger("articles.ecrire")
        stock_initial = round(nombre_import(stock_initial, 0), 3)
        if stock_initial < 0:
            raise ValueError("Le stock de départ ne peut pas être négatif.")
        if stock_initial > 0:
            self._exiger("entrees.saisir")
            if not depot_initial:
                raise ValueError("Choisissez le magasin ou dépôt où se trouve le stock de départ.")
            self._depot_actif(depot_initial, "L'emplacement du stock de départ")
        if (nombre_import(prix_achat) or nombre_import(prix_vente)) and not self.a_droit("prix.ecrire"):
            raise DroitRefuse("Votre rôle ne permet pas de fixer les prix : laissez-les vides.")
        champs = dict(designation=designation, unite_id=unite_id, reference=reference, famille_id=famille_id, marque=marque,
                      dimension=dimension, colis_nom=colis_nom, colis_qte=colis_qte, code_barres=code_barres, seuil=seuil,
                      prix_achat=prix_achat, prix_vente=prix_vente, fournisseur_id=fournisseur_id, note=note)
        with self.cx:
            a = self._valider_article(champs)
            a["reference"] = a.get("reference") or self._reference_libre()
            if self._un("SELECT 1 FROM articles WHERE reference=?", (a["reference"],)):
                raise ValueError(f"La référence « {a['reference']} » existe déjà.")
            a["cump"] = a.get("prix_achat", 0)
            cols = ["reference", "designation", "famille_id", "marque", "dimension", "unite_id", "colis_nom", "colis_qte",
                    "code_barres", "seuil", "prix_achat", "cump", "prix_vente", "fournisseur_id", "note"]
            aid = self.cx.execute(f"INSERT INTO articles({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                                  [a.get(c) for c in cols]).lastrowid
            detail = f"{a['reference']} — {a['designation']}"
            if stock_initial > 0:
                bon = self._creer_bon_tx("entree", "stock_initial", depot_initial,
                                         [{"article_id": aid, "quantite": stock_initial, "prix_unitaire": a.get("prix_achat", 0)}],
                                         aujourdhui(), note="Stock de départ saisi à la création de l'article")
                detail += f" — stock de départ {fmt_qte(stock_initial)} ({self._un('SELECT numero FROM bons WHERE id=?', (bon,))['numero']})"
            self._journal("Article créé", detail)
        return aid

    def article_a_des_mouvements(self, article_id):
        return bool(self._un("SELECT 1 FROM mouvements WHERE article_id=? LIMIT 1", (article_id,)))

    def modifier_article(self, article_id, stock_initial=0, depot_initial=None, **champs):
        """Modifie la fiche. L'unité peut être corrigée (pièce → barre…) : les quantités restent les mêmes, seul leur nom change ;
        refusé seulement vers une unité entière s'il existe des quantités à virgule. stock_initial : comme à la création,
        possible tant que l'article n'a aucun mouvement de stock."""
        self._exiger("articles.ecrire")
        ex = self._un("SELECT * FROM articles WHERE id=?", (article_id,))
        if not ex:
            raise ValueError("Article introuvable.")
        ex = dict(ex)
        stock_initial = round(nombre_import(stock_initial, 0), 3)
        if stock_initial < 0:
            raise ValueError("Le stock de départ ne peut pas être négatif.")
        if stock_initial > 0:
            if self.article_a_des_mouvements(article_id):
                raise ValueError("Cet article a déjà du stock enregistré : pour en ajouter, faites une Entrée (F2).")
            self._exiger("entrees.saisir")
            if not depot_initial:
                raise ValueError("Choisissez le magasin ou dépôt où se trouve le stock de départ.")
            self._depot_actif(depot_initial, "L'emplacement du stock de départ")
        if any(k in champs for k in ("prix_achat", "prix_vente")):
            if not self.a_droit("prix.ecrire") and any(
                    abs(nombre_import(champs[k], 0) - ex[k]) > EPS for k in ("prix_achat", "prix_vente") if k in champs):
                raise DroitRefuse("Votre rôle ne permet pas de modifier les prix.")
        changement_unite = ""
        if champs.get("unite_id") and champs["unite_id"] != ex["unite_id"]:
            ancienne, nouvelle = self._unite(ex["unite_id"]), self._unite(champs["unite_id"])
            if not nouvelle["decimale"]:
                frac = self._un("""SELECT (SELECT COUNT(*) FROM mouvements WHERE article_id=? AND ABS(quantite - ROUND(quantite)) > 1e-9)
                                        + (SELECT COUNT(*) FROM stocks WHERE article_id=? AND ABS(quantite - ROUND(quantite)) > 1e-9) n""",
                                (article_id, article_id))["n"]
                if frac:
                    raise ValueError(f"Impossible de passer à « {nouvelle['nom']} » : cet article a des quantités à virgule, "
                                     "que cette unité n'accepte pas.")
            changement_unite = f" — unité corrigée : {ancienne['code']} → {nouvelle['code']}"
        a = self._valider_article(champs, ex)
        if not a.get("reference"):
            raise ValueError("La référence est obligatoire.")
        if self._un("SELECT 1 FROM articles WHERE reference=? AND id<>?", (a["reference"], article_id)):
            raise ValueError(f"La référence « {a['reference']} » existe déjà.")
        cout_fixe = ""
        if abs(ex["cump"]) <= EPS and a.get("prix_achat"):
            # coût moyen à 0 = coût inconnu (pas encore de stock, ou stock saisi sans prix d'achat) : il prend le prix d'achat
            a["cump"] = a["prix_achat"]
            stock = self._stock_total(article_id)
            if abs(stock) > EPS:
                cout_fixe = f" — {fmt_qte(stock)} en stock sans coût : coût moyen fixé à {fmt(a['prix_achat'])}"
        cols = ["reference", "designation", "famille_id", "marque", "dimension", "unite_id", "colis_nom", "colis_qte",
                "code_barres", "seuil", "prix_achat", "cump", "prix_vente", "fournisseur_id", "note"]
        with self.cx:
            self.cx.execute(f"UPDATE articles SET {','.join(c + '=?' for c in cols)} WHERE id=?", [a.get(c) for c in cols] + [article_id])
            detail = f"{a['reference']} — {a['designation']}{changement_unite}{cout_fixe}"
            if stock_initial > 0:
                bon = self._creer_bon_tx("entree", "stock_initial", depot_initial,
                                         [{"article_id": article_id, "quantite": stock_initial, "prix_unitaire": a.get("prix_achat", 0)}],
                                         aujourdhui(), note="Stock de départ saisi dans la fiche de l'article")
                detail += f" — stock de départ {fmt_qte(stock_initial)} ({self._un('SELECT numero FROM bons WHERE id=?', (bon,))['numero']})"
            self._journal("Article modifié", detail)

    def activer_article(self, article_id, actif):
        self._exiger("articles.ecrire")
        a = self.article(article_id)
        if not actif and abs(a["total"]) > EPS:
            raise ValueError(f"« {a['designation']} » a encore {fmt_qte(a['total'])} {a['unite']} en stock : "
                             "sortez ou ajustez ce stock avant de désactiver l'article.")
        with self.cx:
            self.cx.execute("UPDATE articles SET actif=? WHERE id=?", (int(bool(actif)), article_id))
            self._journal("Article " + ("réactivé" if actif else "désactivé"), a["reference"])

    def supprimer_article(self, article_id):
        """Seulement pour un article créé par erreur, sans aucun mouvement ni inventaire."""
        self._exiger("articles.ecrire")
        a = self.article(article_id)
        if self._un("SELECT 1 FROM mouvements WHERE article_id=? LIMIT 1", (article_id,)) or \
                self._un("SELECT 1 FROM lignes_inventaire WHERE article_id=? LIMIT 1", (article_id,)):
            raise ValueError("Cet article a un historique : il ne peut pas être supprimé, seulement désactivé.")
        with self.cx:
            self.cx.execute("DELETE FROM stocks WHERE article_id=?", (article_id,))
            self.cx.execute("DELETE FROM articles WHERE id=?", (article_id,))
            self._journal("Article supprimé", f"{a['reference']} — {a['designation']}")

    def _stock_total(self, article_id):
        return self._un("SELECT COALESCE(SUM(quantite), 0) q FROM stocks WHERE article_id=?", (article_id,))["q"]

    def _stock_depot(self, article_id, depot_id):
        r = self._un("SELECT quantite FROM stocks WHERE article_id=? AND depot_id=?", (article_id, depot_id))
        return r["quantite"] if r else 0.0

    def _ligne_article(self, r, chemins, voir_prix):
        d = dict(r)
        d["famille"] = chemins.get(d.get("famille_id"), "")
        d["quantite"] = d.get("quantite") or 0.0
        d["total"] = d.get("total") or 0.0
        if d["total"] <= EPS:
            d["statut"] = "rupture"
        elif d["seuil"] and d["total"] <= d["seuil"] + EPS:
            d["statut"] = "alerte"
        else:
            d["statut"] = "ok"
        if voir_prix:
            d["valeur"] = max(d["quantite"], 0) * d["cump"]
        else:
            for cle in ("prix_achat", "cump"):
                d[cle] = None
            d["valeur"] = None
        return d

    def liste_articles(self, recherche="", famille_id=None, depot_id=None, filtre="", inclure_inactifs=False, limite=None):
        """Articles avec leur quantité (dans l'emplacement choisi, ou au total) et leur statut (ok / alerte / rupture).
        filtre : '' | 'alerte' (au minimum ou en dessous, ruptures comprises) | 'rupture' | 'en_stock'.
        La recherche porte sur référence, désignation, dimension, marque et code-barres, sans accents ni majuscules."""
        self._exiger("articles.voir")
        where, args = [], []
        qte = "(SELECT quantite FROM stocks s WHERE s.article_id=a.id AND s.depot_id=?)" if depot_id else \
              "(SELECT SUM(quantite) FROM stocks s WHERE s.article_id=a.id)"
        qargs = [depot_id] if depot_id else []
        if not inclure_inactifs:
            where.append("a.actif=1")
        if famille_id:
            ids = self._ids_famille(famille_id)
            where.append(f"a.famille_id IN ({','.join('?' * len(ids))})")
            args += ids
        for mot in sans_accents(recherche).split():
            where.append("sa(a.reference||' '||a.designation||' '||a.dimension||' '||a.marque||' '||a.code_barres) LIKE ? ESCAPE '\\'")
            args.append(_like(mot))
        sql = f"""SELECT a.*, u.code unite, u.nom unite_nom, u.decimale, f.nom fournisseur, COALESCE({qte}, 0) quantite,
                         COALESCE((SELECT SUM(quantite) FROM stocks s WHERE s.article_id=a.id), 0) total
                  FROM articles a JOIN unites u ON u.id=a.unite_id LEFT JOIN fournisseurs f ON f.id=a.fournisseur_id
                  {'WHERE ' + ' AND '.join(where) if where else ''}
                  ORDER BY a.designation COLLATE NOCASE, a.dimension"""
        chemins, voir_prix = self._chemins_familles(), self.a_droit("prix.voir")
        res = []
        for r in self._q(sql, qargs + args):
            d = self._ligne_article(r, chemins, voir_prix)
            if filtre == "alerte" and d["statut"] == "ok":
                continue
            if filtre == "rupture" and d["quantite"] > EPS:
                continue
            if filtre == "en_stock" and d["quantite"] <= EPS:
                continue
            res.append(d)
            if limite and len(res) >= limite:
                break
        return res

    def article(self, article_id):
        """Fiche complète : champs, unité, famille, total et quantités par emplacement."""
        self._exiger("articles.voir")
        r = self._un("""SELECT a.*, u.code unite, u.nom unite_nom, u.decimale, f.nom fournisseur,
                               COALESCE((SELECT SUM(quantite) FROM stocks s WHERE s.article_id=a.id), 0) total,
                               COALESCE((SELECT SUM(quantite) FROM stocks s WHERE s.article_id=a.id), 0) quantite
                        FROM articles a JOIN unites u ON u.id=a.unite_id LEFT JOIN fournisseurs f ON f.id=a.fournisseur_id
                        WHERE a.id=?""", (article_id,))
        if not r:
            raise ValueError("Article introuvable.")
        d = self._ligne_article(r, self._chemins_familles(), self.a_droit("prix.voir"))
        d["stocks"] = [dict(x) for x in self._q("""SELECT d.id depot_id, d.code, d.nom, d.genre, d.actif, COALESCE(s.quantite, 0) quantite
                                                    FROM depots d LEFT JOIN stocks s ON s.depot_id=d.id AND s.article_id=?
                                                    WHERE d.actif=1 OR ABS(COALESCE(s.quantite, 0)) > 1e-9
                                                    ORDER BY d.genre DESC, length(d.code), d.code""", (article_id,))]
        return d

    def trouver_article(self, code):
        """Recherche exacte par code-barres ou par référence (lecteur de codes-barres, saisie rapide). None sinon."""
        self._exiger("articles.voir")
        code = (code or "").strip()
        if not code:
            return None
        r = self._un("SELECT id FROM articles WHERE actif=1 AND code_barres=? AND code_barres<>''", (code,)) or \
            self._un("SELECT id FROM articles WHERE actif=1 AND reference=? COLLATE NOCASE", (code,))
        return self.article(r["id"]) if r else None

    def historique_article(self, article_id, depot_id=None, debut=None, fin=None, limite=2000):
        """Mouvements d'un article (du plus récent au plus ancien), avec le bon d'origine."""
        self._exiger("bons.voir")
        where, args = ["m.article_id=?"], [article_id]
        if depot_id:
            where.append("m.depot_id=?")
            args.append(depot_id)
        if debut:
            where.append("m.date>=?")
            args.append(debut)
        if fin:
            where.append("m.date<=?")
            args.append(fin)
        return [dict(r) for r in self._q(f"""
            SELECT m.*, b.numero, b.genre, b.motif, b.tiers, b.annule, d.nom depot, f.nom fournisseur
            FROM mouvements m JOIN bons b ON b.id=m.bon_id JOIN depots d ON d.id=m.depot_id
            LEFT JOIN fournisseurs f ON f.id=b.fournisseur_id
            WHERE {' AND '.join(where)} ORDER BY m.date DESC, m.id DESC LIMIT ?""", args + [limite])]

    # ---------------------------------------------------------------- import d'articles
    def importer_articles(self, lignes, depot_id=None, mettre_a_jour=False):
        """Importe une liste d'articles (venue d'Excel). Clés reconnues par ligne :
        reference, designation, famille, sous_famille, marque, dimension, unite, colis_nom, colis_qte, code_barres,
        seuil, prix_achat, prix_vente, fournisseur, note, stock (quantité initiale, rangée dans depot_id), et
        « stock@<id d'emplacement> » pour des quantités par magasin ou dépôt.
        - Pas de référence : une référence ART-00001… est attribuée.
        - Référence déjà présente : ignorée (ou mise à jour si mettre_a_jour, sans toucher au stock).
        - Famille, sous-famille, unité et fournisseur inconnus sont créés.
        - Les quantités initiales forment UN bon d'entrée « Stock initial » par emplacement, valorisé au prix d'achat."""
        self._exiger("import.faire")
        self._exiger("articles.ecrire")
        voir_prix = self.a_droit("prix.ecrire")
        if depot_id:
            self._depot_actif(depot_id, "L'emplacement du stock initial")
        ok, maj, ignores, erreurs = 0, 0, 0, []
        stocks_initiaux = {}  # depot_id -> [lignes]
        cols = ["reference", "designation", "famille_id", "marque", "dimension", "unite_id", "colis_nom", "colis_qte",
                "code_barres", "seuil", "prix_achat", "cump", "prix_vente", "fournisseur_id", "note"]
        with self.cx:
            if not self.cx.in_transaction:
                self.cx.execute("BEGIN")  # tout l'import dans une seule transaction (rapide), une étape de retour par ligne
            for n, l in enumerate(lignes, start=2):  # n = numéro de ligne dans le fichier (1 = en-tête)
                self.cx.execute("SAVEPOINT ligne_import")
                try:
                    designation = _texte(l.get("designation"), 160)
                    if not designation:
                        raise ValueError("désignation vide")
                    reference = _texte(l.get("reference"), 60).upper()
                    existant = self._un("SELECT * FROM articles WHERE reference=?", (reference,)) if reference else None
                    if existant and not mettre_a_jour:
                        ignores += 1
                        self.cx.execute("RELEASE ligne_import")
                        continue
                    unite = None
                    if _texte(l.get("unite")) or not existant:
                        unite = self.trouver_unite(l.get("unite") or "pce")
                        if unite is None:
                            code = sans_accents(l.get("unite")).strip().replace(" ", "")[:12] or "pce"
                            dec = any(k in code for k in ("kg", "tonne", "m3", "litre", "metre"))
                            uid = self.cx.execute("INSERT INTO unites(code, nom, decimale) VALUES (?,?,?)",
                                                  (code, _texte(l.get("unite"), 40).capitalize(), int(dec))).lastrowid
                            unite = self._unite(uid)
                    fam = self._famille_id(l.get("famille"), 0, creer=True)
                    sous = self._famille_id(l.get("sous_famille"), fam, creer=True) if fam and l.get("sous_famille") else None
                    champs = {"designation": designation}
                    if unite is not None:
                        champs["unite_id"] = unite["id"]
                    if fam:
                        champs["famille_id"] = sous or fam
                    if _texte(l.get("fournisseur")):
                        champs["fournisseur_id"] = self._fournisseur_id(l.get("fournisseur"), creer=True)
                    for cle in ("marque", "dimension", "colis_nom", "colis_qte", "code_barres", "seuil", "note") + \
                            (("prix_achat", "prix_vente") if voir_prix else ()):
                        if l.get(cle) not in (None, ""):
                            champs[cle] = l[cle]
                    if existant:
                        if "unite_id" in champs and champs["unite_id"] != existant["unite_id"] and \
                                self._un("SELECT 1 FROM mouvements WHERE article_id=? LIMIT 1", (existant["id"],)):
                            raise ValueError("l'unité ne peut plus changer : l'article a déjà des mouvements")
                        a = self._valider_article(champs, dict(existant))
                        self.cx.execute(f"UPDATE articles SET {','.join(c + '=?' for c in cols)} WHERE id=?",
                                        [a.get(c) for c in cols] + [existant["id"]])
                        maj += 1
                        self.cx.execute("RELEASE ligne_import")
                        continue
                    a = self._valider_article(champs)
                    a["reference"] = reference or self._reference_libre()
                    a["cump"] = a.get("prix_achat", 0)
                    aid = self.cx.execute(f"INSERT INTO articles({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                                          [a.get(c) for c in cols]).lastrowid
                    quantites = []
                    if l.get("stock") not in (None, ""):
                        quantites.append((depot_id, l.get("stock")))
                    for cle, v in l.items():
                        if cle.startswith("stock@") and v not in (None, ""):
                            quantites.append((int(cle[6:]), v))
                    a_ranger = []
                    for did, v in quantites:
                        q = nombre_import(v, 0)
                        if abs(q) <= EPS:
                            continue
                        if q < 0:
                            raise ValueError("stock initial négatif")
                        if not did:
                            raise ValueError("choisissez l'emplacement qui reçoit le stock initial")
                        if not unite["decimale"] and q != int(q):
                            raise ValueError(f"quantité à virgule pour l'unité « {unite['nom']} »")
                        a_ranger.append((did, {"article_id": aid, "quantite": q, "prix_unitaire": a.get("prix_achat", 0)}))
                    for did, ligne in a_ranger:
                        stocks_initiaux.setdefault(did, []).append(ligne)
                    ok += 1
                    self.cx.execute("RELEASE ligne_import")
                except (ValueError, sqlite3.IntegrityError) as e:
                    self.cx.execute("ROLLBACK TO ligne_import")
                    self.cx.execute("RELEASE ligne_import")
                    erreurs.append((n, str(e)))
            bons = []
            for did, lignes_bon in stocks_initiaux.items():
                self._depot_actif(did, "L'emplacement du stock initial")
                bons.append(self._creer_bon_tx("entree", "stock_initial", did, lignes_bon, aujourdhui(), note="Import Excel"))
            self._journal("Import d'articles", f"{ok} créé(s), {maj} mis à jour, {ignores} ignoré(s), {len(erreurs)} erreur(s)")
        return {"ok": ok, "maj": maj, "ignores": ignores, "erreurs": erreurs, "bons": bons}

    # ================================================================ bons et mouvements
    def _numero(self, prefixe, date, table="bons"):
        annee = date[:4]
        r = self._un(f"SELECT numero FROM {table} WHERE numero LIKE ? ORDER BY numero DESC LIMIT 1", (f"{prefixe}-{annee}-%",))
        n = int(r["numero"].rsplit("-", 1)[1]) + 1 if r else 1
        return f"{prefixe}-{annee}-{n:05d}"

    def stock_negatif_autorise(self):
        return self._lire("stock_negatif", "0") == "1"

    def _appliquer(self, article_id, depot_id, dq, cout, bon_id, date, annulation=False):
        """Applique un mouvement : stock de l'emplacement, coût moyen pondéré de l'article, ligne d'historique.
        Le CUMP est recalculé à chaque mouvement par la valeur : (Q × C + dq × coût) / (Q + dq). Une sortie au CUMP
        ne le change donc pas ; une entrée le moyenne ; l'annulation d'une entrée l'enlève."""
        a = self._un("SELECT cump FROM articles WHERE id=?", (article_id,))
        q_total = self._stock_total(article_id)
        c = a["cump"]
        if cout is None or cout <= 0:
            cout = c
        apres = q_total + dq
        if dq > 0 and q_total <= EPS:
            nouveau = cout
        elif apres > EPS:
            nouveau = (max(q_total, 0) * c + dq * cout) / apres if q_total > 0 else c
            if nouveau < 0:
                nouveau = c
        else:
            nouveau = c
        self.cx.execute("UPDATE articles SET cump=? WHERE id=?", (round(nouveau, 4), article_id))
        self.cx.execute("""INSERT INTO stocks(article_id, depot_id, quantite) VALUES (?,?,?)
                           ON CONFLICT(article_id, depot_id) DO UPDATE SET quantite=round(quantite + excluded.quantite, 3)""",
                        (article_id, depot_id, round(dq, 3)))
        stock_apres = self._stock_depot(article_id, depot_id)
        rowid = self.cx.execute("""INSERT INTO mouvements(date, horodatage, article_id, depot_id, quantite, cout_unitaire, stock_apres,
                                                          bon_id, annulation, utilisateur) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                                (date, maintenant(), article_id, depot_id, round(dq, 3), round(cout, 4), stock_apres, bon_id,
                                 int(annulation), self._nom_utilisateur())).lastrowid
        self._sceller("mouvements", rowid)

    def _controler_lignes(self, genre, depot_id, lignes):
        """Vérifie les lignes d'un bon ; retourne [(article, quantite, prix, emplacement)] avec les quantités arrondies.
        Entrées et sorties : chaque ligne peut avoir son propre emplacement (« depot_id » de la ligne), sinon celui du bon.
        Le stock est contrôlé article par article ET emplacement par emplacement."""
        if not lignes:
            raise ValueError("Ajoutez au moins un article au bon.")
        res, cumul, verifies = [], {}, set()
        for l in lignes:
            a = self._un("""SELECT a.*, u.nom unite_nom, u.code unite, u.decimale FROM articles a JOIN unites u ON u.id=a.unite_id
                            WHERE a.id=?""", (l.get("article_id"),))
            if not a:
                raise ValueError("Article introuvable dans le bon.")
            if not a["actif"]:
                raise ValueError(f"L'article « {a['designation']} » est désactivé.")
            q = round(nombre_import(l.get("quantite"), 0), 3)
            if genre == "ajustement":
                if abs(q) <= EPS:
                    continue
            elif q <= EPS:
                raise ValueError(f"Quantité invalide pour « {a['designation']} » : elle doit être supérieure à zéro.")
            if not a["decimale"] and abs(q - round(q)) > EPS:
                raise ValueError(f"« {a['designation']} » se compte en {a['unite_nom'].lower()} : quantité entière obligatoire.")
            p = nombre_import(l.get("prix_unitaire"), 0) if genre == "entree" else 0
            if p < 0:
                raise ValueError(f"Prix négatif pour « {a['designation']} ».")
            d = (l.get("depot_id") or depot_id) if genre in ("entree", "sortie") else depot_id
            if d not in verifies:
                self._depot_actif(d, "L'emplacement d'une ligne")
                verifies.add(d)
            res.append((a, q, p, d))
            cumul[(a["id"], d)] = cumul.get((a["id"], d), 0) + q
        if genre in ("sortie", "transfert") and not self.stock_negatif_autorise():
            manques = []
            for (aid, d), q in cumul.items():
                dispo = self._stock_depot(aid, d)
                if dispo + EPS < q:
                    a = next(x[0] for x in res if x[0]["id"] == aid)
                    manques.append(f"• {a['reference']} {a['designation']} dans « {self.depot(d)['nom']} » : demandé {fmt_qte(q)}, "
                                   f"disponible {fmt_qte(dispo)} {a['unite']}")
            if manques:
                raise ValueError("Stock insuffisant :\n" + "\n".join(manques[:15]) + ("\n…" if len(manques) > 15 else ""))
        return res

    def _creer_bon_tx(self, genre, motif, depot_id, lignes, date, depot_dest_id=None, fournisseur_id=None, tiers="",
                      reference_externe="", note="", inventaire_id=None):
        """Crée le bon et ses mouvements DANS la transaction en cours (sans contrôle de droits). Retourne l'id du bon."""
        controle = self._controler_lignes(genre, depot_id, lignes)
        if not controle:
            raise ValueError("Aucune quantité à enregistrer.")
        numero = self._numero(PREFIXES[genre], date)
        bon_id = self.cx.execute("""INSERT INTO bons(numero, genre, motif, date, depot_id, depot_dest_id, fournisseur_id, tiers,
                                                     reference_externe, note, utilisateur, cree_le, inventaire_id)
                                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                                 (numero, genre, motif, date, depot_id, depot_dest_id, fournisseur_id, _texte(tiers, 160),
                                  _texte(reference_externe, 60), _texte(note, 500), self._nom_utilisateur(), maintenant(),
                                  inventaire_id)).lastrowid
        valeur = 0.0
        for a, q, p, d in controle:
            if genre == "entree":
                cout = p if p > 0 else a["cump"]
                if motif in ("retour_client", "autre_entree") and p <= 0:
                    cout = a["cump"]
                self._appliquer(a["id"], d, q, cout, bon_id, date)
                if p > 0 and motif in ("achat", "stock_initial"):
                    self.cx.execute("UPDATE articles SET prix_achat=? WHERE id=?", (p, a["id"]))
                prix_ligne = cout
            elif genre == "sortie":
                cout = self._un("SELECT cump FROM articles WHERE id=?", (a["id"],))["cump"]
                self._appliquer(a["id"], d, -q, cout, bon_id, date)
                prix_ligne = cout
            elif genre == "transfert":
                cout = self._un("SELECT cump FROM articles WHERE id=?", (a["id"],))["cump"]
                self._appliquer(a["id"], depot_id, -q, cout, bon_id, date)
                self._appliquer(a["id"], depot_dest_id, q, cout, bon_id, date)
                prix_ligne = cout
            else:  # ajustement : quantité signée, valorisée au CUMP
                cout = self._un("SELECT cump FROM articles WHERE id=?", (a["id"],))["cump"]
                self._appliquer(a["id"], depot_id, q, cout, bon_id, date)
                prix_ligne = cout
            self.cx.execute("INSERT INTO lignes_bon(bon_id, article_id, quantite, prix_unitaire, depot_id) VALUES (?,?,?,?,?)",
                            (bon_id, a["id"], q, round(prix_ligne, 4), d))
            valeur += q * prix_ligne
        self.cx.execute("UPDATE bons SET valeur=? WHERE id=?", (round(valeur, 2), bon_id))
        return bon_id

    def creer_bon(self, genre, motif, depot_id, lignes, date=None, depot_dest_id=None, fournisseur_id=None, tiers="",
                  reference_externe="", note=""):
        """Enregistre un bon d'entrée, de sortie ou de transfert.
        lignes : [{article_id, quantite, prix_unitaire (entrées seulement), depot_id (facultatif : emplacement de la ligne,
        entrées et sorties ; sinon celui du bon)}], quantités dans l'unité de l'article. Retourne l'id du bon."""
        if genre not in ("entree", "sortie", "transfert"):
            raise ValueError("Type de bon inconnu.")
        self._exiger(DROIT_GENRE[genre])
        if motif not in MOTIFS[genre]:
            raise ValueError("Motif inconnu pour ce type de bon.")
        date = date_iso(date) if date else aujourdhui()
        if date > aujourdhui():
            raise ValueError("La date du bon ne peut pas être dans le futur.")
        self._depot_actif(depot_id, "Le magasin ou dépôt" if genre != "transfert" else "L'emplacement de départ")
        if genre == "transfert":
            self._depot_actif(depot_dest_id, "L'emplacement d'arrivée")
            if depot_dest_id == depot_id:
                raise ValueError("Le départ et l'arrivée du transfert doivent être différents.")
        else:
            depot_dest_id = None
        if fournisseur_id and not self._un("SELECT 1 FROM fournisseurs WHERE id=?", (fournisseur_id,)):
            raise ValueError("Fournisseur introuvable.")
        if genre == "entree" and motif == "achat" and not fournisseur_id:
            raise ValueError("Indiquez le fournisseur de cet achat.")
        if any(nombre_import(l.get("prix_unitaire"), 0) for l in lignes) and not self.a_droit("prix.voir"):
            raise DroitRefuse("Votre rôle ne permet pas de saisir des prix : laissez-les vides, le coût moyen sera utilisé.")
        with self.cx:
            bon_id = self._creer_bon_tx(genre, motif, depot_id, lignes, date, depot_dest_id, fournisseur_id if genre != "transfert" else None,
                                        tiers, reference_externe, note)
            b = self._un("SELECT numero, valeur FROM bons WHERE id=?", (bon_id,))
            self._journal(f"{GENRES[genre]} enregistrée" if genre != "transfert" else "Transfert enregistré",
                          f"{b['numero']} — {MOTIFS[genre][motif]} — {len(lignes)} ligne(s)")
        return bon_id

    def annuler_bon(self, bon_id, motif):
        """Annule un bon saisi par erreur : chaque mouvement est compensé par un mouvement inverse (même date), le bon
        reste visible, barré, avec le motif. Refusé si le stock ne le permet plus (marchandise déjà ressortie)."""
        self._exiger("bons.annuler")
        motif = _texte(motif, 300)
        if len(motif) < 3:
            raise ValueError("Le motif de l'annulation est obligatoire.")
        b = self._un("SELECT * FROM bons WHERE id=?", (bon_id,))
        if not b:
            raise ValueError("Bon introuvable.")
        if b["annule"]:
            raise ValueError("Ce bon est déjà annulé.")
        mvts = self._q("SELECT * FROM mouvements WHERE bon_id=? AND annulation=0 ORDER BY id DESC", (bon_id,))
        for d in self._q(f"""SELECT DISTINCT d.nom FROM depots d WHERE d.actif=0 AND d.id IN
                             (SELECT depot_id FROM mouvements WHERE bon_id=?)""", (bon_id,)):
            raise ValueError(f"Annulation impossible : « {d['nom']} » est désactivé. Réactivez-le d'abord "
                             "(Magasins et dépôts), sinon le stock remis en place y serait inaccessible.")
        if not self.stock_negatif_autorise():
            besoin = {}
            for m in mvts:
                if m["quantite"] > 0:
                    cle = (m["article_id"], m["depot_id"])
                    besoin[cle] = besoin.get(cle, 0) + m["quantite"]
            for m in mvts:  # ce que l'annulation remet en place compte aussi (transfert : retour au départ)
                if m["quantite"] < 0:
                    cle = (m["article_id"], m["depot_id"])
                    if cle in besoin:
                        besoin[cle] += m["quantite"]
            manques = []
            for (aid, did), q in besoin.items():
                dispo = self._stock_depot(aid, did)
                if q > EPS and dispo + EPS < q:
                    a = self._un("SELECT reference, designation FROM articles WHERE id=?", (aid,))
                    d = self.depot(did)
                    manques.append(f"• {a['reference']} {a['designation']} dans « {d['nom']} » : il faudrait {fmt_qte(q)}, il reste {fmt_qte(dispo)}")
            if manques:
                raise ValueError("Annulation impossible : une partie de cette marchandise est déjà sortie.\n" + "\n".join(manques[:15]))
        with self.cx:
            for m in mvts:
                self._appliquer(m["article_id"], m["depot_id"], -m["quantite"], m["cout_unitaire"], bon_id, b["date"], annulation=True)
            self.cx.execute("UPDATE bons SET annule=1, annule_par=?, annule_le=?, motif_annulation=? WHERE id=?",
                            (self._nom_utilisateur(), maintenant(), motif, bon_id))
            self._journal("Bon annulé", f"{b['numero']} — {motif}")

    def liste_bons(self, genre=None, debut=None, fin=None, depot_id=None, recherche="", inclure_annules=True, limite=2000):
        self._exiger("bons.voir")
        where, args = [], []
        if genre:
            where.append("b.genre=?")
            args.append(genre)
        if debut:
            where.append("b.date>=?")
            args.append(debut)
        if fin:
            where.append("b.date<=?")
            args.append(fin)
        if depot_id:
            where.append("(b.depot_id=? OR b.depot_dest_id=? OR EXISTS (SELECT 1 FROM lignes_bon l WHERE l.bon_id=b.id AND l.depot_id=?))")
            args += [depot_id, depot_id, depot_id]
        if not inclure_annules:
            where.append("b.annule=0")
        for mot in sans_accents(recherche).split():  # numéro, client, fournisseur, pièce… ou un article du bon
            where.append("(sa(b.numero||' '||b.tiers||' '||b.reference_externe||' '||b.note||' '||COALESCE(f.nom,'')) LIKE ? ESCAPE '\\'"
                         " OR EXISTS (SELECT 1 FROM lignes_bon lr JOIN articles ar ON ar.id=lr.article_id WHERE lr.bon_id=b.id"
                         " AND sa(ar.reference||' '||ar.designation||' '||ar.dimension||' '||ar.code_barres) LIKE ? ESCAPE '\\'))")
            args += [_like(mot), _like(mot)]
        sql = f"""SELECT b.*, d.nom depot, dd.nom depot_dest, f.nom fournisseur,
                         (SELECT COUNT(*) FROM lignes_bon l WHERE l.bon_id=b.id) nb_lignes,
                         (SELECT GROUP_CONCAT(DISTINCT dl.nom) FROM lignes_bon l JOIN depots dl ON dl.id=COALESCE(l.depot_id, b.depot_id)
                          WHERE l.bon_id=b.id) emplacements
                  FROM bons b JOIN depots d ON d.id=b.depot_id LEFT JOIN depots dd ON dd.id=b.depot_dest_id
                  LEFT JOIN fournisseurs f ON f.id=b.fournisseur_id
                  {'WHERE ' + ' AND '.join(where) if where else ''} ORDER BY b.date DESC, b.id DESC LIMIT ?"""
        voir_prix = self.a_droit("prix.voir")
        res = []
        for r in self._q(sql, args + [limite]):
            d = dict(r)
            d["motif_libelle"] = MOTIFS.get(d["genre"], {}).get(d["motif"], d["motif"])
            if not voir_prix:
                d["valeur"] = None
            res.append(d)
        self._resumer_bons(res)
        return res

    def _resumer_bons(self, bons):
        """Ajoute à chaque bon « articles » (ce qui a bougé, en clair) et « quantites » (total par unité), pour voir la
        marchandise et les quantités directement dans les listes, sans ouvrir le bon."""
        lignes = {}
        ids = [b["id"] for b in bons]
        for i in range(0, len(ids), 500):
            lot = ids[i:i + 500]
            for r in self._q(f"""SELECT l.bon_id, l.quantite, a.designation, a.dimension, u.code unite
                                  FROM lignes_bon l JOIN articles a ON a.id=l.article_id JOIN unites u ON u.id=a.unite_id
                                  WHERE l.bon_id IN ({','.join('?' * len(lot))}) ORDER BY l.id""", lot):
                lignes.setdefault(r["bon_id"], []).append(r)
        for b in bons:
            ls = lignes.get(b["id"], [])
            signe = b["genre"] == "ajustement"
            par_article, par_unite = {}, {}
            for l in ls:
                nom = f"{l['designation']} {l['dimension']}".strip()
                q, u = par_article.get(nom, (0, l["unite"]))
                par_article[nom] = (q + l["quantite"], u)
                par_unite[l["unite"]] = par_unite.get(l["unite"], 0) + (l["quantite"] if signe else abs(l["quantite"]))
            def q_txt(q):
                return ("+" if signe and q > 0 else "") + fmt_qte(round(q, 3))
            morceaux = [f"{nom} × {q_txt(q)} {u}" for nom, (q, u) in par_article.items()]
            b["articles"] = " ; ".join(morceaux[:3]) + (f" ; + {len(morceaux) - 3} autre(s)" if len(morceaux) > 3 else "")
            b["quantites"] = " + ".join(f"{q_txt(q)} {u}" for u, q in par_unite.items())
        return bons

    def bon(self, bon_id):
        """Bon complet avec ses lignes (pour l'affichage et l'impression)."""
        self._exiger("bons.voir")
        b = self._un("""SELECT b.*, d.nom depot, d.code depot_code, dd.nom depot_dest, dd.code depot_dest_code, f.nom fournisseur,
                               f.telephone fournisseur_tel
                        FROM bons b JOIN depots d ON d.id=b.depot_id LEFT JOIN depots dd ON dd.id=b.depot_dest_id
                        LEFT JOIN fournisseurs f ON f.id=b.fournisseur_id WHERE b.id=?""", (bon_id,))
        if not b:
            raise ValueError("Bon introuvable.")
        d = dict(b)
        d["motif_libelle"] = MOTIFS.get(d["genre"], {}).get(d["motif"], d["motif"])
        d["titre"] = TITRES_BON[d["genre"]]
        voir_prix = self.a_droit("prix.voir")
        d["lignes"] = []
        for l in self._q("""SELECT l.*, a.reference, a.designation, a.dimension, a.marque, u.code unite,
                                   dl.id depot_ligne, dl.code depot_ligne_code, dl.nom depot_ligne_nom
                            FROM lignes_bon l JOIN articles a ON a.id=l.article_id JOIN unites u ON u.id=a.unite_id
                            JOIN depots dl ON dl.id=COALESCE(l.depot_id, ?)
                            WHERE l.bon_id=? ORDER BY l.id""", (d["depot_id"], bon_id)):
            x = dict(l)
            x["montant"] = x["quantite"] * x["prix_unitaire"] if voir_prix else None
            if not voir_prix:
                x["prix_unitaire"] = None
            d["lignes"].append(x)
        emplacements = []
        for x in d["lignes"]:
            if x["depot_ligne_nom"] not in emplacements:
                emplacements.append(x["depot_ligne_nom"])
        d["emplacements"] = emplacements or [d["depot"]]
        d["multi"] = len(emplacements) > 1
        if not voir_prix:
            d["valeur"] = None
        return d

    # ================================================================ inventaires
    def preparer_inventaire(self, depot_id, famille_id=None):
        """Articles (actifs, de la famille choisie) présents dans l'emplacement, et ceux qui n'y sont pas, avec l'endroit
        où ils se trouvent. Retourne {"presents": [ids], "absents": [{"article", "ailleurs"}]}."""
        where, args = ["a.actif=1"], [depot_id]
        if famille_id:
            ids = self._ids_famille(famille_id)
            where.append(f"a.famille_id IN ({','.join('?' * len(ids))})")
            args += ids
        presents, absents = [], []
        for r in self._q(f"""SELECT a.id, a.designation, a.dimension, COALESCE(s.quantite, 0) ici FROM articles a
                             LEFT JOIN stocks s ON s.article_id=a.id AND s.depot_id=?
                             WHERE {' AND '.join(where)} ORDER BY a.designation COLLATE NOCASE, a.dimension""", args):
            if abs(r["ici"]) > EPS:
                presents.append(r["id"])
                continue
            absents.append({"article_id": r["id"], "article": f"{r['designation']} {r['dimension']}".strip(),
                            "ailleurs": self.ou_se_trouve(r["id"])})
        return {"presents": presents, "absents": absents}

    @staticmethod
    def _texte_absents(absents, maxi=8):
        lignes = [f"• {x['article']} → {x['ailleurs']}" for x in absents[:maxi]]
        if len(absents) > maxi:
            lignes.append(f"• … et {len(absents) - maxi} autre(s)")
        return "\n".join(lignes)

    def creer_inventaire(self, depot_id, famille_id=None, note="", avec_absents=False):
        """Ouvre un inventaire sur un emplacement (toute la marchandise ou une famille). La quantité théorique de chaque
        article est relevée à l'ouverture : comptez juste après. Un seul inventaire en cours par emplacement.
        Seuls les articles qui SONT dans cet emplacement (stock non nul) sont à compter ; avec_absents=True ajoute ceux qui
        n'y sont pas (pour retrouver de la marchandise déposée sans bon)."""
        self._exiger("inventaire.compter")
        d = self._depot_actif(depot_id)
        if self._un("SELECT 1 FROM inventaires WHERE depot_id=? AND statut='en_cours'", (depot_id,)):
            raise ValueError(f"Un inventaire est déjà en cours sur « {d['nom']} » : terminez-le ou abandonnez-le.")
        prep = self.preparer_inventaire(depot_id, famille_id)
        ids = prep["presents"] + ([x["article_id"] for x in prep["absents"]] if avec_absents else [])
        if not ids:
            if not prep["absents"]:
                raise ValueError("Aucun article à compter pour ce choix.")
            famille = self._un("SELECT nom FROM familles WHERE id=?", (famille_id,)) if famille_id else None
            quoi = f"de la famille « {famille['nom']} »" if famille else "actif"
            raise ValueError(f"Aucun article {quoi} n'est en stock dans « {d['nom']} » : il n'y a rien à y compter.\n\n"
                             f"Où se trouvent ces articles :\n{self._texte_absents(prep['absents'])}\n\n"
                             "Ouvrez l'inventaire sur le bon emplacement. Si de la marchandise a pu être déposée ici sans bon, "
                             "cochez « Compter aussi les articles absents de cet emplacement ».")
        date = aujourdhui()
        with self.cx:
            numero = self._numero("INV", date, table="inventaires")
            inv = self.cx.execute("""INSERT INTO inventaires(numero, depot_id, famille_id, date, note, utilisateur, cree_le)
                                     VALUES (?,?,?,?,?,?,?)""",
                                  (numero, depot_id, famille_id or None, date, _texte(note, 300), self._nom_utilisateur(), maintenant())).lastrowid
            for i in range(0, len(ids), 500):
                lot = ids[i:i + 500]
                self.cx.execute(f"""INSERT INTO lignes_inventaire(inventaire_id, article_id, theorique, cout)
                                    SELECT ?, a.id, COALESCE(s.quantite, 0), a.cump FROM articles a
                                    LEFT JOIN stocks s ON s.article_id=a.id AND s.depot_id=?
                                    WHERE a.id IN ({','.join('?' * len(lot))})""", [inv, depot_id] + lot)
            self._journal("Inventaire ouvert", f"{numero} — {d['nom']} — {len(ids)} article(s)"
                          + (" (articles absents compris)" if avec_absents and prep["absents"] else ""))
        return inv

    def ajouter_a_inventaire(self, inventaire_id, article_id):
        """Ajoute au comptage un article qui n'était pas sur la fiche (trouvé physiquement dans l'emplacement)."""
        self._exiger("inventaire.compter")
        i = self.inventaire(inventaire_id)
        if i["statut"] != "en_cours":
            raise ValueError("Cet inventaire est terminé.")
        a = self._un("SELECT * FROM articles WHERE id=? AND actif=1", (article_id,))
        if not a:
            raise ValueError("Article introuvable ou désactivé.")
        if self._un("SELECT 1 FROM lignes_inventaire WHERE inventaire_id=? AND article_id=?", (inventaire_id, article_id)):
            return
        with self.cx:
            self.cx.execute("INSERT INTO lignes_inventaire(inventaire_id, article_id, theorique, cout) VALUES (?,?,?,?)",
                            (inventaire_id, article_id, self._stock_depot(article_id, i["depot_id"]), a["cump"]))
            self._journal("Inventaire : article ajouté", f"{i['numero']} — {a['reference']} {a['designation']}")

    def ou_se_trouve(self, article_id):
        """« Dépôt 1 : 300 barre, Magasin 2 : 5 barre » (emplacements actifs où l'article a du stock)."""
        u = self._un("SELECT u.code FROM articles a JOIN unites u ON u.id=a.unite_id WHERE a.id=?", (article_id,))
        return ", ".join(f"{x['nom']} : {fmt_qte(x['quantite'])} {u['code'] if u else ''}".strip() for x in self._q(
            """SELECT d.nom, s.quantite FROM stocks s JOIN depots d ON d.id=s.depot_id
               WHERE s.article_id=? AND d.actif=1 AND ABS(s.quantite) > 1e-9
               ORDER BY d.genre DESC, length(d.code), d.code""", (article_id,))) \
            or "aucun stock nulle part"

    def liste_inventaires(self, limite=500):
        self._exiger_un("inventaire.compter", "rapports.voir")
        return [dict(r) for r in self._q("""
            SELECT i.*, d.nom depot, f.nom famille,
                   (SELECT COUNT(*) FROM lignes_inventaire l WHERE l.inventaire_id=i.id) nb,
                   (SELECT COUNT(*) FROM lignes_inventaire l WHERE l.inventaire_id=i.id AND l.compte IS NOT NULL) nb_comptes
            FROM inventaires i JOIN depots d ON d.id=i.depot_id LEFT JOIN familles f ON f.id=i.famille_id
            ORDER BY i.id DESC LIMIT ?""", (limite,))]

    def inventaire(self, inventaire_id):
        i = self._un("""SELECT i.*, d.nom depot, d.code depot_code, f.nom famille FROM inventaires i JOIN depots d ON d.id=i.depot_id
                        LEFT JOIN familles f ON f.id=i.famille_id WHERE i.id=?""", (inventaire_id,))
        if not i:
            raise ValueError("Inventaire introuvable.")
        return dict(i)

    def lignes_inventaire(self, inventaire_id, recherche="", seulement="", avec_theorique=None):
        """Lignes à compter. seulement : '' | 'a_compter' | 'comptes' | 'ecarts'.
        Le théorique et les écarts ne sont donnés qu'à qui a le droit de valider (comptage « à l'aveugle » sinon)."""
        self._exiger_un("inventaire.compter", "inventaire.valider")
        if avec_theorique is None:
            avec_theorique = self.a_droit("inventaire.valider")
        voir_prix = self.a_droit("prix.voir")
        where, args = ["l.inventaire_id=?"], [inventaire_id]
        for mot in sans_accents(recherche).split():
            where.append("sa(a.reference||' '||a.designation||' '||a.dimension||' '||a.marque||' '||a.code_barres) LIKE ? ESCAPE '\\'")
            args.append(_like(mot))
        chemins = self._chemins_familles()
        res = []
        for r in self._q(f"""SELECT l.*, a.reference, a.designation, a.dimension, a.marque, a.code_barres, a.famille_id,
                                    u.code unite, u.decimale
                             FROM lignes_inventaire l JOIN articles a ON a.id=l.article_id JOIN unites u ON u.id=a.unite_id
                             WHERE {' AND '.join(where)} ORDER BY a.designation COLLATE NOCASE, a.dimension""", args):
            d = dict(r)
            d["famille"] = chemins.get(d["famille_id"], "")
            d["ecart"] = None if d["compte"] is None else round(d["compte"] - d["theorique"], 3)
            d["valeur_ecart"] = (d["ecart"] * d["cout"]) if (d["ecart"] is not None and voir_prix) else None
            if seulement == "a_compter" and d["compte"] is not None:
                continue
            if seulement == "comptes" and d["compte"] is None:
                continue
            if seulement == "ecarts" and not (d["ecart"] and abs(d["ecart"]) > EPS):
                continue
            if not avec_theorique:
                d["theorique"] = d["ecart"] = d["valeur_ecart"] = None
            if not voir_prix:
                d["cout"] = None
            res.append(d)
        return res

    def saisir_comptage(self, inventaire_id, article_id, compte):
        """compte : quantité comptée (None ou '' pour effacer)."""
        self._exiger("inventaire.compter")
        i = self.inventaire(inventaire_id)
        if i["statut"] != "en_cours":
            raise ValueError("Cet inventaire est terminé.")
        l = self._un("""SELECT l.*, a.designation, u.decimale, u.nom unite_nom FROM lignes_inventaire l
                        JOIN articles a ON a.id=l.article_id JOIN unites u ON u.id=a.unite_id
                        WHERE l.inventaire_id=? AND l.article_id=?""", (inventaire_id, article_id))
        if not l:
            raise ValueError("Cet article ne fait pas partie de l'inventaire.")
        if compte is None or str(compte).strip() == "":
            valeur = None
        else:
            valeur = round(nombre_import(compte), 3)
            if valeur < 0:
                raise ValueError("Une quantité comptée ne peut pas être négative.")
            if not l["decimale"] and abs(valeur - round(valeur)) > EPS:
                raise ValueError(f"« {l['designation']} » se compte en {l['unite_nom'].lower()} : nombre entier obligatoire.")
        with self.cx:
            self.cx.execute("UPDATE lignes_inventaire SET compte=?, compte_par=? WHERE inventaire_id=? AND article_id=?",
                            (valeur, self._nom_utilisateur() if valeur is not None else "", inventaire_id, article_id))

    def resume_inventaire(self, inventaire_id):
        self._exiger("inventaire.valider")
        lignes = self.lignes_inventaire(inventaire_id, avec_theorique=True)
        comptes = [l for l in lignes if l["compte"] is not None]
        ecarts = [l for l in comptes if abs(l["ecart"]) > EPS]
        voir_prix = self.a_droit("prix.voir")
        return {
            "nb": len(lignes), "comptes": len(comptes), "a_compter": len(lignes) - len(comptes), "ecarts": len(ecarts),
            "manquants": sum(1 for l in ecarts if l["ecart"] < 0), "surplus": sum(1 for l in ecarts if l["ecart"] > 0),
            "valeur_manquants": sum(l["valeur_ecart"] for l in ecarts if l["ecart"] < 0) if voir_prix else None,
            "valeur_surplus": sum(l["valeur_ecart"] for l in ecarts if l["ecart"] > 0) if voir_prix else None,
        }

    def valider_inventaire(self, inventaire_id, non_comptes_a_zero=False):
        """Valide l'inventaire : pour chaque article compté, l'écart (compté − théorique à l'ouverture) est appliqué au
        stock par un bon d'ajustement. Les ventes faites pendant le comptage restent donc prises en compte.
        non_comptes_a_zero=True : un article non compté est considéré comme absent (compté 0)."""
        self._exiger("inventaire.valider")
        i = self.inventaire(inventaire_id)
        if i["statut"] != "en_cours":
            raise ValueError("Cet inventaire est déjà terminé.")
        lignes = self._q("SELECT * FROM lignes_inventaire WHERE inventaire_id=?", (inventaire_id,))
        ajustements = []
        for l in lignes:
            compte = l["compte"]
            if compte is None:
                if not non_comptes_a_zero:
                    continue
                compte = 0
            ecart = round(compte - l["theorique"], 3)
            if abs(ecart) <= EPS:
                continue
            if ecart < 0:  # ne jamais descendre sous zéro (ventes pendant le comptage)
                ecart = max(ecart, -max(self._stock_depot(l["article_id"], i["depot_id"]), 0))
                if abs(ecart) <= EPS:
                    continue
            ajustements.append({"article_id": l["article_id"], "quantite": ecart})
        with self.cx:
            bon_id = None
            if ajustements:
                bon_id = self._creer_bon_tx("ajustement", "inventaire", i["depot_id"], ajustements, aujourdhui(),
                                            note=f"Inventaire {i['numero']}", inventaire_id=inventaire_id)
            if non_comptes_a_zero:
                self.cx.execute("UPDATE lignes_inventaire SET compte=0 WHERE inventaire_id=? AND compte IS NULL", (inventaire_id,))
            self.cx.execute("UPDATE inventaires SET statut='valide', valide_par=?, valide_le=?, bon_id=? WHERE id=?",
                            (self._nom_utilisateur(), maintenant(), bon_id, inventaire_id))
            self._journal("Inventaire validé", f"{i['numero']} — {len(ajustements)} ajustement(s)")
        return bon_id

    def abandonner_inventaire(self, inventaire_id):
        self._exiger("inventaire.valider")
        i = self.inventaire(inventaire_id)
        if i["statut"] != "en_cours":
            raise ValueError("Cet inventaire est déjà terminé.")
        with self.cx:
            self.cx.execute("UPDATE inventaires SET statut='abandonne', valide_par=?, valide_le=? WHERE id=?",
                            (self._nom_utilisateur(), maintenant(), inventaire_id))
            self._journal("Inventaire abandonné", i["numero"])

    # ================================================================ tableau de bord et rapports
    def tableau_de_bord(self):
        self._exiger("tableau.voir")
        voir_prix = self.a_droit("prix.voir")
        auj = datetime.date.today()
        debut_mois = auj.replace(day=1).isoformat()
        tot = self._un("""SELECT COUNT(*) nb,
                                 SUM(CASE WHEN t.q > 1e-9 THEN t.q * a.cump ELSE 0 END) valeur,
                                 SUM(CASE WHEN t.q > 1e-9 THEN t.q * a.prix_vente ELSE 0 END) valeur_vente,
                                 SUM(CASE WHEN COALESCE(t.q, 0) <= 1e-9 AND (a.seuil > 0 OR EXISTS
                                     (SELECT 1 FROM mouvements m WHERE m.article_id=a.id)) THEN 1 ELSE 0 END) ruptures,
                                 SUM(CASE WHEN t.q > 1e-9 AND a.seuil > 0 AND t.q <= a.seuil + 1e-9 THEN 1 ELSE 0 END) alertes
                          FROM articles a LEFT JOIN (SELECT article_id, SUM(quantite) q FROM stocks GROUP BY article_id) t
                          ON t.article_id=a.id WHERE a.actif=1""")
        mois = {g: self._un("SELECT COUNT(*) nb, COALESCE(SUM(valeur), 0) v FROM bons WHERE genre=? AND annule=0 AND date>=?",
                            (g, debut_mois)) for g in ("entree", "sortie", "transfert")}
        par_depot = [dict(r) for r in self._q("""
            SELECT d.id, d.code, d.nom, d.genre,
                   COALESCE(SUM(CASE WHEN s.quantite > 1e-9 THEN 1 ELSE 0 END), 0) nb_articles,
                   COALESCE(SUM(CASE WHEN s.quantite > 1e-9 THEN s.quantite * a.cump ELSE 0 END), 0) valeur
            FROM depots d LEFT JOIN stocks s ON s.depot_id=d.id LEFT JOIN articles a ON a.id=s.article_id
            WHERE d.actif=1 OR EXISTS (SELECT 1 FROM stocks x WHERE x.depot_id=d.id AND ABS(x.quantite) > 1e-9)
            GROUP BY d.id ORDER BY d.genre DESC, length(d.code), d.code""")]
        top = [dict(r) for r in self._q("""
            SELECT a.id, a.reference, a.designation, a.dimension, u.code unite, SUM(l.quantite) quantite, SUM(l.quantite * l.prix_unitaire) valeur
            FROM lignes_bon l JOIN bons b ON b.id=l.bon_id JOIN articles a ON a.id=l.article_id JOIN unites u ON u.id=a.unite_id
            WHERE b.genre='sortie' AND b.annule=0 AND b.date>=? GROUP BY a.id ORDER BY valeur DESC, quantite DESC LIMIT 8""", (debut_mois,))]
        if not voir_prix:
            for t in top + par_depot:
                t["valeur"] = None
        return {
            "nb_articles": tot["nb"] or 0, "ruptures": tot["ruptures"] or 0, "alertes": tot["alertes"] or 0,
            "valeur_stock": (tot["valeur"] or 0) if voir_prix else None,
            "valeur_vente": (tot["valeur_vente"] or 0) if voir_prix else None,
            "entrees_mois": {"nb": mois["entree"]["nb"], "valeur": mois["entree"]["v"] if voir_prix else None},
            "sorties_mois": {"nb": mois["sortie"]["nb"], "valeur": mois["sortie"]["v"] if voir_prix else None},
            "transferts_mois": {"nb": mois["transfert"]["nb"]},
            "par_depot": par_depot, "top_sorties": top,
            "inventaires_en_cours": self._un("SELECT COUNT(*) c FROM inventaires WHERE statut='en_cours'")["c"],
            "derniers_bons": self.liste_bons(limite=8) if self.a_droit("bons.voir") else [],
        }

    def stock_par_emplacement(self, famille_id=None, recherche="", seulement_en_stock=True):
        """Tableau croisé : une ligne par article, une colonne par emplacement (tous les magasins et dépôts, quel que soit
        leur nombre), plus le total. La somme des colonnes est toujours égale au total."""
        self._exiger("rapports.voir")
        depots = self.depots_rapport()
        articles = self.liste_articles(recherche=recherche, famille_id=famille_id)
        q = {}
        for r in self._q("SELECT article_id, depot_id, quantite FROM stocks"):
            q[(r["article_id"], r["depot_id"])] = r["quantite"]
        lignes = []
        for a in articles:
            a["par_depot"] = [q.get((a["id"], d["id"]), 0.0) for d in depots]
            if seulement_en_stock and all(abs(x) <= EPS for x in a["par_depot"]):
                continue
            if a["cump"] is not None:  # valeur = somme des emplacements (égale aux cadres par emplacement du rapport)
                a["valeur"] = sum(max(x, 0) for x in a["par_depot"]) * a["cump"]
            lignes.append(a)
        return {"depots": [dict(d) for d in depots], "lignes": lignes}

    def rapport_mouvements(self, debut, fin, depot_id=None, genre=None, article_id=None, inclure_annules=False):
        """Lignes des bons de la période (une ligne par article et par bon)."""
        self._exiger("rapports.voir")
        where, args = ["b.date>=?", "b.date<=?"], [debut, fin]
        if not inclure_annules:
            where.append("b.annule=0")
        if depot_id:
            where.append("(COALESCE(l.depot_id, b.depot_id)=? OR b.depot_dest_id=?)")
            args += [depot_id, depot_id]
        if genre:
            where.append("b.genre=?")
            args.append(genre)
        if article_id:
            where.append("l.article_id=?")
            args.append(article_id)
        voir_prix = self.a_droit("prix.voir")
        res = []
        for r in self._q(f"""SELECT b.date, b.numero, b.genre, b.motif, b.tiers, b.annule, d.nom depot, dd.nom depot_dest,
                                    f.nom fournisseur, a.reference, a.designation, a.dimension, u.code unite, l.quantite,
                                    l.prix_unitaire, b.utilisateur
                             FROM lignes_bon l JOIN bons b ON b.id=l.bon_id JOIN articles a ON a.id=l.article_id
                             JOIN unites u ON u.id=a.unite_id JOIN depots d ON d.id=COALESCE(l.depot_id, b.depot_id)
                             LEFT JOIN depots dd ON dd.id=b.depot_dest_id LEFT JOIN fournisseurs f ON f.id=b.fournisseur_id
                             WHERE {' AND '.join(where)} ORDER BY b.date, b.id, l.id""", args):
            d = dict(r)
            d["motif_libelle"] = MOTIFS.get(d["genre"], {}).get(d["motif"], d["motif"])
            d["montant"] = d["quantite"] * d["prix_unitaire"] if voir_prix else None
            if not voir_prix:
                d["prix_unitaire"] = None
            res.append(d)
        return res

    def rapport_sorties_par_article(self, debut, fin, depot_id=None, motif=None):
        """Quantités et valeurs sorties par article sur la période (les plus fortes d'abord)."""
        self._exiger("rapports.voir")
        where, args = ["b.genre='sortie'", "b.annule=0", "b.date>=?", "b.date<=?"], [debut, fin]
        if depot_id:
            where.append("COALESCE(l.depot_id, b.depot_id)=?")
            args.append(depot_id)
        if motif:
            where.append("b.motif=?")
            args.append(motif)
        voir_prix = self.a_droit("prix.voir")
        res = []
        for r in self._q(f"""SELECT a.id, a.reference, a.designation, a.dimension, u.code unite, COUNT(DISTINCT b.id) nb_bons,
                                    SUM(l.quantite) quantite, SUM(l.quantite * l.prix_unitaire) valeur,
                                    SUM(l.quantite * a.prix_vente) valeur_vente
                             FROM lignes_bon l JOIN bons b ON b.id=l.bon_id JOIN articles a ON a.id=l.article_id
                             JOIN unites u ON u.id=a.unite_id WHERE {' AND '.join(where)}
                             GROUP BY a.id ORDER BY valeur DESC, quantite DESC""", args):
            d = dict(r)
            if not voir_prix:
                d["valeur"] = d["valeur_vente"] = None
            res.append(d)
        return res

    def rapport_entrees_par_fournisseur(self, debut, fin):
        self._exiger("rapports.voir")
        voir_prix = self.a_droit("prix.voir")
        res = []
        for r in self._q("""SELECT COALESCE(f.nom, '(sans fournisseur)') fournisseur, COUNT(*) nb_bons, SUM(b.valeur) valeur,
                                   MAX(b.date) derniere
                            FROM bons b LEFT JOIN fournisseurs f ON f.id=b.fournisseur_id
                            WHERE b.genre='entree' AND b.motif='achat' AND b.annule=0 AND b.date>=? AND b.date<=?
                            GROUP BY b.fournisseur_id ORDER BY valeur DESC""", (debut, fin)):
            d = dict(r)
            if not voir_prix:
                d["valeur"] = None
            res.append(d)
        return res

    def articles_dormants(self, jours=None, depot_id=None):
        """Articles en stock qui ne sont pas sortis depuis N jours (argent immobilisé)."""
        self._exiger("rapports.voir")
        jours = int(jours or self._lire("jours_dormant", "90") or 90)
        limite = (datetime.date.today() - datetime.timedelta(days=jours)).isoformat()
        res = []
        for a in self.liste_articles(depot_id=depot_id, filtre="en_stock"):
            r = self._un("""SELECT MAX(b.date) d FROM lignes_bon l JOIN bons b ON b.id=l.bon_id
                            WHERE l.article_id=? AND b.genre='sortie' AND b.annule=0""" + (" AND COALESCE(l.depot_id, b.depot_id)=?" if depot_id else ""),
                         (a["id"], depot_id) if depot_id else (a["id"],))
            derniere = r["d"] if r else None
            if derniere is None or derniere < limite:
                a["derniere_sortie"] = derniere or ""
                a["jours"] = (datetime.date.today() - datetime.date.fromisoformat(derniere)).days if derniere else None
                res.append(a)
        res.sort(key=lambda x: -(x["valeur"] or 0))
        return res

    def reapprovisionnement(self, jours_conso=90):
        """Articles à commander, regroupés par fournisseur habituel :
        - au minimum ou en dessous (minimum fixé), ou en rupture alors qu'ils se vendent ;
        - quantité suggérée = de quoi tenir un mois de sorties (moyenne des `jours_conso` derniers jours), et au moins
          le double du minimum, moins le stock actuel ; arrondie au conditionnement (carton…) ou à l'unité."""
        self._exiger("rapports.voir")
        depuis = (datetime.date.today() - datetime.timedelta(days=jours_conso)).isoformat()
        conso = {r["article_id"]: r["q"] for r in self._q(
            """SELECT l.article_id, SUM(l.quantite) q FROM lignes_bon l JOIN bons b ON b.id=l.bon_id
               WHERE b.genre='sortie' AND b.annule=0 AND b.date>=? GROUP BY l.article_id""", (depuis,))}
        res = []
        for a in self.liste_articles(filtre="alerte"):
            mensuelle = conso.get(a["id"], 0) * 30 / jours_conso
            if not (a["seuil"] > 0 or mensuelle > 0):
                continue
            besoin = max(2 * (a["seuil"] or 0), mensuelle) - max(a["total"], 0)
            if besoin <= EPS:
                continue
            if a["colis_qte"]:
                besoin = math.ceil(besoin / a["colis_qte"] - 1e-9) * a["colis_qte"]
            elif not a["decimale"]:
                besoin = math.ceil(besoin - 1e-9)
            a["conso_mensuelle"] = round(mensuelle, 2)
            a["suggestion"] = round(besoin, 3)
            a["fournisseur"] = a.get("fournisseur") or "(fournisseur non renseigné)"
            a["valeur_suggestion"] = a["suggestion"] * (a["prix_achat"] or a["cump"] or 0) if a["cump"] is not None else None
            res.append(a)
        res.sort(key=lambda x: (x["fournisseur"] == "(fournisseur non renseigné)", x["fournisseur"].lower(), x["designation"].lower()))
        return res

    def stock_a_date(self, date, depot_id=None, famille_id=None):
        """Quantités en stock à la fin d'une journée passée (d'après l'historique), valorisées au coût moyen actuel."""
        self._exiger("rapports.voir")
        date = date_iso(date)
        args = [date] + ([depot_id] if depot_id else [])
        q = {r["article_id"]: r["q"] for r in self._q(
            "SELECT article_id, SUM(quantite) q FROM mouvements WHERE date<=?" + (" AND depot_id=?" if depot_id else "") +
            " GROUP BY article_id", args)}
        res = []
        for a in self.liste_articles(famille_id=famille_id, inclure_inactifs=True):
            qa = round(q.get(a["id"], 0.0), 3)
            if abs(qa) <= EPS:
                continue
            a["quantite"] = qa
            a["valeur"] = qa * a["cump"] if a["cump"] is not None else None
            res.append(a)
        return res

    # ================================================================ sauvegardes
    def sauvegarder(self, dossier, nom=None):
        """Copie cohérente de toute la base (même pendant le travail). Retourne le chemin du fichier créé."""
        self._exiger("sauvegarde.faire")
        chemin = self._copier_base(dossier, nom)
        with self.cx:
            self._journal("Sauvegarde", chemin)
        return chemin

    def _copier_base(self, dossier, nom=None):
        os.makedirs(dossier, exist_ok=True)
        nom = nom or f"NEXORA_Stock_{datetime.datetime.now():%Y-%m-%d_%Hh%M%S}.db"
        chemin = os.path.join(dossier, nom)
        dest = sqlite3.connect(chemin)
        try:
            self.cx.backup(dest)
        finally:
            dest.close()
        verifier_sauvegarde(chemin)
        return chemin

    def sauvegarde_automatique(self, dossier, garder=30, forcer=False):
        """Sauvegarde automatique, sans contrôle de droits : une copie par jour (auto_AAAA-MM-JJ.db), créée à la première
        ouverture du jour et REMISE À JOUR quand forcer=True (toutes les 30 minutes de travail et à la fermeture).
        Les `garder` plus récentes sont conservées. Si un 2e dossier est choisi (clé USB laissée branchée, autre disque,
        dossier OneDrive / Google Drive), la copie y est aussi faite. Ne lève jamais d'erreur : retourne True si réussie."""
        import shutil
        nom = f"auto_{datetime.date.today().isoformat()}.db"
        try:
            os.makedirs(dossier, exist_ok=True)
            chemin = os.path.join(dossier, nom)
            if forcer or not os.path.exists(chemin):
                provisoire = self._copier_base(dossier, nom + ".tmp")  # copie vérifiée, puis remplacement d'un coup
                os.replace(provisoire, chemin)
            self._rotation(dossier, garder)
            etat = {"derniere_sauvegarde_auto": maintenant()}
            copie = self._lire("dossier_sauvegarde_2")
            if copie:
                try:
                    cible = os.path.join(copie, "NEXORA Stock - sauvegardes")
                    if not os.path.isdir(copie):
                        raise OSError("dossier absent")
                    os.makedirs(cible, exist_ok=True)
                    shutil.copyfile(chemin, os.path.join(cible, nom + ".tmp"))
                    os.replace(os.path.join(cible, nom + ".tmp"), os.path.join(cible, nom))
                    self._rotation(cible, garder)
                    etat["derniere_copie_2"] = maintenant()
                    etat["echec_copie_2"] = ""
                except OSError as e:
                    etat["echec_copie_2"] = f"{maintenant()} : {e}"
            with self.cx:
                for cle, val in etat.items():
                    self._poser(cle, val)
            return True
        except (OSError, sqlite3.Error, ValueError):
            return False  # une sauvegarde automatique ratée ne doit jamais empêcher de travailler

    @staticmethod
    def _rotation(dossier, garder):
        existantes = sorted(f for f in os.listdir(dossier) if f.startswith("auto_") and f.endswith(".db"))
        for f in existantes[:-garder] if len(existantes) > garder else []:
            try:
                os.remove(os.path.join(dossier, f))
            except OSError:
                pass

    def etat_sauvegardes(self):
        return {cle: self._lire(cle) for cle in ("derniere_sauvegarde_auto", "dossier_sauvegarde_2", "derniere_copie_2", "echec_copie_2")}


def verifier_sauvegarde(chemin):
    """Vérifie qu'un fichier est bien une base NEXORA Stock intacte. Retourne un petit résumé, ou lève ValueError."""
    try:
        import pathlib
        if not os.path.isfile(chemin):
            raise ValueError("Fichier de sauvegarde introuvable.")
        cx = sqlite3.connect(pathlib.Path(chemin).resolve().as_uri() + "?mode=ro", uri=True)
        try:
            if cx.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Le fichier de sauvegarde est endommagé.")
            r = cx.execute("SELECT valeur FROM parametres WHERE cle='logiciel'").fetchone()
            if not r or r[0] != CODE_LOGICIEL:
                raise ValueError("Ce fichier n'est pas une sauvegarde de NEXORA Stock.")
            nom = cx.execute("SELECT valeur FROM parametres WHERE cle='nom'").fetchone()
            return {
                "entreprise": nom[0] if nom else "",
                "articles": cx.execute("SELECT COUNT(*) FROM articles").fetchone()[0],
                "bons": cx.execute("SELECT COUNT(*) FROM bons").fetchone()[0],
                "dernier_bon": (cx.execute("SELECT MAX(cree_le) FROM bons").fetchone()[0] or ""),
            }
        finally:
            cx.close()
    except sqlite3.Error as e:
        raise ValueError(f"Fichier illisible : {e}") from None
