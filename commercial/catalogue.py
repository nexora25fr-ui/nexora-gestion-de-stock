"""Catalogue de prix NEXORA Stock 2026 (document CLIENT) -> catalogue_prix_stock.html, puis PDF."""
from _commun import document, page

T = "CATALOGUE DE PRIX · 2026"
N = 3

p1 = f"""
<div class="sur">Logiciel de gestion de stock</div>
<h1>Votre stock, magasin<br>par magasin, sans Internet.</h1>
<p class="chapo">NEXORA Stock suit chaque article dans chacun de vos magasins et dépôts : ce qui entre, ce qui sort, ce qui est
déplacé, ce qui manque. Il s'installe sur votre PC Windows, fonctionne sans connexion et se paie une seule fois.</p>
<div class="badges"><span class="badge">Licence perpétuelle</span><span class="badge">Essai gratuit de 14 jours</span>
<span class="badge">Sans Internet</span><span class="badge">Windows 10 / 11</span><span class="badge">En FCFA</span></div>
<div class="sur">Ce que fait NEXORA Stock</div>
<div class="grille">
 <div class="carte"><b>Plusieurs magasins et dépôts</b><span>Un stock propre à chaque emplacement, et des transferts de l'un à l'autre avec un bon à signer.</span></div>
 <div class="carte"><b>Entrées et sorties</b><span>Achats, ventes, livraisons sur chantier, casse et retours. Les bons s'impriment ou s'enregistrent en PDF.</span></div>
 <div class="carte"><b>Valeur exacte du stock</b><span>Coût moyen pondéré recalculé à chaque achat, et valeur par emplacement.</span></div>
 <div class="carte"><b>Inventaires</b><span>Fiche de comptage, saisie à la douchette, écarts chiffrés, stock ajusté en un clic.</span></div>
 <div class="carte"><b>Alertes et commandes</b><span>Ruptures, articles qui dorment, et liste à commander par fournisseur d'après vos ventes réelles.</span></div>
 <div class="carte"><b>Rapports et Excel</b><span>Une dizaine de rapports. Votre liste d'articles s'importe depuis Excel et les rapports s'exportent vers Excel.</span></div>
</div>
<div class="bande"><h3>Conçu contre les pertes et les vols</h3><ul>
 <li>Chaque employé a son compte, et chaque opération porte son nom, sa date et son heure.</li>
 <li>Rien ne s'efface : une erreur s'annule par le directeur, avec un motif, et reste visible.</li>
 <li>Le magasinier saisit les mouvements sans voir les prix d'achat ni la valeur du stock.</li>
 <li>L'inventaire se compte « à l'aveugle » : les écarts apparaissent, chiffrés en FCFA.</li></ul></div>
<div style="margin-top:6mm"><div class="sur">Pour qui ?</div><div class="pourqui">
<span>Quincailleries et matériaux de construction</span><span>Plomberie et sanitaire</span><span>Grossistes et négoce</span>
<span>Entreprises de BTP</span><span>Boutiques à plusieurs points de vente</span></div></div>
<p class="petit" style="margin-top:5mm">Unités adaptées au terrain : barre, rouleau, sac, carton, tonne, m³… avec conversion automatique des cartons.
Fonctionne sur un PC modeste. Données sauvegardées chaque jour, et sur clé USB en un clic.</p>
"""

p2 = f"""
<div class="sur">Nos offres</div>
<h2>Une licence payée une seule fois</h2>
<p class="chapo" style="font-size:10.5pt">Toutes les offres ont <b>toutes les fonctions</b>. Elles se distinguent par le nombre de magasins et dépôts suivis.
Chacune comprend l'installateur Windows et 14 jours d'essai. La maintenance annuelle est facultative.</p>
<div class="offres">
 <div class="offre"><h3>Boutique</h3><div class="pour">Un point de vente et sa réserve</div>
  <div class="prix">100 000<small>FCFA · paiement unique</small></div>
  <ul><li>2 emplacements (ex. 1 magasin + 1 dépôt)</li><li>Toutes les fonctions</li><li>Utilisateurs illimités</li><li>1 PC, sans Internet</li></ul>
  <div class="maint">Maintenance facultative : <b>15 000 FCFA/an</b></div></div>
 <div class="offre reco"><div class="ruban">RECOMMANDÉ</div><h3>Pro</h3><div class="pour">Plusieurs magasins ou dépôts</div>
  <div class="prix">180 000<small>FCFA · paiement unique</small></div>
  <ul><li>Jusqu'à 5 emplacements</li><li>Toutes les fonctions</li><li>Utilisateurs illimités</li><li>1 PC, sans Internet</li></ul>
  <div class="maint">Maintenance facultative : <b>27 000 FCFA/an</b></div></div>
 <div class="offre"><h3>Multi-sites</h3><div class="pour">Réseaux de magasins et de dépôts</div>
  <div class="prix">280 000<small>FCFA · paiement unique</small></div>
  <ul><li>Jusqu'à 12 emplacements</li><li>Toutes les fonctions</li><li>Utilisateurs illimités</li><li>Emplacement supplémentaire : 15 000 FCFA</li></ul>
  <div class="maint">Maintenance facultative : <b>42 000 FCFA/an</b></div></div>
</div>
<div class="deux">
 <div class="encadre"><h3>Plusieurs PC à équiper ?</h3>Une licence couvre un seul PC. 2e licence : <b>−15 %</b>. 3e licence et suivantes : <b>−25 %</b>.</div>
 <div class="encadre"><h3>Déjà client NEXORA ?</h3>Vous avez NEXORA Gestion commerciale : <b>−20 %</b> sur la licence NEXORA Stock.</div>
 <div class="encadre"><h3>Vous grandissez ?</h3>Passez à l'offre supérieure à tout moment : vous ne payez que la différence.</div>
 <div class="encadre"><h3>Essayez avant d'acheter</h3>14 jours complets. Ensuite, vos données restent consultables, imprimables et exportables jusqu'à l'achat.</div>
</div>
<div class="encadre or" style="margin-top:5mm"><h3>Comparez sur 3 ans</h3>
Un logiciel en ligne à <b>15 000 FCFA par mois</b> coûte <b>540 000 FCFA</b> en 3 ans, et s'arrête si l'abonnement n'est plus payé.<br>
NEXORA Stock Pro avec 3 ans de maintenance coûte <b>261 000 FCFA</b>. Sans maintenance, il reste à <b>180 000 FCFA</b> et continue de fonctionner.</div>
"""

