"""Manuel d'utilisation en PDF, mis en page pour l'impression (appelé par fabriquer_manuels.py, imprimé par _pdf.js).

Le texte vient de ../manuel_utilisation.html (l'aide installée avec le logiciel) : on ne le recopie pas, on l'habille.
- couverture, page « Bienvenue » avec un sommaire paginé ;
- bandeau NEXORA et pied de page « page n / N » sur chaque page, chapitre en cours dans le bandeau ;
- captures d'écran de la démonstration (images/, refaites par captures_manuel.py) ;
- découpage en pages fait dans le navigateur (script plus bas) : un titre ne reste jamais seul en bas de page, une liste trop
  longue continue sur la page suivante, une image trop grande est réduite si elle tient presque."""
import os
import re
import struct

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
VERSION = "1.1.0"
LOGO = """<svg viewBox="0 0 60 60" width="{t}" height="{t}"><polygon points="30,4 56,17 30,30 4,17" fill="#f3d98b" stroke="#9a6f1f" stroke-width="1.5"/>
<polygon points="4,17 30,30 30,56 4,43" fill="#d9a73a" stroke="#9a6f1f" stroke-width="1.5"/><polygon points="30,30 56,17 56,43 30,56" fill="#9a6f1f" stroke="#6e4e12" stroke-width="1.5"/>
<text x="17" y="47" font-family="Inter,Arial" font-weight="800" font-size="17" fill="#04251e" text-anchor="middle">N</text></svg>"""

# (repère dans le texte, balise de fin du bloc après lequel placer l'image, image, largeur en %, légende)
FIGURES = [
    ('id="demarrer"', "</ol>", "01_connexion", 68,
     "L’écran de connexion. En bas : « Mot de passe oublié ? » et le lien réservé à la maintenance NEXORA."),
    ("Pour s'exercer sans risque", "</p>", "02_tableau_de_bord", 100,
     "Le tableau de bord, après la connexion : valeur du stock, alertes, stock par magasin et dépôt, derniers bons. Le menu est à gauche."),
    ('id="articles"', "</p>", "03_articles", 100,
     "Articles et stock : la liste se filtre par famille et par emplacement ; la case Rechercher trouve « pvc 32 »."),
    ("La <b>recherche</b> ignore", "</p>", "04_fiche_article", 92,
     "Double-clic sur un article : son stock dans chaque emplacement et tout son historique."),
    ("Un seul bon pour plusieurs emplacements", "</p>", "05_saisie_bon", 94,
     "Un bon de sortie : la liste « Pris dans » montre le stock de l’article dans chaque magasin et dépôt."),
    ("<b>Retrouver un bon :</b>", "</p>", "06_transferts", 100,
     "La liste des transferts. Le cadre « Détail du bon », en bas, montre les lignes du bon sélectionné."),
    ('id="inventaire"', "</ol>", "09_comptage", 86,
     "La saisie du comptage : quantité théorique, quantité comptée et écart, article par article."),
    ('id="alertes"', "</ul>", "10_alertes", 100,
     "Alertes et commandes : les articles à commander, regroupés par fournisseur, avec une quantité suggérée."),
    ('id="rapports"', "</table>", "11_rapports", 72,
     "Rapports : choisissez le rapport, l’emplacement et la famille, puis Afficher / imprimer ou Exporter vers Excel."),
    ('id="utilisateurs"', "</table>", "13_utilisateurs", 100, "Utilisateurs : un compte par personne, avec son rôle."),
    ("<b>Copies automatiques :</b>", "</p>", "14_sauvegardes", 100,
     "Sauvegardes : « Choisir le dossier… » règle la copie automatique vers une clé USB ou un autre disque."),
]

