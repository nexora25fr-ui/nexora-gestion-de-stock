"""Dépliant A4 3 volets NEXORA Stock, prêt pour l'imprimeur.

Format : A4 à l'italienne (297 × 210 mm), recto-verso, pli roulé : volets de 100 / 100 / 97 mm (le volet de 97 mm se replie
à l'intérieur). Fonds perdus de 3 mm : chaque page fait 303 × 216 mm. Marges de sécurité : 8 mm des bords, 7 mm des plis.

    python depliant.py        →  depliant.html (et depliant_guides.html, avec traits de coupe et de pli)
    node _pdf_depliant.js     →  Depliant_NEXORA_Stock_IMPRIMEUR.pdf + aperçus PNG
"""
import os
import re

from _commun import LOGO

ICI = os.path.dirname(os.path.abspath(__file__))
WHATSAPP = "+229 01 96 39 44 14"
TEL = "+229 01 40 13 57 14"
EMAIL = "nexora25fr@gmail.com"
ADRESSE = "Ab-Calavi, Tokan (Bénin)"
RCCM, IFU = "RB/ABC/25 A 129410", "0202214085796"


def svg_fichier(nom):
    return open(os.path.join(ICI, "depliant_img", nom), encoding="utf-8").read()


def icone(chemin, taille=6.2, couleur="currentColor", epaisseur=1.8):
    return (f'<svg viewBox="0 0 24 24" style="width:{taille}mm;height:{taille}mm" fill="none" stroke="{couleur}" '
            f'stroke-width="{epaisseur}" stroke-linecap="round" stroke-linejoin="round"><path d="{chemin}"/></svg>')


I = {
    "magasin": "M3 10l1.5-5h15L21 10M4 10v10h16V10M3 10h18M9 20v-6h6v6",
    "transfert": "M4 8h13l-4-4M20 16H7l4 4",
    "cube": "M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3zM4 7.5l8 4.5 8-4.5M12 12v9",
    "inventaire": "M9 3h6v3H9zM7 4.5H5V21h14V4.5h-2M8.5 13.5l2.5 2.5 4.5-4.5",
    "alerte": "M6 17h12l-1.5-2v-4a4.5 4.5 0 0 0-9 0v4L6 17zM10 20a2 2 0 0 0 4 0",
    "rapport": "M4 20V4M4 20h16M8.5 16v-5M12.5 16V8M16.5 16v-3",
    "excel": "M4 4h16v16H4zM4 9.5h16M4 15h16M10 4v16",
    "sans_reseau": "M3 3l18 18M8.5 16.5a5 5 0 0 1 7 0M5 12.8a10 10 0 0 1 4.5-2.6M19 12.8a10 10 0 0 0-2.4-1.6M12 20h.01",
    "courant": "M13 2L4 14h7l-1 8 9-12h-7l1-8z",
    "cadenas": "M6 11h12v10H6zM8.5 11V8a3.5 3.5 0 0 1 7 0v3M12 15v2.5",
    "droits": "M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM3 20c0-3.3 2.7-6 6-6s6 2.7 6 6M16 4.5a3.5 3.5 0 0 1 0 6.5M18 14c2 .8 3 3 3 6",
    "briques": "M3 6h18v12H3zM3 12h18M9 6v6M15 12v6",
    "goutte": "M12 3s6 7 6 11a6 6 0 0 1-12 0c0-4 6-11 6-11z",
    "cartons": "M3 13h8v8H3zM13 13h8v8h-8zM8 3h8v8H8z",
    "casque": "M3 18h18M5 18a7 7 0 0 1 14 0M10 11V6h4v5",
    "chariot": "M3 4h2l2.5 11h11L21 7H7M9.5 20.5a1 1 0 1 0 0-2 1 1 0 0 0 0 2zM17 20.5a1 1 0 1 0 0-2 1 1 0 0 0 0 2z",
    "engrenage": "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM12 2v3M12 19v3M4.9 4.9L7 7M17 17l2.1 2.1M2 12h3M19 12h3M4.9 19.1L7 17M17 7l2.1-2.1",
    "coche": "M5 12.5l4.5 4.5L19 7.5",
}

