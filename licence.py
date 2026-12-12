"""NEXORA Gestion de stock — essai gratuit de 14 jours, puis licence perpétuelle liée à un PC (hors ligne, signée Ed25519).

Repris de NEXORA Gestion commerciale (même clé d'éditeur, même code PC), avec une SÉPARATION STRICTE :
- une licence de la Gestion commerciale n'active pas NEXORA Stock, et inversement (préfixe signé « NS1 » au lieu de « NX1 ») ;
- l'essai et la licence de NEXORA Stock sont rangés à part (fichiers, registre et base différents) : installer les deux
  logiciels sur le même PC ne fait ni démarrer, ni finir, ni partager l'essai de l'autre.

- Premier lancement : l'essai démarre (14 jours). Après : consultation, impression et export seulement ; la saisie est bloquée.
- Licence : clé signée par l'éditeur (outil `emetteur_licences.py`, clé privée gardée par NEXORA) pour le code d'UN PC.
  Le logiciel ne contient que la clé PUBLIQUE : il peut vérifier une licence, jamais en fabriquer.
- L'état de l'essai est écrit à plusieurs endroits, signé (HMAC lié au PC) : effacer un seul fichier ne relance pas l'essai.
  Une date de PC reculée est détectée. Aucune protection hors ligne n'est absolue : elle décourage l'usage ordinaire.
- NEXORA Stock fonctionne sur un seul PC : c'est lui qui porte l'essai et la licence.
- Espace NEXORA (1.1.0) : ouvert par un CODE D'ACCÈS DU JOUR (préfixe signé « NSA »), fabriqué par l'outil de l'éditeur pour
  CE PC et CE jour (date du calendrier du PC). Le logiciel ne garde aucun secret : il vérifie la signature avec la clé publique.
  Un code de la Gestion commerciale (« NXA ») n'ouvre pas l'espace NEXORA Stock, et inversement."""
import base64
import binascii
import hashlib
import hmac
import json
import math
import os
import sys
import time

import ed25519

VERSION = "1.1.0"
DUREE_ESSAI_JOURS = 14
# Clé publique de l'éditeur (64 caractères hexadécimaux) : elle vérifie les licences, elle ne peut pas en fabriquer.
# Depuis la 1.9.9 elle est EMBARQUÉE ici, dans le programme même, et non plus seulement dans le fichier cle_editeur.py :
# ainsi, effacer ou remplacer cle_editeur.py ne permet ni de désactiver le contrôle, ni d'y glisser une autre clé.
# Si vous renouvelez un jour vos clés (Licences_Editeur.bat, option 1), recopiez la nouvelle valeur ci-dessous.
CLE_PUBLIQUE_EMBARQUEE = "3c65106232522cb4309ffac35a5cf39dee0c59d9b54cb418a69c4679ada460ed"
try:
    from cle_editeur import CLE_PUBLIQUE_HEX as _CLE_FICHIER
except ImportError:
    _CLE_FICHIER = ""
# La clé embarquée fait foi. Le fichier ne sert que si aucune clé n'est embarquée (cas d'un futur renouvellement non reporté).
CLE_PUBLIQUE_HEX = CLE_PUBLIQUE_EMBARQUEE or _CLE_FICHIER
MAGIE = b"NS2"  # licences NEXORA Stock avec l'offre (la Gestion commerciale utilise b"NX1")
MAGIE_SANS_OFFRE = b"NS1"  # toutes premières clés de test, sans offre : acceptées, tous les emplacements
MAGIE_ADMIN = b"NSA"  # code d'accès du jour à l'espace NEXORA (la Gestion commerciale utilise b"NXA")
# Offres : code -> (nom, nombre d'emplacements compris). Multi-sites peut en compter davantage (emplacements supplémentaires).
OFFRES = {"B": ("Boutique", 2), "P": ("Pro", 5), "M": ("Multi-sites", 12)}
EMPLACEMENTS_MAX = 50
TOLERANCE_HORLOGE = 3600  # secondes : décalage d'horloge toléré (heure d'été, synchronisation)

LECTURE_SEULE = {"sauvegarde.faire"}  # après l'essai on peut encore sauvegarder ses données


