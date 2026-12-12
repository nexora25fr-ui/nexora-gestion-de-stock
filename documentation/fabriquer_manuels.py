"""Fabrique les manuels en PDF : python fabriquer_manuels.py && node _pdf.js
- Manuel d'utilisation (client) : à partir de ../manuel_utilisation.html, avec une page de couverture.
- Manuel de procédure (NEXORA, confidentiel) : à partir de ../MANUEL_PROCEDURE.md (demande le module « markdown »)."""
import os
import re

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
LOGO = """<svg viewBox="0 0 60 60" width="{t}" height="{t}"><polygon points="30,4 56,17 30,30 4,17" fill="#f3d98b" stroke="#9a6f1f" stroke-width="1.5"/>
<polygon points="4,17 30,30 30,56 4,43" fill="#d9a73a" stroke="#9a6f1f" stroke-width="1.5"/><polygon points="30,30 56,17 56,43 30,56" fill="#9a6f1f" stroke="#6e4e12" stroke-width="1.5"/>
<text x="17" y="47" font-family="Inter,Arial" font-weight="800" font-size="17" fill="#04251e" text-anchor="middle">N</text></svg>"""
CONTACT = "Assistance NEXORA : WhatsApp +229 01 96 39 44 14 · Ab-Calavi, Tokan (Bénin)"


def couverture(titre, sous_titre, mention=""):
    return f"""<section class="couverture"><div class="cv-haut">{LOGO.format(t=120)}<div class="cv-marque">NEXORA</div>
<div class="cv-produit">G E S T I O N &nbsp; D E &nbsp; S T O C K</div></div>
<div class="cv-titre">{titre}</div><div class="cv-sous">{sous_titre}</div>
{f'<div class="cv-mention">{mention}</div>' if mention else ''}
<div class="cv-bas">Version 1.1.0 · décembre 2026<br>{CONTACT}</div></section>"""


CSS_COUVERTURE = """
.couverture { box-sizing: border-box; height: 262mm; page-break-after: always; page-break-inside: avoid; background: linear-gradient(160deg, #04251e 0%, #0b6b52 100%); border-radius: 4mm;
  color: #fff; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; padding: 20mm;
  border-bottom: 3mm solid #d9a73a; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.cv-haut { margin-bottom: 18mm; } .cv-marque { font-size: 40pt; font-weight: 800; letter-spacing: 2px; margin-top: 4mm; }
.cv-produit { color: #f3d98b; font-weight: 700; font-size: 11pt; letter-spacing: 1px; margin-top: 1mm; }
.cv-titre { font-size: 30pt; font-weight: 800; margin-bottom: 4mm; } .cv-sous { font-size: 13pt; color: #d8ede4; max-width: 140mm; }
.cv-mention { margin-top: 10mm; border: .6mm solid #f3d98b; color: #f3d98b; padding: 2mm 6mm; font-weight: 800; letter-spacing: 2px; font-size: 10pt; }
.cv-bas { margin-top: 30mm; color: #cfe8dd; font-size: 9.5pt; line-height: 1.6; }
"""

# ---------------------------------------------------------------- manuel d'utilisation (client)
html = open(os.path.join(RACINE, "manuel_utilisation.html"), encoding="utf-8").read()
html = html.replace("</style>", CSS_COUVERTURE + """
@page { size: A4; margin: 0; }
body { background: #fff !important; }
.page { padding: 0 !important; max-width: none !important; }
header { margin: 0 0 16px !important; border-radius: 3mm; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
h2 { page-break-after: avoid; } table, .encadre, .attention { page-break-inside: avoid; }
.sommaire { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
</style>""", 1)
html = html.replace('<div class="page">', '<div class="page">' + couverture(
    "Manuel d'utilisation", "Suivez votre stock magasin par magasin, dépôt par dépôt : entrées, sorties, transferts, inventaires, "
    "alertes et rapports."), 1)
open(os.path.join(ICI, "_manuel_utilisation_pdf.html"), "w", encoding="utf-8").write(html)

# ---------------------------------------------------------------- manuel de procédure (NEXORA, confidentiel)
import markdown