CSS = """
@page { size: 303mm 216mm; margin: 0; }
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { font-family: 'Inter', Arial, sans-serif; color: #14302a; font-size: 8.6pt; line-height: 1.38; }
.page { width: 303mm; height: 216mm; position: relative; overflow: hidden; page-break-after: always; background: #fff; }
.page:last-child { page-break-after: auto; }
.volet { position: absolute; top: 0; height: 216mm; overflow: hidden; }
.contenu { position: absolute; top: 12mm; height: 192mm; display: flex; flex-direction: column; }
.sg { font-family: 'Space Grotesk', Arial, sans-serif; }
.sur { font-size: 7pt; font-weight: 700; letter-spacing: 2.2px; text-transform: uppercase; color: #0b6b52; margin-bottom: 1.6mm; }
h2 { font-family: 'Space Grotesk', Arial, sans-serif; font-size: 17pt; line-height: 1.08; font-weight: 700; color: #04251e; letter-spacing: -.3px; }
.sombre { background: linear-gradient(160deg, #04251e 0%, #073a2f 55%, #0b6b52 100%); color: #fff; }
.sombre h2 { color: #fff; } .sombre .sur { color: #f3d98b; }
.motif { position: absolute; inset: 0; opacity: .075; }
.pale { background: #f2f7f4; } .ivoire { background: #fbf4e2; } .blanc { background: #ffffff; }
.bande-or { position: absolute; left: 0; right: 0; top: 0; height: 3.5mm; background: #d9a73a; }

/* couverture */
.marque { display: flex; align-items: center; gap: 3mm; }
.marque .nom { font-family: 'Space Grotesk', Arial, sans-serif; font-weight: 700; font-size: 19pt; letter-spacing: 2.5px; line-height: 1; }
.marque .gs { font-size: 6.8pt; font-weight: 700; letter-spacing: 2.6px; color: #f3d98b; margin-top: 1.2mm; }
.titre-couv { font-family: 'Space Grotesk', Arial, sans-serif; font-size: 30pt; font-weight: 700; line-height: 1.02; letter-spacing: -.6px; margin-top: 12mm; }
.titre-couv span { color: #f3d98b; }
.sous-couv { font-size: 10pt; color: #cfe3da; margin-top: 4mm; line-height: 1.4; }
.portable { margin-top: auto; align-self: center; width: 84mm; }
.ecran { background: #0d1513; border-radius: 3mm 3mm 0 0; padding: 2.2mm 2.2mm 2.6mm; box-shadow: 0 4mm 9mm rgba(0,0,0,.35); }
.ecran img { display: block; width: 100%; border-radius: .6mm; }
.socle { height: 3.2mm; background: linear-gradient(#c9d3cf, #8f9b97); border-radius: 0 0 4mm 4mm; margin: 0 -5mm; }
.pastilles { margin-top: auto; display: flex; flex-direction: column; gap: 2.2mm; }
.pastille { display: flex; align-items: center; gap: 2.2mm; background: rgba(243,217,139,.12); border: .3mm solid rgba(243,217,139,.55);
            border-radius: 6mm; padding: 1.6mm 3.5mm; font-weight: 600; font-size: 9pt; color: #fff; }
.pastille .r { width: 4.6mm; height: 4.6mm; border-radius: 50%; background: #d9a73a; color: #04251e; display: flex; align-items: center; justify-content: center; }

/* rabat extérieur : pour qui */
.question { font-size: 9.4pt; color: #3d5a51; margin-top: 3mm; }
.publics { display: grid; grid-template-columns: 1fr 1fr; grid-template-rows: repeat(3, 1fr); gap: 3mm; margin: 6mm 0 6mm; flex: 1; }
.public { background: #fff; border-radius: 2.5mm; padding: 3.5mm 3.2mm; border: .3mm solid #ecdcb2; display: flex; flex-direction: column; justify-content: center; }
.public .ic { width: 10mm; height: 10mm; border-radius: 2.2mm; background: #04251e; color: #f3d98b; display: flex; align-items: center; justify-content: center; margin-bottom: 1.8mm; }
.public b { display: block; font-size: 8.8pt; line-height: 1.22; color: #04251e; }
.public span { font-size: 7.6pt; color: #5b6f68; line-height: 1.3; display: block; margin-top: .6mm; }
.citation { background: #04251e; color: #fff; border-radius: 3mm; padding: 4.5mm 5mm; }
.citation .g { font-family: 'Space Grotesk', Arial, sans-serif; font-size: 12.5pt; font-weight: 700; line-height: 1.15; }
.citation .g span { color: #f3d98b; }
.citation p { font-size: 7.8pt; color: #cfe3da; margin-top: 2mm; }

/* fonctions */
.fonctions { display: flex; flex-direction: column; justify-content: space-evenly; flex: 1; margin: 3mm 0 4mm; }
.fct { display: flex; gap: 3.2mm; align-items: flex-start; }
.fct .ic { flex: 0 0 10.5mm; height: 10.5mm; border-radius: 50%; background: #dcece5; color: #0b6b52; display: flex; align-items: center; justify-content: center; }
.fct b { display: block; font-size: 9.8pt; color: #04251e; line-height: 1.2; }
.fct span { font-size: 8.4pt; color: #46655b; line-height: 1.35; display: block; margin-top: .5mm; }
.en-bas { margin-top: auto; border-top: .4mm solid #d9a73a; padding-top: 3mm; font-size: 7.8pt; color: #46655b; }
.en-bas b { color: #04251e; }

/* volet central intérieur */
.capture { margin-top: 5mm; background: #fff; border-radius: 2.5mm; padding: 1.6mm; box-shadow: 0 3mm 7mm rgba(0,0,0,.3); }
.capture img { display: block; width: 100%; border-radius: 1.2mm; }
.legende { font-size: 7.4pt; color: #cfe3da; margin-top: 2mm; }
.securite { display: flex; flex-direction: column; justify-content: space-evenly; flex: 1; }
.sec { display: flex; gap: 3mm; align-items: flex-start; }
.sec .ic { flex: 0 0 9.5mm; height: 9.5mm; border-radius: 2mm; background: rgba(243,217,139,.14); border: .3mm solid rgba(243,217,139,.5); color: #f3d98b;
           display: flex; align-items: center; justify-content: center; }
.sec b { display: block; font-size: 9.6pt; color: #fff; line-height: 1.2; }
.sec span { font-size: 8.1pt; color: #cfe3da; line-height: 1.35; display: block; margin-top: .4mm; }

/* tarifs */
.offres { display: flex; flex-direction: column; gap: 3mm; margin-top: 5mm; }
.offre { background: #fff; border-radius: 2.8mm; border: .3mm solid #d7e6df; padding: 3mm 4mm 3mm 5mm; position: relative; overflow: hidden; }
.offre:before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 1.6mm; background: #0b6b52; }
.offre.or:before { background: #d9a73a; }
.offre .l1 { display: flex; justify-content: space-between; align-items: baseline; }
.offre .nom { font-family: 'Space Grotesk', Arial, sans-serif; font-size: 12pt; font-weight: 700; color: #04251e; }
.offre .emp { font-size: 7.4pt; font-weight: 700; color: #0b6b52; }
.offre .prix { font-family: 'Space Grotesk', Arial, sans-serif; font-size: 19pt; font-weight: 700; color: #04251e; line-height: 1.05; margin-top: 1mm; }
.offre .ex { font-size: 7.4pt; color: #5b6f68; margin-top: .6mm; }
.offre .prix small { font-family: 'Inter', Arial, sans-serif; font-size: 7.4pt; font-weight: 600; color: #46655b; margin-left: 1mm; }
.commun { margin: 4mm 0 4mm; font-size: 8pt; color: #33514a; flex: 1; display: flex; flex-direction: column; justify-content: space-evenly; }
.commun li { list-style: none; padding-left: 3.6mm; position: relative; }
.commun li:before { content: ""; position: absolute; left: 0; top: 1.5mm; width: 1.6mm; height: 1.6mm; border-radius: 50%; background: #d9a73a; }
.essai { margin-top: auto; background: #04251e; border-radius: 3mm; padding: 3.6mm 4mm; color: #fff; }
.essai .g { font-family: 'Space Grotesk', Arial, sans-serif; font-size: 13pt; font-weight: 700; color: #f3d98b; line-height: 1.1; }
.essai p { font-size: 7.6pt; color: #cfe3da; margin-top: 1.2mm; }

/* dos : contact */
.qr-carte { margin-top: 4mm; background: #fff; border-radius: 3mm; border: .3mm solid #d7e6df; padding: 3.2mm 4mm; display: flex; gap: 4mm; align-items: center; }
.qr-carte .qr { flex: 0 0 28mm; height: 28mm; }
.qr-carte .qr svg { width: 28mm; height: 28mm; display: block; }
.qr-carte b { display: block; font-size: 9.2pt; color: #04251e; line-height: 1.25; }
.qr-carte span { font-size: 7.6pt; color: #46655b; display: block; margin-top: 1mm; }
.coord { margin-top: 4mm; display: flex; flex-direction: column; gap: 1.3mm; }
.coord .wa { font-family: 'Space Grotesk', Arial, sans-serif; font-size: 16pt; font-weight: 700; color: #04251e; }
.coord .wa small { display: block; font-family: 'Inter', Arial, sans-serif; font-size: 7pt; letter-spacing: 2px; font-weight: 700; color: #0b6b52; }
.coord div { font-size: 8.6pt; color: #33514a; }
.etapes { margin-top: 5mm; display: flex; flex-direction: column; gap: 1.5mm; }
.etape { display: flex; gap: 2.8mm; align-items: center; }
.etape .n { flex: 0 0 6.2mm; height: 6.2mm; border-radius: 50%; background: #d9a73a; color: #04251e; font-weight: 800; font-size: 8.4pt;
            display: flex; align-items: center; justify-content: center; }
.etape div { font-size: 8.2pt; color: #14302a; line-height: 1.25; }
.etape div span { color: #5b6f68; font-size: 7.4pt; }
.engagements { margin-top: auto; margin-bottom: 3mm; background: #fff; border: .3mm solid #d7e6df; border-radius: 2.5mm; padding: 3.2mm 3.6mm; display: flex; flex-direction: column; gap: 1.6mm; font-size: 8pt; color: #14302a; }
.engagements div { display: flex; gap: 1.8mm; align-items: center; }
.signature { margin-top: auto; display: flex; align-items: center; gap: 2.6mm; border-top: .4mm solid #cfe3da; padding-top: 3mm; }
.signature .t { font-size: 7pt; color: #5b6f68; line-height: 1.35; }
.signature .t b { color: #04251e; font-size: 8.4pt; }

/* repères (aperçu seulement) */
.guides .rep { display: block; }
.rep { display: none; position: absolute; pointer-events: none; }
.rep.coupe { border: .25mm dashed #e0218a; }
.rep.pli { top: 0; bottom: 0; width: 0; border-left: .3mm dashed #1d6fe0; }
.rep.lib { font: 600 6.5pt Inter, Arial; color: #1d6fe0; background: rgba(255,255,255,.85); padding: .3mm 1mm; }
"""