CSS = """
@page { size: A4; margin: 0; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body { font-family: Inter, "Segoe UI", Arial, sans-serif; color: #14302a; font-size: 10.4pt; line-height: 1.5;
       -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.page { width: 210mm; height: 297mm; position: relative; overflow: hidden; page-break-after: always; background: #fff; }
.page:last-child { page-break-after: auto; }
.haut { position: absolute; top: 0; left: 0; right: 0; height: 14mm; background: linear-gradient(90deg, #04251e, #0b6b52);
        border-bottom: 1.2mm solid #d9a73a; display: flex; align-items: center; justify-content: space-between; padding: 0 18mm; color: #fff; }
.haut .marque { display: flex; align-items: center; gap: 2.5mm; font-weight: 800; letter-spacing: .5px; font-size: 12pt; }
.haut .marque span { font-weight: 600; opacity: .8; }
.haut .chap-courant { color: #f3d98b; font-weight: 700; letter-spacing: 1.6px; font-size: 7.5pt; text-transform: uppercase; }
.bas { position: absolute; bottom: 0; left: 0; right: 0; height: 11mm; border-top: .4mm solid #d9a73a; display: flex; align-items: center;
       justify-content: space-between; padding: 0 18mm; font-size: 8pt; color: #56756a; }
.contenu { position: absolute; top: 22mm; bottom: 16mm; left: 18mm; right: 18mm; overflow: hidden; }
.flux > :first-child { margin-top: 0 !important; }
p { margin: 0 0 2.4mm; }
b { color: #04251e; }
h2.chap { display: flex; align-items: center; gap: 3.5mm; font-size: 17pt; line-height: 1.2; color: #04251e; font-weight: 800;
          margin: 7mm 0 3.5mm; padding-bottom: 2mm; border-bottom: .7mm solid #d9a73a; }
h2.chap .num { flex: none; width: 10mm; height: 10mm; border-radius: 2mm; background: #0b6b52; color: #fff; font-size: 14pt;
               display: flex; align-items: center; justify-content: center; }
h3 { font-size: 12pt; color: #0b6b52; margin: 5mm 0 1.8mm; }
ol, ul { margin: 0 0 2.8mm; padding-left: 7mm; }
li { margin-bottom: 1.4mm; padding-left: 1mm; }
ol > li::marker { color: #0b6b52; font-weight: 800; }
ul > li::marker { color: #d9a73a; }
kbd { display: inline-block; min-width: 6mm; text-align: center; border: .3mm solid #04251e; border-bottom-width: .8mm; border-radius: 1mm;
      padding: 0 1.2mm; font-family: inherit; font-weight: 800; font-size: 8.6pt; line-height: 1.35; background: #fff; }
.encadre, .attention { margin: 3mm 0 3.5mm; padding: 3mm 4.5mm; border-radius: 0 2mm 2mm 0; font-size: 9.8pt; }
.encadre { background: #eef6f2; border-left: 1.4mm solid #0b6b52; }
.attention { background: #fdf3e1; border-left: 1.4mm solid #d9a73a; }
table { width: 100%; border-collapse: collapse; margin: 2mm 0 3.5mm; font-size: 9.4pt; }
th { background: #0b6b52; color: #fff; text-align: left; padding: 2mm 3mm; font-weight: 700; }
td { padding: 1.9mm 3mm; border-bottom: .25mm solid #dcece5; vertical-align: top; }
tr:nth-child(even) td { background: #f6faf8; }
figure { margin: 3.5mm 0 4.5mm; text-align: center; }
figure img { display: block; margin: 0 auto; max-width: 100%; height: auto; border: .3mm solid #b9d3c8; border-radius: 1.6mm;
             box-shadow: 0 1mm 3mm rgba(4, 37, 30, .14); }
figcaption { margin: 2mm auto 0; max-width: 150mm; font-size: 8.4pt; color: #56756a; font-style: italic; line-height: 1.35; }
.fin { margin-top: 6mm; background: #04251e; color: #e6f2ec; border-radius: 2.5mm; padding: 4mm 5mm; font-size: 9.4pt; }
.fin b { color: #f3d98b; }
/* couverture */
.couverture { background: linear-gradient(160deg, #04251e 0%, #0b6b52 100%); color: #fff; text-align: center; }
.couverture .bord { position: absolute; left: 0; right: 0; bottom: 0; height: 4mm; background: #d9a73a; }
.cv-haut { position: absolute; top: 30mm; left: 0; right: 0; }
.cv-marque { font-size: 40pt; font-weight: 800; letter-spacing: 3px; margin-top: 3mm; }
.cv-produit { color: #f3d98b; font-weight: 700; font-size: 11pt; letter-spacing: 6px; margin-top: 1mm; }
.cv-titre { font-size: 32pt; font-weight: 800; margin-top: 16mm; }
.cv-sous { font-size: 12.5pt; color: #d8ede4; max-width: 140mm; margin: 3mm auto 0; line-height: 1.45; }
.cv-ecran { position: absolute; top: 160mm; left: 25mm; right: 25mm; }
.cv-ecran img { width: 100%; border-radius: 2.5mm; border: .8mm solid rgba(243, 217, 139, .85); box-shadow: 0 4mm 10mm rgba(0, 0, 0, .35); }
.cv-bas { position: absolute; bottom: 14mm; left: 0; right: 0; color: #cfe8dd; font-size: 9.5pt; line-height: 1.6; }
/* page Bienvenue */
.sur { color: #0b6b52; font-weight: 800; letter-spacing: 2.5px; font-size: 8pt; text-transform: uppercase; margin-bottom: 1mm; }
h1 { font-size: 24pt; line-height: 1.15; color: #04251e; font-weight: 800; margin: 0 0 4mm; }
.intro { font-size: 11.2pt; color: #24463c; }
.sommaire { margin: 5mm 0 0; border: .3mm solid #cfe3da; border-radius: 2.5mm; padding: 3mm 6mm 2mm; background: #f6faf8; }
.sommaire h3 { margin: 0 0 1.5mm; color: #04251e; }
.toc { display: flex; align-items: baseline; gap: 2mm; padding: 1.75mm 0; font-size: 10.8pt; border-bottom: .2mm dashed #cfe3da; }
.toc:last-child { border-bottom: 0; }
.toc .n { width: 7mm; color: #0b6b52; font-weight: 800; }
.toc .t { flex: 1; }
.toc .p { font-weight: 800; color: #04251e; min-width: 8mm; text-align: right; }
.reperes { display: grid; grid-template-columns: 1fr 1fr; gap: 4mm; margin-top: 5mm; }
.carte { border: .3mm solid #cfe3da; border-radius: 2.5mm; padding: 3mm 4mm; font-size: 9.6pt; }
.carte h3 { margin: 0 0 1.5mm; font-size: 11pt; }
.carte p { margin: 0 0 1.3mm; }
.aide { background: linear-gradient(135deg, #04251e, #0b6b52); color: #fff; border: 0; }
.aide h3 { color: #f3d98b; } .aide b { color: #fff; }
.gros { font-size: 13.5pt; font-weight: 800; color: #f3d98b; }
.demo { margin-top: 3.5mm; font-size: 8.3pt; color: #56756a; }
"""

