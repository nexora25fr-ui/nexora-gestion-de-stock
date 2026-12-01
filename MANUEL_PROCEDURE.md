# NEXORA Stock — Manuel de procédure

**Confidentiel, réservé à NEXORA (éditeur). Version 1.0.0.**

Ce document décrit pas à pas tout ce que NEXORA fait autour du logiciel :
- préparer son PC et mettre le logiciel à jour ;
- fabriquer l'installateur ;
- installer chez un client et le former ;
- émettre les licences et redonner l'accès à un directeur bloqué ;
- protéger les données : coupures, sauvegardes, fraude ;
- régler les problèmes courants.

Le client, lui, reçoit le **manuel d'utilisation** (`Manuel_utilisation_NEXORA_Stock.pdf`).

> **Règle d'or : la clé privée ne quitte jamais la clé USB.**
> `cle_privee_EDITEUR.txt` est la même clé que pour NEXORA Gestion commerciale.
> - Elle ne va jamais sur un PC client, ni sur Internet, ni dans un e-mail, ni dans GitHub.
> - Sa **perte** : plus aucune licence ne peut être émise.
> - Sa **fuite** : n'importe qui peut fabriquer des licences.
>
> **Ne relancez jamais l'option « Initialisation » de l'ancien outil de la Gestion commerciale** : elle invaliderait toutes les licences des deux logiciels.

---

## 1. Le PC de NEXORA (une seule fois)

À installer :
- **Python 3.12 ou plus récent**, en cochant « py launcher » à l'installation.
- **Git pour Windows** (git-scm.com), avec les options par défaut.
- **Inno Setup** (jrsoftware.org), avec les options par défaut. C'est lui qui fabrique l'installateur.

Dossier de travail : `C:\NEXORA GESTION DE STOCK`. Il est relié au dépôt GitHub privé `nexora25fr-ui/nexora-gestion-de-stock`.

S'il faut tout refaire sur un autre PC, ouvrez l'Invite de commandes et lancez cette ligne une fois. GitHub demande alors de se connecter dans le navigateur.

```
cd /d "C:\NEXORA GESTION DE STOCK" && git init && git remote add origin https://github.com/nexora25fr-ui/nexora-gestion-de-stock.git && git fetch origin main && git reset --hard origin/main
```

## 2. Mettre le logiciel à jour sur le PC de NEXORA

Quand une correction ou une nouveauté est publiée sur GitHub :

1. **Fermez NEXORA Stock.**
2. Double-cliquez sur **`Mettre_a_jour.bat`**. Il :
   - télécharge la dernière version ;
   - remplace les fichiers du logiciel ;
   - vous propose de refabriquer l'installateur : répondez **O**.
3. Ne modifiez jamais les fichiers du logiciel à la main : la mise à jour les remplace.

Les dossiers `dist`, `build` et `installateur` ne sont pas touchés, ni les données de test (`C:\Users\<nom>\NEXORA Stock`).

## 3. Fabriquer l'installateur

Il y a deux façons de faire.

