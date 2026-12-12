"""Rôles, droits d'accès et outils de mots de passe — NEXORA Gestion de stock (bibliothèque standard uniquement).

Un rôle = un ensemble de droits. Le logiciel ne teste jamais « est-ce un magasinier ? » mais « a-t-il le droit X ? » :
pour changer ce que peut faire un rôle, il suffit de modifier le tableau DROITS ci-dessous.

Depuis la 1.1.0, NEXORA peut régler chez un client les droits des rôles prévus et créer des rôles personnalisés (espace
NEXORA, service payant) : le tableau DROITS reste la valeur d'origine ; les réglages sont rangés dans la base du client.
Le directeur garde toujours tous les droits.
"""
import hashlib
import hmac
import secrets

VERSION = "1.1.0"
CONTACT_NEXORA = "NEXORA — WhatsApp +229 01 96 39 44 14"

ROLES = {
    "directeur": "Directeur",
    "gestionnaire": "Gestionnaire de stock",
    "magasinier": "Magasinier",
    "consultation": "Consultation (lecture seule)",
}

# droit -> libellé (utilisé dans les messages de refus et dans le tableau récapitulatif)
PERMISSIONS = {
    "tableau.voir": "Voir le tableau de bord",
    "articles.voir": "Voir les articles et les quantités en stock",
    "articles.ecrire": "Créer ou modifier les articles, les familles et les unités",
    "prix.voir": "Voir les prix d'achat, le coût moyen et la valeur du stock",
    "prix.ecrire": "Fixer les prix d'achat et de vente des articles",
    "fournisseurs.voir": "Voir les fournisseurs",
    "fournisseurs.ecrire": "Créer ou modifier les fournisseurs",
    "depots.gerer": "Créer ou modifier les magasins et les dépôts",
    "entrees.saisir": "Enregistrer les entrées de stock (réceptions, retours clients)",
    "sorties.saisir": "Enregistrer les sorties de stock (ventes, livraisons, casse…)",
    "transferts.saisir": "Transférer de la marchandise entre magasins et dépôts",
    "bons.voir": "Voir et imprimer les bons et l'historique des mouvements",
    "bons.annuler": "Annuler un bon saisi par erreur (mouvement inverse, motif obligatoire)",
    "inventaire.compter": "Ouvrir un inventaire et saisir les quantités comptées",
    "inventaire.valider": "Valider un inventaire (ajuste le stock)",
    "rapports.voir": "Consulter, imprimer et exporter les rapports",
    "import.faire": "Importer des articles ou des fournisseurs depuis un fichier Excel",
    "parametres.ecrire": "Modifier les informations de l'entreprise et les options",
    "utilisateurs.gerer": "Gérer les utilisateurs et leurs rôles",
    "journal.voir": "Consulter le journal des actions",
    "sauvegarde.faire": "Faire une sauvegarde des données",
    "sauvegarde.restaurer": "Restaurer une sauvegarde (remplace les données actuelles)",
}

DROITS = {
    "directeur": set(PERMISSIONS),
    "gestionnaire": set(PERMISSIONS) - {"utilisateurs.gerer", "parametres.ecrire", "depots.gerer", "bons.annuler",
                                         "sauvegarde.restaurer"},
    "magasinier": {"articles.voir", "fournisseurs.voir", "entrees.saisir", "sorties.saisir", "transferts.saisir",
                   "bons.voir", "inventaire.compter", "sauvegarde.faire"},
    "consultation": {"tableau.voir", "articles.voir", "prix.voir", "fournisseurs.voir", "bons.voir", "rapports.voir",
                     "journal.voir"},
}

LONGUEUR_MIN_MDP = 6
ITERATIONS = 200_000


def hacher(mot_de_passe, sel=None):
    """Retourne (sel, empreinte) en hexadécimal. Le mot de passe lui-même n'est jamais conservé."""
    sel = sel or secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", mot_de_passe.encode("utf-8"), bytes.fromhex(sel), ITERATIONS)
    return sel, h.hex()


def verifier(mot_de_passe, sel, empreinte):
    return hmac.compare_digest(hacher(mot_de_passe, sel)[1], empreinte)


def code_secours():
    """Code de secours à conserver : permet de réinitialiser un mot de passe de directeur oublié."""
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sans O, I, 0, 1 (confusions)
    return "-".join("".join(secrets.choice(alphabet) for _ in range(4)) for _ in range(3))


def tableau_des_droits(roles=None, droits_par_role=None):
    """[(libellé du droit, {rôle: bool})] — pour affichage et documentation. Par défaut : les rôles et droits d'origine ;
    la base du client passe ses propres rôles (réglages NEXORA compris)."""
    roles = roles or ROLES
    droits_par_role = droits_par_role or DROITS
    return [(lib, {r: perm in droits_par_role.get(r, ()) for r in roles}) for perm, lib in PERMISSIONS.items()]
