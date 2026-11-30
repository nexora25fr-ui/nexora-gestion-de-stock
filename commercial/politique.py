"""Politique de prix NEXORA Stock (document INTERNE, confidentiel) -> politique_prix_stock.html, puis PDF."""
from _commun import document, page

T = "POLITIQUE DE PRIX · CONFIDENTIEL"
N = 4

p1 = """
<div class="sur">Document interne NEXORA</div>
<h1 style="font-size:21pt;margin-top:3mm">Politique de prix NEXORA Stock</h1>
<p class="chapo">Objectif : vendre NEXORA Stock à d'autres entreprises que le premier client, à des prix cohérents avec la gamme NEXORA,
compétitifs face aux logiciels en ligne, et rentables pour NEXORA.</p>
<div class="sur" style="margin-top:5mm">Six principes</div>
<div class="grille">
 <div class="carte"><b>1. Licence perpétuelle</b><span>Payée une fois. C'est notre premier argument : les concurrents vendent des abonnements mensuels.</span></div>
 <div class="carte"><b>2. Prix selon la taille</b><span>Le nombre d'emplacements suivis fait le prix. Toutes les offres ont toutes les fonctions.</span></div>
 <div class="carte"><b>3. Maintenance à 15 %</b><span>Par an, facultative, comme la Gestion commerciale. Elle finance les mises à jour et l'assistance.</span></div>
 <div class="carte"><b>4. Services payés à part</b><span>Installation, reprise du catalogue, inventaire de démarrage : du temps facturé, pas offert.</span></div>
 <div class="carte"><b>5. Prix publics fermes</b><span>Les remises sont encadrées (page 3). On offre un service plutôt que de baisser le prix.</span></div>
 <div class="carte"><b>6. Cohérence de gamme</b><span>Un logiciel de stock seul coûte moins que la Gestion commerciale complète de même taille.</span></div>
</div>
<div class="sur" style="margin-top:5mm">Concurrence relevée sur les sites des éditeurs (30/11/2026, à revérifier avant usage)</div>
<table><tr><th>Logiciel</th><th>Type</th><th class="n">Prix affiché</th><th class="n">Coût sur 3 ans</th></tr>
<tr><td>Madata (quincaillerie)</td><td>En ligne · Bénin couvert</td><td class="n">dès 15 000 / mois</td><td class="n">540 000</td></tr>
<tr><td>STOCKALIO (Sénégal)</td><td>En ligne</td><td class="n">15 000 à 25 000 / mois</td><td class="n">540 000 à 900 000</td></tr>
<tr><td>IconeStock (Sénégal)</td><td>En ligne</td><td class="n">15 000 / mois ou 150 000 / an</td><td class="n">450 000</td></tr>
<tr><td>GestoclocPro</td><td>En ligne</td><td class="n">12 000 à 25 000 / mois</td><td class="n">375 000 et plus</td></tr>
<tr><td>Naro</td><td>En ligne · par boutique</td><td class="n">dès 7 500 / mois</td><td class="n">270 000 par boutique</td></tr>
<tr><td>Jookko Commerce</td><td>En ligne · entrée : 100 articles</td><td class="n">5 000 à 25 000 / mois</td><td class="n">180 000 à 900 000</td></tr>
<tr class="total"><td>NEXORA Stock Pro</td><td>PC · hors ligne · perpétuel</td><td class="n">180 000 une fois</td><td class="n">180 000<br>(261 000 avec maintenance)</td></tr>
</table>
<p class="petit" style="margin-top:1.5mm">FCFA · 3 ans = prix mensuel × 36 ou annuel × 3. Leur avantage : accès par téléphone et plusieurs postes
(NEXORA Stock : 1 PC). Le nôtre : ni abonnement, ni Internet, conçu pour plusieurs dépôts.</p>
"""