def est_lecture(droit):
    """Droits qui restent possibles après l'essai : consulter, imprimer, exporter, sauvegarder."""
    return droit.endswith(".voir") or droit in LECTURE_SEULE


# ---------------------------------------------------------------- code du PC
def _identifiant_machine():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0, winreg.KEY_READ | getattr(winreg, "KEY_WOW64_64KEY", 0)) as k:
            return "win:" + str(winreg.QueryValueEx(k, "MachineGuid")[0])
    except Exception:
        pass
    for chemin in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
        try:
            with open(chemin, encoding="utf-8") as f:
                return "mid:" + f.read().strip()
        except OSError:
            pass
    import uuid
    return "mac:%012x" % uuid.getnode()


def octets_machine(identifiant=None):
    return hashlib.sha256(b"NEXORA|" + (identifiant or _identifiant_machine()).encode("utf-8")).digest()[:8]


def code_machine(identifiant=None):
    """Code du PC à communiquer à NEXORA pour obtenir la licence, ex. 3F2A-91BC-07D4-EE10."""
    h = octets_machine(identifiant).hex().upper()
    return "-".join(h[i:i + 4] for i in range(0, 16, 4))


def octets_depuis_code(code):
    h = "".join(c for c in (code or "").upper() if c in "0123456789ABCDEF")
    if len(h) != 16:
        raise ValueError("Code PC invalide : il doit ressembler à 3F2A-91BC-07D4-EE10.")
    return bytes.fromhex(h)


def code_machine_depuis_octets(octets_pc):
    h = octets_pc.hex().upper()
    return "-".join(h[i:i + 4] for i in range(0, 16, 4))


# ---------------------------------------------------------------- clés de licence
def verifier_offre(offre, emplacements=None):
    """Contrôle une offre et son nombre d'emplacements ; retourne (offre, emplacements)."""
    offre = (offre or "").strip().upper()[:1]
    if offre not in OFFRES:
        raise ValueError("Offre inconnue : B (Boutique), P (Pro) ou M (Multi-sites).")
    defaut = OFFRES[offre][1]
    emplacements = int(emplacements or defaut)
    if offre == "M":
        if not defaut <= emplacements <= EMPLACEMENTS_MAX:
            raise ValueError(f"Multi-sites : de {defaut} à {EMPLACEMENTS_MAX} emplacements.")
    elif emplacements != defaut:
        raise ValueError(f"L'offre {OFFRES[offre][0]} comprend {defaut} emplacements (au-delà : offre supérieure).")
    return offre, emplacements


