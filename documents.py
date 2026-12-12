"""Documents imprimables de NEXORA Stock (HTML ouvert dans le navigateur : Imprimer, ou « Enregistrer au format PDF »).

Aucune bibliothèque externe : le navigateur du PC (Edge, Chrome…) sert d'aperçu avant impression et de créateur de PDF."""
import datetime
import os
import tempfile
import webbrowser
from html import escape as esc

from db import GENRES_DEPOT, date_fr, fmt, fmt_qte

VERSION = "1.1.0"

CSS = """
@page { size: A4 %(orientation)s; margin: 12mm 10mm; }
* { box-sizing: border-box; }
body { font-family: "Segoe UI", Arial, sans-serif; color: #14302a; font-size: 11.5px; margin: 0; padding: 18px; background: #fff; }
.barre { position: fixed; top: 0; left: 0; right: 0; background: #04251e; color: #fff; padding: 8px 18px; display: flex;
         gap: 12px; align-items: center; font-size: 13px; z-index: 5; }
.barre button { background: #d9a73a; color: #04251e; border: 0; border-radius: 4px; padding: 7px 16px; font-weight: 700;
                cursor: pointer; font-size: 13px; }
.barre span { opacity: .8 }
.page { margin-top: 44px; }
header { display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 3px solid #d9a73a;
         padding-bottom: 10px; margin-bottom: 14px; gap: 20px; }
.ent-nom { font-size: 18px; font-weight: 800; color: #04251e; }
.ent-info { color: #35594b; line-height: 1.45; }
.doc { text-align: right; }
.doc-titre { font-size: 17px; font-weight: 800; color: #0b6b52; letter-spacing: .5px; }
.doc-num { font-size: 14px; font-weight: 700; margin-top: 2px; }
.doc-sous { color: #35594b; margin-top: 4px; line-height: 1.45; }
.annule { border: 3px solid #b00020; color: #b00020; font-weight: 800; padding: 6px 10px; margin: 0 0 12px;
          text-align: center; font-size: 14px; letter-spacing: 1px; }
.cadres { display: flex; gap: 12px; margin-bottom: 12px; }
.cadre { flex: 1; border: 1px solid #9cc2b4; border-radius: 4px; padding: 8px 10px; }
.cadre b { color: #0b6b52; display: block; font-size: 10px; text-transform: uppercase; letter-spacing: .6px; margin-bottom: 3px; }
table { width: 100%%; border-collapse: collapse; }
thead th { background: #0b6b52; color: #fff; padding: 6px 6px; text-align: left; font-weight: 700; font-size: 11px; }
tbody td { padding: 5px 6px; border-bottom: 1px solid #dcece5; vertical-align: top; }
tbody tr:nth-child(even) td { background: #f5faf8; }
tr.groupe td { background: #dcece5 !important; font-weight: 700; color: #04251e; }
tfoot td { padding: 6px; font-weight: 800; border-top: 2px solid #04251e; }
.d { text-align: right; white-space: nowrap; } .c { text-align: center; }
.rouge { color: #b00020; font-weight: 700; } .vert { color: #0b6b52; font-weight: 700; } .gris { color: #7a948b; }
.case { border: 1px solid #86b0a0; height: 20px; min-width: 70px; }
.note { margin-top: 10px; color: #35594b; }
.signatures { display: flex; gap: 16px; margin-top: 28px; }
.signatures div { flex: 1; border-top: 1px solid #14302a; padding-top: 4px; text-align: center; min-height: 60px; }
footer { margin-top: 18px; border-top: 1px solid #9cc2b4; padding-top: 6px; color: #56756a; font-size: 10px;
         display: flex; justify-content: space-between; }
.resume { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
.resume div { border: 1px solid #9cc2b4; border-radius: 4px; padding: 6px 10px; min-width: 120px; }
.resume b { display: block; font-size: 15px; color: #04251e; }
@media print { .barre { display: none; } .page { margin-top: 0; } body { padding: 0; }
               thead { display: table-header-group; } tr { page-break-inside: avoid; } }
"""