p2 = """
<div class="sur">Grille tarifaire</div>
<h2>Offres et justification</h2>
<table><tr><th>Offre</th><th>Emplacements</th><th class="n">Licence</th><th class="n">Maintenance / an</th><th>Cible</th></tr>
<tr><td><b>Boutique</b></td><td>2</td><td class="n">100 000</td><td class="n">15 000</td><td>Boutique et sa réserve</td></tr>
<tr><td><b>Pro</b></td><td>jusqu'à 5</td><td class="n">180 000</td><td class="n">27 000</td><td>Quincaillerie à quelques sites</td></tr>
<tr><td><b>Multi-sites</b></td><td>jusqu'à 12 (+15 000 / emplacement au-delà)</td><td class="n">280 000</td><td class="n">42 000</td><td>Négoce, réseaux de dépôts</td></tr>
</table>
<div class="deux">
 <div class="encadre"><h3>Place dans la gamme NEXORA</h3>Gestion commerciale : 150 000 / 250 000 / 450 000 (ventes + stock + caisse).<br>
 NEXORA Stock : 100 000 / 180 000 / 280 000 (stock seul, mais plusieurs emplacements). Le stock seul reste moins cher que le logiciel complet.</div>
 <div class="encadre"><h3>Face à la concurrence</h3>Pro (180 000) = 12 mois d'un abonnement à 15 000 FCFA. Au bout d'un an, le client a « remboursé »
 son logiciel ; ensuite il ne paie que s'il veut la maintenance.</div>
</div>
<div class="sur" style="margin-top:6mm">Exemple de devis : premier client (5 magasins + 5 dépôts = 10 emplacements)</div>
<table><tr><th>Ligne</th><th class="n">Montant (FCFA)</th></tr>
<tr><td>Licence NEXORA Stock Multi-sites (10 emplacements inclus sur 12)</td><td class="n">280 000</td></tr>
<tr><td>Installation et formation sur site</td><td class="n">30 000 + transport</td></tr>
<tr><td>Reprise du catalogue (selon le nombre d'articles)</td><td class="n">25 000 à 75 000</td></tr>
<tr><td>Inventaire de démarrage accompagné (si demandé, 2 jours)</td><td class="n">80 000</td></tr>
<tr class="total"><td>Total sans inventaire / avec inventaire de 2 jours</td><td class="n">335 000 à 385 000 / 415 000 à 465 000</td></tr>
<tr><td>Maintenance facultative (années suivantes)</td><td class="n">42 000 / an</td></tr>
</table>
<div class="encadre or" style="margin-top:4mm">Si un prix a déjà été annoncé à ce client, c'est ce prix qui compte : on l'honore. La grille s'applique aux nouveaux clients.</div>
<div class="sur" style="margin-top:6mm">Pourquoi le stock de départ est payant</div>
<p>Un logiciel de stock ne vaut que si le stock de départ est juste. La reprise du catalogue et l'inventaire d'ouverture sont du vrai
travail (souvent 1 à 3 jours pour une quincaillerie) : les facturer protège notre temps, et le client y gagne des chiffres justes dès le premier jour.</p>
"""

p3 = """
<div class="sur">Règles commerciales</div>
<h2>Remises, paiements, maintenance</h2>
<table><tr><th style="width:30%">Sujet</th><th>Règle</th></tr>
<tr><td><b>Remise négociée</b></td><td>Jusqu'à <b>10 %</b> par le vendeur, jusqu'à <b>15 %</b> par le directeur. Jamais sur la maintenance, le changement de PC ni la récupération d'accès.</td></tr>
<tr><td><b>Remises prévues</b></td><td>2e licence −15 %, 3e et suivantes −25 %. Client NEXORA Gestion commerciale : −20 % sur la licence Stock. Les remises ne s'additionnent pas : on applique la plus forte, <b>30 % au total au maximum</b>.</td></tr>
<tr><td><b>Montée en gamme</b></td><td>Boutique → Pro → Multi-sites : le client paie la différence de prix. Pas de remboursement en cas de descente.</td></tr>
<tr><td><b>Offre de lancement</b></td><td>Proposée jusqu'au 31/03/2027, pour les 10 premiers clients : installation sur site offerte (valeur 30 000). On ne baisse pas le prix de la licence.</td></tr>
<tr><td><b>Paiement</b></td><td>50 % à la commande, 50 % à l'activation. La clé de licence est remise une fois le paiement complet reçu. Les 14 jours d'essai laissent le temps de payer.</td></tr>
<tr><td><b>Paiement en plusieurs fois</b></td><td>Pour Pro et Multi-sites : 3 versements sur 60 jours au plus. La clé est remise quand 70 % sont payés. Refusé après un impayé.</td></tr>
<tr><td><b>Maintenance</b></td><td>Facultative, 15 % de la licence par an. Elle comprend les mises à jour et l'assistance WhatsApp aux heures ouvrables. Sans maintenance, le logiciel continue de fonctionner, et l'assistance est facturée 10 000 par intervention.</td></tr>
<tr><td><b>Reprise de maintenance</b></td><td>Après une interruption : l'année en cours + 50 %.</td></tr>
<tr><td><b>Apporteur d'affaires</b></td><td>10 % de la licence payée, versés après encaissement complet.</td></tr>
<tr><td><b>Revendeur agréé</b></td><td>Formé par NEXORA, il assure l'installation. Il achète la licence −30 % et la revend au prix public. NEXORA émet les clés.</td></tr>
<tr><td><b>Révision des prix</b></td><td>Une fois par an, en janvier, +10 % au plus. Une licence déjà vendue n'est jamais refacturée.</td></tr>
<tr><td><b>Fiscalité</b></td><td>Vérifier le régime de NEXORA (TPS ou réel). Si NEXORA est assujetti à la TVA, indiquer HT et TTC sur les devis et émettre des factures normalisées.</td></tr>
</table>
<div class="encadre rouge" style="margin-top:5mm"><h3>À ne jamais faire</h3>Donner une clé avant paiement complet, sauf échéancier validé. Transmettre la clé privée. Promettre une fonction qui
n'existe pas : plusieurs PC en réseau, accès par téléphone, facturation. Vendre une offre plus petite en sachant que le client dépassera ses emplacements.</div>
"""