def page_exterieure():
    qr = re.sub(r'width="\d+" height="\d+"', 'width="100%" height="100%"', svg_fichier("qr_whatsapp.svg"), count=1)
    motif = """<svg class="motif" width="100%" height="100%"><defs><pattern id="cubes" width="18mm" height="20.8mm" patternUnits="userSpaceOnUse">
<g transform="scale(0.34)" fill="none" stroke="#f3d98b" stroke-width="1.4"><polygon points="30,4 56,17 30,30 4,17"/><polygon points="4,17 30,30 30,56 4,43"/>
<polygon points="30,30 56,17 56,43 30,56"/></g></pattern></defs><rect width="100%" height="100%" fill="url(#cubes)"/></svg>"""
    publics = [("briques", "Quincailleries et matériaux", "ciment, fer, tôles, agrégats"),
               ("goutte", "Plomberie, sanitaire, électricité", "tubes, raccords, câbles"),
               ("cartons", "Grossistes et distributeurs", "plusieurs entrepôts"),
               ("casque", "Entreprises du BTP", "magasins de chantier"),
               ("chariot", "Boutiques et supermarchés", "avec réserve ou dépôt"),
               ("engrenage", "Ateliers et usines", "pièces et consommables")]
    tuiles = "".join(f'<div class="public"><div class="ic">{icone(I[ic], 5.6)}</div><b>{t}</b><span>{d}</span></div>' for ic, t, d in publics)
    etapes = [("Démonstration gratuite", "chez vous ou à distance"),
              ("Installation et reprise de vos articles", "depuis votre fichier Excel ou votre liste"),
              ("Essai complet de 14 jours", "avec vos vrais articles, sans engagement"),
              ("Licence à vie", "payée une seule fois, sans abonnement")]
    etapes_html = "".join(f'<div class="etape"><div class="n">{i}</div><div>{t}<br><span>{d}</span></div></div>' for i, (t, d) in enumerate(etapes, 1))
    return f"""
<section class="page">
  <div class="volet ivoire" style="left:0;width:100mm"><div class="bande-or"></div>
    <div class="contenu" style="left:11mm;width:82mm">
      <div class="sur" style="color:#9a6f1f">Pour qui ?</div>
      <h2>Vous avez plusieurs magasins ou dépôts ?</h2>
      <p class="question">NEXORA Stock vous dit à tout moment ce qu’il y a dans chacun : les quantités, la valeur et chaque mouvement.</p>
      <div class="publics">{tuiles}</div>
      <div class="citation"><div class="g">Fini les cahiers, les écarts découverts trop tard et les <span>ruptures surprises</span>.</div>
        <p>Votre stock, magasin par magasin, dépôt par dépôt, sur votre PC.</p></div>
    </div>
  </div>
  <div class="volet pale" style="left:100mm;width:100mm">
    <div class="contenu" style="left:7mm;width:86mm">
      <div class="sur">Contact</div>
      <h2>Demandez votre démonstration gratuite</h2>
      <div class="qr-carte"><div class="qr">{qr}</div>
        <div><b>Scannez avec votre téléphone</b><span>WhatsApp s’ouvre directement sur notre conversation.</span></div></div>
      <div class="coord">
        <div class="wa"><small>WHATSAPP</small>{WHATSAPP}</div>
        <div>Téléphone : <b>{TEL}</b></div>
        <div>E-mail : <b>{EMAIL}</b></div>
        <div>{ADRESSE}</div>
      </div>
      <div class="sur" style="margin-top:4.5mm">Comment ça se passe ?</div>
      <div class="etapes" style="margin-top:0">{etapes_html}</div>
      <div class="engagements"><div class="sur" style="margin-bottom:2mm">Nos engagements</div>
        <div>{icone(I['coche'], 3.6, '#0b6b52', 2.6)} Installation et formation sur place : Abomey-Calavi, Cotonou et environs</div>
        <div>{icone(I['coche'], 3.6, '#0b6b52', 2.6)} Assistance en français, par WhatsApp</div>
        <div>{icone(I['coche'], 3.6, '#0b6b52', 2.6)} Vos données restent sur votre PC et vous appartiennent</div></div>
      <div class="signature">{LOGO.format(t=36)}
        <div class="t"><b>NEXORA</b> · Éditeur de logiciels<br>Aussi chez NEXORA : NEXORA Gestion commerciale<br>RCCM {RCCM} · IFU {IFU}</div></div>
    </div>
  </div>
  <div class="volet sombre" style="left:200mm;width:103mm">{motif}
    <div class="contenu" style="left:7mm;width:85mm">
      <div class="marque">{LOGO.format(t=62)}<div><div class="nom">NEXORA</div><div class="gs">GESTION DE STOCK</div></div></div>
      <div class="titre-couv">Tout votre stock,<br><span>à sa place.</span></div>
      <div class="sous-couv">Le logiciel de gestion de stock pour les commerces à plusieurs magasins et dépôts.</div>
      <div class="portable"><div class="ecran"><img src="depliant_img/tableau_de_bord.png" alt="Tableau de bord NEXORA Stock"></div><div class="socle"></div></div>
      <div class="pastilles">
        <div class="pastille"><span class="r">{icone(I['coche'], 3.4, '#04251e', 3)}</span>Fonctionne sans Internet</div>
        <div class="pastille"><span class="r">{icone(I['coche'], 3.4, '#04251e', 3)}</span>Payé une fois, sans abonnement</div>
        <div class="pastille"><span class="r">{icone(I['coche'], 3.4, '#04251e', 3)}</span>Essai gratuit de 14 jours</div>
      </div>
    </div>
  </div>
  <div class="rep coupe" style="left:3mm;top:3mm;width:297mm;height:210mm"></div>
  <div class="rep pli" style="left:100mm"></div><div class="rep pli" style="left:200mm"></div>
  <div class="rep lib" style="left:4mm;top:4mm">RABAT (se replie dedans) · 97 mm</div>
  <div class="rep lib" style="left:101mm;top:4mm">DOS · 100 mm</div>
  <div class="rep lib" style="left:201mm;top:4mm">COUVERTURE · 100 mm</div>
</section>"""


