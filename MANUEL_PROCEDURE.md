# NEXORA Stock — Manuel de procédure (éditeur)

**Confidentiel, réservé à NEXORA.** Ce document décrit pas à pas toutes les opérations :
- fabrication de l'installateur ;
- installation chez un client ;
- émission des licences ;
- récupération d'accès ;
- sauvegardes et mises à jour.

Le client, lui, reçoit `manuel_utilisation.html` (à imprimer en PDF).

> **Règle d'or : la clé privée ne sort jamais de la clé USB.**
> `cle_privee_EDITEUR.txt` est la même clé que pour la Gestion commerciale. Elle reste sur la clé USB : jamais sur un PC client, jamais sur Internet, jamais dans un e-mail.
>
> NEXORA Stock utilise la clé publique déjà embarquée dans la Gestion commerciale : il n'y a **rien à recréer**.
> **Ne relancez jamais l'option 1 (« Initialisation ») de l'ancien outil** : elle invaliderait toutes les licences des deux logiciels.

---

## 0. Ce qu'il faut sur le PC de NEXORA (une seule fois)

- **Python 3.12 ou plus récent** (64 bits), avec le « py launcher » coché à l'installation.
- **Inno Setup 6** (gratuit, jrsoftware.org) : il fabrique l'installateur.
- **La clé USB** avec `cle_privee_EDITEUR.txt` à la racine. Les outils NEXORA Stock vont dans un sous-dossier `NEXORA Stock` (voir §4).

## 1. Récupérer le code

Le dépôt est `nexora25fr-ui/nexora-gestion-de-stock` (privé). Bouton **Code** → **Download ZIP**, puis décompressez dans `C:\NEXORA Stock`.

Vérifiez avant toute fabrication :

```
cd /d "C:\NEXORA Stock"
py -3 -m unittest
```

Attendu : `OK`. **Ne jamais livrer si les tests échouent.**

## 2. Fabriquer l'installateur

Il y a deux façons de faire.

**Option A, automatique (recommandée)**
1. À chaque envoi sur GitHub, l'installateur est fabriqué et vérifié automatiquement.
2. Dans le dépôt, ouvrez l'onglet **Actions**, puis la dernière exécution verte « Installateur Windows ».
3. Dans **Artifacts**, téléchargez `Installer_NEXORA_Stock` : c'est un ZIP qui contient `Installer_NEXORA_Stock_1.0.0.exe`.

**Option B, sur le PC de NEXORA**
1. Double-cliquez sur `Fabriquer_installateur.bat`. Il enchaîne :
   - les tests ;
   - PyInstaller ;
   - la vérification du programme fabriqué (`NEXORA-Stock.exe --verifier`) ;
   - Inno Setup.
2. Le résultat est `installateur\Installer_NEXORA_Stock_1.0.0.exe`.

Si **Smart App Control** de Windows bloque, désactivez-le le temps de la fabrication.

Tant que l'installateur n'est pas signé (certificat payant au nom de NEXORA), Windows affiche « Windows a protégé votre ordinateur ». Cliquez alors **Informations complémentaires**, puis **Exécuter quand même**.

## 3. Installer chez un client

1. Copiez l'installateur sur le **disque** du PC. Ne le lancez pas depuis la clé USB : certains antivirus bloquent.
2. Double-cliquez dessus et suivez l'assistant. Il ne demande pas de droits administrateur.
3. Lancez **NEXORA Stock** depuis l'icône du Bureau, puis :
   - créez le compte **directeur** ;
   - faites **noter le code de secours sur papier** ;
   - faites la configuration : nom, nombre de magasins et de dépôts (pour le premier client : 5 et 5), pack « Matériaux et plomberie ».
4. Dans **Paramètres**, renseignez l'adresse, le téléphone, l'IFU et le RCCM.
5. Dans **Magasins et dépôts**, renommez les emplacements avec les vrais noms (ex. « Magasin Akpakpa »).
6. Importez le catalogue (voir §7).
7. Le directeur crée les comptes des employés : magasinier, gestionnaire.
8. Faites un bon de chaque type avec le client (entrée, sortie, transfert) et imprimez-les.
9. Formation : 1 heure suffit avec le manuel.