p4 = """
<div class="sur">Valeur et projections</div>
<h2>Combien rapporte NEXORA Stock ?</h2>
<p>Un logiciel vaut d'abord ce qu'il rapporte. Hypothèses : licence moyenne <b>180 000</b>, services moyens <b>50 000</b> par client,
<b>60 %</b> des clients qui prennent la maintenance (27 000 en moyenne) à partir de la 2e année.</p>
<table><tr><th>Scénario</th><th class="n">Ventes par an</th><th class="n">Année 1</th><th class="n">Année 2</th><th class="n">Année 3</th></tr>
<tr><td>Prudent</td><td class="n">10</td><td class="n">2 300 000</td><td class="n">2 462 000</td><td class="n">2 624 000</td></tr>
<tr><td>Réaliste</td><td class="n">25</td><td class="n">5 750 000</td><td class="n">6 155 000</td><td class="n">6 560 000</td></tr>
<tr><td>Ambitieux</td><td class="n">50</td><td class="n">11 500 000</td><td class="n">12 310 000</td><td class="n">13 120 000</td></tr>
</table>
<p class="petit" style="margin-top:2mm">FCFA. Année N = ventes de l'année (licences + services) + maintenance des clients des années précédentes.
Ces chiffres sont des hypothèses de travail, pas des prévisions : à recaler sur les ventes réelles après 6 mois.</p>
<div class="deux">
 <div class="encadre"><h3>Le marché</h3>Le logiciel fonctionne en FCFA : il convient tel quel aux 8 pays de l'UEMOA (Bénin, Togo, Côte d'Ivoire, Sénégal, Burkina Faso,
 Mali, Niger, Guinée-Bissau). Pour aller au-delà du Bénin, il faut des revendeurs locaux.</div>
 <div class="encadre"><h3>Les leviers</h3>1. Des démonstrations chez les quincailleries et les grossistes.<br>2. La vente aux clients de la Gestion commerciale (−20 %).
 <br>3. La maintenance, qui fait le revenu récurrent.<br>4. Les revendeurs dans les autres villes et pays.</div>
</div>
<div class="sur" style="margin-top:6mm">À mettre en place dans le logiciel avant la première vente</div>
<div class="encadre or"><b>L'offre doit être inscrite dans la clé de licence</b> (Boutique, Pro ou Multi-sites).
Le logiciel limitera alors lui-même le nombre d'emplacements, et l'outil des licences demandera l'offre.<br>
C'est à faire <b>avant la première licence vendue</b> : les clés déjà émises ne pourraient plus être changées.
Tant que ce n'est pas fait, toutes les licences donnent tous les emplacements.</div>
<div class="encadre" style="margin-top:4mm"><b>À suivre chaque mois</b> : licences vendues par offre, services vendus, taux de maintenance,
remises accordées (moyenne et maximum), et délai de paiement.</div>
"""

html = document("NEXORA Stock — Politique de prix (interne)", [page(p, T, i, N, confidentiel=True) for i, p in enumerate((p1, p2, p3, p4), start=1)])
open("politique_prix_stock.html", "w", encoding="utf-8").write(html)
print("politique_prix_stock.html")
