"""Captures d'écran du manuel d'utilisation, prises sur la base de DÉMONSTRATION (données fictives).
Sous Linux : xvfb-run -a -s "-screen 0 1600x900x24" python3 captures_manuel.py   (demande ImageMagick : import, convert)
Les images recadrées vont dans documentation/images/ ; ensuite : python3 fabriquer_manuels.py && node _pdf.js"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(ICI))
from tkinter import messagebox  # noqa: E402

messagebox.askyesno = lambda *a, **k: False
messagebox.showinfo = lambda *a, **k: None
erreurs = []
messagebox.showerror = lambda *a, **k: erreurs.append(a[1])
import webbrowser  # noqa: E402

webbrowser.open = lambda url, *a, **k: True
import app as appmod  # noqa: E402
import ecrans  # noqa: E402

IMAGES = os.path.join(ICI, "images")
BRUT = tempfile.mkdtemp(prefix="captures_")
# nom final -> (capture brute, recadrage "LxH+X+Y" ou None pour l'écran entier)
RECADRAGES = {
    "01_connexion": ("connexion", "1040x560+300+160"),
    "02_tableau_de_bord": ("tableau", None),
    "03_articles": ("articles", None),
    "04_fiche_article": ("fiche", "1196x500+196+110"),
    "05_saisie_bon": ("sortie", "1236x790+182+0"),
    "06_transferts": ("transferts", None),
    "09_comptage": ("comptage", "1195x750+200+50"),
    "10_alertes": ("alertes", None),
    "11_rapports": ("rapports", "860x400+240+86"),
    "13_utilisateurs": ("utilisateurs", "1600x370+0+0"),
    "14_sauvegardes": ("sauvegardes", "1370x280+230+90"),  # sans les chemins des dossiers
}

dossier = appmod.preparer_demo()
a = appmod.Application(dossier=dossier, demo=True, avec_licence=False)
a.report_callback_exception = lambda *e: erreurs.append(repr(e[1]))
a.geometry("1600x900+0+0")


def pomper(n=15):
    for _ in range(n):
        a.update()
        time.sleep(0.03)


def photo(nom):
    pomper(8)
    subprocess.run(["import", "-window", "root", os.path.join(BRUT, nom + ".png")], check=True)


pomper()
photo("connexion")
b = a.base
b.connecter("directeur", "demo2026")
a.interface()
pomper(20)
photo("tableau")
a.aller("articles")
pomper()
pvc = next(x["id"] for x in b.liste_articles("pvc pression 32"))
photo("articles")
f = ecrans.FicheArticle(a.ecran, pvc)
pomper(20)
photo("fiche")
f.destroy()
# bon de sortie pris dans plusieurs emplacements, liste « Pris dans » ouverte
dep = {d["code"]: d["id"] for d in b.liste_depots()}
a.nouveau_bon("sortie")
pomper()
s = [w for w in a.winfo_children() if isinstance(w, ecrans.SaisieBon)][0]
s.tiers.set("Chantier Résidence Les Palmiers")
for q, ou, n in (("ciment cpj", "D1", "40"), ("fer 10", "D3", "60"), ("pvc evacuation 100", "M1", "12"), ("coude 100", "M1", "24"),
                 ("colle 250", "M1", "6")):
    aid = next(x["id"] for x in b.liste_articles(q))
    s.selecteur.var.set(q)
    pomper(12)
    s.selecteur._choisir(aid)
    pomper(3)
    if b._stock_depot(aid, dep[ou]) < float(n):
        ou = max(dep, key=lambda c: b._stock_depot(aid, dep[c]))
    s.depot_ligne.choisir(dep[ou])
    s._maj_info()
    s.qte.set(n)
    s.ajouter()
    pomper(3)
aid = next(x["id"] for x in b.liste_articles("tube pvc pression 25"))
s.selecteur.var.set("pvc pression")
pomper(15)
s.selecteur._choisir(aid)
pomper(5)
s.depot_ligne.focus_set()
a.tk.call("ttk::combobox::Post", str(s.depot_ligne))
pomper(10)
photo("sortie")
a.tk.call("ttk::combobox::Unpost", str(s.depot_ligne))
pomper(3)
s.destroy()
a.aller("transferts")
pomper()
photo("transferts")
a.aller("inventaires")
pomper()
inv = next(i for i in b.liste_inventaires() if i["statut"] == "en_cours")
si = ecrans.SaisieInventaire(a.ecran, inv["id"])
pomper(15)
photo("comptage")
si.destroy()
for ecran in ("alertes", "rapports", "utilisateurs", "sauvegardes"):
    a.aller(ecran)
    pomper()
    photo(ecran)
a.quitter()

os.makedirs(IMAGES, exist_ok=True)
for nom, (brut, rognage) in RECADRAGES.items():
    cmd = ["convert", os.path.join(BRUT, brut + ".png")] + (["-crop", rognage, "+repage"] if rognage else []) + \
          ["-strip", os.path.join(IMAGES, nom + ".png")]
    subprocess.run(cmd, check=True)
shutil.rmtree(BRUT, ignore_errors=True)
print("erreurs :", erreurs or "aucune", "—", len(RECADRAGES), "images dans", IMAGES)