def _entete(entreprise):
    e = entreprise or {}
    infos = []
    if e.get("activite"):
        infos.append(esc(e["activite"]))
    if e.get("adresse"):
        infos.append(esc(e["adresse"]))
    contacts = " · ".join(esc(x) for x in (e.get("telephone"), e.get("email")) if x)
    if contacts:
        infos.append(contacts)
    ident = " · ".join(f"{k} : {esc(e[c])}" for k, c in (("IFU", "ifu"), ("RCCM", "rccm")) if e.get(c))
    if ident:
        infos.append(ident)
    return f'<div><div class="ent-nom">{esc(e.get("nom") or "Mon entreprise")}</div><div class="ent-info">{"<br>".join(infos)}</div></div>'


def page(titre, corps, entreprise, utilisateur="", numero="", sous_titre="", paysage=False):
    """Enveloppe commune : barre « Imprimer », en-tête de l'entreprise, titre du document, pied de page."""
    edite = datetime.datetime.now().strftime("%d/%m/%Y à %H:%M")
    pied = esc((entreprise or {}).get("pied_page") or "")
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>{esc(titre)} {esc(numero)}</title>
<style>{CSS % {"orientation": "landscape" if paysage else "portrait"}}</style></head><body>
<div class="barre"><button onclick="window.print()">🖨 Imprimer / Enregistrer en PDF</button>
<span>Astuce : dans la fenêtre d'impression, choisissez « Microsoft Print to PDF » pour obtenir un PDF.</span></div>
<div class="page"><header>{_entete(entreprise)}<div class="doc"><div class="doc-titre">{esc(titre)}</div>
{f'<div class="doc-num">{esc(numero)}</div>' if numero else ''}<div class="doc-sous">{sous_titre}</div></div></header>
{corps}
<footer><span>{pied}</span><span>Édité le {edite}{' par ' + esc(utilisateur) if utilisateur else ''} — NEXORA Gestion de stock</span></footer>
</div></body></html>"""


def ouvrir(nom, html):
    """Écrit le document dans le dossier temporaire et l'ouvre dans le navigateur. Retourne le chemin."""
    sur = "".join(c if c.isalnum() or c in "-_" else "_" for c in nom)[:80] or "document"
    chemin = os.path.join(tempfile.gettempdir(), f"NEXORA_{sur}.html")
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(html)
    webbrowser.open("file:///" + chemin.replace("\\", "/").lstrip("/"))
    return chemin


