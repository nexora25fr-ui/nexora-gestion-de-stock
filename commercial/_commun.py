"""Habillage commun des documents commerciaux NEXORA Stock (HTML imprimé en PDF par Chromium)."""
LOGO = """<svg viewBox="0 0 60 60" width="{t}" height="{t}"><polygon points="30,4 56,17 30,30 4,17" fill="#f3d98b" stroke="#9a6f1f" stroke-width="1.5"/>
<polygon points="4,17 30,30 30,56 4,43" fill="#d9a73a" stroke="#9a6f1f" stroke-width="1.5"/><polygon points="30,30 56,17 56,43 30,56" fill="#9a6f1f" stroke="#6e4e12" stroke-width="1.5"/>
<text x="17" y="47" font-family="Inter,Arial" font-weight="800" font-size="17" fill="#04251e" text-anchor="middle">N</text></svg>"""

CSS = """
@page { size: A4; margin: 0; }
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: Inter, "Segoe UI", Arial, sans-serif; color: #14302a; font-size: 10.5pt; line-height: 1.45; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.page { width: 210mm; height: 297mm; position: relative; overflow: hidden; padding: 24mm 16mm 20mm; page-break-after: always; background: #fff; }
.page:last-child { page-break-after: auto; }
.haut { position: absolute; top: 0; left: 0; right: 0; height: 14mm; background: linear-gradient(90deg, #04251e, #0b6b52); border-bottom: 1.2mm solid #d9a73a;
        display: flex; align-items: center; justify-content: space-between; padding: 0 16mm; color: #fff; }
.haut .marque { display: flex; align-items: center; gap: 2.5mm; font-weight: 800; letter-spacing: .5px; font-size: 12pt; }
.haut .doc { color: #f3d98b; font-weight: 700; letter-spacing: 2px; font-size: 7.5pt; }
.bas { position: absolute; bottom: 0; left: 0; right: 0; height: 11mm; border-top: .4mm solid #d9a73a; display: flex; align-items: center;
       justify-content: space-between; padding: 0 16mm; font-size: 8pt; color: #56756a; }
h1 { font-size: 25pt; line-height: 1.12; color: #04251e; font-weight: 800; margin: 6mm 0 3mm; }
h2 { font-size: 15pt; color: #04251e; margin: 0 0 2mm; font-weight: 800; }
h3 { font-size: 11pt; color: #0b6b52; margin: 0 0 1mm; }
.sur { color: #0b6b52; font-weight: 800; letter-spacing: 2.5px; font-size: 8pt; text-transform: uppercase; margin-bottom: 1.5mm; }
.chapo { font-size: 12pt; color: #35594b; max-width: 165mm; }
.badges { display: flex; gap: 2.5mm; flex-wrap: wrap; margin: 5mm 0 7mm; }
.badge { border: .35mm solid #0b6b52; color: #0b6b52; border-radius: 10mm; padding: 1.2mm 4mm; font-weight: 700; font-size: 9pt; }
.grille { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4mm; }
.carte { border: .3mm solid #cfe3da; border-radius: 2.5mm; padding: 3mm 3.5mm; background: #f6faf8; }
.carte b { display: block; color: #04251e; font-size: 10.5pt; margin-bottom: 1mm; }
.carte span { color: #35594b; font-size: 9pt; }
.bande { margin-top: 6mm; background: #04251e; color: #fff; border-radius: 2.5mm; padding: 5mm 6mm; }
.bande h3 { color: #f3d98b; }
.bande ul { margin: 2mm 0 0 5mm; } .bande li { margin-bottom: 1mm; }
.pourqui { display: flex; gap: 2mm; flex-wrap: wrap; margin-top: 2mm; }
.pourqui span { background: #dcece5; color: #04251e; padding: 1mm 3mm; border-radius: 1.5mm; font-size: 9pt; font-weight: 600; }
.offres { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4mm; margin-top: 5mm; align-items: stretch; }
.offre { border: .4mm solid #cfe3da; border-radius: 3mm; padding: 5mm 4.5mm; position: relative; background: #fff; display: flex; flex-direction: column; }
.offre.reco { border: .7mm solid #d9a73a; box-shadow: 0 2mm 5mm rgba(4,37,30,.12); }
.offre .ruban { position: absolute; top: -3.2mm; left: 50%; transform: translateX(-50%); background: #d9a73a; color: #04251e; font-weight: 800;
                font-size: 7.5pt; letter-spacing: 1.5px; padding: .8mm 3mm; border-radius: 1mm; white-space: nowrap; }
.offre h3 { font-size: 13pt; color: #04251e; }
.offre .pour { color: #56756a; font-size: 9pt; min-height: 9mm; }
.prix { font-size: 22pt; font-weight: 800; color: #0b6b52; margin-top: 3mm; line-height: 1; }
.prix small { display: block; font-size: 8pt; color: #56756a; font-weight: 600; margin-top: 1mm; }
.offre ul { list-style: none; margin: 4mm 0; flex: 1; }
.offre li { padding: 1.1mm 0 1.1mm 5mm; position: relative; font-size: 9.2pt; border-bottom: .2mm dashed #dcece5; }
.offre li:before { content: "✓"; position: absolute; left: 0; color: #0b6b52; font-weight: 800; }
.maint { background: #f6faf8; border-radius: 1.5mm; padding: 2mm 3mm; font-size: 8.5pt; color: #35594b; }
.deux { display: grid; grid-template-columns: 1fr 1fr; gap: 4mm; margin-top: 5mm; }
.encadre { border-left: 1.2mm solid #0b6b52; background: #f6faf8; padding: 3mm 4mm; border-radius: 0 2mm 2mm 0; font-size: 9.5pt; }
.encadre.or { border-left-color: #d9a73a; background: #fdf6e6; }
.encadre.rouge { border-left-color: #b00020; background: #fbeef0; }
table { width: 100%; border-collapse: collapse; margin-top: 3mm; font-size: 9pt; }
th { background: #0b6b52; color: #fff; text-align: left; padding: 2mm 2.5mm; font-weight: 700; }
td { padding: 1.6mm 2.5mm; border-bottom: .25mm solid #dcece5; vertical-align: top; }
tr:nth-child(even) td { background: #f6faf8; }
td.n, th.n { text-align: right; white-space: nowrap; }
tr.total td { font-weight: 800; border-top: .5mm solid #04251e; background: #fff !important; }
.contact { margin-top: 6mm; background: linear-gradient(135deg, #04251e, #0b6b52); color: #fff; border-radius: 3mm; padding: 5mm 6mm; display: flex;
           justify-content: space-between; align-items: center; }
.contact .gros { font-size: 15pt; font-weight: 800; color: #f3d98b; }
.petit { font-size: 8pt; color: #56756a; }
.confidentiel { color: #b00020; font-weight: 800; letter-spacing: 2px; font-size: 8pt; }
"""

ADRESSE = "NEXORA · Ab-Calavi, Tokan (Bénin)"
WHATSAPP = "WhatsApp +229 01 96 39 44 14"


def page(contenu, titre_doc, num, total, confidentiel=False):
    bas_gauche = ADRESSE if not confidentiel else '<span class="confidentiel">CONFIDENTIEL — USAGE INTERNE NEXORA</span>'
    return f"""<section class="page"><div class="haut"><div class="marque">{LOGO.format(t=30)} NEXORA <span style="font-weight:600;opacity:.8">Stock</span></div>
<div class="doc">{titre_doc}</div></div>{contenu}<div class="bas"><span>{bas_gauche}</span><span>{WHATSAPP} · page {num}/{total}</span></div></section>"""


def document(titre, pages):
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>{titre}</title><style>{CSS}</style></head><body>{''.join(pages)}</body></html>"""