def fabriquer_cle(secret, octets_pc, client, offre="M", emplacements=None, jour=None):
    """(Outil éditeur) Retourne la clé de licence signée pour ce PC, avec l'offre et le nombre d'emplacements."""
    offre, emplacements = verifier_offre(offre, emplacements)
    nom = client.strip().encode("utf-8")[:60]
    jour = int(time.time() // 86400) if jour is None else jour
    charge = MAGIE + octets_pc + jour.to_bytes(3, "big") + offre.encode("ascii") + bytes([emplacements, len(nom)]) + nom
    brut = charge + ed25519.signer(secret, charge)
    texte = base64.b32encode(brut).decode("ascii").rstrip("=")
    return "-".join(texte[i:i + 6] for i in range(0, len(texte), 6))


MAGIE_RESET = b"NSR"  # codes de réinitialisation maître NEXORA Stock (distinct de MAGIE : une licence n'est pas un reset)


def fabriquer_reset(secret, octets_pc, jour=None):
    """(Outil éditeur) Code maître pour réinitialiser le directeur d'UN PC donné, quand le mot de passe ET le code de
    secours sont perdus. Signé par NEXORA ; le logiciel le vérifie avec la seule clé publique et ne peut pas en fabriquer."""
    jour = int(time.time() // 86400) if jour is None else jour
    charge = MAGIE_RESET + octets_pc + jour.to_bytes(3, "big")
    brut = charge + ed25519.signer(secret, charge)
    texte = base64.b32encode(brut).decode("ascii").rstrip("=")
    return "-".join(texte[i:i + 6] for i in range(0, len(texte), 6))


def lire_reset(code, octets_pc, publique=None):
    """Vérifie un code de réinitialisation maître ; retourne {'jour', 'jeton'} (jeton = empreinte, pour l'usage unique)."""
    publique = publique if publique is not None else (bytes.fromhex(CLE_PUBLIQUE_HEX) if CLE_PUBLIQUE_HEX else b"")
    if not publique:
        raise ValueError("Ce logiciel n'est pas configuré pour les codes de réinitialisation (clé de l'éditeur absente).")
    texte = "".join(c for c in (code or "").upper() if c.isalnum())
    try:
        brut = base64.b32decode(texte + "=" * (-len(texte) % 8))
    except (binascii.Error, ValueError):
        raise ValueError("Code de réinitialisation illisible : recopiez-le en entier, sans espace ajouté.") from None
    if len(brut) != 3 + 8 + 3 + 64 or not brut.startswith(MAGIE_RESET):
        raise ValueError("Code de réinitialisation invalide.")
    charge, signature = brut[:-64], brut[-64:]
    if not ed25519.verifier(publique, charge, signature):
        raise ValueError("Code de réinitialisation invalide (signature non reconnue).")
    if charge[3:11] != octets_pc:
        raise ValueError("Ce code de réinitialisation a été établi pour un autre PC.")
    return {"jour": int.from_bytes(charge[11:14], "big"), "jeton": hashlib.sha256(signature).hexdigest()}


def lire_cle(cle, octets_pc, publique=None):
    """Vérifie la clé ; retourne {'client', 'jour', 'offre', 'offre_nom', 'emplacements'} ou lève ValueError (message clair)."""
    publique = publique if publique is not None else (bytes.fromhex(CLE_PUBLIQUE_HEX) if CLE_PUBLIQUE_HEX else b"")
    if not publique:
        raise ValueError("Ce logiciel n'est pas encore configuré pour les licences (clé de l'éditeur absente).")
    texte = "".join(c for c in (cle or "").upper() if c.isalnum())
    try:
        brut = base64.b32decode(texte + "=" * (-len(texte) % 8))
    except (binascii.Error, ValueError):
        raise ValueError("Clé de licence illisible : recopiez-la en entier, sans espace ajouté.") from None
    if brut.startswith(MAGIE_ADMIN) or brut.startswith(MAGIE_RESET):
        raise ValueError("Ce code n'est pas une clé de licence (c'est un code d'accès NEXORA ou un code de réinitialisation).")
    if brut.startswith(b"NX"):
        raise ValueError("Cette clé est une licence de NEXORA Gestion commerciale : elle n'active pas NEXORA Stock. "
                         "Demandez à NEXORA une licence NEXORA Stock pour ce PC.")
    if len(brut) < 3 + 8 + 3 + 1 + 64 or not (brut.startswith(MAGIE) or brut.startswith(MAGIE_SANS_OFFRE)):
        raise ValueError("Clé de licence invalide.")
    charge, signature = brut[:-64], brut[-64:]
    if not ed25519.verifier(publique, charge, signature):
        raise ValueError("Clé de licence invalide (signature non reconnue).")
    if charge.startswith(MAGIE):  # NS2 : offre (1 octet) + emplacements (1 octet) + longueur du nom + nom
        if len(charge) < 17:
            raise ValueError("Clé de licence invalide.")
        offre, emplacements, n, debut_nom = chr(charge[14]), charge[15], charge[16], 17
        if offre not in OFFRES or not 1 <= emplacements <= EMPLACEMENTS_MAX:
            raise ValueError("Clé de licence invalide.")
        offre_nom = OFFRES[offre][0]
    else:  # NS1 : clé sans offre (essais de l'éditeur) : tous les emplacements
        offre, offre_nom, emplacements, n, debut_nom = "M", "Multi-sites", EMPLACEMENTS_MAX, charge[14], 15
    if len(charge) != debut_nom + n:
        raise ValueError("Clé de licence invalide.")
    if charge[3:11] != octets_pc:
        raise ValueError("Cette licence a été établie pour un autre PC. Pour changer de PC, contactez NEXORA.")
    return {"client": charge[debut_nom:debut_nom + n].decode("utf-8", "replace"), "jour": int.from_bytes(charge[11:14], "big"),
            "offre": offre, "offre_nom": offre_nom, "emplacements": emplacements}


# ---------------------------------------------------------------- code d'accès du jour (espace NEXORA)
def jour_local(date=None):
    """Numéro du jour (calendrier du PC) : jours écoulés depuis le 1er janvier 1970."""
    import datetime
    date = date or datetime.date.today()
    return date.toordinal() - datetime.date(1970, 1, 1).toordinal()


def date_du_jour_local(numero):
    import datetime
    return datetime.date.fromordinal(datetime.date(1970, 1, 1).toordinal() + numero)


def fabriquer_code_admin(secret, octets_pc, date=None):
    """(Outil éditeur) Code d'accès à l'espace NEXORA Stock, valable pour CE PC et CE jour seulement (date du calendrier du PC)."""
    charge = MAGIE_ADMIN + octets_pc + jour_local(date).to_bytes(3, "big")
    brut = charge + ed25519.signer(secret, charge)
    texte = base64.b32encode(brut).decode("ascii").rstrip("=")
    return "-".join(texte[i:i + 6] for i in range(0, len(texte), 6))


def lire_code_admin(code, octets_pc, publique=None, aujourd_hui=None):
    """Vérifie un code d'accès du jour ; retourne {'jour', 'date'} ou lève ValueError (message clair)."""
    publique = publique if publique is not None else (bytes.fromhex(CLE_PUBLIQUE_HEX) if CLE_PUBLIQUE_HEX else b"")
    if not publique:
        raise ValueError("Ce logiciel n'est pas configuré pour l'espace NEXORA (clé de l'éditeur absente).")
    texte = "".join(c for c in (code or "").upper() if c.isalnum())
    try:
        brut = base64.b32decode(texte + "=" * (-len(texte) % 8))
    except (binascii.Error, ValueError):
        raise ValueError("Code d'accès illisible : recopiez-le en entier.") from None
    if brut.startswith(b"NXA"):
        raise ValueError("Ce code d'accès est celui de NEXORA Gestion commerciale : il n'ouvre pas NEXORA Stock. "
                         "Fabriquez le code du jour avec l'outil NEXORA Stock (Licences_Stock.bat).")
    if len(brut) != 3 + 8 + 3 + 64 or not brut.startswith(MAGIE_ADMIN):
        raise ValueError("Code d'accès NEXORA invalide.")
    charge, signature = brut[:-64], brut[-64:]
    if not ed25519.verifier(publique, charge, signature):
        raise ValueError("Code d'accès NEXORA invalide (signature non reconnue).")
    if charge[3:11] != octets_pc:
        raise ValueError("Ce code d'accès a été établi pour un autre PC.")
    jour = int.from_bytes(charge[11:14], "big")
    aujourd_hui = jour_local() if aujourd_hui is None else aujourd_hui
    if jour != aujourd_hui:
        quand = date_du_jour_local(jour).strftime("%d/%m/%Y")
        raise ValueError(f"Ce code d'accès est valable le {quand} seulement (vérifiez aussi la date de ce PC).")
    return {"jour": jour, "date": date_du_jour_local(jour).isoformat()}


# ---------------------------------------------------------------- stockage redondant
class StockageFichier:
    def __init__(self, chemin):
        self.chemin = chemin

    def lire(self):
        try:
            with open(self.chemin, encoding="ascii") as f:
                return f.read()
        except OSError:
            return None
        except UnicodeDecodeError:
            return "?"

    def ecrire(self, texte):
        os.makedirs(os.path.dirname(self.chemin), exist_ok=True)
        with open(self.chemin, "w", encoding="ascii") as f:
            f.write(texte)


class StockageRegistre:
    CLE = r"Software\NEXORA\Stock"

    def lire(self):
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.CLE) as k:
                return winreg.QueryValueEx(k, "e")[0]
        except OSError:
            return None

    def ecrire(self, texte):
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, self.CLE) as k:
            winreg.SetValueEx(k, "e", 0, winreg.REG_SZ, texte)


