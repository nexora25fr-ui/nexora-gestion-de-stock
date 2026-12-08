"""Générateur de QR code en Python pur (bibliothèque standard uniquement).

Mode « octets » (UTF-8), niveau de correction d'erreurs M, versions 1 à 20 (jusqu'à 666 octets).
Sert à imprimer le QR code renvoyé par e-MECeF sur les factures normalisées.
Sortie : matrice de booléens ou image SVG.
"""

NIVEAU_M_BITS = 0b00  # indicateur de niveau M dans les bits de format

# Octets de correction par bloc et nombre de blocs, niveau M, index = version (1 à 20).
_ECC_PAR_BLOC = [0, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22, 24, 24, 28, 28, 26, 26, 26]
_NB_BLOCS = [0, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9, 9, 10, 10, 11, 13, 14, 16]
VERSION_MAX = 20


def _modules_donnees_bruts(v):
    r = (16 * v + 128) * v + 64
    if v >= 2:
        n = v // 7 + 2
        r -= (25 * n - 10) * n - 55
        if v >= 7:
            r -= 36
    return r


def _octets_donnees(v):
    return _modules_donnees_bruts(v) // 8 - _ECC_PAR_BLOC[v] * _NB_BLOCS[v]


def capacite_octets(v):
    """Nombre maximal d'octets de texte pour la version v."""
    bits_compteur = 8 if v < 10 else 16
    return (_octets_donnees(v) * 8 - 4 - bits_compteur) // 8


# ---------- Reed-Solomon sur GF(256), polynôme 0x11D ----------
def _mul(x, y):
    z = 0
    for i in reversed(range(8)):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z


def _diviseur(degre):
    res = [0] * (degre - 1) + [1]
    racine = 1
    for _ in range(degre):
        for j in range(degre):
            res[j] = _mul(res[j], racine)
            if j + 1 < degre:
                res[j] ^= res[j + 1]
        racine = _mul(racine, 2)
    return res


def _reste(donnees, diviseur):
    res = [0] * len(diviseur)
    for b in donnees:
        facteur = b ^ res.pop(0)
        res.append(0)
        for i, coef in enumerate(diviseur):
            res[i] ^= _mul(coef, facteur)
    return res


def _codewords(octets, v):
    """Données + correction d'erreurs, entrelacées par blocs."""
    nb_blocs, ecc_len = _NB_BLOCS[v], _ECC_PAR_BLOC[v]
    brut = _modules_donnees_bruts(v) // 8
    nb_courts = nb_blocs - brut % nb_blocs
    long_court = brut // nb_blocs
    diviseur = _diviseur(ecc_len)
    blocs, k = [], 0
    for i in range(nb_blocs):
        n = long_court - ecc_len + (0 if i < nb_courts else 1)
        dat = list(octets[k:k + n])
        k += n
        ecc = _reste(dat, diviseur)
        if i < nb_courts:
            dat.append(0)
        blocs.append(dat + ecc)
    res = []
    for i in range(len(blocs[0])):
        for j, bloc in enumerate(blocs):
            if i != long_court - ecc_len or j >= nb_courts:
                res.append(bloc[i])
    return res


def _flux_bits(texte_octets, v):
    bits = []

    def ajouter(valeur, n):
        bits.extend((valeur >> i) & 1 for i in reversed(range(n)))

    ajouter(0b0100, 4)  # mode octets
    ajouter(len(texte_octets), 8 if v < 10 else 16)
    for b in texte_octets:
        ajouter(b, 8)
    capacite_bits = _octets_donnees(v) * 8
    ajouter(0, min(4, capacite_bits - len(bits)))
    ajouter(0, -len(bits) % 8)
    pad = 0xEC
    while len(bits) < capacite_bits:
        ajouter(pad, 8)
        pad ^= 0xEC ^ 0x11
    return [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]


# ---------- Matrice ----------
def _positions_alignement(v):
    if v == 1:
        return []
    n = v // 7 + 2
    pas = (v * 4 + n * 2 + 1) // (n * 2 - 2) * 2
    taille = v * 4 + 17
    return list(reversed([taille - 7 - i * pas for i in range(n - 1)] + [6]))