**Sur le PC de NEXORA (c'est la méthode utilisée)**
1. Fermez NEXORA Stock.
2. Double-cliquez sur **`Fabriquer_installateur.bat`**. Il enchaîne :
   - les tests automatiques ;
   - la fabrication du programme ;
   - sa vérification (`NEXORA-Stock.exe --verifier`) ;
   - Inno Setup.
3. Le résultat est `installateur\Installer_NEXORA_Stock_1.0.0.exe`.

**Si les tests échouent, rien n'est fabriqué. Ne livrez jamais dans cet état.**

Si le fichier `.bat` ne trouve pas Inno Setup, il vous demande de **glisser `ISCC.exe`** dans la fenêtre. Pour le trouver : menu Démarrer → tapez « Inno Setup » → clic droit sur **Inno Setup Compiler** → **Ouvrir l'emplacement du fichier**, deux fois si besoin. Le chemin est ensuite mémorisé.

**Automatiquement sur GitHub (pas encore vérifié)**
- À chaque envoi sur GitHub, une fabrication est lancée.
- Pour la retrouver : dépôt → onglet **Actions** → « Installateur Windows ». Si elle est verte, téléchargez `Installer_NEXORA_Stock` dans **Artifacts**.
- Si elle est rouge, utilisez la méthode du PC de NEXORA.

**L'avertissement de Windows.** Tant que l'installateur n'est pas signé (certificat payant au nom de NEXORA), Windows affiche « Windows a protégé votre ordinateur ». Cliquez **Informations complémentaires**, puis **Exécuter quand même**.

## 4. Installer chez un client

**Avant de partir :**
- l'installateur, sur une clé USB ;
- le manuel d'utilisation en PDF ;
- le catalogue du client, déjà vérifié ;
- votre clé USB des licences.

**Chez le client :**
1. Copiez l'installateur sur le **disque** du PC, puis lancez-le de là. Pas depuis la clé USB : certains antivirus bloquent.
2. Suivez l'assistant. Il ne demande pas de droits administrateur.
3. Lancez **NEXORA Stock** (icône du Bureau).
4. **Compte directeur** : faites créer le compte au patron. Il doit **noter le code de secours sur papier** et le ranger.
5. **Configuration** : nom de l'entreprise, nombre de magasins et de dépôts (premier client : 5 et 5), pack « Matériaux et plomberie ».
6. **Paramètres** : adresse, téléphone, IFU, RCCM. Ces informations apparaissent sur tous les bons.
7. **Magasins et dépôts** : renommez les emplacements avec les vrais noms (ex. « Magasin Akpakpa »).
8. **Import du catalogue** (voir §8), ou saisie des articles avec leur **stock de départ**.
9. **Utilisateurs** : un compte par employé (magasinier, gestionnaire).
10. **Sauvegardes → Choisir le dossier** : choisissez une clé USB laissée branchée, un autre disque ou un dossier OneDrive. **Indispensable** : c'est la seule protection contre le vol ou la panne du PC.
11. Faites avec lui un bon de chaque type (entrée, sortie, transfert) et imprimez-les.
12. **Formation** : environ 1 heure, avec le manuel d'utilisation.

Les données du client sont dans `C:\Users\<nom>\NEXORA Stock\stock.db`. Les sauvegardes automatiques sont dans le sous-dossier `sauvegardes`.

**Faire une démonstration à un prospect** (avec la présentation NEXORA Stock) :
- Menu Démarrer › **NEXORA Stock - Démonstration** (ou `Demo_NEXORA_Stock.bat` sur le PC de NEXORA, ou `NEXORA-Stock.exe --demo`).
- Connexion : identifiant **directeur**, mot de passe **demo2026**. Autres comptes pour montrer les droits : **gestion**, **magasin** (voit les quantités et le prix de vente, mais ni les prix d'achat, ni le coût moyen, ni la valeur du stock), **compta** (lecture seule).
- Une quincaillerie **fictive** est recréée à chaque lancement : 5 magasins, 5 dépôts, 49 articles, environ 900 bons sur trois mois qui finissent aujourd'hui, des alertes, des articles dormants, un bon annulé, un inventaire validé et un en cours. On peut tout essayer devant le client : rien n'est gardé.
- Les vraies données (`NEXORA Stock`) ne sont jamais touchées : la démo vit dans `NEXORA Stock DEMO`. Elle reste soumise à la licence du PC (essai de 14 jours ou licence achetée).

## 5. Émettre une licence

Chaque licence est **perpétuelle**, **liée au PC** du client, et **fixe le nombre de magasins et dépôts** selon l'offre.

Une licence de la Gestion commerciale n'active pas NEXORA Stock, et inversement. Le logiciel le dit clairement au client.

**Préparer la clé USB (une seule fois, et après chaque mise à jour de ces fichiers).** Créez un dossier `NEXORA Stock` à côté de `cle_privee_EDITEUR.txt`. Copiez-y ces 4 fichiers du dépôt :

| Fichier | Rôle |
| --- | --- |
| `emetteur_licences_stock.py` | l'outil qui fabrique les licences |
| `licence.py` | version NEXORA Stock (même nom que celle de la Gestion commerciale, d'où le sous-dossier) |
| `ed25519.py` | les signatures |
| `Licences_Stock.bat` | le lanceur |

**Émettre la licence (une fois le paiement reçu) :**
1. Le client ouvre le menu **Licence** et vous envoie le **code du PC** (ex. `3F2A-91BC-07D4-EE10`).
2. Branchez la clé USB et lancez `NEXORA Stock\Licences_Stock.bat`. Choisissez **1**.
3. Saisissez le nom du client, son code PC et l'**offre achetée** :
   - **B** : Boutique, 2 emplacements ;
   - **P** : Pro, 5 emplacements ;
   - **M** : Multi-sites, 12 emplacements ou plus (l'outil demande le nombre).
4. L'outil affiche la clé et la note dans `licences_emises_stock.csv`.
5. Envoyez la clé au client. Il la colle dans **Licence**, puis clique **Activer**.

**Ce que fait l'offre :**
- Le logiciel bloque tout magasin ou dépôt au-delà de l'offre. L'essai de 14 jours, lui, n'a pas de limite.
- Une clé trop petite pour ce que le client utilise déjà est refusée, avec un message clair. Émettez alors la bonne offre.
- **Montée en gamme** : émettez une nouvelle clé avec la nouvelle offre. Elle remplace l'ancienne. Le client paie la différence.

L'outil vérifie que `cle_privee_EDITEUR.txt` est bien la clé de NEXORA. Sinon, il refuse.

En ligne de commande :

```
py -3 emetteur_licences_stock.py licence "Nom du client" 3F2A-91BC-07D4-EE10 M 12
```

## 6. Redonner l'accès au directeur

- **Il a son code de secours.**
  1. Écran de connexion → « Mot de passe oublié ? » → **Oui**.
  2. Il saisit le code de secours et un nouveau mot de passe.
  3. Un nouveau code de secours s'affiche : il doit le noter.
- **Il a aussi perdu le code de secours.**
  1. Il répond **Non** à la question. L'écran affiche le code du PC, qu'il vous envoie.
  2. Lancez `Licences_Stock.bat`, choisissez **2**, puis saisissez ce code PC.
  3. Le code de réinitialisation obtenu est **à usage unique**, valable **pour ce seul PC**. Il est noté dans `resets_emis_stock.csv`.
  4. Le client le colle avec son identifiant et un nouveau mot de passe.

  **Ses données ne sont pas touchées.** Service facturé 10 000 FCFA.
- **Un employé a perdu son mot de passe.** Le directeur lui en donne un nouveau : **Utilisateurs → Réinitialiser le mot de passe**.

## 7. Protéger les données

**Coupure de courant : rien n'est perdu.**
- Chaque opération validée est écrite sur le disque à l'instant même.
- Le **bon en cours de saisie** est gardé en brouillon à chaque ligne. À la réouverture (F2, F3 ou F4), le logiciel propose de le reprendre.

**Sauvegardes automatiques.**
- Une copie complète est faite à l'ouverture, toutes les 30 minutes de travail et à la fermeture.
- Une copie par jour, 30 jours conservés dans `NEXORA Stock\sauvegardes`.
- Si un **2e emplacement** est réglé (§4, point 10), chaque copie y est aussi faite. Un échec, par exemple une clé débranchée, est affiché en rouge dans **Sauvegardes**.

**Fraude sur le fichier de données.**
- Le journal et l'historique des mouvements sont **scellés**.
- Une modification faite avec un autre programme est signalée au directeur dès sa connexion. Le contrôle est aussi disponible dans **Journal → Vérifier l'intégrité des données**.
- Le directeur peut alors :
  - restaurer une sauvegarde saine ;
  - ou, après vérification, « accepter l'état actuel ». Les quantités sont remises d'après l'historique, et sa décision est inscrite au journal.

**Changement de PC (service : 25 000 FCFA).**
1. Faites une sauvegarde sur clé USB depuis l'ancien PC.
2. Installez NEXORA Stock sur le nouveau PC et créez un compte provisoire.
3. **Sauvegardes → Restaurer une sauvegarde**, puis choisissez le fichier de la clé USB.
4. Reconnectez-vous avec les comptes de l'ancien PC.
5. La licence est liée au PC : émettez une **nouvelle licence** pour le nouveau code PC. Notez « remplacement » dans le CSV.

## 8. Importer le catalogue du client

**Fichier Excel (.xlsx) ou CSV.**
- Les colonnes sont reconnues par leur nom, même sous un titre. Par exemple : Désignation, Référence, Famille, Unité, Qté, Prix d'achat, Prix de vente, Stock minimum, Fournisseur.
- Des colonnes au nom d'un magasin ou d'un dépôt (« Magasin 1 », « D2 ») remplissent le stock de chaque emplacement.
- Le menu **Articles → Excel ▾ → Télécharger le modèle Excel** donne un modèle prêt à remplir.

**Ancien format .xls** : ouvrez-le dans Excel, puis **Enregistrer sous → Classeur Excel (.xlsx)**.

**Simple liste** (papier, message WhatsApp) : **Excel ▾ → Coller une liste d'articles**, une ligne par article, avec `; quantité` en fin de ligne.

**Comportement de l'import :**
- Les lignes en erreur sont listées avec leur numéro ; les autres sont importées.
- Une référence déjà présente est ignorée, sauf si vous cochez « mettre à jour ».
- Les familles, unités et fournisseurs inconnus sont créés.
- Le stock initial forme **un bon « Stock initial » par emplacement**, valorisé au prix d'achat.

**Conseil** : importez d'abord sur votre PC pour vérifier le fichier, puis chez le client.

## 9. Mettre à jour le logiciel chez un client

1. Fabriquez le nouvel installateur (§2 puis §3).
2. Chez le client, faites d'abord une **sauvegarde sur clé USB**, par prudence.
3. Lancez le nouvel installateur : il remplace le programme. **Les données et la licence sont conservées.**

Tous les fichiers du programme portent le même numéro de version. Le logiciel refuse de démarrer après une mise à jour incomplète : réinstallez alors.

## 10. Problèmes fréquents

| Problème | Solution |
| --- | --- |
| La fabrication échoue avec « Accès refusé » (`PermissionError`) | NEXORA Stock est encore ouvert. Fermez-le. Au besoin : Gestionnaire des tâches (Ctrl + Maj + Échap) → `NEXORA-Stock.exe` → Fin de tâche. Relancez. |
| « Inno Setup est introuvable » | Glissez `ISCC.exe` dans la fenêtre (voir §3), ou installez Inno Setup. |
| Inno Setup : « No files found matching dist\NEXORA-Stock\* » | Le programme n'est pas fabriqué. Lancez `Fabriquer_installateur.bat`, pas la compilation depuis Inno Setup. |
| « Windows a protégé votre ordinateur » | **Informations complémentaires** → **Exécuter quand même** (installateur non signé). |
| L'affichage déborde de l'écran | Mettez à jour le logiciel : l'affichage s'adapte aux écrans agrandis (125 %, 150 %). |
| La licence est refusée : « couvre N emplacements » | Le client a plus de magasins et dépôts actifs que l'offre. Émettez la bonne offre. |
| La licence est refusée : « établie pour un autre PC » | Le code PC n'est pas celui de ce PC. Redemandez le code affiché dans le menu **Licence**. |
| La licence est refusée : « licence de NEXORA Gestion commerciale » | Ce n'est pas une clé NEXORA Stock. Émettez-la avec `Licences_Stock.bat`. |
| Alerte « données modifiées en dehors du logiciel » | Voir §7, Fraude. |
| « Erreur inattendue » chez le client | Demandez le fichier `erreurs.log` du dossier `C:\Users\<nom>\NEXORA Stock`. |
| La copie vers le 2e emplacement échoue | La clé USB est débranchée ou le disque est absent. Rebranchez-le ; la copie reprend à la sauvegarde suivante. |

## 11. Liste de contrôle de la livraison

- [ ] Logiciel mis à jour et installateur refabriqué ; tests au vert.
- [ ] Licence de test émise et activée sur le PC de NEXORA avec la vraie clé privée.
- [ ] Catalogue du client importé et vérifié sur le PC de NEXORA.
- [ ] Chez le client : installation, compte directeur, code de secours noté.
- [ ] Configuration : 5 magasins, 5 dépôts, renommés avec les vrais noms.
- [ ] Paramètres : adresse, téléphone, IFU, RCCM.
- [ ] Catalogue importé, stocks de départ vérifiés.
- [ ] Comptes des employés créés.
- [ ] Copie automatique vers un 2e emplacement réglée, et premier essai réussi.
- [ ] Un bon de chaque type imprimé avec le client.
- [ ] Formation faite, manuel d'utilisation remis.
- [ ] Paiement reçu, puis licence Multi-sites émise et activée.

## 12. Ce qui ne va jamais dans GitHub

Le fichier `.gitignore` les écarte :
- `cle_privee_EDITEUR.txt` ;
- `licences_emises*.csv` et `resets_emis*.csv` ;
- toute base `*.db` de client ;
- la politique de prix confidentielle.