Les données du client sont dans `C:\Users\<nom>\NEXORA Stock\stock.db`, avec les sauvegardes automatiques dans `sauvegardes\`.

## 4. Émettre une licence

Chaque licence est **liée au PC** du client et **perpétuelle**. Une licence de la Gestion commerciale **n'active pas** NEXORA Stock, et inversement : le logiciel le dit clairement au client.

**Préparer la clé USB (une seule fois).** Dans un dossier `NEXORA Stock` à côté de `cle_privee_EDITEUR.txt`, copiez ces 4 fichiers du dépôt :

| Fichier | Rôle |
| --- | --- |
| `emetteur_licences_stock.py` | l'outil qui fabrique les licences |
| `licence.py` | la version de NEXORA Stock (elle porte le même nom que celle de la Gestion commerciale, d'où le sous-dossier) |
| `ed25519.py` | les signatures |
| `Licences_Stock.bat` | le lanceur |

**Émettre la licence.**
1. Le client ouvre le menu **Licence** (ou « Activer une licence » sur l'écran de connexion) et vous envoie le **code du PC** (ex. `3F2A-91BC-07D4-EE10`).
2. Branchez la clé USB et double-cliquez sur `NEXORA Stock\Licences_Stock.bat`, puis choisissez **1**.
3. Saisissez le nom du client, son code PC et l'**offre achetée** :
   - **B** = Boutique, 2 emplacements ;
   - **P** = Pro, 5 emplacements ;
   - **M** = Multi-sites, 12 emplacements ou plus (l'outil demande le nombre).
4. L'outil affiche la clé de licence et la note dans `licences_emises_stock.csv`, avec l'offre.

**Ce que fait l'offre dans le logiciel :**
- La licence limite le nombre de magasins et dépôts actifs. L'essai, lui, n'a pas de limite.
- Si le client utilise déjà plus d'emplacements que l'offre, l'activation est refusée avec un message clair : émettez alors l'offre qui correspond.
- Pour une **montée en gamme**, émettez une nouvelle clé avec la nouvelle offre. Le client la colle dans **Licence** : elle remplace l'ancienne.
5. Envoyez la clé au client. Il la colle dans **Licence**, puis clique **Activer**.

L'outil vérifie que `cle_privee_EDITEUR.txt` est bien la clé de NEXORA (elle doit correspondre à la clé publique du logiciel). Sinon, il refuse.

Sans menu, en ligne de commande :

```
py -3 emetteur_licences_stock.py licence "Nom du client" 3F2A-91BC-07D4-EE10 M 12
```

## 5. Le directeur a perdu son mot de passe

- **Il a son code de secours.** Écran de connexion → « Mot de passe oublié ? » → **Oui**. Il saisit le code de secours et un nouveau mot de passe. Un nouveau code de secours s'affiche : il doit le noter.
- **Il a aussi perdu le code de secours.**
  1. Le client répond **Non** à la question : l'écran affiche le code du PC, qu'il vous envoie.
  2. Lancez `Licences_Stock.bat` et choisissez l'**option 2**, puis saisissez ce code PC.
  3. Vous obtenez un code de réinitialisation **à usage unique**, valable **pour ce seul PC**, noté dans `resets_emis_stock.csv`.
  4. Le client le colle avec son identifiant et un nouveau mot de passe.

  Ses **données ne sont pas touchées**.
- **Un employé a perdu son mot de passe.** Le directeur lui en donne un nouveau : **Utilisateurs → Réinitialiser le mot de passe**.

## 6. Sauvegardes, coupures, changement de PC

- **Coupure de courant** : rien n'est perdu.
  - Chaque opération validée est écrite immédiatement sur le disque.
  - Le bon en cours de saisie est gardé en brouillon et proposé à la réouverture.
- **Fraude sur le fichier de données** : le journal et les mouvements sont scellés.
  - Une modification faite avec un autre programme est signalée au directeur dès la connexion.
  - Le directeur peut ensuite « accepter l'état actuel » : les quantités sont remises d'après l'historique, et sa décision est inscrite au journal.

- **Automatique** : à l'ouverture, toutes les 30 minutes de travail et à la fermeture. Une copie par jour, 30 jours conservés dans `NEXORA Stock\sauvegardes`.
- **2e emplacement (à régler chez chaque client)** : menu **Sauvegardes → Choisir le dossier**. Prenez une clé USB laissée branchée, un autre disque ou un dossier OneDrive / Google Drive : chaque copie automatique y est aussi faite.
- **Clé USB** : menu **Sauvegardes → Sauvegarder sur clé USB**. Conseillez-le chaque semaine au client.
- **Nouveau PC** :
  1. Installez NEXORA Stock.
  2. Créez un compte provisoire.
  3. Menu **Sauvegardes → Restaurer une sauvegarde**, puis choisissez le fichier de la clé USB.
  4. Reconnectez-vous avec les comptes de l'ancien PC.
  5. La licence étant liée au PC, émettez une **nouvelle licence** pour le nouveau code PC. Notez dans le CSV qu'il s'agit d'un remplacement.

## 7. Importer le catalogue du client

- **Fichier Excel** (.xlsx ou .csv) :
  - Les colonnes sont reconnues par leur nom, même avec un titre au-dessus du tableau. Par exemple : Désignation, Référence, Famille, Unité, Qté, Prix d'achat, Prix de vente, Stock minimum, Fournisseur.
  - Des colonnes au nom d'un magasin ou d'un dépôt (« Magasin 1 », « D2 ») remplissent le stock de chaque emplacement.
  - Le bouton **Excel ▾ → Télécharger le modèle Excel** donne un modèle prêt à remplir.
- **Ancien format .xls** : ouvrez-le dans Excel, puis **Enregistrer sous → Classeur Excel (.xlsx)**.
- **Simple liste** (papier, message) : **Excel ▾ → Coller une liste d'articles**, une ligne par article, `; quantité` en fin de ligne.
- **Comportement de l'import** :
  - Les lignes en erreur sont listées par numéro de ligne ; les autres sont importées.
  - Une référence déjà présente est ignorée, sauf si l'on coche « mettre à jour ».
  - Les familles, unités et fournisseurs inconnus sont créés.
  - Le stock initial forme **un bon « Stock initial » par emplacement**, valorisé au prix d'achat.

## 8. Mises à jour

1. Fabriquez le nouvel installateur.
2. Lancez-le sur le PC du client : il remplace le programme. **Les données (stock.db) et la licence sont conservées.**
3. Faites d'abord une sauvegarde sur clé USB, par prudence.

Tous les fichiers `.py` portent le même numéro de version : le logiciel refuse de démarrer après une mise à jour incomplète.

## 9. À ne jamais mettre dans le dépôt GitHub

Le fichier `.gitignore` les écarte :
- `cle_privee_EDITEUR.txt` ;
- `licences_emises*.csv` et `resets_emis*.csv` ;
- toute base `*.db` de client.
