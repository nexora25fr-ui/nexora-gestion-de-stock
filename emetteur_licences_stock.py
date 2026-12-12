"""OUTIL ÉDITEUR — réservé à NEXORA. Fabrique les licences NEXORA Stock, les codes de réinitialisation du directeur et
les codes d'accès du jour à l'espace NEXORA (maintenance).

À garder sur la CLÉ USB, à côté de cle_privee_EDITEUR.txt (la même clé que pour la Gestion commerciale : rien à recréer).
Ne jamais copier cet outil ni la clé privée chez un client, sur Internet ou dans un e-mail.

Utilisation (fenêtre de commande ouverte dans le dossier de la clé USB) :
    python emetteur_licences_stock.py                                   -> menu
    python emetteur_licences_stock.py licence "Nom du client" 3F2A-91BC-07D4-EE10 M 12
        (offre : B = Boutique 2 emplacements, P = Pro 5, M = Multi-sites 12 ou plus)
    python emetteur_licences_stock.py reset 3F2A-91BC-07D4-EE10
    python emetteur_licences_stock.py admin 3F2A-91BC-07D4-EE10 [jj/mm/aaaa]     (code d'accès du jour)

Les licences émises sont notées dans licences_emises_stock.csv, les codes de réinitialisation dans resets_emis_stock.csv,
les codes d'accès du jour dans codes_admin_emis_stock.csv (à côté de cet outil). Une licence NEXORA Stock (préfixe NS)
n'active pas la Gestion commerciale, et inversement ; de même pour les codes d'accès du jour."""
import base64
import binascii
import csv
import datetime
import os
import re
import sys

import ed25519
import licence

VERSION = "1.1.0"
NOM_CLE = "cle_privee_EDITEUR.txt"
DOSSIER = os.path.dirname(os.path.abspath(__file__))
MOTIF_CODE_PC = re.compile(r"^[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}$")


def candidats(texte):
    """Toutes les façons raisonnables de lire 32 octets de clé privée dans le fichier (hexadécimal ou base64)."""
    vus = []
    for h in re.findall(r"[0-9a-fA-F]{64,128}", texte):
        for i in range(0, len(h) - 63, 64):
            vus.append(bytes.fromhex(h[i:i + 64]))
    for b in re.findall(r"[A-Za-z0-9+/=_-]{43,90}", texte):
        try:
            brut = base64.b64decode(b + "=" * (-len(b) % 4), altchars=b"-_" if ("-" in b or "_" in b) else None)
        except (binascii.Error, ValueError):
            continue
        if len(brut) in (32, 64):
            vus.append(brut[:32])
    return vus


def lire_cle_privee(chemin, publique_hex=None):
    """Lit la clé privée et vérifie qu'elle correspond à la clé publique embarquée dans le logiciel."""
    publique_hex = (publique_hex or licence.CLE_PUBLIQUE_HEX).lower()
    try:
        with open(chemin, encoding="utf-8", errors="replace") as f:
            texte = f.read()
    except OSError as e:
        raise ValueError(f"Impossible de lire {chemin} : {e}") from None
    for secret in candidats(texte):
        if ed25519.cle_publique(secret).hex() == publique_hex:
            return secret
    raise ValueError("Ce fichier ne contient pas la clé privée de NEXORA (elle ne correspond pas à la clé publique du logiciel). "
                     "Vérifiez que vous utilisez bien le fichier cle_privee_EDITEUR.txt de la clé USB.")


def trouver_cle_privee():
    for chemin in (os.environ.get("NEXORA_CLE_PRIVEE", ""), os.path.join(DOSSIER, NOM_CLE), os.path.join(os.path.dirname(DOSSIER), NOM_CLE),
                   os.path.join(os.getcwd(), NOM_CLE)):
        if chemin and os.path.isfile(chemin):
            return chemin
    chemin = input(f"Emplacement de {NOM_CLE} (glissez le fichier ici puis Entrée) : ").strip().strip('"')
    if not os.path.isfile(chemin):
        raise ValueError("Fichier introuvable.")
    return chemin