PAGINATION = r"""
<script>
(function () {
  const HAUT = `<div class="haut"><div class="marque">__LOGO__ NEXORA <span>Stock</span></div><div class="chap-courant"></div></div>`;
  const BAS = `<div class="bas"><span>NEXORA Stock — Manuel d’utilisation · version __VERSION__</span><span class="num-page"></span></div>`;
  const source = document.getElementById('source');
  const mm = v => v * 96 / 25.4;
  let flux, max;
  function nouvellePage() {
    const s = document.createElement('section');
    s.className = 'page';
    s.innerHTML = HAUT + '<div class="contenu"><div class="flux"></div></div>' + BAS;
    document.body.insertBefore(s, source);
    flux = s.querySelector('.flux');
    max = s.querySelector('.contenu').clientHeight;
  }
  const deborde = () => flux.offsetHeight > max + 0.5;
  const titre = el => el && /^H[23]$/.test(el.tagName);
  function reporterTitres() {             // un titre ne reste jamais seul en bas de page
    const r = [];
    while (titre(flux.lastElementChild)) r.unshift(flux.removeChild(flux.lastElementChild));
    nouvellePage();
    r.forEach(x => flux.appendChild(x));
  }
  function placer(b) {
    if (b.matches('h2.chap') && flux.children.length && max - flux.offsetHeight < mm(75)) nouvellePage();
    flux.appendChild(b);
    if (!deborde()) return;
    if (b.tagName === 'FIGURE') {           // image presque à sa place : on la réduit un peu
      const img = b.querySelector('img'), h = img.getBoundingClientRect().height;
      const reste = h - (flux.offsetHeight - max) - 1;
      if (reste >= 0.72 * h && reste > mm(45)) { img.style.height = reste + 'px'; img.style.width = 'auto'; if (!deborde()) return; }
      img.style.height = ''; img.style.width = '';
    }
    if ((b.tagName === 'OL' || b.tagName === 'UL') && b.children.length > 1) {   // liste coupée entre deux pages
      const suite = b.cloneNode(false);
      while (deborde() && b.children.length > 1) suite.insertBefore(b.lastElementChild, suite.firstChild);
      if (!deborde()) {
        if (b.tagName === 'OL') suite.setAttribute('start', (parseInt(b.getAttribute('start') || '1', 10)) + b.children.length);
        nouvellePage();
        placer(suite);
        return;
      }
      while (suite.firstChild) b.appendChild(suite.firstChild);
    }
    flux.removeChild(b);
    reporterTitres();
    flux.appendChild(b);
    if (deborde()) console.log('TROP GRAND : ' + b.outerHTML.slice(0, 90));
  }
  function paginer() {
    nouvellePage();
    Array.from(source.children).forEach(placer);
    source.remove();
    const pages = Array.from(document.querySelectorAll('.page'));
    let chap = '';
    pages.forEach((p, i) => {
      const n = p.querySelector('.num-page');
      if (n) n.textContent = 'page ' + (i + 1) + ' / ' + pages.length;
      const c = p.querySelector('.chap-courant');
      if (!c) return;
      const premier = p.querySelector('.flux > :first-child');
      if (premier && premier.matches('h2.chap')) chap = premier.dataset.titre;
      c.textContent = chap || c.dataset.defaut || '';
      p.querySelectorAll('h2.chap').forEach(h => { chap = h.dataset.titre; });
    });
    document.querySelectorAll('.toc').forEach(t => {
      const h = document.getElementById(t.dataset.cible);
      const page = h && h.closest('.page');
      t.querySelector('.p').textContent = page ? (pages.indexOf(page) + 1) : '?';
    });
    document.body.dataset.pret = '1';
  }
  if (document.readyState === 'complete') paginer(); else window.addEventListener('load', paginer);
})();
</script>
"""