class _Matrice:
    def __init__(self, v):
        self.v = v
        self.n = v * 4 + 17
        self.m = [[False] * self.n for _ in range(self.n)]
        self.fonction = [[False] * self.n for _ in range(self.n)]

    def poser(self, x, y, noir, fonction=True):
        self.m[y][x] = bool(noir)
        if fonction:
            self.fonction[y][x] = True

    def motifs_fixes(self):
        n = self.n
        for i in range(n):
            self.poser(6, i, i % 2 == 0)
            self.poser(i, 6, i % 2 == 0)
        for cx, cy in ((3, 3), (n - 4, 3), (3, n - 4)):
            for dy in range(-4, 5):
                for dx in range(-4, 5):
                    x, y = cx + dx, cy + dy
                    if 0 <= x < n and 0 <= y < n:
                        dist = max(abs(dx), abs(dy))
                        self.poser(x, y, dist not in (2, 4))
        pos = _positions_alignement(self.v)
        for i, cx in enumerate(pos):
            for j, cy in enumerate(pos):
                if (i == 0 and j == 0) or (i == 0 and j == len(pos) - 1) or (i == len(pos) - 1 and j == 0):
                    continue
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        self.poser(cx + dx, cy + dy, max(abs(dx), abs(dy)) != 1)
        self.format(0)  # réserve les cases de format
        if self.v >= 7:
            reste = self.v
            for _ in range(12):
                reste = (reste << 1) ^ ((reste >> 11) * 0x1F25)
            bits = self.v << 12 | reste
            for i in range(18):
                b = (bits >> i) & 1
                a, c = n - 11 + i % 3, i // 3
                self.poser(a, c, b)
                self.poser(c, a, b)

    def format(self, masque):
        data = NIVEAU_M_BITS << 3 | masque
        reste = data
        for _ in range(10):
            reste = (reste << 1) ^ ((reste >> 9) * 0x537)
        bits = (data << 10 | reste) ^ 0x5412
        n = self.n
        for i in range(0, 6):
            self.poser(8, i, (bits >> i) & 1)
        self.poser(8, 7, (bits >> 6) & 1)
        self.poser(8, 8, (bits >> 7) & 1)
        self.poser(7, 8, (bits >> 8) & 1)
        for i in range(9, 15):
            self.poser(14 - i, 8, (bits >> i) & 1)
        for i in range(0, 8):
            self.poser(n - 1 - i, 8, (bits >> i) & 1)
        for i in range(8, 15):
            self.poser(8, n - 15 + i, (bits >> i) & 1)
        self.poser(8, n - 8, True)  # module sombre fixe

    def placer_donnees(self, mots):
        n, i = self.n, 0
        total = len(mots) * 8
        for droite in range(n - 1, 0, -2):
            if droite == 6:
                droite = 5
            for vert in range(n):
                for j in range(2):
                    x = droite - j
                    montant = ((droite + 1) & 2) == 0
                    y = (n - 1 - vert) if montant else vert
                    if not self.fonction[y][x] and i < total:
                        self.m[y][x] = bool((mots[i >> 3] >> (7 - (i & 7))) & 1)
                        i += 1

    def masquer(self, masque):
        n = self.n
        for y in range(n):
            for x in range(n):
                if masque == 0:
                    inv = (x + y) % 2 == 0
                elif masque == 1:
                    inv = y % 2 == 0
                elif masque == 2:
                    inv = x % 3 == 0
                elif masque == 3:
                    inv = (x + y) % 3 == 0
                elif masque == 4:
                    inv = (x // 3 + y // 2) % 2 == 0
                elif masque == 5:
                    inv = x * y % 2 + x * y % 3 == 0
                elif masque == 6:
                    inv = (x * y % 2 + x * y % 3) % 2 == 0
                else:
                    inv = ((x + y) % 2 + x * y % 3) % 2 == 0
                if inv and not self.fonction[y][x]:
                    self.m[y][x] = not self.m[y][x]

    def penalite(self):
        n, m = self.n, self.m
        score = 0
        for lignes in (m, [list(c) for c in zip(*m)]):  # lignes puis colonnes
            for ligne in lignes:
                serie = 1
                for i in range(1, n):
                    if ligne[i] == ligne[i - 1]:
                        serie += 1
                    else:
                        score += serie - 2 if serie >= 5 else 0
                        serie = 1
                score += serie - 2 if serie >= 5 else 0
                s = "".join("1" if c else "0" for c in ligne)
                score += 40 * (s.count("10111010000") + s.count("00001011101"))
        for y in range(n - 1):
            for x in range(n - 1):
                if m[y][x] == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1]:
                    score += 3
        noirs = sum(c for ligne in m for c in ligne)
        k = (abs(noirs * 20 - n * n * 10) + n * n - 1) // (n * n) - 1
        return score + k * 10


def matrice(texte):
    """Retourne la matrice (liste de listes de booléens, True = module noir) du QR code."""
    octets = texte.encode("utf-8")
    version = next((v for v in range(1, VERSION_MAX + 1) if len(octets) <= capacite_octets(v)), None)
    if version is None:
        raise ValueError(f"Texte trop long pour le QR code ({len(octets)} octets, maximum {capacite_octets(VERSION_MAX)}).")
    mots = _codewords(_flux_bits(octets, version), version)
    meilleur, meilleur_score = None, None
    for masque in range(8):
        q = _Matrice(version)
        q.motifs_fixes()
        q.placer_donnees(mots)
        q.masquer(masque)
        q.format(masque)
        sc = q.penalite()
        if meilleur is None or sc < meilleur_score:
            meilleur, meilleur_score = q, sc
    return meilleur.m


def svg(texte, taille=160, marge=4):
    """QR code en image SVG (carrés noirs sur fond blanc, marge blanche de 4 modules)."""
    m = matrice(texte)
    n = len(m)
    total = n + 2 * marge
    chemin = "".join(f"M{x + marge},{y + marge}h1v1h-1z" for y, ligne in enumerate(m) for x, noir in enumerate(ligne) if noir)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{taille}" height="{taille}" viewBox="0 0 {total} {total}" '
        f'shape-rendering="crispEdges"><rect width="{total}" height="{total}" fill="#fff"/>'
        f'<path d="{chemin}" fill="#000"/></svg>'
    )