class StockageSqlite:
    """4e mémoire de l'état d'essai/licence : une ligne dans le fichier de données lui-même.
    Avantage : ce fichier est celui que le client veut garder (son stock) — il ne l'efface pas pour relancer l'essai,
    alors qu'il pourrait trouver et supprimer les fichiers et la clé de registre. Connexion courte à chaque accès, et
    toute erreur (base verrouillée par le programme principal, disque plein…) est ignorée : les autres mémoires suffisent."""

    def __init__(self, fichier):
        self.fichier = fichier

    def _cx(self):
        import sqlite3
        cx = sqlite3.connect(self.fichier, timeout=3)
        cx.execute("PRAGMA busy_timeout=3000")
        cx.execute("CREATE TABLE IF NOT EXISTS nexora_securite (cle TEXT PRIMARY KEY, valeur TEXT NOT NULL)")
        return cx

    def lire(self):
        cx = self._cx()
        try:
            r = cx.execute("SELECT valeur FROM nexora_securite WHERE cle='e'").fetchone()
            return r[0] if r else None
        finally:
            cx.close()

    def ecrire(self, texte):
        cx = self._cx()
        try:
            cx.execute("INSERT INTO nexora_securite(cle,valeur) VALUES ('e',?) ON CONFLICT(cle) DO UPDATE SET valeur=excluded.valeur", (texte,))
            cx.commit()
        finally:
            cx.close()