def taille_png(chemin):
    with open(chemin, "rb") as f:
        tete = f.read(24)
    if tete[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{chemin} n'est pas une image PNG")
    return struct.unpack(">II", tete[16:24])


def figure(nom, largeur, legende):
    chemin = os.path.join(ICI, "images", nom + ".png")
    l, h = taille_png(chemin)
    return (f'\n<figure><img src="images/{nom}.png" width="{l}" height="{h}" style="width:{largeur}%" alt="">'
            f'<figcaption>{legende}</figcaption></figure>')


def entre(texte, debut, fin):
    i = texte.index(debut) + len(debut)
    return texte[i:texte.index(fin, i)]


def fabriquer():
    source = open(os.path.join(RACINE, "manuel_utilisation.html"), encoding="utf-8").read()
    intro = entre(source, "</header>", '<ol class="sommaire">').strip()
    corps = entre(source, '<ol class="sommaire">', "</body>")
    corps = corps[corps.index("</ol>") + 5:]
    i_fin = corps.index('<p style="margin-top:30px')
    fin = re.sub(r"^<p[^>]*>|</p>\s*$", "", corps[i_fin:corps.rindex("</p>") + 4].strip())
    corps = corps[:i_fin]

    for repere, balise, nom, largeur, legende in FIGURES:
        i = corps.index(repere)
        j = corps.index(balise, i) + len(balise)
        corps = corps[:j] + figure(nom, largeur, legende) + corps[j:]

    chapitres = re.findall(r'<h2 id="(\w+)">(\d+)\. ([^<]+)</h2>', corps)
    if len(chapitres) < 10:
        raise ValueError("chapitres introuvables dans manuel_utilisation.html")
    corps = re.sub(r'<h2 id="(\w+)">(\d+)\. ([^<]+)</h2>',
                   lambda m: f'<h2 id="{m[1]}" class="chap" data-titre="{m[2]}. {m[3]}"><span class="num">{m[2]}</span>{m[3]}</h2>', corps)
    corps += f'\n<div class="fin">{fin}</div>'

    toc = "".join(f'<div class="toc" data-cible="{i}"><span class="n">{n}</span><span class="t">{t}</span><span class="p"></span></div>'
                  for i, n, t in chapitres)
    contact = "WhatsApp +229 01 96 39 44 14"
    couverture = f"""<section class="page couverture"><div class="cv-haut">{LOGO.format(t=96)}<div class="cv-marque">NEXORA</div>
<div class="cv-produit">GESTION DE STOCK</div><div class="cv-titre">Manuel d’utilisation</div>
<div class="cv-sous">Suivez votre stock magasin par magasin, dépôt par dépôt : entrées, sorties, transferts, inventaires, alertes et rapports.</div></div>
<div class="cv-ecran"><img src="images/02_tableau_de_bord.png" alt=""></div>
<div class="cv-bas">Version {VERSION} · décembre 2026<br>Assistance NEXORA : {contact} · Ab-Calavi, Tokan (Bénin)</div><div class="bord"></div></section>"""
    bienvenue = f"""<section class="page"><div class="haut"><div class="marque">{LOGO.format(t=30)} NEXORA <span>Stock</span></div>
<div class="chap-courant">Sommaire</div></div><div class="contenu">
<div class="sur">Manuel d’utilisation · version {VERSION}</div><h1>Bienvenue dans NEXORA Stock</h1>
<p class="intro">{intro}</p>
<div class="sommaire"><h3>Sommaire</h3>{toc}</div>
<div class="reperes">
<div class="carte"><h3>Les 3 touches à retenir</h3>
<p><kbd>F2</kbd> Nouvelle entrée de marchandise</p><p><kbd>F3</kbd> Nouvelle sortie (vente, chantier, casse…)</p>
<p><kbd>F4</kbd> Nouveau transfert entre magasins et dépôts</p></div>
<div class="carte aide"><h3>Besoin d’aide ?</h3><div class="gros">{contact}</div>
<p>Assistance NEXORA, aux heures ouvrables. Envoyez une photo de l’écran : c’est souvent le plus rapide.</p></div>
</div>
<p class="demo">Les écrans de ce manuel viennent de la <b>démonstration</b> livrée avec le logiciel (quincaillerie fictive) :
vos noms de magasins, d’articles et de clients seront les vôtres.</p>
</div><div class="bas"><span>NEXORA Stock — Manuel d’utilisation · version {VERSION}</span><span class="num-page"></span></div></section>"""
    script = PAGINATION.replace("__LOGO__", LOGO.format(t=30).replace("\n", " ")).replace("__VERSION__", VERSION)
    html = (f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>NEXORA Stock — Manuel d’utilisation</title>'
            f'<style>{CSS}</style></head><body>{couverture}{bienvenue}<div id="source">{corps}</div>{script}</body></html>')
    open(os.path.join(ICI, "_manuel_utilisation_pdf.html"), "w", encoding="utf-8").write(html)
    return len(chapitres)


if __name__ == "__main__":
    print(fabriquer(), "chapitres")