def page_interieure():
    fonctions = [("magasin", "Le stock de chaque magasin et dépôt", "Quantités et valeur de chaque emplacement, en un coup d’œil."),
                 ("transfert", "Entrées, sorties et transferts", "Des bons numérotés, imprimés et signés. Rien ne bouge sans bon."),
                 ("cube", "Adapté à vos produits", "Barres, rouleaux, sacs, m³, cartons… Code-barres et douchette."),
                 ("inventaire", "Inventaires sans fermer", "Comptage à l’aveugle, écarts en valeur, ventes maintenues."),
                 ("alerte", "Alertes et commandes", "Ce qu’il faut commander, chez quel fournisseur, et combien."),
                 ("rapport", "Rapports prêts à imprimer", "Stock valorisé, mouvements, sorties, articles dormants…"),
                 ("excel", "Excel, à l’entrée comme à la sortie", "Votre catalogue importé, vos rapports exportés en PDF ou Excel.")]
    fct = "".join(f'<div class="fct"><div class="ic">{icone(I[ic], 5.2)}</div><div><b>{t}</b><span>{d}</span></div></div>' for ic, t, d in fonctions)
    securite = [("sans_reseau", "Sans Internet", "Installé sur votre PC : il marche même quand le réseau coupe."),
                ("courant", "Coupure de courant ?", "Chaque opération est enregistrée à l’instant, et sauvegardée sur clé USB."),
                ("cadenas", "Rien ne s’efface", "Tout est daté et signé. Une erreur s’annule, elle ne se cache pas."),
                ("droits", "Chacun ses droits", "Le magasinier ne voit ni les prix d’achat ni la valeur du stock.")]
    sec = "".join(f'<div class="sec"><div class="ic">{icone(I[ic], 4.8)}</div><div><b>{t}</b><span>{d}</span></div></div>' for ic, t, d in securite)
    offres = [("Boutique", "2 emplacements", "100 000", "", "Ex. : 1 magasin et 1 dépôt"),
              ("Pro", "jusqu’à 5 emplacements", "180 000", "", "Ex. : 3 magasins et 2 dépôts"),
              ("Multi-sites", "jusqu’à 12 emplacements", "280 000", " or", "Ex. : 5 magasins et 5 dépôts")]
    off = "".join(f'<div class="offre{c}"><div class="l1"><span class="nom">{n}</span><span class="emp">{e}</span></div>'
                  f'<div class="prix">{p}<small>FCFA</small></div><div class="ex">{x}</div></div>' for n, e, p, c, x in offres)
    return f"""
<section class="page">
  <div class="volet blanc" style="left:0;width:103mm">
    <div class="contenu" style="left:11mm;width:85mm">
      <div class="sur">Fonctions</div>
      <h2>Ce que fait NEXORA Stock</h2>
      <div class="fonctions">{fct}</div>
      <div class="en-bas"><b>Utilisateurs illimités</b>, chacun avec son identifiant : directeur, gestionnaire, magasinier, comptable.<br><b>Windows 10 et 11</b>, sur un seul PC. Aucun abonnement, aucune connexion Internet nécessaire.</div>
    </div>
  </div>
  <div class="volet sombre" style="left:103mm;width:100mm">
    <div class="contenu" style="left:7mm;width:86mm">
      <div class="sur">Le plus NEXORA</div>
      <h2>Un seul bon, plusieurs dépôts</h2>
      <p class="sous-couv" style="margin-top:2.5mm;font-size:8.6pt">Ciment au dépôt, tubes au magasin : sur le même bon de sortie, chaque ligne dit d’où elle sort.</p>
      <div class="capture"><img src="depliant_img/pris_dans.png" alt="Bon de sortie : le stock de l’article dans chaque magasin et dépôt"></div>
      <div class="legende">Capture réelle : le stock de l’article dans chacun des 10 emplacements.</div>
      <div class="sur" style="margin-top:6mm">Sécurité et sérénité</div>
      <div class="securite">{sec}</div>
    </div>
  </div>
  <div class="volet pale" style="left:203mm;width:100mm"><div class="bande-or"></div>
    <div class="contenu" style="left:7mm;width:82mm">
      <div class="sur">Tarifs</div>
      <h2>Payé une fois, à vous pour toujours</h2>
      <div class="offres">{off}</div>
      <ul class="commun">
        <li><b>Licence à vie</b> pour 1 PC, toutes les fonctions, utilisateurs illimités.</li>
        <li>Au-delà de 12 emplacements : 15 000 FCFA par emplacement.</li>
        <li>Installation et formation : dès 15 000 FCFA.</li>
        <li>Reprise de votre catalogue d’articles : dès 25 000 FCFA.</li>
        <li>Maintenance facultative (mises à jour et assistance WhatsApp) : 15 000 / 27 000 / 42 000 FCFA par an selon l’offre.</li>
        <li>Paiement Mobile Money (MTN MoMo, Moov Money) ou virement.</li>
      </ul>
      <div class="essai"><div class="g">Essai gratuit de 14 jours</div><p>Installé avec vos articles. Vous ne payez que si vous le gardez.</p></div>
    </div>
  </div>
  <div class="rep coupe" style="left:3mm;top:3mm;width:297mm;height:210mm"></div>
  <div class="rep pli" style="left:103mm"></div><div class="rep pli" style="left:203mm"></div>
  <div class="rep lib" style="left:4mm;top:4mm">INTÉRIEUR GAUCHE · 100 mm</div>
  <div class="rep lib" style="left:104mm;top:4mm">INTÉRIEUR CENTRE · 100 mm</div>
  <div class="rep lib" style="left:204mm;top:4mm">RABAT INTÉRIEUR · 97 mm</div>
</section>"""


def document(guides=False):
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Dépliant NEXORA Stock</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=Inter:wght@400;600;700;800&display=swap">
<style>{CSS}</style></head><body{' class="guides"' if guides else ''}>{page_exterieure()}{page_interieure()}</body></html>"""


if __name__ == "__main__":
    for nom, guides in (("depliant.html", False), ("depliant_guides.html", True)):
        with open(os.path.join(ICI, nom), "w", encoding="utf-8") as f:
            f.write(document(guides))
    print("depliant.html, depliant_guides.html")
