"""Lecture et écriture de fichiers Excel (.xlsx) et CSV — bibliothèque standard uniquement (zipfile + XML).

- lire_tableau(chemin) : lit la 1re feuille d'un .xlsx, ou un .csv / .txt (encodage et séparateur détectés).
- reconnaitre(table, correspondance) : trouve la ligne d'en-tête (même sous un titre) et les colonnes par leur nom,
  sans se soucier des majuscules, des accents ni de la ponctuation.
- lire_liste_texte(texte) : une « simple liste » collée (un article par ligne, quantité facultative en fin de ligne).
- ecrire_xlsx(chemin, feuilles) : écrit un vrai fichier Excel (en-tête en gras, filtres, volets figés, nombres).
"""
import csv
import io
import re
import unicodedata
import zipfile
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

VERSION = "1.1.0"

# --------------------------------------------------------------------- correspondances de colonnes
MAP_ARTICLES = {
    "reference": "reference", "ref": "reference", "code": "reference", "code_article": "reference", "code_produit": "reference",
    "reference_article": "reference", "codification": "reference", "code_interne": "reference",
    "designation": "designation", "nom": "designation", "produit": "designation", "libelle": "designation",
    "article": "designation", "description": "designation", "nom_du_produit": "designation", "intitule": "designation",
    "designation_article": "designation", "nom_article": "designation", "articles": "designation", "produits": "designation",
    "famille": "famille", "categorie": "famille", "rayon": "famille", "groupe": "famille", "type": "famille", "gamme": "famille",
    "sous_famille": "sous_famille", "sous_categorie": "sous_famille", "sousfamille": "sous_famille",
    "marque": "marque", "fabricant": "marque",
    "dimension": "dimension", "dimensions": "dimension", "diametre": "dimension", "taille": "dimension", "format": "dimension",
    "calibre": "dimension", "mesure": "dimension", "epaisseur": "dimension", "section": "dimension", "longueur": "dimension",
    "unite": "unite", "u": "unite", "unite_de_mesure": "unite", "um": "unite", "unite_de_vente": "unite", "unites": "unite",
    "conditionnement": "colis_qte", "colisage": "colis_qte", "qte_par_carton": "colis_qte", "par_carton": "colis_qte",
    "nb_par_colis": "colis_qte", "qte_par_colis": "colis_qte", "quantite_par_carton": "colis_qte",
    "type_de_colis": "colis_nom", "colis": "colis_nom", "emballage": "colis_nom",
    "code_barres": "code_barres", "code_barre": "code_barres", "codebarre": "code_barres", "ean": "code_barres",
    "gencod": "code_barres", "ean13": "code_barres",
    "seuil": "seuil", "seuil_alerte": "seuil", "seuil_d_alerte": "seuil", "stock_minimum": "seuil", "minimum": "seuil",
    "stock_mini": "seuil", "stock_min": "seuil", "alerte": "seuil", "mini": "seuil", "stock_de_securite": "seuil",
    "prix_achat": "prix_achat", "prix_d_achat": "prix_achat", "pa": "prix_achat", "pu_achat": "prix_achat", "cout": "prix_achat",
    "prix_de_revient": "prix_achat", "prix_achat_unitaire": "prix_achat", "p_achat": "prix_achat", "achat": "prix_achat",
    "cout_unitaire": "prix_achat", "prix_achat_ht": "prix_achat",
    "prix_vente": "prix_vente", "prix_de_vente": "prix_vente", "pv": "prix_vente", "pu_vente": "prix_vente", "prix": "prix_vente",
    "prix_unitaire": "prix_vente", "pu": "prix_vente", "p_vente": "prix_vente", "vente": "prix_vente", "prix_vente_ttc": "prix_vente",
    "prix_ttc": "prix_vente", "prix_de_vente_ttc": "prix_vente",
    "fournisseur": "fournisseur", "fournisseurs": "fournisseur", "fourn": "fournisseur", "fournisseur_principal": "fournisseur",
    "stock": "stock", "quantite": "stock", "qte": "stock", "qte_stock": "stock", "stock_initial": "stock",
    "quantite_en_stock": "stock", "stock_actuel": "stock", "qte_en_stock": "stock", "quantites": "stock", "qty": "stock",
    "stock_disponible": "stock", "en_stock": "stock",
    "note": "note", "observation": "note", "observations": "note", "remarque": "note", "commentaire": "note",
}
MAP_FOURNISSEURS = {
    "nom": "nom", "fournisseur": "nom", "raison_sociale": "nom", "societe": "nom", "entreprise": "nom", "designation": "nom",
    "telephone": "telephone", "tel": "telephone", "portable": "telephone", "contact": "telephone", "numero": "telephone",
    "cel": "telephone", "cellulaire": "telephone", "whatsapp": "telephone",
    "email": "email", "mail": "email", "courriel": "email", "e_mail": "email",
    "adresse": "adresse", "ville": "adresse", "localisation": "adresse", "quartier": "adresse",
    "ifu": "ifu", "note": "note", "observation": "note", "remarque": "note",
}
ENTETES_MODELE_ARTICLES = [
    ("Référence", "reference"), ("Désignation", "designation"), ("Famille", "famille"), ("Sous-famille", "sous_famille"),
    ("Marque", "marque"), ("Dimension / diamètre", "dimension"), ("Unité", "unite"), ("Colis (carton, palette…)", "colis_nom"),
    ("Quantité par colis", "colis_qte"), ("Code-barres", "code_barres"), ("Stock minimum", "seuil"),
    ("Prix d'achat", "prix_achat"), ("Prix de vente", "prix_vente"), ("Fournisseur", "fournisseur"), ("Stock initial", "stock"),
]
COLONNES_MODELE_ARTICLES = [e for e, _ in ENTETES_MODELE_ARTICLES]
EXEMPLES_ARTICLES = [
    ["PVC-P-32", "Tube PVC pression", "Tuyauterie PVC", "Tubes PVC pression", "", "Ø 32 PN10", "barre", "", "", "", "20", "2500", "3000", "Grossiste Cotonou", "150"],
    ["CPVC-90-32", "Coude PVC 90°", "Tuyauterie PVC", "Raccords PVC", "", "Ø 32", "pièce", "carton", "50", "", "100", "150", "250", "Grossiste Cotonou", "800"],
    ["PEHD-25-100", "Rouleau PEHD", "Polyéthylène (PEHD)", "Rouleaux PEHD", "", "Ø 25 - 100 m", "rouleau", "", "", "", "5", "45000", "52000", "", "12"],
    ["CIM-CPJ45", "Ciment CPJ 45 (50 kg)", "Ciment et liants", "Ciment", "", "", "sac", "", "", "", "100", "4800", "5300", "", "400"],
    ["SABLE-LAG", "Sable lagunaire", "Agrégats", "Sable", "", "", "m3", "", "", "", "", "9000", "12000", "", "35,5"],
]
ENTETES_MODELE_FOURNISSEURS = [("Nom", "nom"), ("Téléphone", "telephone"), ("E-mail", "email"), ("Adresse", "adresse"),
                               ("IFU", "ifu"), ("Note", "note")]