def stockages_par_defaut(dossier_base, fichier_donnees=None):
    s = []
    commun = os.environ.get("PROGRAMDATA")
    if commun:
        s.append(StockageFichier(os.path.join(commun, "NEXORA", "stock_essai.dat")))
    else:
        s.append(StockageFichier(os.path.join(os.path.expanduser("~"), ".nexora_stock_essai.dat")))
    if sys.platform == "win32":
        s.append(StockageRegistre())
    if dossier_base:
        s.append(StockageFichier(os.path.join(dossier_base, "nexora_stock_essai.dat")))
    if fichier_donnees:  # 4e mémoire, dans la base de données (la plus difficile à effacer sans perdre ses ventes)
        s.append(StockageSqlite(fichier_donnees))
    return s


# ---------------------------------------------------------------- gestionnaire
class Licence:
    def __init__(self, dossier_base=None, stockages=None, maintenant=time.time, identifiant_machine=None, publique=None, fichier_donnees=None):
        self.stockages = stockages if stockages is not None else stockages_par_defaut(dossier_base, fichier_donnees)
        self.maintenant = maintenant
        self.octets_pc = octets_machine(identifiant_machine)
        self.code = code_machine(identifiant_machine)
        self.publique = publique
        self._secret = hashlib.sha256(b"NEXORA-STOCK-essai-v1|" + self.octets_pc).digest()
        self._cache = None
        self._cache_a = 0.0

    # --- enregistrements signés
    def _sceller(self, enr):
        corps = base64.urlsafe_b64encode(json.dumps(enr, sort_keys=True, separators=(",", ":")).encode("utf-8")).decode("ascii")
        return "NX1." + corps + "." + hmac.new(self._secret, corps.encode("ascii"), hashlib.sha256).hexdigest()

    def _ouvrir(self, texte):
        try:
            tete, corps, mac = texte.strip().split(".")
            if tete != "NX1" or not hmac.compare_digest(mac, hmac.new(self._secret, corps.encode("ascii"), hashlib.sha256).hexdigest()):
                return None
            enr = json.loads(base64.urlsafe_b64decode(corps.encode("ascii")))
            return enr if isinstance(enr, dict) else None
        except (ValueError, TypeError, binascii.Error):
            return None

    def _lire_tous(self):
        valides, alteres = [], 0
        for s in self.stockages:
            try:
                brut = s.lire()
            except Exception:
                brut = None
            if brut is None or not brut.strip():
                continue
            enr = self._ouvrir(brut)
            if enr is None:
                alteres += 1
            else:
                valides.append(enr)
        return valides, alteres

    def _ecrire_tous(self, enr):
        texte = self._sceller(enr)
        for s in self.stockages:
            try:
                s.ecrire(texte)
            except Exception:
                pass  # un emplacement inaccessible (droits, pas de registre) ne doit pas gêner : les autres suffisent

    # --- état
    def etat(self, forcer=False):
        t = self.maintenant()
        if not forcer and self._cache is not None and abs(t - self._cache_a) < 30:
            return self._cache
        self._cache, self._cache_a = self._calculer(t), t
        return self._cache

    def _etat(self, mode, message, jours=None, client="", raison="", info=None):
        info = info or {}
        return {"mode": mode, "jours": jours, "client": client, "raison": raison, "code": self.code, "message": message,
                "offre": info.get("offre"), "offre_nom": info.get("offre_nom", ""), "emplacements": info.get("emplacements")}

    def _calculer(self, t):
        valides, alteres = self._lire_tous()
        cle = next((e["cle"] for e in valides if e.get("cle")), None)
        if cle:
            try:
                info = lire_cle(cle, self.octets_pc, self.publique)
                return self._etat("licence", f"Licence {info['offre_nom']} activée — {info['client']}", client=info["client"], info=info)
            except ValueError:
                pass  # clé non valable pour ce PC : on retombe sur l'essai
        debuts = [e["debut"] for e in valides if isinstance(e.get("debut"), (int, float))]
        derniers = [e["dernier"] for e in valides if isinstance(e.get("dernier"), (int, float))]
        if not debuts:
            if alteres:
                return self._etat("expire", "Les données de la période d'essai ont été modifiées : activez une licence pour continuer.", 0, raison="altere")
            self._ecrire_tous({"debut": t, "dernier": t})  # premier lancement : l'essai commence
            debut, dernier = t, t
        else:
            debut, dernier = min(debuts), max(derniers or [t])
        if t < dernier - TOLERANCE_HORLOGE:
            return self._etat("expire", "La date de ce PC a été reculée : remettez la date exacte pour continuer l'essai.", 0, raison="horloge")
        restant = DUREE_ESSAI_JOURS * 86400 - (t - debut)
        if debuts and (len(valides) < len(self.stockages) or alteres or t - dernier > 600):
            cle_ex = next((e["cle"] for e in valides if e.get("cle")), None)
            self._ecrire_tous({"debut": debut, "dernier": max(t, dernier), **({"cle": cle_ex} if cle_ex else {})})  # remet à niveau les copies effacées
        if restant <= 0:
            return self._etat("expire", "Période d'essai terminée : NEXORA Stock reste consultable (impression, export, sauvegarde) mais la saisie est bloquée. Activez une licence pour continuer.", 0, raison="fin")
        jours = max(1, math.ceil(restant / 86400))
        return self._etat("essai", f"Version d'essai : {jours} jour{'s' if jours > 1 else ''} restant{'s' if jours > 1 else ''}", jours)

    def bloque(self):
        return self.etat()["mode"] == "expire"

    def exiger_ecriture(self):
        e = self.etat()
        if e["mode"] == "expire":
            from db import DroitRefuse
            raise DroitRefuse(e["message"])

    def verifier_reset(self, code):
        """Vérifie un code de réinitialisation maître pour CE PC (lève ValueError sinon)."""
        return lire_reset(code, self.octets_pc, self.publique)

    def verifier_code_admin(self, code):
        """Vérifie le code d'accès du jour à l'espace NEXORA pour CE PC et la date du jour de CE PC (ValueError sinon)."""
        return lire_code_admin(code, self.octets_pc, self.publique, jour_local(self._date_du_jour()))

    def _date_du_jour(self):
        import datetime
        return datetime.date.fromtimestamp(self.maintenant())

    def activer(self, cle):
        info = lire_cle(cle, self.octets_pc, self.publique)  # ValueError si invalide
        valides, _ = self._lire_tous()
        t = self.maintenant()
        debut = min([e["debut"] for e in valides if isinstance(e.get("debut"), (int, float))] or [t])
        self._ecrire_tous({"debut": debut, "dernier": t, "cle": cle.strip()})
        return self.etat(forcer=True)