p3 = f"""
<div class="sur">Services</div>
<h2>Services annexes</h2>
<p class="chapo" style="font-size:10.5pt">Pour démarrer vite avec un stock juste dès le premier jour. Tous les prix sont en FCFA.</p>
<table><tr><th>Service</th><th>Détail</th><th class="n">Prix (FCFA)</th></tr>
<tr><td>Installation et formation à distance</td><td>WhatsApp ou visioconférence, environ 1 h</td><td class="n">15 000</td></tr>
<tr><td>Installation et formation sur site</td><td>Abomey-Calavi, Cotonou et environs</td><td class="n">30 000 + transport</td></tr>
<tr><td>Reprise du catalogue d'articles</td><td>Import de votre fichier Excel ou d'une liste : jusqu'à 300 articles / jusqu'à 1 000 / au-delà</td><td class="n">25 000 / 50 000 / 75 000</td></tr>
<tr><td>Inventaire de démarrage accompagné</td><td>Comptage avec vos équipes et saisie du stock de départ, par journée</td><td class="n">40 000 / jour + transport</td></tr>
<tr><td>Formation d'un nouvel employé</td><td>À distance, une séance</td><td class="n">10 000</td></tr>
<tr><td>Emplacement supplémentaire</td><td>Au-delà de 12 emplacements (offre Multi-sites)</td><td class="n">15 000 / emplacement</td></tr>
<tr><td>Changement de PC</td><td>Nouvelle licence pour le nouvel ordinateur, données transférées</td><td class="n">25 000</td></tr>
<tr><td>Récupération d'accès</td><td>Mot de passe et code de secours perdus : réinitialisation à distance, sans perte de données</td><td class="n">10 000</td></tr>
<tr><td>Maintenance annuelle</td><td>Mises à jour et assistance WhatsApp, facultative, dès la 1re année (15 % de la licence)</td><td class="n">15 000 / 27 000 / 42 000 par an</td></tr>
</table>
<div class="deux" style="margin-top:4mm">
 <div class="encadre"><h3>Paiement</h3>En FCFA, par Mobile Money (MTN MoMo, Moov Money) ou virement. <b>50 %</b> à la commande, <b>50 %</b> à l'activation de la licence.</div>
 <div class="encadre"><h3>Licence</h3>Perpétuelle et liée à un seul PC. Activation sans Internet. Vos données restent chez vous, sur votre ordinateur.</div>
 <div class="encadre"><h3>Non inclus</h3>Le matériel : PC, imprimante, onduleur, lecteur de codes-barres. Conseils d'achat sur demande.</div>
 <div class="encadre"><h3>Ce qu'il faut</h3>Un PC sous Windows 10 ou 11 et une imprimante, si vous imprimez les bons. Internet n'est pas nécessaire.</div>
</div>
<div class="contact"><div><div class="sur" style="color:#f3d98b">Commander ou demander une démonstration</div>
<div class="gros">WhatsApp +229 01 96 39 44 14</div><div>Christophe G. Kanontin, Directeur de NEXORA · Ab-Calavi, Tokan (Bénin)</div>
<div style="font-size:8pt;opacity:.75;margin-top:1.5mm">Prix valables du 1er décembre 2026 au 31 décembre 2027 · Gamme NEXORA : Gestion commerciale et Stock.</div></div></div>
"""

html = document("NEXORA Stock — Catalogue de prix 2026", [page(p1, T, 1, N), page(p2, T, 2, N), page(p3, T, 3, N)])
open("catalogue_prix_stock.html", "w", encoding="utf-8").write(html)
print("catalogue_prix_stock.html")