def _noter(fichier, entetes, ligne, dossier=None):
    chemin = os.path.join(dossier or DOSSIER, fichier)
    nouveau = not os.path.exists(chemin)
    with open(chemin, "a", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        if nouveau:
            w.writerow(entetes)
        w.writerow(ligne)


def clients_du_registre(dossier=None):
    """Clients du registre licences_emises_stock.csv : [(nom, code PC)], un par PC (la dernière licence émise compte)."""
    chemin = os.path.join(dossier or DOSSIER, "licences_emises_stock.csv")
    par_pc = {}
    try:
        with open(chemin, encoding="utf-8-sig", newline="") as f:
            for ligne in csv.reader(f, delimiter=";"):
                cellules = [c.strip() for c in ligne]
                code = next((c.upper() for c in cellules if MOTIF_CODE_PC.match(c)), None)
                if not code:
                    continue
                i = next(i for i, c in enumerate(cellules) if c.upper() == code)
                avant = [c for c in cellules[:i] if c and not re.match(r"^\d{2}/\d{2}/\d{4}", c)]
                par_pc[code] = avant[-1] if avant else "(sans nom)"
    except OSError:
        return []
    return sorted(((nom, code) for code, nom in par_pc.items()), key=lambda x: x[0].lower())


def emettre_licence(secret, client, code_pc, offre="M", emplacements=None, publique=None, noter=True, dossier=None):
    client = (client or "").strip()
    if not client:
        raise ValueError("Le nom du client est obligatoire.")
    offre, emplacements = licence.verifier_offre(offre, emplacements)
    octets = licence.octets_depuis_code(code_pc)
    cle = licence.fabriquer_cle(secret, octets, client, offre, emplacements)
    info = licence.lire_cle(cle, octets, publique if publique is not None else ed25519.cle_publique(secret))  # contrôle immédiat
    assert info["client"] == client.encode("utf-8")[:60].decode("utf-8", "ignore") and info["emplacements"] == emplacements
    if noter:
        _noter("licences_emises_stock.csv", ["Date", "Client", "Code PC", "Offre", "Emplacements", "Clé de licence NEXORA Stock"],
               [datetime.datetime.now().strftime("%d/%m/%Y %H:%M"), client, licence.code_machine_depuis_octets(octets),
                info["offre_nom"], emplacements, cle], dossier)
    return cle


def emettre_reset(secret, code_pc, publique=None, noter=True, dossier=None):
    octets = licence.octets_depuis_code(code_pc)
    code = licence.fabriquer_reset(secret, octets)
    licence.lire_reset(code, octets, publique if publique is not None else ed25519.cle_publique(secret))
    if noter:
        _noter("resets_emis_stock.csv", ["Date", "Code PC", "Code de réinitialisation"],
               [datetime.datetime.now().strftime("%d/%m/%Y %H:%M"), licence.code_machine_depuis_octets(octets), code], dossier)
    return code


def emettre_code_admin(secret, code_pc, date=None, client="", publique=None, noter=True, dossier=None):
    """Code d'accès à l'espace NEXORA Stock pour ce PC, valable le jour `date` (calendrier du PC du client) seulement."""
    date = date or datetime.date.today()
    octets = licence.octets_depuis_code(code_pc)
    code = licence.fabriquer_code_admin(secret, octets, date)
    licence.lire_code_admin(code, octets, publique if publique is not None else ed25519.cle_publique(secret), licence.jour_local(date))
    if noter:
        _noter("codes_admin_emis_stock.csv", ["Émis le", "Valable le", "Client", "Code PC", "Code d'accès du jour (NEXORA Stock)"],
               [datetime.datetime.now().strftime("%d/%m/%Y %H:%M"), date.strftime("%d/%m/%Y"), client,
                licence.code_machine_depuis_octets(octets), code], dossier)
    return code


def lire_date(texte, defaut=None):
    """« 25/12/2026 », « d » (demain) ou vide (défaut : aujourd'hui)."""
    texte = (texte or "").strip().lower()
    if not texte:
        return defaut or datetime.date.today()
    if texte in ("d", "demain"):
        return datetime.date.today() + datetime.timedelta(days=1)
    try:
        return datetime.datetime.strptime(texte, "%d/%m/%Y").date()
    except ValueError:
        raise ValueError("Date invalide : écrivez-la sous la forme jj/mm/aaaa (ex. 25/12/2026), ou D pour demain.") from None


def preparer_tournee(secret, choisis, date, dossier=None):
    """Codes du jour pour plusieurs clients NEXORA Stock : écrit un fichier texte à copier sur le téléphone ou une clé USB.
    Retourne le chemin du fichier."""
    lignes = [f"NEXORA Stock — codes d'accès à l'espace NEXORA, valables le {date.strftime('%d/%m/%Y')} seulement", ""]
    for nom, code_pc in choisis:
        code = emettre_code_admin(secret, code_pc, date, nom, dossier=dossier)
        lignes += [f"{nom} — PC {code_pc}", code, ""]
    chemin = os.path.join(dossier or DOSSIER, f"codes_du_jour_stock_{date.isoformat()}.txt")
    with open(chemin, "w", encoding="utf-8") as f:
        f.write("\n".join(lignes))
    return chemin


def _choisir_clients(clients):
    for i, (nom, code) in enumerate(clients, start=1):
        print(f"  {i:>3}. {nom}  ({code})")
    saisie = input("Numéros des clients (ex. 1,3,5), ou T pour tous : ").strip().upper()
    if saisie == "T":
        return list(clients)
    try:
        return [clients[int(n) - 1] for n in re.split(r"[ ,;]+", saisie) if n]
    except (ValueError, IndexError):
        raise ValueError("Numéro de client invalide.") from None


def menu():
    print("=" * 64)
    print(f" NEXORA STOCK — outil de l'éditeur (version {VERSION})")
    print("=" * 64)
    secret = lire_cle_privee(trouver_cle_privee())
    print("Clé privée NEXORA reconnue.\n")
    while True:
        print("1. Émettre une licence NEXORA Stock")
        print("2. Émettre un code de réinitialisation du directeur (mot de passe ET code de secours perdus)")
        print("3. Code d'accès du jour à l'espace NEXORA (maintenance) — un client")
        print("4. Préparer les codes d'accès d'une tournée (plusieurs clients du registre, un jour donné)")
        print("0. Quitter")
        choix = input("Votre choix : ").strip()
        try:
            if choix == "1":
                client = input("Nom du client (tel qu'il apparaîtra dans le logiciel) : ")
                code = input("Code du PC communiqué par le client (ex. 3F2A-91BC-07D4-EE10) : ")
                print("Offre :  B = Boutique (2 emplacements)   P = Pro (5)   M = Multi-sites (12 ou plus)")
                offre = input("Offre achetée (B, P ou M) : ").strip().upper()[:1]
                emplacements = None
                if offre == "M":
                    saisie = input("Nombre d'emplacements (12 compris ; Entrée = 12) : ").strip()
                    emplacements = int(saisie) if saisie else 12
                cle = emettre_licence(secret, client, code, offre, emplacements)
                print("\nCLÉ DE LICENCE À ENVOYER AU CLIENT :\n\n    " + cle + "\n\n(notée dans licences_emises_stock.csv)\n")
            elif choix == "2":
                code = input("Code du PC communiqué par le client : ")
                reset = emettre_reset(secret, code)
                print("\nCODE DE RÉINITIALISATION (usage unique, pour CE PC seulement) :\n\n    " + reset +
                      "\n\nLe client : écran de connexion → « Mot de passe oublié ? » → Non → colle ce code.\n")
            elif choix == "3":
                clients = clients_du_registre()
                code = input("Code du PC du client (Entrée = choisir dans le registre) : ").strip()
                nom = ""
                if not code:
                    if not clients:
                        raise ValueError("Le registre licences_emises_stock.csv est vide ou absent : tapez le code du PC.")
                    nom, code = _choisir_clients(clients)[0]
                else:
                    nom = next((n for n, c in clients if c == code.upper()), "")
                date = lire_date(input("Jour de la visite (jj/mm/aaaa ; Entrée = aujourd'hui ; D = demain) : "))
                acces = emettre_code_admin(secret, code, date, nom)
                print(f"\nCODE D'ACCÈS NEXORA STOCK — valable le {date.strftime('%d/%m/%Y')} seulement, sur ce PC seulement :\n\n"
                      f"    {acces}\n\nChez le client : écran de connexion → « Espace NEXORA (maintenance) » → coller ce code.\n")
            elif choix == "4":
                clients = clients_du_registre()
                if not clients:
                    raise ValueError("Le registre licences_emises_stock.csv est vide ou absent.")
                choisis = _choisir_clients(clients)
                date = lire_date(input("Jour de la tournée (jj/mm/aaaa ; Entrée = demain) : "), datetime.date.today() + datetime.timedelta(days=1))
                chemin = preparer_tournee(secret, choisis, date)
                print(f"\n{len(choisis)} code(s) préparé(s), valables le {date.strftime('%d/%m/%Y')} :\n    {chemin}\n"
                      "Copiez ce fichier sur votre téléphone ou une clé USB ; chez chaque client, copiez-collez son code.\n")
            elif choix == "0":
                return
        except ValueError as e:
            print(f"\nERREUR : {e}\n")


def main(argv):
    if len(argv) >= 5 and argv[1] == "licence":
        print(emettre_licence(lire_cle_privee(trouver_cle_privee()), argv[2], argv[3], argv[4], int(argv[5]) if len(argv) > 5 else None))
    elif len(argv) >= 3 and argv[1] == "reset":
        print(emettre_reset(lire_cle_privee(trouver_cle_privee()), argv[2]))
    elif len(argv) >= 3 and argv[1] == "admin":
        date = lire_date(argv[3]) if len(argv) > 3 else datetime.date.today()
        print(emettre_code_admin(lire_cle_privee(trouver_cle_privee()), argv[2], date))
    else:
        menu()


if __name__ == "__main__":
    try:
        main(sys.argv)
    except ValueError as e:
        print(f"ERREUR : {e}")
        sys.exit(1)
    except (KeyboardInterrupt, EOFError):
        print()