COLONNES_MODELE_FOURNISSEURS = [e for e, _ in ENTETES_MODELE_FOURNISSEURS]
EXEMPLES_FOURNISSEURS = [["Grossiste Cotonou", "+229 01 97 00 00 00", "", "Dantokpa, Cotonou", "", ""]]


def _completer_correspondances():
    """Les en-têtes des modèles et les noms internes sont toujours reconnus."""
    for entetes, carte in ((ENTETES_MODELE_ARTICLES, MAP_ARTICLES), (ENTETES_MODELE_FOURNISSEURS, MAP_FOURNISSEURS)):
        for libelle, cle in entetes:
            carte[cle_colonne(libelle)] = cle
            carte[cle] = cle


def sans_accents(texte):
    return "".join(c for c in unicodedata.normalize("NFD", str(texte or "").lower()) if unicodedata.category(c) != "Mn")


def cle_colonne(entete):
    """« Prix de vente (FCFA) » -> « prix_de_vente_fcfa » ; « Désignation » -> « designation »."""
    t = sans_accents(entete).strip().replace("°", " ").replace("'", " ")
    return "_".join(p for p in "".join(c if c.isalnum() else " " for c in t).split())


def _correspondre(entete, correspondance):
    cle = cle_colonne(entete)
    if not cle:
        return None
    if cle in correspondance:
        return correspondance[cle]
    for suffixe in ("_fcfa", "_cfa", "_f", "_xof", "_unitaire", "_u", "_ht"):  # « Prix d'achat FCFA », « PU HT »
        if cle.endswith(suffixe) and cle[: -len(suffixe)] in correspondance:
            return correspondance[cle[: -len(suffixe)]]
    return None


