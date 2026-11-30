"""OUTIL ÉDITEUR — réservé à NEXORA. Fabrique les licences NEXORA Stock et les codes de réinitialisation du directeur.

À garder sur la CLÉ USB, à côté de cle_privee_EDITEUR.txt (la même clé que pour la Gestion commerciale : rien à recréer).
Ne jamais copier cet outil ni la clé privée chez un client, sur Internet ou dans un e-mail.

Utilisation (fenêtre de commande ouverte dans le dossier de la clé USB) :
    python emetteur_licences_stock.py                                   -> menu
    python emetteur_licences_stock.py licence "Nom du client" 3F2A-91BC-07D4-EE10 M 12
        (offre : B = Boutique 2 emplacements, P = Pro 5, M = Multi-sites 12 ou plus)
    python emetteur_licences_stock.py reset 3F2A-91BC-07D4-EE10

Les licences émises sont notées dans licences_emises_stock.csv, les codes de réinitialisation dans resets_emis_stock.csv
(à côté de cet outil). Une licence NEXORA Stock (préfixe NS1) n'active pas la Gestion commerciale, et inversement."""
import base64
import binascii
import csv
import datetime
import os
import re
import sys

import ed25519
import licence

VERSION = "1.0.0"
NOM_CLE = "cle_privee_EDITEUR.txt"
DOSSIER = os.path.dirname(os.path.abspath(__file__))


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


def _noter(fichier, entetes, ligne):
    chemin = os.path.join(DOSSIER, fichier)
    nouveau = not os.path.exists(chemin)
    with open(chemin, "a", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        if nouveau:
            w.writerow(entetes)
        w.writerow(ligne)


def emettre_licence(secret, client, code_pc, offre="M", emplacements=None, publique=None, noter=True):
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
                info["offre_nom"], emplacements, cle])
    return cle


def emettre_reset(secret, code_pc, publique=None, noter=True):
    octets = licence.octets_depuis_code(code_pc)
    code = licence.fabriquer_reset(secret, octets)
    licence.lire_reset(code, octets, publique if publique is not None else ed25519.cle_publique(secret))
    if noter:
        _noter("resets_emis_stock.csv", ["Date", "Code PC", "Code de réinitialisation"],
               [datetime.datetime.now().strftime("%d/%m/%Y %H:%M"), licence.code_machine_depuis_octets(octets), code])
    return code


def menu():
    print("=" * 64)
    print(f" NEXORA STOCK — outil de l'éditeur (version {VERSION})")
    print("=" * 64)
    secret = lire_cle_privee(trouver_cle_privee())
    print("Clé privée NEXORA reconnue.\n")
    while True:
        print("1. Émettre une licence NEXORA Stock")
        print("2. Émettre un code de réinitialisation du directeur (mot de passe ET code de secours perdus)")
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
            elif choix == "0":
                return
        except ValueError as e:
            print(f"\nERREUR : {e}\n")


def main(argv):
    if len(argv) >= 5 and argv[1] == "licence":
        print(emettre_licence(lire_cle_privee(trouver_cle_privee()), argv[2], argv[3], argv[4], int(argv[5]) if len(argv) > 5 else None))
    elif len(argv) >= 3 and argv[1] == "reset":
        print(emettre_reset(lire_cle_privee(trouver_cle_privee()), argv[2]))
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