# --------------------------------------------------------------------- bons
def html_bon(bon, entreprise, devise="FCFA", utilisateur=""):
    voir_prix = bon.get("valeur") is not None
    genre = bon["genre"]
    multi = bool(bon.get("multi")) and genre in ("entree", "sortie")
    if multi:
        cadres = [f"<div class='cadre'><b>{'Pris dans' if genre == 'sortie' else 'Rangé dans'}</b>"
                  f"{esc(', '.join(bon['emplacements']))}</div>"]
    else:
        depart = (f"{bon['depot']} ({bon['depot_code']})" if genre == "transfert"
                  else bon["lignes"][0]["depot_ligne_nom"] if bon.get("lignes") else bon["depot"])
        cadres = [f"<div class='cadre'><b>{'Départ' if genre == 'transfert' else 'Emplacement'}</b>{esc(depart)}</div>"]
    if genre == "transfert":
        cadres.append(f"<div class='cadre'><b>Arrivée</b>{esc(bon['depot_dest'] or '')} ({esc(bon['depot_dest_code'] or '')})</div>")
    if bon.get("fournisseur"):
        cadres.append(f"<div class='cadre'><b>Fournisseur</b>{esc(bon['fournisseur'])}"
                      f"{'<br>' + esc(bon['fournisseur_tel']) if bon.get('fournisseur_tel') else ''}</div>")
    if bon.get("tiers"):
        cadres.append(f"<div class='cadre'><b>{'Client / chantier' if genre == 'sortie' else 'Provenance'}</b>{esc(bon['tiers'])}</div>")
    if bon.get("reference_externe"):
        cadres.append(f"<div class='cadre'><b>Pièce jointe (BL, facture…)</b>{esc(bon['reference_externe'])}</div>")
    entetes = "<th>N°</th><th>Référence</th><th>Désignation</th>"
    if multi:
        entetes += f"<th>{'Pris dans' if genre == 'sortie' else 'Rangé dans'}</th>"
    entetes += "<th class='d'>Quantité</th><th>Unité</th>"
    if voir_prix:
        entetes += f"<th class='d'>{'Prix unitaire' if genre == 'entree' else 'Coût unitaire'}</th><th class='d'>Montant ({esc(devise)})</th>"
    lignes, total_q = [], 0
    for i, l in enumerate(bon["lignes"], start=1):
        des = esc(l["designation"]) + (f" <span class='gris'>{esc(l['dimension'])}</span>" if l.get("dimension") else "")
        q = l["quantite"]
        total_q += q
        cl = " class='d rouge'" if q < 0 else " class='d'"
        ligne = f"<tr><td>{i}</td><td>{esc(l['reference'])}</td><td>{des}</td>"
        if multi:
            ligne += f"<td><b>{esc(l['depot_ligne_nom'])}</b></td>"
        ligne += f"<td{cl}>{fmt_qte(q)}</td><td>{esc(l['unite'])}</td>"
        if voir_prix:
            ligne += f"<td class='d'>{fmt(l['prix_unitaire'])}</td><td class='d'>{fmt(l['montant'])}</td>"
        lignes.append(ligne + "</tr>")
    pied = f"<tfoot><tr><td colspan='{4 if multi else 3}'>{len(bon['lignes'])} ligne(s)</td><td class='d'></td><td></td>"
    pied += f"<td></td><td class='d'>{fmt(bon['valeur'])}</td></tr></tfoot>" if voir_prix else "</tr></tfoot>"
    if genre == "transfert":
        signatures = ["Remis par (départ)", "Transporté par", "Reçu par (arrivée)"]
    elif genre == "entree":
        signatures = ["Livré par", "Réceptionné par", "Visa du responsable"]
    elif genre == "sortie":
        signatures = ["Établi par", "Remis par (magasin)", "Reçu par (client)"]
    else:
        signatures = ["Établi par", "Visa du responsable"]
    annule = ""
    if bon.get("annule"):
        annule = (f"<div class='annule'>BON ANNULÉ le {esc(date_fr(bon['annule_le']))} par {esc(bon['annule_par'])} — "
                  f"motif : {esc(bon['motif_annulation'])}</div>")
    corps = f"""{annule}<div class="cadres">{''.join(cadres)}</div>
<table><thead><tr>{entetes}</tr></thead><tbody>{''.join(lignes)}</tbody>{pied}</table>
{f"<p class='note'><b>Note :</b> {esc(bon['note'])}</p>" if bon.get('note') else ''}
<div class="signatures">{''.join(f'<div>{s}</div>' for s in signatures)}</div>"""
    sous = f"{esc(bon['motif_libelle'])}<br>Date : <b>{date_fr(bon['date'])}</b> · Saisi par {esc(bon['utilisateur'] or '—')}"
    return page(bon["titre"], corps, entreprise, utilisateur, numero=bon["numero"], sous_titre=sous)


# --------------------------------------------------------------------- espace NEXORA : fiche d'intervention
def html_fiche_intervention(donnees):
    """Fiche d'intervention de maintenance, à laisser au client (deux signatures). donnees : Base.admin_intervention()."""
    m, ent = donnees["intervention"], donnees["entreprise"]
    actions = "<br>".join(esc(l) for l in (m.get("actions") or "").splitlines())
    lignes = [("Client", esc(ent.get("nom") or "")), ("Logiciel", f"NEXORA Gestion de stock — version {esc(donnees.get('version', ''))}"),
              ("Licence", f"{esc(donnees.get('licence', ''))} — code du PC {esc(donnees.get('code_pc', ''))}"),
              ("Date", date_fr(m["date"])), ("Nature", esc(m.get("nature", ""))), ("Intervenant", esc(m.get("intervenant", ""))),
              ("Travaux effectués", actions), ("Prochaine visite", date_fr(m["prochaine"]) if m.get("prochaine") else "—")]
    corps = ("<table><tbody>" + "".join(f"<tr><td style='width:28%'><b>{t}</b></td><td>{v}</td></tr>" for t, v in lignes) +
             "</tbody></table><div class='signatures'><div>Pour le client (nom, signature)</div>"
             "<div>Pour NEXORA (nom, signature)</div></div>")
    return page("FICHE D'INTERVENTION NEXORA", corps, ent, numero=f"N° {m['id']}", sous_titre="Maintenance du logiciel")