# --------------------------------------------------------------------- lecture
def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _col_index(ref):
    lettres = "".join(c for c in ref if c.isalpha())
    n = 0
    for c in lettres.upper():
        n = n * 26 + (ord(c) - 64)
    return n - 1


def _texte_nombre(v):
    """Valeur numérique d'une cellule (« 1500 », « 35.5 », « 1.2E3 ») -> texte simple (« 1500 », « 35.5 », « 1200 »)."""
    try:
        f = float(v)
    except ValueError:
        return v
    if f == int(f) and abs(f) < 1e15:
        return str(int(f))
    return format(round(f, 6), ".10g")


def lire_xlsx(chemin):
    """Retourne la 1re feuille d'un classeur .xlsx sous forme de liste de lignes (listes de textes)."""
    try:
        z = zipfile.ZipFile(chemin)
    except zipfile.BadZipFile:
        raise ValueError("ce fichier n'est pas un classeur Excel .xlsx valide") from None
    with z:
        noms = set(z.namelist())
        partages = []
        if "xl/sharedStrings.xml" in noms:
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")):
                if _local(si.tag) == "si":
                    partages.append("".join(t.text or "" for t in si.iter() if _local(t.tag) == "t"))
        feuille = None
        if "xl/workbook.xml" in noms and "xl/_rels/workbook.xml.rels" in noms:
            wb = ET.fromstring(z.read("xl/workbook.xml"))
            rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
            for el in wb.iter():
                if _local(el.tag) == "sheet":
                    rid = next((v for k, v in el.attrib.items() if _local(k) == "id"), None)
                    cible = rels.get(rid)
                    if cible:
                        cible = cible.lstrip("/")
                        feuille = cible if cible.startswith("xl/") else "xl/" + cible
                    break
        if not feuille or feuille not in noms:
            feuilles = sorted(n for n in noms if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"))
            if not feuilles:
                raise ValueError("aucune feuille trouvée dans le classeur")
            feuille = feuilles[0]
        lignes = []
        for row in ET.fromstring(z.read(feuille)).iter():
            if _local(row.tag) != "row":
                continue
            cellules = {}
            suivant = 0
            for c in row:
                if _local(c.tag) != "c":
                    continue
                ref = c.get("r")
                i = _col_index(ref) if ref else suivant
                suivant = i + 1
                t = c.get("t", "n")
                v = None
                for enfant in c:
                    nom = _local(enfant.tag)
                    if nom == "v":
                        v = enfant.text or ""
                    elif nom == "is":
                        v = "".join(x.text or "" for x in enfant.iter() if _local(x.tag) == "t")
                if v is None:
                    continue
                if t == "s":
                    try:
                        v = partages[int(v)]
                    except (ValueError, IndexError):
                        v = ""
                elif t == "b":
                    v = "VRAI" if v == "1" else "FAUX"
                elif t in ("n", "") and v:
                    v = _texte_nombre(v)
                cellules[i] = str(v).strip()
            if cellules:
                largeur = max(cellules) + 1
                lignes.append([cellules.get(i, "") for i in range(largeur)])
            else:
                lignes.append([])
        return lignes


def lire_csv(chemin):
    texte = None
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            with open(chemin, encoding=enc) as f:
                texte = f.read()
            break
        except UnicodeDecodeError:
            continue
    if texte is None:
        raise ValueError("fichier illisible")
    lignes = [l for l in texte.splitlines() if l.strip()]
    if not lignes:
        raise ValueError("fichier vide")
    premiere = max(lignes[:5], key=lambda l: max(l.count(c) for c in ";,\t"))
    sep = max((";", "\t", ","), key=lambda c: premiere.count(c))
    if premiere.count(sep) == 0:
        sep = ";"
    return [[c.strip() for c in r] for r in csv.reader(io.StringIO(texte), delimiter=sep)]


def lire_tableau(chemin):
    """Lit un .xlsx, .csv ou .txt. Lève ValueError avec un message clair sinon."""
    bas = chemin.lower()
    if bas.endswith(".xls"):
        raise ValueError("ancien format Excel (.xls) : dans Excel, faites « Enregistrer sous » → « Classeur Excel (.xlsx) »")
    if bas.endswith((".xlsx", ".xlsm")):
        return lire_xlsx(chemin)
    if bas.endswith(".ods"):
        raise ValueError("format OpenOffice/LibreOffice (.ods) : enregistrez le fichier au format .xlsx")
    with open(chemin, "rb") as f:
        debut = f.read(4)
    if debut == b"PK\x03\x04":  # un .xlsx renommé
        return lire_xlsx(chemin)
    if debut[:4] == b"\xd0\xcf\x11\xe0":
        raise ValueError("ancien format Excel (.xls) : dans Excel, faites « Enregistrer sous » → « Classeur Excel (.xlsx) »")
    return lire_csv(chemin)


def reconnaitre(table, correspondance, extra=None):
    """Trouve l'en-tête (dans les 15 premières lignes : celle qui reconnaît le plus de colonnes) et retourne
    (lignes, colonnes) : lignes = [{clé: valeur}], colonnes = {clé: entête d'origine}.
    extra : {clé_colonne: clé} supplémentaires (ex. les noms des magasins et dépôts pour les quantités par emplacement)."""
    corr = dict(correspondance)
    for k, v in (extra or {}).items():
        corr[cle_colonne(k)] = v
    meilleure, idx, cles = 0, None, None
    for i, ligne in enumerate(table[:15]):
        trouvees = [_correspondre(c, corr) for c in ligne]
        n = len({t for t in trouvees if t})
        if n > meilleure:
            meilleure, idx, cles = n, i, trouvees
    if idx is None:
        raise ValueError("aucune colonne reconnue dans l'en-tête : utilisez le bouton « Modèle » pour voir les noms de colonnes attendus")
    vus, colonnes = set(), {}
    for j, cle in enumerate(cles):  # une colonne reconnue deux fois : on garde la première
        if cle in vus:
            cles[j] = None
        elif cle:
            vus.add(cle)
            colonnes[cle] = table[idx][j]
    res = []
    for ligne in table[idx + 1:]:
        d = {}
        for j, cle in enumerate(cles):
            if cle and j < len(ligne) and str(ligne[j]).strip():
                d[cle] = str(ligne[j]).strip()
        if d:
            res.append(d)
    return res, colonnes, idx + 1


def lire_liste_texte(texte):
    """« Simple liste » collée ou tapée : un article par ligne. Une quantité peut terminer la ligne, séparée par une
    tabulation, un point-virgule ou « : » (« Ciment CPJ 45 ; 200 », « Coude PVC 32	150 »). Une puce ou un numéro en début
    de ligne est ignoré. Retourne [{designation, stock?}]."""
    res = []
    for brute in (texte or "").splitlines():
        l = brute.strip()
        if not l:
            continue
        l = re.sub(r"^(\d+\s*[\).\-]\s+|[-•*]\s+)", "", l)  # « 1) », « 2. », « - », « • »
        quantite = None
        for sep in ("\t", ";", ":"):
            if sep in l:
                avant, _, apres = l.rpartition(sep)
                if re.fullmatch(r"\s*\d[\d\s]*([.,]\d+)?\s*", apres):
                    l, quantite = avant.strip(), apres.strip()
                break
        if l:
            d = {"designation": l}
            if quantite:
                d["stock"] = quantite
            res.append(d)
    return res


# --------------------------------------------------------------------- écriture .xlsx
_INVALIDES = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _nom_col(i):
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<numFmts count="2"><numFmt numFmtId="164" formatCode="#,##0"/><numFmt numFmtId="165" formatCode="#,##0.###"/></numFmts>
<fonts count="4"><font><sz val="10"/><name val="Arial"/></font><font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Arial"/></font>
<font><b/><sz val="14"/><color rgb="FF04251E"/><name val="Arial"/></font><font><i/><sz val="9"/><color rgb="FF56756A"/><name val="Arial"/></font></fonts>
<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FF0B6B52"/><bgColor indexed="64"/></patternFill></fill></fills>
<borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border>
<border><left/><right/><top/><bottom style="thin"><color rgb="FF9CC2B4"/></bottom><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="8">
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"><alignment wrapText="1" vertical="center"/></xf>
<xf numFmtId="164" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/>
<xf numFmtId="165" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/>
<xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1"/>
<xf numFmtId="0" fontId="3" fillId="0" borderId="0" xfId="0" applyFont="1"/>
<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1"/>
<xf numFmtId="49" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
</cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>"""


def _cellule(ref, valeur, quantite=False):
    """Une cellule : texte (chaîne en ligne) ou nombre (séparateur de milliers ; décimales pour une quantité à virgule)."""
    if valeur is None or valeur == "":
        return f'<c r="{ref}" s="6"/>'
    if isinstance(valeur, bool):
        valeur = "Oui" if valeur else "Non"
    if isinstance(valeur, (int, float)):
        if isinstance(valeur, float):
            if valeur != valeur or valeur in (float("inf"), float("-inf")):
                return f'<c r="{ref}" s="6"/>'
            v = round(valeur, 6)
            entier = v == int(v)
            texte = str(int(v)) if entier else format(v, ".12g")
        else:
            entier, texte = True, str(valeur)
        style = 3 if (quantite and not entier) else 2
        return f'<c r="{ref}" s="{style}"><v>{texte}</v></c>'
    texte = escape(_INVALIDES.sub("", str(valeur)))
    espace = ' xml:space="preserve"' if texte != texte.strip() else ""
    return f'<c r="{ref}" t="inlineStr" s="6"><is><t{espace}>{texte}</t></is></c>'


def _feuille_xml(entetes, lignes, titres=(), formats=None, largeurs_min=None, colonnes_texte=()):
    """formats : {index de colonne: 'montant' | 'quantite' | 'texte'} (montant par défaut pour les nombres).
    largeurs_min : largeurs minimales des colonnes (en caractères), pour une feuille vide à remplir.
    colonnes_texte : colonnes au format Texte dans Excel (ce qu'on y tape reste tel quel : IFU, téléphone 01…, 3/4)."""
    formats = formats or {}
    xml = []
    n = 0
    for i, t in enumerate(titres):
        n += 1
        style = 4 if i == 0 else 5
        xml.append(f'<row r="{n}"><c r="A{n}" t="inlineStr" s="{style}"><is><t>{escape(_INVALIDES.sub("", str(t)))}</t></is></c></row>')
    if titres:
        n += 1
        xml.append(f'<row r="{n}"/>')
    n += 1
    ligne_entete = n
    xml.append(f'<row r="{n}" ht="30" customHeight="1">' + "".join(
        f'<c r="{_nom_col(j)}{n}" t="inlineStr" s="1"><is><t>{escape(str(e))}</t></is></c>' for j, e in enumerate(entetes)) + "</row>")
    largeurs = [max(8, min(60, len(str(e)) + 2)) for e in entetes]
    for j, w in enumerate(largeurs_min or ()):
        if j < len(largeurs):
            largeurs[j] = max(largeurs[j], w)
    for ligne in lignes:
        n += 1
        cells = []
        for j, v in enumerate(ligne):
            fmt = formats.get(j, "montant")
            if fmt == "texte" and v is not None:
                v = str(v)
            cells.append(_cellule(f"{_nom_col(j)}{n}", v, quantite=(fmt == "quantite")))
            if j < len(largeurs):
                largeurs[j] = max(largeurs[j], min(60, len(str(v if v is not None else "")) + 2))
        xml.append(f'<row r="{n}">' + "".join(cells) + "</row>")
    derniere_col = _nom_col(max(len(entetes) - 1, 0))
    cols = "".join(f'<col min="{j + 1}" max="{j + 1}" width="{w}" customWidth="1"' + (' style="7"' if j in colonnes_texte else '') + '/>'
                   for j, w in enumerate(largeurs))
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheetViews><sheetView workbookViewId="0"><pane ySplit="{ligne_entete}" topLeftCell="A{ligne_entete + 1}" '
        'activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
        f'<cols>{cols}</cols><sheetData>{"".join(xml)}</sheetData>'
        f'<autoFilter ref="A{ligne_entete}:{derniere_col}{max(n, ligne_entete)}"/>'
        '<pageMargins left="0.4" right="0.4" top="0.5" bottom="0.5" header="0.3" footer="0.3"/>'
        '<pageSetup orientation="landscape" fitToWidth="1" fitToHeight="0"/></worksheet>'
    ), ligne_entete, n, derniere_col


def _nom_feuille(nom, deja):
    nom = re.sub(r"[\[\]\*\?/\\:]", " ", str(nom or "Feuille")).strip()[:31] or "Feuille"
    base, i = nom, 2
    while nom.lower() in deja:
        suffixe = f" ({i})"
        nom = base[: 31 - len(suffixe)] + suffixe
        i += 1
    deja.add(nom.lower())
    return nom


def ecrire_xlsx(chemin, feuilles):
    """feuilles : [{"nom", "entetes", "lignes", "titres" (facultatif), "formats" (facultatif)}]."""
    if isinstance(feuilles, dict):
        feuilles = [feuilles]
    deja, noms, xmls, filtres = set(), [], [], []
    for i, f in enumerate(feuilles):
        nom = _nom_feuille(f.get("nom", f"Feuille {i + 1}"), deja)
        xml, entete, fin, derniere = _feuille_xml(f["entetes"], f["lignes"], f.get("titres", ()), f.get("formats"), f.get("largeurs"), f.get("colonnes_texte", ()))
        noms.append(nom)
        xmls.append(xml)
        filtres.append((i, f"'{nom.replace(chr(39), chr(39) * 2)}'!$A${entete}:${derniere}${max(fin, entete)}"))  # « ' » doublée
    types = "".join(f'<Override PartName="/xl/worksheets/sheet{i + 1}.xml" '
                    'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(len(xmls)))
    contenu = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        f'{types}</Types>',
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>',
        "xl/workbook.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
        + "".join(f'<sheet name="{escape(n, {chr(34): "&quot;"})}" sheetId="{i + 1}" r:id="rId{i + 1}"/>' for i, n in enumerate(noms))
        + '</sheets><definedNames>'
        + "".join(f'<definedName name="_xlnm._FilterDatabase" localSheetId="{i}" hidden="1">{escape(ref)}</definedName>' for i, ref in filtres)
        + '</definedNames></workbook>',
        "xl/_rels/workbook.xml.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(f'<Relationship Id="rId{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                  f'Target="worksheets/sheet{i + 1}.xml"/>' for i in range(len(xmls)))
        + f'<Relationship Id="rId{len(xmls) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        '</Relationships>',
        "xl/styles.xml": STYLES,
    }
    for i, xml in enumerate(xmls):
        contenu[f"xl/worksheets/sheet{i + 1}.xml"] = xml
    with zipfile.ZipFile(chemin, "w", zipfile.ZIP_DEFLATED) as z:
        for nom, data in contenu.items():
            z.writestr(nom, data)
    return chemin


# Mode d'emploi des modèles : (colonne, obligatoire, ce qu'il faut écrire, exemple)
AIDE_ARTICLES = [
    ("Référence", "Non", "Votre code article. Laissée vide, le logiciel en crée une (ART-00001…).", "PVC-P-32"),
    ("Désignation", "OUI", "Le nom de l'article.", "Tube PVC pression"),
    ("Famille", "Non", "Le rayon ou la catégorie. Créée si elle n'existe pas encore.", "Tuyauterie PVC"),
    ("Sous-famille", "Non", "Une subdivision de la famille.", "Tubes PVC pression"),
    ("Marque", "Non", "La marque ou le fabricant.", ""),
    ("Dimension / diamètre", "Non", "Taille, diamètre, longueur, épaisseur…", "Ø 32 PN10"),
    ("Unité", "Non", "Comment l'article se compte : pièce, barre, rouleau, sac, m3, kg, litre… Vide = pièce.", "barre"),
    ("Colis (carton, palette…)", "Non", "Le conditionnement, si l'article se vend aussi par colis.", "carton"),
    ("Quantité par colis", "Non", "Combien d'unités dans un colis (nombre entier).", "50"),
    ("Code-barres", "Non", "Pour la douchette (lecteur de code-barres).", ""),
    ("Stock minimum", "Non", "En dessous de ce nombre, l'article passe en alerte.", "20"),
    ("Prix d'achat", "Non", "Prix d'achat d'UNE unité, en FCFA, chiffres seuls.", "2500"),
    ("Prix de vente", "Non", "Prix de vente d'UNE unité, en FCFA, chiffres seuls.", "3000"),
    ("Fournisseur", "Non", "Le fournisseur habituel. Créé s'il n'existe pas encore.", "Grossiste Cotonou"),
    ("Stock initial", "Non", "La quantité en stock aujourd'hui. À l'import, vous choisissez le magasin ou dépôt qui la reçoit.", "150"),
]
CONSIGNES_ARTICLES = [
    "Remplissez la feuille « Articles » : une ligne par article, sans ligne vide au-dessus.",
    "Ne modifiez pas les titres de la 1re ligne. Les colonnes inutiles peuvent rester vides.",
    "Stock réparti entre plusieurs magasins et dépôts : à la place de « Stock initial », ajoutez une colonne par "
    "emplacement, avec son code comme titre (M1, M2, D1…) ou son nom.",
    "Puis, dans NEXORA Stock : Articles et stock › Excel › Importer un fichier Excel…",
    "La feuille « Exemples » montre des lignes déjà remplies : elle n'est jamais importée.",
]
AIDE_FOURNISSEURS = [
    ("Nom", "OUI", "Le nom du fournisseur ou de la société.", "Grossiste Cotonou"),
    ("Téléphone", "Non", "Un ou plusieurs numéros.", "+229 01 97 00 00 00"),
    ("E-mail", "Non", "", ""),
    ("Adresse", "Non", "Ville, quartier…", "Dantokpa, Cotonou"),
    ("IFU", "Non", "Numéro d'identifiant fiscal.", ""),
    ("Note", "Non", "Toute remarque utile.", ""),
]
CONSIGNES_FOURNISSEURS = [
    "Remplissez la feuille « Fournisseurs » : une ligne par fournisseur, sans ligne vide au-dessus.",
    "Ne modifiez pas les titres de la 1re ligne. Un nom déjà enregistré est ignoré.",
    "Puis, dans NEXORA Stock : Fournisseurs › Importer Excel.",
]


def ecrire_modele(chemin, genre):
    """Modèle d'import à remplir dans Excel (.xlsx). La 1re feuille, celle qui est importée, est VIDE : les exemples sont
    sur une feuille à part (jamais importée), avec le mode d'emploi. En .csv : l'en-tête seul."""
    if genre == "fournisseur":
        nom, entetes, exemples, aide, consignes = ("Fournisseurs", COLONNES_MODELE_FOURNISSEURS, EXEMPLES_FOURNISSEURS,
                                                   AIDE_FOURNISSEURS, CONSIGNES_FOURNISSEURS)
        largeurs, en_texte = [28, 22, 26, 26, 16, 30], (1, 4)  # téléphone, IFU
    else:
        nom, entetes, exemples, aide, consignes = ("Articles", COLONNES_MODELE_ARTICLES, EXEMPLES_ARTICLES,
                                                   AIDE_ARTICLES, CONSIGNES_ARTICLES)
        largeurs, en_texte = [14, 34, 20, 20, 12, 18, 10, 14, 10, 16, 10, 12, 12, 20, 12], (0, 5, 9)  # référence, dimension, code-barres
    if chemin.lower().endswith(".csv"):
        with open(chemin, "w", encoding="utf-8-sig", newline="") as f:
            csv.writer(f, delimiter=";").writerow(entetes)
        return chemin
    texte = {j: "texte" for j in range(len(entetes))}
    return ecrire_xlsx(chemin, [
        {"nom": nom, "entetes": entetes, "lignes": [], "formats": texte, "largeurs": largeurs, "colonnes_texte": en_texte},
        {"nom": "Mode d'emploi", "titres": [f"Comment remplir la feuille « {nom} »"] + consignes,
         "entetes": ["Colonne", "Obligatoire ?", "Ce qu'il faut écrire", "Exemple"], "lignes": [list(a) for a in aide],
         "formats": {j: "texte" for j in range(4)}},
        {"nom": "Exemples", "entetes": entetes, "lignes": exemples, "formats": texte},
    ])


_completer_correspondances()