md = open(os.path.join(RACINE, "MANUEL_PROCEDURE.md"), encoding="utf-8").read()
md = md.split("\n", 1)[1]  # le titre va sur la couverture
md = md.replace("- [ ] ", "- ☐ ")


def preparer(texte):
    """Python-Markdown veut une ligne vide avant une liste et 4 espaces pour une sous-liste : on adapte le texte."""
    liste = re.compile(r"^\s*([-*]|\d+\.)\s")
    sortie, dans_code = [], False
    for l in texte.splitlines():
        if l.startswith("```"):
            dans_code = not dans_code
            sortie.append(l)
            continue
        if dans_code:
            sortie.append(l)
            continue
        m = re.match(r"^( {1,3})(\S.*)$", l)
        if m:
            l = "    " + m.group(2)
        prec = sortie[-1] if sortie else ""
        if l.startswith("> ") and liste.match(l[2:]) and prec.startswith(">") and prec.strip() != ">" and not liste.match(prec[2:]):
            sortie.append(">")
        elif liste.match(l) and not l.startswith("    ") and prec.strip() and not liste.match(prec) and not prec.startswith("    "):
            sortie.append("")
        sortie.append(l)
    return "\n".join(sortie)


md = preparer(md)
corps = markdown.markdown(md, extensions=["tables", "fenced_code", "sane_lists"])
corps = re.sub(r"<h2>(\d+)\. ", r'<h2><span class="num">\1</span>', corps)
proc = f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>NEXORA Stock — Manuel de procédure</title><style>
@page {{ size: A4; margin: 0; }}
body {{ font-family: Inter, "Segoe UI", Arial, sans-serif; color: #14302a; font-size: 10.5pt; line-height: 1.55; margin: 0; }}
{CSS_COUVERTURE}
h2 {{ color: #04251e; font-size: 15pt; margin: 9mm 0 3mm; padding-bottom: 1.5mm; border-bottom: .6mm solid #d9a73a; page-break-after: avoid; }}
h2 .num {{ display: inline-block; background: #0b6b52; color: #fff; border-radius: 1.5mm; padding: 0 2.5mm; margin-right: 3mm; font-size: 12pt;
  -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
p {{ margin: 2mm 0; }} ul, ol {{ margin: 1.5mm 0 1.5mm 6mm; padding-left: 4mm; }} li {{ margin: .8mm 0; }}
strong {{ color: #04251e; }}
code {{ background: #eef5f1; border-radius: 1mm; padding: .2mm 1.2mm; font-size: 9.5pt; }}
pre {{ background: #04251e; color: #f3d98b; border-radius: 2mm; padding: 3mm 4mm; white-space: pre-wrap; word-break: break-all;
  -webkit-print-color-adjust: exact; print-color-adjust: exact; page-break-inside: avoid; }}
pre code {{ background: none; color: inherit; padding: 0; font-size: 9pt; }}
blockquote {{ margin: 4mm 0; padding: 3mm 5mm; background: #fbeef0; border-left: 1.5mm solid #b00020; border-radius: 0 2mm 2mm 0;
  -webkit-print-color-adjust: exact; print-color-adjust: exact; page-break-inside: avoid; }}
blockquote p {{ margin: 1mm 0; }}
table {{ width: 100%; border-collapse: collapse; margin: 3mm 0; font-size: 9.5pt; page-break-inside: auto; }}
th {{ background: #0b6b52; color: #fff; text-align: left; padding: 2mm 2.5mm; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
td {{ padding: 2mm 2.5mm; border-bottom: .25mm solid #dcece5; vertical-align: top; }} tr {{ page-break-inside: avoid; }}
hr {{ border: 0; border-top: .4mm solid #dcece5; margin: 6mm 0; }}
.contenu > p:first-child {{ font-size: 11.5pt; }}
</style></head><body>{couverture("Manuel de procédure", "Fabrication, installation, licences, récupération d'accès, protection des données "
"et dépannage : toutes les opérations de l'éditeur, pas à pas.", "CONFIDENTIEL — RÉSERVÉ À NEXORA")}
<div class="contenu">{corps}</div></body></html>"""
open(os.path.join(ICI, "_manuel_procedure.html"), "w", encoding="utf-8").write(proc)
print("HTML prêts")