# --------------------------------------------------------------------- tableaux génériques
def html_tableau(titre, colonnes, lignes, entreprise, utilisateur="", sous_titre="", totaux=None, resume=None,
                 paysage=False, note=""):
    """colonnes : [(libellé, 'g' | 'd' | 'c')] ; lignes : [[valeurs déjà formatées]] ou ('groupe', libellé) pour un
    intertitre ; totaux : [valeurs] (même nombre de colonnes) ; resume : [(libellé, valeur)] affichés en cartouches."""
    classes = {"g": "", "d": " class='d'", "c": " class='c'"}
    th = "".join(f"<th{classes[a]}>{esc(l)}</th>" for l, a in colonnes)
    corps_lignes = []
    for l in lignes:
        if isinstance(l, tuple) and l and l[0] == "groupe":
            corps_lignes.append(f"<tr class='groupe'><td colspan='{len(colonnes)}'>{esc(l[1])}</td></tr>")
            continue
        cellules = []
        for (lib, a), v in zip(colonnes, l):
            if isinstance(v, tuple):  # (texte, classe css)
                cellules.append(f"<td class='{'d ' if a == 'd' else ''}{v[1]}'>{esc(str(v[0]))}</td>")
            else:
                cellules.append(f"<td{classes[a]}>{esc('' if v is None else str(v))}</td>")
        corps_lignes.append("<tr>" + "".join(cellules) + "</tr>")
    if not lignes:
        corps_lignes.append(f"<tr><td colspan='{len(colonnes)}' class='c gris'>Aucune ligne.</td></tr>")
    pied = ""
    if totaux:
        pied = "<tfoot><tr>" + "".join(f"<td{classes[a]}>{esc('' if v is None else str(v))}</td>" for (l, a), v in zip(colonnes, totaux)) + "</tr></tfoot>"
    bloc_resume = ""
    if resume:
        bloc_resume = "<div class='resume'>" + "".join(f"<div>{esc(l)}<b>{esc(str(v))}</b></div>" for l, v in resume) + "</div>"
    corps = f"{bloc_resume}<table><thead><tr>{th}</tr></thead><tbody>{''.join(corps_lignes)}</tbody>{pied}</table>"
    if note:
        corps += f"<p class='note'>{esc(note)}</p>"
    return page(titre, corps, entreprise, utilisateur, sous_titre=sous_titre, paysage=paysage)


def html_fiche_comptage(inv, lignes, entreprise, utilisateur=""):
    """Fiche de comptage à l'aveugle (sans la quantité théorique), groupée par famille, avec une case à remplir."""
    colonnes = [("Référence", "g"), ("Désignation", "g"), ("Dimension", "g"), ("Unité", "c"), ("Quantité comptée", "c"), ("Observations", "g")]
    th = "".join(f"<th{' class=c' if a == 'c' else ''}>{l}</th>" for l, a in colonnes)
    corps, famille = [], None
    for l in sorted(lignes, key=lambda x: ((x.get("famille") or "~"), x["designation"].lower())):
        if l.get("famille", "") != famille:
            famille = l.get("famille", "")
            corps.append(f"<tr class='groupe'><td colspan='6'>{esc(famille or 'Sans famille')}</td></tr>")
        deja = fmt_qte(l["compte"]) if l.get("compte") is not None else ""
        corps.append(f"<tr><td>{esc(l['reference'])}</td><td>{esc(l['designation'])}</td><td>{esc(l.get('dimension') or '')}</td>"
                     f"<td class='c'>{esc(l['unite'])}</td><td class='c'><div class='case'>{deja}</div></td><td class='case'></td></tr>")
    sous = (f"Emplacement : <b>{esc(inv['depot'])}</b>{' · Famille : ' + esc(inv['famille']) if inv.get('famille') else ''}"
            f"<br>Ouvert le {date_fr(inv['date'])} par {esc(inv['utilisateur'])} · {len(lignes)} article(s)")
    html = f"""<table><thead><tr>{th}</tr></thead><tbody>{''.join(corps)}</tbody></table>
<p class="note">Comptez ce qui se trouve physiquement dans l'emplacement, article par article, puis reportez les quantités dans
NEXORA Stock (Inventaires → Saisir le comptage). Une case vide = article non compté.</p>
<div class="signatures"><div>Compté par</div><div>Contrôlé par</div><div>Date et heure</div></div>"""
    return page("FICHE DE COMPTAGE", html, entreprise, utilisateur, numero=inv["numero"], sous_titre=sous)


def libelle_depot(d):
    return f"{d['nom']} ({GENRES_DEPOT.get(d['genre'], '')})"
