#!/usr/bin/env python3
"""Vidéo « SOFTNESS 0 % → 100 % » (format satisfying, 9:16) en un seul script, 100 % gratuit (Blender + numpy).

Une capsule tombe sur 4 scies circulaires qui tournent au-dessus d'un socle hexagonal percé d'un trou.
Dure (0 %) : elle rebondit et reste bloquée. Moyenne : elle s'écrase et reste coincée à moitié.
Molle (≥ 60 %) : elle se faufile entre les scies comme de la pâte et tombe dans le trou.

Usage :
  python3 softness.py --out videos/softness/softness.mp4            # 0 à 100 % par pas de 10
  python3 softness.py --steps 0,20,40,60,80,100 --color rouge         # moins d'essais = plus rapide
  python3 softness.py --test                                          # 3 images de contrôle seulement
Options : --fps 24, --seconds 2.8 (par essai), --samples 12, --res 540x960 (agrandi en 1080x1920).
"""
import argparse, math, os, subprocess, sys, tempfile, wave
import numpy as np

COLORS = {"chrome": (0.92, 0.92, 0.95), "or": (1.0, 0.7, 0.18), "bleu": (0.08, 0.35, 0.95), "rouge": (0.9, 0.05, 0.08), "vert": (0.1, 0.75, 0.2),
          "jaune": (1.0, 0.75, 0.02), "rose": (1.0, 0.3, 0.6), "violet": (0.5, 0.15, 0.9), "orange": (1.0, 0.4, 0.02)}

# ---------- géométrie de la capsule et loi de déformation ----------
R0, HC = 0.45, 2.6          # rayon, hauteur
PLANE = 1.26                # dessus des scies (ou haut du tube)
GAP = 0.2                   # rayon du passage entre les 4 scies (ou rayon intérieur du tube)
HOLE = 0.56                 # rayon du trou du socle
GAME = "scies"              # "scies", "tube", "grille", "engrenages", "etoile", "tamis", "tuyaux" ou "spirale"
STYLE = "rose"              # "rose" (socle hexagonal) ou "marbre" (marbre gris, bagues dorées, rayons de lumière)
TUBE_IN, TUBE_TOP = 0.3, 1.9
GEAR_R, GEAR_X, GEAR_Z = 0.7, 0.75, 1.55   # rayon des engrenages, écart au centre, hauteur de l'axe
STAR_RO, STAR_RI, STAR_TOP = 0.54, 0.22, 1.85  # filière étoile : rayons des pointes / des creux, dessus de la plaque


SIEVE_R, SIEVE_TH = 0.07, 0.22  # rayon des trous de la passoire, épaisseur de la plaque
SIEVE_HOLES = [(0.0, 0.0)] + [(0.2 * math.cos(k * math.pi / 3), 0.2 * math.sin(k * math.pi / 3)) for k in range(6)] \
    + [(0.36 * math.cos(k * math.pi / 6), 0.36 * math.sin(k * math.pi / 6)) for k in range(12)]
STRANDS = []  # spaghettis (cylindre + bout arrondi) de la passoire
BAR_R, BAR_YS = 0.065, [-0.6, -0.4, -0.2, 0.0, 0.2, 0.4, 0.6]   # barreaux dorés (le long de y) : rayon, positions en x
BAR_SLOTS = [(-0.3, 0.2), (-0.1, 0.3), (0.1, 0.3), (0.3, 0.2)]  # fentes entre barreaux sous l'objet : (x, demi-largeur du ruban en y)
RIB_A = 0.06                    # demi-épaisseur des rubans (en x)
FIL_R, FIL_SLOTS, FIL_A = 0.028, [(-0.22, 0.34), (0.22, 0.34)], 0.17  # fil à couper : rayon du fil, deux moitiés (x, demi-largeur y), demi-épaisseur
RIBBONS = []  # rubans de pâte qui sortent entre les barreaux
FILS = ("fil", "lame")  # jeux où l'objet est tranché en deux moitiés (fil d'or, lame)
LAME_A = 0.15  # lame : demi-angle du tranchant
QUARTERS = []  # croix : quatre quartiers de pâte tranchés par les deux fils
CROIX_Q, CROIX_A = 0.2, 0.19  # croix : décalage des quartiers depuis le centre, rayon d'un quartier
HOSE_R, HOSE_W = 0.2, 0.05      # tuyau souple : rayon intérieur au repos, épaisseur du caoutchouc
HOSE = []  # tuyau souple : objet, nb de sommets autour, hauteurs des anneaux
PIPE_R = 0.26                   # rayon intérieur des tuyaux de verre (tuyaux / spirale)
PIPE_TOP = {"tuyaux": 3.15, "spirale": 3.3, "escalier": 3.3, "slalom": 3.3, "sapin": 3.3, "saucisses": 3.3}
SAU_X, SAU_Z0, SAU_Z1 = 0.55, 2.62, 3.18   # machine à saucisses : bord droit, bas et haut du caisson
SAU_P = 0.5                                   # longueur d'une saucisse (chapelet de boules)
SAP_TIP, SAP_BASE, SAP_R, SAP_TURNS = 3.0, 1.0, 0.8, 2.0  # sapin : pointe, base, rayon du cône, tours de guirlande
SLALOM = [(0.0, 2.55, 1), (0.0, 1.75, -1), (0.0, 0.95, 1)]   # slalom : piquets dorés (x, z, côté de passage)
SLALOM_D = 0.42                                                 # écart du boudin à l'axe d'un piquet
ESC_A = [(-0.45, 0.35, 2.55), (0.35, 0.68, 2.35), (0.68, 1.0, 2.15)]   # marches (x début, x fin, z dessus)
ESC_B = [(0.5, 1.0, 1.4), (0.26, 0.5, 1.2)]                           # 2e volée, descend vers la gauche
PRESS_TOP, PRESS_HOLE = 2.0, 0.4   # presse : dessus de la plaque, rayon du trou
PRESS = []                          # tête de presse + tige (déplacées à chaque image)
VERRE_ZC, VERRE_C, VERRE_RB, VERRE_MOUTH = 1.6, 0.85, 0.95, 0.36  # verre ballon : centre, demi-hauteur, rayon, bouche
VERRE_TOP = VERRE_ZC + VERRE_C * math.sqrt(1 - (VERRE_MOUTH / VERRE_RB) ** 2)
_vz = np.linspace(VERRE_ZC - VERRE_C, VERRE_TOP, 2000)
_vr2 = VERRE_RB ** 2 * np.clip(1 - ((_vz - VERRE_ZC) / VERRE_C) ** 2, 0, None)
VERRE_V = np.concatenate([[0], np.cumsum(np.pi * (_vr2[1:] + _vr2[:-1]) / 2 * np.diff(_vz))])  # volume sous chaque niveau
SAB_NECK, SAB_TOP, SAB_R, SAB_HOLE, SAB_Z0 = 2.0, 3.7, 0.82, 0.2, 0.1  # sablier : col, haut, rayon des chambres, trou, fond
SAB_V = math.pi * (SAB_R * 0.985) ** 2 * (SAB_NECK - 0.15 - SAB_Z0)                 # volume de la chambre du bas
VERRE = []                          # gelée dans le verre + filet de pâte (recalculés à chaque image)
PATH = {}                        # chemin du tuyau : points, abscisse, tangentes, normales
WORM = []                        # boudin de pâte qui voyage dans le tuyau
TRAMP_Z, TRAMP_R, TRAMP_HOLE = 1.5, 1.3, 0.22  # trampoline : hauteur de la toile, rayon, trou central
FUN_NECK, FUN_GAP, FUN_TOP, FUN_RIM = 2.2, 0.2, 3.3, 1.25  # entonnoir : haut du goulot, rayon du goulot, bord, rayon du bord
FUN_K = (FUN_RIM - FUN_GAP) / (FUN_TOP - FUN_NECK)          # pente du cône (rayon gagné par unité de hauteur)
PICS_Z, PICS_H, PICS_GAP = 1.6, 0.38, 0.4
ANN_Z, ANN_GAP, ANN_W = 2.0, 0.2, 0.13   # anneau : hauteur du col, rayon du passage, rayon du jonc doré  # planche à clous : dessus de la plaque, hauteur des pics, rayon du trou
CATA_X0, CATA_XP, CATA_ZP, CATA_L = -0.8, 0.1, 0.75, 0.9   # catapulte : x du plateau, pivot (x, z), demi-longueur
CATA_TH = math.radians(14)                                   # inclinaison de la bascule
CATA_R, CATA_TUBE, CATA_BELL = 0.2, 0.29, 3.55               # rayon de la bille, du tube, bas de la cloche
CATA_LIFT = [2.9, 1.85, 1.15, 0.55, 0.12]                       # hauteur de lancer de la bille à 0/20/50/75/100 %
CATA = []                                                    # bascule (pivot), bille, cloche
_cata_cache = {}
TRAMP = []                       # toile élastique + bague du trou (déformées à chaque image)


def _arc(c, r, a0, a1, n=40):
    """Arc de cercle dans le plan xz (centre c=(x,z), angles en radians)."""
    return [(c[0] + r * math.cos(a), 0.0, c[1] + r * math.sin(a)) for a in np.linspace(a0, a1, n)]


def build_path(game):
    """Chemin 3D du tuyau, échantillonné finement, avec repère qui ne vrille pas (transport parallèle)."""
    top = PIPE_TOP[game]
    pts = [(0.0, 0.0, top + 1.0), (0.0, 0.0, top)]   # prolongé au-dessus de l'embouchure (cachée dans la pâte)
    if game == "tuyaux":  # zigzag : 3 longueurs horizontales reliées par des demi-tours
        B, X = 0.45, 0.9
        z1 = top - 0.15 - B
        pts += [(0.0, 0.0, top - 0.15)]
        pts += _arc((B, top - 0.15), B, math.pi, 1.5 * math.pi)
        pts += [(X, 0.0, z1)]
        pts += _arc((X, z1 - B), B, 0.5 * math.pi, -0.5 * math.pi)
        z2 = z1 - 2 * B
        pts += [(-X, 0.0, z2)]
        pts += _arc((-X, z2 - B), B, 0.5 * math.pi, 1.5 * math.pi)
        z3 = z2 - 2 * B
        pts += [(-B, 0.0, z3)]
        pts += _arc((-B, z3 - B), B, 0.5 * math.pi, 0.0)
        pts += [(0.0, 0.0, -3.0)]
    elif game == "escalier":  # escaliers de marbre flottants : 1re volée vers la droite, chute, 2e volée vers la gauche
        r, B = PIPE_R, 0.3
        zA = [z for _, _, z in ESC_A]
        pts += [(0.0, 0.0, zA[0] + r + B)]
        pts += _arc((B, zA[0] + r + B), B, math.pi, 1.5 * math.pi, 20)
        for k in range(len(ESC_A) - 1):  # marche : on suit le dessus puis on glisse par-dessus le nez
            xe = ESC_A[k][1]
            pts += [(xe - 0.05, 0.0, zA[k] + r), (xe + 0.45, 0.0, zA[k + 1] + r)]
        E, zE = ESC_A[-1][1], zA[-1]
        Bu = 0.4
        zB = [z for _, _, z in ESC_B]
        pts += _arc((E, zE), r, 0.5 * math.pi, 0.0, 20)           # bascule par-dessus le bout du palier
        pts += _arc((E + r - Bu, zB[0] + r + Bu), Bu, 0.0, -0.5 * math.pi, 30)  # chute et demi-tour
        for k in range(len(ESC_B) - 1):
            xe = ESC_B[k][0]
            pts += [(xe + 0.05, 0.0, zB[k] + r), (xe - 0.45, 0.0, zB[k + 1] + r)]
        xl = ESC_B[-1][0]
        pts += _arc((xl, zB[-1]), r, 0.5 * math.pi, math.pi, 20)    # dernier nez puis chute dans le trou
        pts += [(0.0, 0.0, -3.0)]
    elif game == "sapin":  # la pâte s'enroule en guirlande autour d'un sapin, puis passe dessous jusqu'au trou
        z0, z1 = SAP_TIP - 0.05, SAP_BASE + 0.12
        for i in range(1601):
            t = i / 1600
            z = z0 - t * (z0 - z1)
            r = SAP_R * (SAP_TIP - z) / (SAP_TIP - SAP_BASE) + PIPE_R * 0.95
            th = 2 * math.pi * SAP_TURNS * t
            pts.append((r * math.sin(th), -r * math.cos(th), z))
        pts += [(0.0, -0.45, SAP_BASE - 0.32), (0.0, 0.0, SAP_BASE - 0.45), (0.0, 0.0, 0.25), (0.0, 0.0, -3.0)]
    elif game == "saucisses":  # la machine (caisson) découpe la pâte en chapelet qui file dans un tuyau de verre
        pts += [(0.0, 0.0, 3.0)]
        pts += _arc((0.3, 3.0), 0.3, math.pi, 1.5 * math.pi)
        pts += [(1.05, 0.0, 2.7)]
        pts += _arc((1.05, 2.25), 0.45, 0.5 * math.pi, -0.5 * math.pi)
        pts += [(0.45, 0.0, 1.8)]
        pts += _arc((0.45, 1.35), 0.45, 0.5 * math.pi, math.pi)
        pts += [(0.0, 0.0, -3.0)]
    elif game == "slalom":  # le boudin serpente entre 3 piquets dorés, à droite, à gauche, à droite
        pts += [(0.0, 0.0, top - 0.2)]
        for x, z, side in SLALOM:
            pts += [(x + side * SLALOM_D, 0.0, z + 0.12), (x + side * SLALOM_D, 0.0, z - 0.12)]
        pts += [(0.0, 0.0, 0.25), (0.0, 0.0, -3.0)]
    else:  # spirale : tire-bouchon de 2 tours autour d'un mât doré (axe derrière l'embouchure)
        Rh, P, turns, u0 = 0.72, 1.1, 2, 0.5
        w = 2 * math.pi / P                       # vitesse angulaire pour une descente de 1 par unité de u
        U = 2 * math.pi * turns / w + u0          # départ et arrivée en douceur (vertical -> hélice -> vertical)
        th = 0.0
        for u in np.arange(0.004, U, 0.004):
            g = min(1.0, u / u0, (U - u) / u0)
            th += w * g * g * (3 - 2 * g) * 0.004
            pts.append((Rh * math.sin(th), Rh - Rh * math.cos(th), top - u))
        pts += [(0.0, 0.0, -3.0)]
    P0 = np.array(pts, dtype=float)
    seg = np.linalg.norm(np.diff(P0, axis=0), axis=1)
    keep = np.concatenate([[True], seg > 1e-6])
    P0 = P0[keep]
    seg = np.linalg.norm(np.diff(P0, axis=0), axis=1)
    sa = np.concatenate([[0.0], np.cumsum(seg)])
    S = np.arange(0.0, sa[-1], 0.01)
    Pf = np.stack([np.interp(S, sa, P0[:, i]) for i in range(3)], axis=1)
    for _ in range(40 if game in ("escalier", "slalom", "sapin", "saucisses") else 6):  # lissage des raccords
        Pf[1:-1] = 0.25 * Pf[:-2] + 0.5 * Pf[1:-1] + 0.25 * Pf[2:]
    seg = np.linalg.norm(np.diff(Pf, axis=0), axis=1)
    S = np.concatenate([[0.0], np.cumsum(seg)])
    T = np.gradient(Pf, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    N = np.zeros_like(T)
    n = np.array([0.0, 1.0, 0.0])
    for i in range(len(T)):
        n = n - np.dot(n, T[i]) * T[i]
        if np.linalg.norm(n) < 1e-6:
            n = np.cross(T[i], [1.0, 0.0, 0.0])
        n /= np.linalg.norm(n)
        N[i] = n
    s_mouth = S[np.argmax(Pf[:, 2] <= top)]
    PATH.update(P=Pf, S=S - s_mouth, T=T, N=N, Bn=np.cross(T, N))
    PATH["end"] = S[np.nonzero(Pf[:, 2] >= 0.0)[0][-1]] - s_mouth  # sortie dans le socle
    PATH["stop"] = 1e9
    if game == "sapin":  # aux paliers < 100 %, la guirlande s'arrête avant de passer sous le sapin
        PATH["stop"] = S[np.argmax(Pf[:, 2] < SAP_BASE + 0.15)] - s_mouth
    if game == "saucisses":  # sortie du caisson (début du chapelet) ; < 100 % : arrêt avant la descente finale
        PATH["exit"] = S[np.argmax(Pf[:, 0] > SAU_X)] - s_mouth
        PATH["stop"] = S[np.argmax((Pf[:, 2] < 1.25) & (Pf[:, 0] < 0.1))] - s_mouth
    if game == "slalom":  # aux paliers < 100 %, le bout s'arrête avant la chute finale dans le trou
        PATH["stop"] = S[np.argmax(Pf[:, 2] < SLALOM[-1][1] - 0.15)] - s_mouth
    if game == "escalier":  # aux paliers < 100 %, le bout du boudin s'arrête avant la dernière chute
        PATH["stop"] = S[np.argmax((Pf[:, 2] < ESC_B[-1][2] + 0.1) & (Pf[:, 0] < 0.2))] - s_mouth - 0.35



def path_frame(s):
    S = PATH["S"]
    i = np.clip(np.searchsorted(S, s), 1, len(S) - 1)
    w = np.clip((s - S[i - 1]) / np.maximum(S[i] - S[i - 1], 1e-9), 0, 1)[:, None]
    lerp = lambda A: A[i - 1] * (1 - w) + A[i] * w
    return lerp(PATH["P"]), lerp(PATH["N"]), lerp(PATH["Bn"])


def star_r(theta):
    """Rayon de l'étoile à 5 branches (pointe vers +x) dans la direction theta."""
    a = math.pi / 5
    phi = np.mod(theta, 2 * a)
    phi = np.where(phi > a, 2 * a - phi, phi)
    p1 = np.array([STAR_RO, 0.0])
    e = np.array([STAR_RI * math.cos(a), STAR_RI * math.sin(a)]) - p1
    num = p1[0] * e[1] - p1[1] * e[0]
    return num / (np.cos(phi) * e[1] - np.sin(phi) * e[0])


_hu = np.linspace(0, 2 * math.pi, 4000, endpoint=False)
_hx = 16 * np.sin(_hu) ** 3
_hy = 13 * np.cos(_hu) - 5 * np.cos(2 * _hu) - 2 * np.cos(3 * _hu) - np.cos(4 * _hu) + 1.5
_ha = np.arctan2(_hy, _hx)
_ho = np.argsort(_ha)
HEART_A, HEART_R = _ha[_ho], np.hypot(_hx, _hy)[_ho] / np.hypot(_hx, _hy).max()
HEART_RO = 0.78                   # emporte-pièce : rayon max du cœur (pointe vers la caméra, lobes au fond)


def heart_r(theta):
    """Rayon du cœur dans la direction theta (pointe vers -y)."""
    th = np.mod(np.asarray(theta) + math.pi, 2 * math.pi) - math.pi
    return HEART_RO * np.interp(th, HEART_A, HEART_R, period=2 * math.pi)


def cut_r(theta):
    """Contour de la filière (étoile ou cœur) dans la direction theta du monde."""
    return heart_r(theta) if GAME == "coeur" else star_r(np.asarray(theta) + math.pi / 2)


def shape_prof():
    """Profil de section de la pâte qui sort de la filière (1 au rayon max) et rapport d'aire."""
    global SF, AF
    ro = HEART_RO if GAME == "coeur" else STAR_RO
    SF = cut_r(VT) / ro
    _t = np.linspace(0, 2 * math.pi, 2000, endpoint=False)
    AF = float(np.mean((cut_r(_t) / ro) ** 2))


def set_game(game):
    global GAME, PLANE, GAP, PIPE_R
    GAME = game
    if game == "sapin":  # guirlande plus fine (donc plus longue) pour faire plusieurs tours du sapin
        PIPE_R = 0.17
    if game == "souple":  # tuyau de caoutchouc étroit qui gonfle autour de la pâte molle comme un serpent qui avale
        PLANE, GAP = TUBE_TOP, HOSE_R
    elif game == "tube":
        PLANE, GAP = TUBE_TOP, TUBE_IN
    elif game in ("engrenages", "rouleaux"):  # l'objet repose dans le creux entre les deux engrenages
        PLANE = GEAR_Z + math.sqrt((GEAR_R + R0) ** 2 - GEAR_X ** 2) - R0
        GAP = 0.09
    elif game == "etoile":  # plaque percée d'une étoile : la pâte ressort en boudin étoilé
        PLANE, GAP = STAR_TOP, STAR_RO
    elif game == "coeur":  # emporte-pièce : plaque percée d'un cœur, la pâte ressort en boudin en forme de cœur
        PLANE, GAP = STAR_TOP, HEART_RO
        shape_prof()
    elif game == "tamis":  # passoire : la pâte ressort en dizaines de spaghettis
        PLANE, GAP = STAR_TOP, SIEVE_R
    elif game == "fil":  # fil d'or tendu : dure, l'objet repose dessus ; molle, le fil le tranche en deux moitiés
        PLANE, GAP = STAR_TOP, SIEVE_R
    elif game == "lame":  # grande lame dorée tranchant vers le haut : molle, l'objet est coupé en deux et glisse de chaque côté
        PLANE, GAP = STAR_TOP, SIEVE_R
    elif game == "croix":  # deux fils d'or croisés : molle, la pâte est tranchée en quatre quartiers qui s'ouvrent
        PLANE, GAP = STAR_TOP, SIEVE_R
    elif game == "barreaux":  # barreaux dorés serrés : la pâte molle se divise en rubans qui passent entre eux
        PLANE, GAP = STAR_TOP, SIEVE_R
    elif game == "presse":  # presse hydraulique : la tête descend et pousse l'objet à travers la plaque
        PLANE, GAP = PRESS_TOP, PRESS_HOLE
    elif game == "verre":  # verre ballon : la pâte coule par la bouche et remplit le verre comme une gelée
        PLANE, GAP = VERRE_TOP, VERRE_MOUTH
    elif game == "sablier":  # sablier : l'objet tombe dans la chambre du haut, la pâte coule par le col
        PLANE, GAP = SAB_NECK, SAB_HOLE
    elif game == "entonnoir":  # grand entonnoir de verre : la pâte molle coule par le goulot jusqu'au trou
        PLANE, GAP = FUN_NECK, FUN_GAP
    elif game == "anneau":  # anneau doré suspendu : la pâte molle s'étrangle en sablier et passe au travers
        PLANE, GAP = ANN_Z, ANN_GAP
    elif game == "pics":  # planche à clous dorés : dure, l'objet repose sur les pointes ; molle, il s'empale et passe
        PLANE, GAP = PICS_Z, PICS_GAP
    elif game == "catapulte":  # bascule : l'objet tombe sur un bout, la bille d'acier part de l'autre dans un tube
        PLANE, GAP = CATA_ZP + CATA_L * math.sin(CATA_TH) + 0.08, 0.2
    elif game == "trampoline":  # toile élastique percée au centre : dure, l'objet rebondit ; molle, il passe
        PLANE, GAP = TRAMP_Z, TRAMP_HOLE
    elif game in ("tuyaux", "spirale", "escalier", "slalom", "sapin", "saucisses"):  # la pâte part en boudin dans un long tuyau de verre courbé
        PLANE, GAP = PIPE_TOP[game], PIPE_R
        build_path(game)
NT, NC, NB = 48, 12, 26     # segments autour, anneaux par demi-sphère, anneaux du corps


def r0_of(h):
    h = np.asarray(h, dtype=float)
    r = np.full_like(h, R0)
    lo, hi = h < R0, h > HC - R0
    r[lo] = np.sqrt(np.clip(R0 ** 2 - (R0 - h[lo]) ** 2, 0, None))
    r[hi] = np.sqrt(np.clip(R0 ** 2 - (h[hi] - (HC - R0)) ** 2, 0, None))
    return r


def capsule_mesh():
    d = (math.pi / 2) / NC
    rings = [R0 + R0 * math.sin(-math.pi / 2 + i * d) for i in range(1, NC + 1)]
    rings += [R0 + (HC - 2 * R0) * j / NB for j in range(1, NB)]
    rings += [HC - R0 + R0 * math.sin(i * d) for i in range(0, NC)]
    th = np.linspace(0, 2 * math.pi, NT, endpoint=False)
    verts_h, verts_t = [0.0], [0.0]
    for h in rings:
        verts_h += [h] * NT
        verts_t += list(th)
    verts_h.append(HC); verts_t.append(0.0)
    faces = []
    nr = len(rings)
    idx = lambda r, k: 1 + r * NT + (k % NT)
    for k in range(NT):
        faces.append((0, idx(0, k + 1), idx(0, k)))
    for r in range(nr - 1):
        for k in range(NT):
            faces.append((idx(r, k), idx(r, k + 1), idx(r + 1, k + 1), idx(r + 1, k)))
    top = 1 + nr * NT
    for k in range(NT):
        faces.append((idx(nr - 1, k), idx(nr - 1, k + 1), top))
    return np.array(verts_h), np.array(verts_t), faces


def init_object(r0, hc):
    """Capsule (r0, hc) ou bille (hc = 2 r0) : maillage + table des volumes."""
    global R0, HC, NB, VH, VT, FACES, _hh, _F, VOL, KC, VF, COS, SIN
    R0, HC = r0, hc
    NB = max(1, int(round(26 * (HC - 2 * R0) / 1.7)))
    VH, VT, FACES = capsule_mesh()
    _hh = np.linspace(0, HC, 4000)
    dv = np.pi * r0_of(_hh) ** 2
    _F = np.concatenate([[0], np.cumsum((dv[1:] + dv[:-1]) / 2 * np.diff(_hh))])
    VOL = _F[-1]
    _F = _F / VOL
    KC = VOL / (math.pi * R0 ** 2 * HC)
    VF = np.interp(VH, _hh, _F)            # fraction de volume de chaque sommet (du bas vers le haut)
    COS, SIN = np.cos(VT), np.sin(VT)
    shape_prof()  # profil étoilé (1 aux pointes, une pointe vers la caméra) ou en cœur


init_object(R0, HC)


def shape(qh):
    return r0_of(qh * HC) / R0


def q_of(fv):
    return np.interp(fv, _F, _hh) / HC


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


PRESS_V, PRESS_WAIT, PRESS_GAP = 2.5, 0.2, 1.2


def press_aeq(s):
    return 0.03 + 0.08 * s  # sous la presse l'objet garde sa forme jusqu'au contact


def press_tc(s):
    """Temps (après l'impact) où la tête de presse touche le haut de l'objet (légèrement tassé)."""
    return PRESS_WAIT + (PRESS_GAP + HC * (1 - 1 / (1 + press_aeq(s)) ** 2)) / PRESS_V


def press_z(t, top):
    """Bas de la tête de presse : descend à vitesse constante et s'arrête sur la pâte (ou sur la plaque)."""
    t_hit = math.sqrt(2 * 1.25 / 9.8)
    anim = PLANE + HC + PRESS_GAP - PRESS_V * max(0.0, t - t_hit - PRESS_WAIT)
    return max(anim, top if top > PLANE else PLANE)


def tramp_dip(s, t, st):
    """Enfoncement de la toile du trampoline : bosse à chaque choc + affaissement sous le poids."""
    hits = impacts(s)
    if s >= 0.55:
        hits = hits[:-1]  # pas le choc au fond du trou
    D = 0.0
    for ti, k in hits:
        x = t - ti
        if 0 < x < 0.18:
            D += 0.6 * k * math.sin(math.pi * x / 0.18)
    if st["hit"] and not st["free"]:
        g = 9.8
        tau = t - math.sqrt(2 * 1.25 / g)
        sag = (0.08 + 0.5 * min(1.0, max(0.0, st["a"]))) * (1 - st["f"])
        D += sag * ease(tau / 0.12)
        if st["f"] >= 0.999 and st["drop"] > 0:  # la toile se détend et vibre une fois l'objet passé
            D = 0.0
    return D


def state(s, t):
    """Paramètres de forme pour la softness s (0..1) au temps t de l'essai."""
    g = 9.8
    z0 = PLANE + 1.25
    t_hit = math.sqrt(2 * (z0 - PLANE) / g)
    st = {"free": True, "bottom": PLANE, "f": 0.0, "a": 0.0, "bl": 0.9, "drop": 0.0, "jx": 0.0, "jy": 0.0,
          "hit": False, "flat": 0.0}
    if t < t_hit:
        st["bottom"] = z0 - 0.5 * g * t * t
        st["a"] = -0.06 * s * t / t_hit  # s'étire un peu en tombant
        return st
    tau = t - t_hit
    st["hit"] = True
    # écrasement : équilibre + oscillation amortie (plus lente et plus ample quand c'est mou)
    a_eq = 0.0 if s < 0.05 else 0.05 + 0.5 * s ** 1.1
    amp = 0.03 + 0.55 * s
    w = 26 - 16 * s
    st["a"] = a_eq * ease(tau / 0.08) + amp * math.exp(-5.5 * tau) * math.sin(w * tau)
    if GAME == "presse":
        st["a"] = press_aeq(s) * ease(tau / 0.08) + (0.03 + 0.2 * s) * math.exp(-5.5 * tau) * math.sin(w * tau)
    st["flat"] = min(0.17, max(0.0, st["a"]) * 0.45)
    # rebonds des capsules dures
    hard = 0.1 if GAME in ("tube", "souple", "tuyaux", "spirale", "escalier", "slalom", "sapin", "saucisses", "presse", "verre", "sablier", "trampoline", "entonnoir", "catapulte") else 0.25
    if s < hard:
        h1 = (hard - s) * (6.0 if GAME == "trampoline" else 1.9)  # la toile renvoie l'objet dur bien plus haut
        e = 0.55 if GAME == "trampoline" else 0.42
        tt, h = tau, h1
        while h > 0.004:
            T = 2 * math.sqrt(2 * h / g)
            if tt < T:
                v = math.sqrt(2 * g * h)
                st["bottom"] = PLANE + max(0.0, v * tt - 0.5 * g * tt * tt)
                st["free"] = st["bottom"] > PLANE + 1e-4
                break
            tt -= T
            h *= e * e
        else:
            st["free"] = False
        if not st["free"]:
            st["bottom"] = PLANE
            if GAME == "presse" and tau > press_tc(s):  # la presse bute sur l'objet dur et l'écrase à peine
                st["a"] = max(st["a"], 0.05 * ease((tau - press_tc(s)) / 0.15))
            st["jx"] = 0.012 * math.sin(53 * tau) + 0.007 * math.sin(77 * tau + 1)
            st["jy"] = 0.010 * math.sin(61 * tau + 2)
        return st
    st["free"] = False
    if GAME == "presse":
        tc = press_tc(s)
        pts = [(0.1, 0.0), (0.2, 0.1), (0.5, 0.4), (0.75, 0.72), (0.95, 1.0)]
        fmax = 1.0 if s >= 0.95 else float(np.interp(s, [p[0] for p in pts], [p[1] for p in pts]))
        x = max(0.0, tau - tc)
        if tau > tc:
            st["a"] = max(st["a"], 0.08 * ease(x / 0.15))
        if fmax < 1.0:
            rate = 0.6 + 1.2 * s
            st["f"] = fmax * (1 - math.exp(-rate * x / max(fmax, 1e-3)))
            st["jx"] = 0.004 * math.sin(41 * tau)
        else:
            rate = 1.1
            st["f"] = min(1.0, x * rate)
            done = tc + 1.0 / rate
            if tau > done:
                tp = tau - done
                st["drop"] = 1.2 * tp + 0.5 * g * tp * tp
        st["bl"] = 1.0
        return st
    if GAME in ("verre", "sablier"):
        pts = [(0.1, 0.0), (0.2, 0.08), (0.5, 0.35), (0.75, 0.7), (0.95, 1.0)]
        fmax = 1.0 if s >= 0.95 else float(np.interp(s, [p[0] for p in pts], [p[1] for p in pts]))
        x = max(0.0, tau - 0.1)
        if fmax < 1.0:
            rate = 0.25 + 0.9 * s
            st["f"] = fmax * (1 - math.exp(-rate * x / max(fmax, 1e-3)))
            st["jx"] = 0.004 * math.sin(41 * tau)
        else:
            rate = 0.8
            st["f"] = min(1.0, x * rate)
            done = 0.1 + 1.0 / rate
            if tau > done:
                tp = tau - done
                st["drop"] = 1.2 * tp + 0.5 * g * tp * tp
        st["bl"] = 1.0
        return st
    if GAME in ("tuyaux", "spirale", "escalier", "slalom", "sapin", "saucisses"):
        pts = [(0.1, 0.0), (0.2, 0.08), (0.5, 0.35), (0.75, 0.7), (0.95, 0.9)]
        if GAME == "saucisses":  # le début du boudin est caché dans le caisson : on avance les paliers
            pts = [(0.1, 0.0), (0.2, 0.4), (0.5, 0.6), (0.75, 0.85), (0.95, 0.95)]
        fmax = 1.0 if s >= 0.95 else float(np.interp(s, [p[0] for p in pts], [p[1] for p in pts]))
        Lf = VOL / (math.pi * PIPE_R ** 2)
        if fmax < 1.0:  # chemin plus court que le boudin (escalier) : on garde la progression visible
            fmax *= min(1.0, (PATH["stop"] + PIPE_R) / (0.9 * Lf))
        x = max(0.0, tau - 0.1)
        if fmax < 1.0:
            rate = 0.25 + 0.9 * s
            st["f"] = fmax * (1 - math.exp(-rate * x / max(fmax, 1e-3)))
            st["jx"] = 0.004 * math.sin(41 * tau)
        else:
            rate = 1.3
            st["f"] = min(1.0, x * rate)
            done = 1.0 / rate + 0.1
            slide = 0.0
            if tau > done:
                tp = tau - done
                st["slide"] = (rate, tp)
                slide = VOL / (math.pi * PIPE_R ** 2) * rate * tp + 2.5 * tp * tp
            head = -PIPE_R + st["f"] * VOL / (math.pi * PIPE_R ** 2) + slide
            st["drop"] = max(0.0, head - PATH["end"])  # la pâte tombe dans le trou du socle (pour le « gloup »)
        st["bl"] = 1.0
        return st
    if GAME in ("tube", "souple"):
        pts = [(0.1, 0.0), (0.2, 0.04), (0.5, 0.15), (0.75, 0.32), (0.95, 0.6)]
        if GAME == "souple":  # le caoutchouc se laisse gonfler : la pâte entre bien plus loin
            pts = [(0.1, 0.0), (0.2, 0.12), (0.5, 0.38), (0.75, 0.62), (0.95, 0.85)]
        fmax = 1.0 if s >= 0.95 else float(np.interp(s, [p[0] for p in pts], [p[1] for p in pts]))
        x = max(0.0, tau - 0.12)
        if fmax < 1.0:
            rate = 0.25 + 0.9 * s
            st["f"] = fmax * (1 - math.exp(-rate * x / max(fmax, 1e-3)))
            st["jx"] = 0.004 * math.sin(41 * tau)
        else:
            rate = 0.9
            st["f"] = min(1.0, (x * rate) ** 1.1)
            done = 1.0 / rate + 0.12
            if tau > done:
                tp = tau - done
                st["drop"] = 1.5 * tp + 0.5 * g * tp * tp
        st["bl"] = 0.82 if GAME == "souple" else 1.0
        return st
    # passage entre les scies
    delay = 0.12
    if s < 0.55:
        fmax = 0.1 + (s - 0.25) * 1.25
        rate = 0.25 + 1.2 * (s - 0.25)
        x = max(0.0, tau - delay)
        st["f"] = fmax * (1 - math.exp(-rate * x / fmax))
        st["jx"] = 0.006 * math.sin(47 * tau)
        st["jy"] = 0.005 * math.sin(59 * tau + 1)
    else:
        rate = 0.6 + 2.6 * (s - 0.55)
        x = max(0.0, tau - delay)
        st["f"] = min(1.0, (x * rate) ** 1.15)
        done = (1.0 ** (1 / 1.15)) / rate + delay
        if tau > done:
            tp = tau - done
            st["drop"] = 1.2 * tp + 0.5 * g * tp * tp
    st["bl"] = 0.88 + 0.08 * math.sin(18 * tau) * math.exp(-2 * tau)
    return st


_state_raw = state


def state(s, t):
    st = _state_raw(s, t)
    if GAME == "pics":  # hauteur des pointes sous l'objet : il s'enfonce entre les clous s'il est mou
        tau = t - math.sqrt(2 * 1.25 / 9.8)
        sink = 0.0
        if st["hit"] and not st["free"] and s >= 0.25:
            sink = min(1.0, (s - 0.25) / 0.45) * ease(tau / 0.35)
        st["lift"] = PICS_H * (1 - sink)
    return st


def cata_theta(s, t):
    """Angle de la bascule (positif : bout de l'objet en haut). Dur : elle claque d'un coup ; mou : elle s'enfonce lentement."""
    tau = t - math.sqrt(2 * 1.25 / 9.8)
    if tau <= 0:
        return CATA_TH
    return CATA_TH - 2 * CATA_TH * ease(tau / (0.07 + 0.45 * s))


def cata_traj(s):
    """Trajectoire simulée de la bille (temps, hauteur) + chocs (temps, force, « cloche »)."""
    key = round(s, 3)
    if key in _cata_cache:
        return _cata_cache[key]
    g, dt = 9.8, 1 / 600
    t_hit = math.sqrt(2 * 1.25 / g)
    T = 0.07 + 0.45 * s
    h = float(np.interp(s, [0, 0.2, 0.5, 0.75, 1.0], CATA_LIFT))
    cup = lambda th: CATA_ZP - CATA_L * math.sin(th) + 0.08 + CATA_R
    ts, zs, ev = [], [], []
    z, vz, free, done = cup(CATA_TH), 0.0, False, False
    t = 0.0
    while t < 9.0:
        th = cata_theta(s, t)
        if not free and not done:
            z = cup(th)
            if t >= t_hit + T:
                free, vz = True, math.sqrt(2 * g * h)
        elif free:
            vz -= g * dt
            z += vz * dt
            if vz > 0 and z + CATA_R >= CATA_BELL:  # ding !
                z = CATA_BELL - CATA_R
                ev.append((t, min(1.0, vz / 7.0), True))
                vz = -0.3 * vz
            c = cup(th)
            if vz < 0 and z <= c:
                z = c
                if -vz > 0.6:
                    ev.append((t, min(1.0, -vz / 9.0) * 0.6, False))
                    vz = -0.3 * vz
                else:
                    free, done = False, True
        else:
            z = cup(th)
        ts.append(t)
        zs.append(z)
        t += dt
    _cata_cache[key] = (np.array(ts), np.array(zs), ev)
    return _cata_cache[key]


_state_raw2 = state


def state(s, t):
    st = _state_raw2(s, t)
    if GAME == "catapulte":  # rien ne passe : l'objet s'écrase sur le plateau qui descend avec la bascule
        st["f"], st["drop"] = 0.0, 0.0
        st["jx"] += CATA_X0
        st["dz"] = (CATA_ZP + CATA_L * math.sin(cata_theta(s, t)) + 0.08) - PLANE
    return st


def deform(st):
    """Position de chaque sommet (N x 3) pour un état donné."""
    if st["free"] or not st["hit"]:
        a = st["a"]
        rad = r0_of(VH) * (1 + a)
        z = st["bottom"] + VH / (1 + a) ** 2
    else:
        f = st["f"]
        Vu, Vl = (1 - f) * VOL, f * VOL
        Ru = R0 * (1 + max(-0.1, st["a"]))
        if Vu > 1e-6:
            Ru = min(Ru, 1.25 * (3 * Vu / (4 * math.pi)) ** (1 / 3))
        if GAME == "sablier":  # la pâte reste dans la chambre de verre du haut
            Ru = min(Ru, SAB_R * 0.95)
        Hu = Vu / (math.pi * Ru ** 2 * KC) if Vu > 1e-9 else 0.0
        Rl = GAP if GAME in ("tube", "etoile", "coeur", "entonnoir", "tuyaux", "spirale", "escalier", "slalom", "sapin", "saucisses", "presse", "verre", "sablier") else min(R0 * st["bl"], HOLE * 0.9)
        if Vl > 1e-9:
            Rl = min(Rl, 1.1 * (3 * Vl / (4 * math.pi)) ** (1 / 3))
        af = AF if GAME in ("etoile", "coeur") else 1.0
        Hl = Vl / (math.pi * Rl ** 2 * KC * af) if Vl > 1e-9 else 0.0
        z = np.empty_like(VH)
        rad = np.empty_like(VH)
        low = VF < f
        if low.any():
            q = q_of(VF[low] / max(f, 1e-9))
            z[low] = PLANE - Hl + q * Hl - st["drop"]
            rad[low] = Rl * shape(q) * (SF[low] if GAME in ("etoile", "coeur") else 1.0)
            if GAME == "tamis":  # la partie passée est dans les spaghettis : on la cache dans la plaque
                z[low] = PLANE - SIEVE_TH / 2
                rad[low] = np.minimum(rad[low], R0)
            if GAME in ("barreaux", "fil", "lame", "croix"):  # la partie passée est dans les rubans : aplatie entre les barreaux
                z[low] = PLANE - (BAR_R if GAME == "barreaux" else FIL_R)
                rad[low] = np.minimum(rad[low], R0 * 0.9 if GAME == "barreaux" else 0.02)
            if GAME in ("tuyaux", "spirale", "escalier", "slalom", "sapin", "saucisses"):  # la partie passée est dans le boudin : cachée dans l'embouchure
                z[low] = PLANE - 0.05
                rad[low] = np.minimum(rad[low], GAP * 0.9)
            if GAME == "sablier":  # la partie passée est dans le col doré (le filet et la gelée en bas la montrent)
                z[low] = PLANE - 0.1
                rad[low] = np.minimum(rad[low], GAP * 0.9)
            if GAME == "verre":  # la partie passée est dans le verre : la pâte s'effile en filet sous la bouche
                qn = VF[low] / max(f, 1e-9)
                z[low] = PLANE - 0.22 * (1 - qn)
                rad[low] = 0.13 + (GAP * 0.85 - 0.13) * qn ** 0.7
        up = ~low
        if up.any():
            q = q_of((VF[up] - f) / max(1 - f, 1e-9))
            qc = st["flat"] if f < 0.02 else 0.0
            z[up] = PLANE + Hu * np.clip((q - qc) / (1 - qc), 0, None)
            rad[up] = Ru * shape(q)
        if 0.0 < f < 1.0 and GAME not in ("tube", "souple", "etoile", "coeur", "entonnoir", "tamis", "barreaux", "fil", "lame", "croix", "tuyaux", "spirale", "escalier", "slalom", "sapin", "saucisses", "presse", "verre", "sablier"):  # col de pâte entre les scies
            rad = np.maximum(rad, GAP * np.exp(-((z - PLANE) / 0.12) ** 2))
            rad = np.where(np.abs(z - PLANE) < 0.05, np.minimum(rad, GAP), rad)
        z = z if Vl > 0 else z
    kx = np.ones_like(rad)
    if GAME in ("engrenages", "rouleaux") and not (st["free"] or not st["hit"]):
        # entre les engrenages la pâte est laminée : très fine en x, large en y
        nip = (z < PLANE) & (z > GEAR_Z - GEAR_R * 0.9)
        kx = np.where(nip, np.minimum(1.0, GAP / np.maximum(rad, 1e-4)), 1.0)
        rad = np.where(nip, np.minimum(rad * 1.25, 0.6), rad)
    if GAME == "catapulte":
        z = z + st.get("dz", 0.0)
    if GAME == "pics":  # la partie au-dessus de la plaque est portée par les pointes
        z = np.where(z >= PLANE - 1e-6, z + st.get("lift", 0.0), z)
    if GAME == "entonnoir":  # au-dessus du goulot, la pâte épouse le cône de l'entonnoir
        rad = np.where(z >= PLANE, np.minimum(rad, GAP * 0.95 + (z - PLANE) * FUN_K * 0.97), rad)
    x = COS * rad * kx + st["jx"]
    y = SIN * rad + st["jy"]
    return np.stack([x, y, z], axis=1)


# ---------- scène Blender ----------
def build_scene(color, res, samples):
    import bpy, bmesh
    from mathutils import Vector
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene

    def mat(name, col, rough=0.5, metal=0.0, sss=0.0, emit=0.0):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*col, 1)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        if sss:
            b.inputs["Subsurface Weight"].default_value = sss
            b.inputs["Subsurface Radius"].default_value = (0.2, 0.2, 0.3)
        if emit:
            b.inputs["Emission Color"].default_value = (*col, 1)
            b.inputs["Emission Strength"].default_value = emit
        return m

    def marble():
        m = bpy.data.materials.new("marbre")
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Roughness"].default_value = 0.65
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 6
        n.inputs["Detail"].default_value = 12
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (0.55, 0.42, 0.75, 1)
        ramp.color_ramp.elements[1].color = (0.92, 0.6, 0.62, 1)
        ramp.color_ramp.elements[0].position = 0.42
        ramp.color_ramp.elements[1].position = 0.58
        nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.25
        nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
        return m

    def grey_marble():
        m = bpy.data.materials.new("marbre_gris")
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Roughness"].default_value = 0.35
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 3
        n.inputs["Detail"].default_value = 15
        n.inputs["Distortion"].default_value = 2.5
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (0.32, 0.33, 0.36, 1)
        ramp.color_ramp.elements[1].color = (0.82, 0.83, 0.85, 1)
        ramp.color_ramp.elements[0].position = 0.38
        ramp.color_ramp.elements[1].position = 0.62
        nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
        return m

    gold = mat("or", (1.0, 0.72, 0.15), 0.2, 1.0)
    chrome = mat("chrome", (0.9, 0.9, 0.92), 0.12, 1.0)
    stone = grey_marble() if STYLE == "marbre" else marble()
    # socle percé (hexagonal ou rond)
    if STYLE == "marbre":
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1.85, depth=4, location=(0, 0, -2))
    else:
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=1.75, depth=4, location=(0, 0, -2),
                                            rotation=(0, 0, math.radians(30)))
    ped = bpy.context.object
    ped.data.materials.append(stone)
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=HOLE, depth=6, location=(0, 0, -2))
    cut = bpy.context.object
    mod = ped.modifiers.new("trou", "BOOLEAN")
    mod.operation, mod.object = "DIFFERENCE", cut
    bpy.context.view_layer.objects.active = ped
    bpy.ops.object.modifier_apply(modifier="trou")
    bpy.data.objects.remove(cut)
    bpy.ops.object.shade_flat()
    if STYLE == "marbre":
        bpy.ops.object.shade_smooth()
    # arêtes dorées et bord du trou
    top = [] if STYLE == "marbre" else [ped.matrix_world @ v.co for v in ped.data.vertices if abs((ped.matrix_world @ v.co).z) < 1e-3
           and (ped.matrix_world @ v.co).xy.length > 1.5]
    corners = sorted({(round(v.x, 4), round(v.y, 4)) for v in top}, key=lambda c: math.atan2(c[1], c[0]))
    if STYLE == "marbre":  # bagues dorées et rondelle autour du trou
        for z in (-0.04, -1.0):  # anneaux dorés autour du socle (pas un disque plein)
            bpy.ops.mesh.primitive_torus_add(major_radius=1.85, minor_radius=0.05, major_segments=128, location=(0, 0, z))
            bpy.context.object.data.materials.append(gold)
            bpy.ops.object.shade_smooth()
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=HOLE + 0.28, depth=0.04, location=(0, 0, 0.01))
        washer = bpy.context.object
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=HOLE, depth=1, location=(0, 0, 0))
        hcut = bpy.context.object
        wm = washer.modifiers.new("trou", "BOOLEAN")
        wm.operation, wm.object = "DIFFERENCE", hcut
        bpy.context.view_layer.objects.active = washer
        bpy.ops.object.modifier_apply(modifier="trou")
        bpy.data.objects.remove(hcut)
        washer.data.materials.clear()
        washer.data.materials.append(gold)
    for k, (x, y) in enumerate(corners):
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.025, depth=4, location=(x, y, -2))
        bpy.context.object.data.materials.append(gold)
        x2, y2 = corners[(k + 1) % 6]
        L = math.hypot(x2 - x, y2 - y)
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.025, depth=L, location=((x + x2) / 2, (y + y2) / 2, 0),
                                            rotation=(0, math.pi / 2, math.atan2(y2 - y, x2 - x)))
        bpy.context.object.data.materials.append(gold)
    if STYLE != "marbre":
        bpy.ops.mesh.primitive_torus_add(major_radius=HOLE + 0.02, minor_radius=0.03, location=(0, 0, 0))
        bpy.context.object.data.materials.append(gold)
    # intérieur du trou bien sombre
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=HOLE - 0.005, depth=0.01, location=(0, 0, -1.4))
    bpy.context.object.data.materials.append(mat("fond", (0.02, 0.01, 0.01), 0.9))
    blades = []
    if GAME == "tube":
        glass = bpy.data.materials.new("verre")
        glass.use_nodes = True
        gb = glass.node_tree.nodes["Principled BSDF"]
        gb.inputs["Base Color"].default_value = (0.9, 0.97, 1.0, 1)
        gb.inputs["Roughness"].default_value = 0.02
        gb.inputs["Alpha"].default_value = 0.22  # verre translucide : on voit la capsule dedans
        gb.inputs["Coat Weight"].default_value = 1.0
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=TUBE_IN + 0.06, depth=TUBE_TOP + 1.5,
                                            location=(0, 0, (TUBE_TOP - 1.5) / 2))
        tube = bpy.context.object
        sol = tube.modifiers.new("epaisseur", "SOLIDIFY")
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=TUBE_IN, depth=TUBE_TOP + 2, location=(0, 0, (TUBE_TOP - 1.5) / 2))
        inner = bpy.context.object
        mod = tube.modifiers.new("creux", "BOOLEAN")
        mod.operation, mod.object = "DIFFERENCE", inner
        bpy.context.view_layer.objects.active = tube
        tube.modifiers.remove(sol)
        bpy.ops.object.modifier_apply(modifier="creux")
        bpy.data.objects.remove(inner)
        bpy.ops.object.shade_smooth()
        tube.data.materials.clear()
        tube.data.materials.append(glass)
        bpy.ops.mesh.primitive_torus_add(major_radius=TUBE_IN + 0.03, minor_radius=0.045, location=(0, 0, TUBE_TOP))
        bpy.context.object.data.materials.append(gold)
        bpy.ops.mesh.primitive_torus_add(major_radius=TUBE_IN + 0.08, minor_radius=0.04, location=(0, 0, 0.02))
        bpy.context.object.data.materials.append(gold)
    HOSE.clear()
    if GAME == "souple":  # tuyau de caoutchouc translucide (surface de révolution recalculée à chaque image)
        rub = bpy.data.materials.new("caoutchouc")
        rub.use_nodes = True
        rb = rub.node_tree.nodes["Principled BSDF"]
        rb.inputs["Base Color"].default_value = (0.03, 0.32, 0.36, 1)
        rb.inputs["Roughness"].default_value = 0.18
        # caoutchouc opaque : on voit la bosse descendre comme un serpent qui avale
        rb.inputs["Coat Weight"].default_value = 1.0
        na = 64
        zs = np.linspace(-1.4, TUBE_TOP, 140)
        hv = [(0, 0, 0)] * (len(zs) * na)
        hf = [(i * na + k, i * na + (k + 1) % na, (i + 1) * na + (k + 1) % na, (i + 1) * na + k)
              for i in range(len(zs) - 1) for k in range(na)]
        hme = bpy.data.meshes.new("tuyau")
        hme.from_pydata(hv, [], hf)
        hme.update()
        for pl in hme.polygons:
            pl.use_smooth = True
        hme.materials.append(rub)
        ho = bpy.data.objects.new("tuyau", hme)
        sc.collection.objects.link(ho)
        sol = ho.modifiers.new("ep", "SOLIDIFY")
        sol.thickness, sol.offset = HOSE_W, 1.0
        HOSE.extend([ho, na, zs])
        bpy.ops.mesh.primitive_torus_add(major_radius=HOSE_R + HOSE_W + 0.06, minor_radius=0.05, location=(0, 0, 0.04))
        bpy.context.object.data.materials.append(gold)
        bpy.ops.object.shade_smooth()
    if GAME == "engrenages":  # deux engrenages qui tournent en sens inverse
        teeth_n = 12
        stp = 2 * math.pi / teeth_n
        outline = []
        for k in range(teeth_n):
            a0 = k * stp
            for frac, rr in ((0.0, 0.55), (0.12, GEAR_R), (0.45, GEAR_R), (0.57, 0.55)):
                outline.append((rr * math.cos(a0 + frac * stp), rr * math.sin(a0 + frac * stp)))
        # maillage construit à la main (faces en éventail depuis le centre : pas de mauvaise triangulation)
        nO = len(outline)
        gverts = [(x, y, -0.75) for x, y in outline] + [(x, y, 0.75) for x, y in outline] + [(0, 0, -0.75), (0, 0, 0.75)]
        cF, cB = 2 * nO, 2 * nO + 1
        gfaces = []
        for i in range(nO):
            j = (i + 1) % nO
            gfaces.append((i, j, nO + j, nO + i))
            gfaces.append((cF, j, i))
            gfaces.append((cB, nO + i, nO + j))
        gb = bmesh.new()
        bvs = [gb.verts.new(v) for v in gverts]
        for f in gfaces:
            gb.faces.new([bvs[i] for i in f])
        bmesh.ops.recalc_face_normals(gb, faces=gb.faces[:])
        gmesh = bpy.data.meshes.new("engrenage")
        gb.to_mesh(gmesh)
        gb.free()
        gmat = grey_marble() if STYLE == "marbre" else stone
        if STYLE == "marbre":  # engrenages plus foncés pour se détacher du fond clair
            r = gmat.node_tree.nodes["Color Ramp"].color_ramp
            r.elements[0].color = (0.16, 0.17, 0.19, 1)
            r.elements[1].color = (0.5, 0.51, 0.54, 1)
            gmat.node_tree.nodes["Noise Texture"].inputs["Scale"].default_value = 1.2
        gmesh.materials.append(gmat)
        for side in (-1, 1):
            g = bpy.data.objects.new("engrenage", gmesh)
            sc.collection.objects.link(g)
            g.location = (side * GEAR_X, 0, GEAR_Z)
            g.rotation_euler = (math.pi / 2, 0, 0)
            g["sens"] = side
            blades.append(g)
            bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.16, depth=1.56, location=(side * GEAR_X, 0, GEAR_Z),
                                                rotation=(math.pi / 2, 0, 0))
            bpy.context.object.data.materials.append(gold)
            bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.045, depth=GEAR_Z - GEAR_R * 0.6,
                                                location=(side * GEAR_X, -0.5, (GEAR_Z - GEAR_R * 0.6) / 2))
            bpy.context.object.data.materials.append(chrome)
    if GAME == "rouleaux":  # deux rouleaux de pâtissier en marbre blanc veiné, poignées et bagues dorées
        wm = bpy.data.materials.new("marbre_blanc")
        wm.use_nodes = True
        nt = wm.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Roughness"].default_value = 0.18
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 2.2
        n.inputs["Detail"].default_value = 15
        n.inputs["Distortion"].default_value = 3.5
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (0.25, 0.26, 0.3, 1)
        ramp.color_ramp.elements[1].color = (0.95, 0.95, 0.96, 1)
        ramp.color_ramp.elements[0].position = 0.47
        ramp.color_ramp.elements[1].position = 0.53
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
        nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
        for side in (-1, 1):
            bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=GEAR_R, depth=2.1, location=(side * GEAR_X, 0, GEAR_Z),
                                                rotation=(math.pi / 2, 0, 0))
            r = bpy.context.object
            r.data.materials.append(wm)
            bpy.ops.object.shade_smooth()
            bev = r.modifiers.new("bev", "BEVEL")
            bev.width, bev.segments = 0.06, 4
            r["sens"] = side
            blades.append(r)
            for yy in (-1.0, 1.0):  # bagues dorées aux bouts
                bpy.ops.mesh.primitive_torus_add(major_radius=GEAR_R - 0.02, minor_radius=0.045, location=(side * GEAR_X, yy * 0.95, GEAR_Z),
                                                 rotation=(math.pi / 2, 0, 0))
                bpy.context.object.data.materials.append(gold)
            # axe + poignées dorées
            bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.09, depth=3.3, location=(side * GEAR_X, 0, GEAR_Z),
                                                rotation=(math.pi / 2, 0, 0))
            bpy.context.object.data.materials.append(gold)
            for yy in (-1, 1):
                bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.17, depth=0.55, location=(side * GEAR_X, yy * 1.6, GEAR_Z),
                                                    rotation=(math.pi / 2, 0, 0))
                h = bpy.context.object
                h.data.materials.append(gold)
                bpy.ops.object.shade_smooth()
                bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.05, depth=GEAR_Z,
                                                    location=(side * GEAR_X, yy * 1.6, GEAR_Z / 2))
                bpy.context.object.data.materials.append(chrome)
    if GAME == "fil":  # un seul fil d'or tendu entre deux colonnes chromées coiffées de boules dorées
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=FIL_R, depth=2.34, location=(0, 0, STAR_TOP - FIL_R),
                                            rotation=(math.pi / 2, 0, 0))
        bpy.context.object.data.materials.append(gold)
        bpy.ops.object.shade_smooth()
        for side in (-1, 1):
            bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.08, depth=STAR_TOP + 0.1,
                                                location=(0, side * 1.17, (STAR_TOP + 0.1) / 2))
            bpy.context.object.data.materials.append(chrome)
            bpy.ops.object.shade_smooth()
            bpy.ops.mesh.primitive_torus_add(major_radius=0.1, minor_radius=0.035, location=(0, side * 1.17, STAR_TOP - FIL_R),
                                             rotation=(math.pi / 2, 0, 0))
            bpy.context.object.data.materials.append(gold)
            bpy.ops.object.shade_smooth()
            bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.13, location=(0, side * 1.17, STAR_TOP + 0.18))
            bpy.context.object.data.materials.append(gold)
            bpy.ops.object.shade_smooth()
    if GAME == "lame":  # grande lame chromée posée sur le socle, tranchant doré vers le haut, au-dessus du trou
        top_z, half_y = STAR_TOP - FIL_R, 0.95
        w = (top_z + 0.6) * math.tan(LAME_A)
        verts = [(0, -half_y, top_z), (w, -half_y, -0.6), (-w, -half_y, -0.6), (0, half_y, top_z), (w, half_y, -0.6), (-w, half_y, -0.6)]
        faces = [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (0, 2, 5, 3), (1, 4, 5, 2)]
        me = bpy.data.meshes.new("lame")
        me.from_pydata(verts, [], faces)
        me.update()
        ob = bpy.data.objects.new("lame", me)
        bpy.context.collection.objects.link(ob)
        ob.data.materials.append(gold)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.normals_make_consistent(inside=False)
        bpy.ops.object.mode_set(mode="OBJECT")
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=FIL_R, depth=2 * half_y, location=(0, 0, top_z),
                                            rotation=(math.pi / 2, 0, 0))
        bpy.context.object.data.materials.append(chrome)
        bpy.ops.object.shade_smooth()
        for side in (-1, 1):  # talons dorés aux deux bouts de la lame
            bpy.ops.mesh.primitive_cube_add(size=1, location=(0, side * (half_y + 0.06), top_z / 2))
            c = bpy.context.object
            c.scale = (0.2, 0.12, top_z)
            c.data.materials.append(chrome)
    if GAME == "croix":  # deux fils d'or croisés en X entre quatre colonnes chromées coiffées de boules dorées
        for k, ang in enumerate((math.pi / 4, -math.pi / 4)):
            bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=FIL_R, depth=2.6,
                                                location=(0, 0, STAR_TOP - FIL_R - 2 * FIL_R * k),
                                                rotation=(math.pi / 2, 0, ang))
            bpy.context.object.data.materials.append(gold)
            bpy.ops.object.shade_smooth()
        for ang in (math.pi / 4, 3 * math.pi / 4, 5 * math.pi / 4, 7 * math.pi / 4):
            cx, cy = 1.3 * math.cos(ang), 1.3 * math.sin(ang)
            bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.08, depth=STAR_TOP + 0.1, location=(cx, cy, (STAR_TOP + 0.1) / 2))
            bpy.context.object.data.materials.append(chrome)
            bpy.ops.object.shade_smooth()
            bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.13, location=(cx, cy, STAR_TOP + 0.18))
            bpy.context.object.data.materials.append(gold)
            bpy.ops.object.shade_smooth()
    if GAME == "barreaux":  # rangée de barreaux dorés serrés, sur un cadre doré porté par 4 colonnes
        for by in BAR_YS:
            bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=BAR_R, depth=2.3, location=(by, 0, STAR_TOP - BAR_R),
                                                rotation=(math.pi / 2, 0, 0))
            bpy.context.object.data.materials.append(gold)
            bpy.ops.object.shade_smooth()
        for side in (-1, 1):
            bpy.ops.mesh.primitive_cube_add(size=1, location=(0, side * 1.17, STAR_TOP - BAR_R))
            fr = bpy.context.object
            fr.scale = (1.5, 0.14, 0.18)
            fr.data.materials.append(gold)
            bev = fr.modifiers.new("b", "BEVEL")
            bev.width, bev.segments = 0.03, 3
            for xx in (-0.62, 0.62):
                bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.07, depth=STAR_TOP - 0.15,
                                                    location=(xx, side * 1.17, (STAR_TOP - 0.15) / 2))
                bpy.context.object.data.materials.append(chrome)
                bpy.ops.object.shade_smooth()
    if GAME == "tamis":  # passoire : plaque percée de 19 petits trous
        plate_mat = mat("plaque", (0.95, 0.95, 0.97), 0.15, 1.0)
        th = SIEVE_TH
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1.3, depth=th, location=(0, 0, STAR_TOP - th / 2))
        plate = bpy.context.object
        cutters = []
        for hx, hy in SIEVE_HOLES:
            bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=SIEVE_R, depth=2, location=(hx, hy, STAR_TOP))
            cutters.append(bpy.context.object)
        bpy.ops.object.select_all(action="DESELECT")
        for c in cutters:
            c.select_set(True)
        bpy.context.view_layer.objects.active = cutters[0]
        bpy.ops.object.join()
        scut = bpy.context.object
        mod = plate.modifiers.new("trous", "BOOLEAN")
        mod.operation, mod.object = "DIFFERENCE", scut
        bpy.context.view_layer.objects.active = plate
        bpy.ops.object.modifier_apply(modifier="trous")
        bpy.data.objects.remove(scut)
        bpy.ops.object.shade_flat()
    if GAME in ("etoile", "coeur"):  # plaque dorée épaisse percée d'une étoile (ou d'un cœur), posée sur 4 colonnes
        plate_mat = mat("plaque", (0.95, 0.95, 0.97), 0.15, 1.0)
        th = 0.22
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1.3, depth=th, location=(0, 0, STAR_TOP - th / 2))
        plate = bpy.context.object
        tt = np.linspace(0, 2 * math.pi, 200, endpoint=False)
        rr = cut_r(tt)
        n = len(tt)
        sv = [(rr[i] * math.cos(tt[i]), rr[i] * math.sin(tt[i]), z) for z in (STAR_TOP - 1, STAR_TOP + 1) for i in range(n)]
        sf = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        smesh = bpy.data.meshes.new("etoile")
        smesh.from_pydata(sv, [], sf)
        smesh.update()
        scut = bpy.data.objects.new("etoile", smesh)
        sc.collection.objects.link(scut)
        mod = plate.modifiers.new("etoile", "BOOLEAN")
        mod.operation, mod.object = "DIFFERENCE", scut
        bpy.context.view_layer.objects.active = plate
        bpy.ops.object.modifier_apply(modifier="etoile")
        bpy.data.objects.remove(scut)
        if GAME == "coeur":  # liseré doré qui dessine le cœur sur la plaque
            bv = [(r_ * math.cos(tt[i]), r_ * math.sin(tt[i]), STAR_TOP + 0.006) for r_s in (0.0, 0.06) for i, r_ in
                  ((i, rr[i] + r_s) for i in range(n))]
            bf = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
            bmesh_ = bpy.data.meshes.new("lisere")
            bmesh_.from_pydata(bv, [], bf)
            lis = bpy.data.objects.new("lisere", bmesh_)
            sc.collection.objects.link(lis)
            lis.data.materials.append(gold)
            sol = lis.modifiers.new("ep", "SOLIDIFY")
            sol.thickness = 0.02
    if GAME in ("etoile", "coeur", "tamis"):
        plate.data.materials.clear()
        plate.data.materials.append(plate_mat)
        bpy.ops.mesh.primitive_torus_add(major_radius=1.3, minor_radius=0.06, major_segments=128, location=(0, 0, STAR_TOP - th / 2))
        bpy.context.object.data.materials.append(gold)
        bpy.ops.object.shade_smooth()
        for k in range(4):
            ang = math.pi / 4 + k * math.pi / 2
            bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.07, depth=STAR_TOP - th,
                                                location=(1.12 * math.cos(ang), 1.12 * math.sin(ang), (STAR_TOP - th) / 2))
            bpy.context.object.data.materials.append(gold)
            bpy.ops.object.shade_smooth()
    if GAME == "grille":  # grille de barreaux, ouverture carrée au centre
        steel = mat("acier", (0.85, 0.85, 0.9), 0.18, 1.0)
        for i, c in enumerate([-1.0, -0.62, -GAP - 0.05, GAP + 0.05, 0.62, 1.0]):
            for axis in (0, 1):
                z = PLANE - 0.05 - (0.1 if axis else 0.0)
                loc = (c, 0, z) if axis == 0 else (0, c, z)
                rot = (math.pi / 2, 0, 0) if axis == 0 else (0, math.pi / 2, 0)
                bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.05, depth=2.4, location=loc, rotation=rot)
                bpy.context.object.data.materials.append(steel)
                bpy.ops.object.shade_smooth()
        for c in (-1.2, 1.2):  # cadre doré
            for axis in (0, 1):
                loc = (c, 0, PLANE - 0.1) if axis == 0 else (0, c, PLANE - 0.1)
                rot = (math.pi / 2, 0, 0) if axis == 0 else (0, math.pi / 2, 0)
                bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.07, depth=2.54, location=loc, rotation=rot)
                bpy.context.object.data.materials.append(gold)
    CATA.clear()
    if GAME == "catapulte":  # bascule dorée sur pivot, bille d'acier, tube de verre à 3 niveaux, cloche dorée
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=HOLE + 0.12, depth=0.04, location=(0, 0, 0.02))
        bpy.context.object.data.materials.append(gold)  # cache le trou du socle
        bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.32, radius2=0.06, depth=CATA_ZP, location=(CATA_XP, 0, CATA_ZP / 2))
        bpy.context.object.data.materials.append(gold)
        bpy.ops.object.empty_add(location=(CATA_XP, 0, CATA_ZP))
        piv = bpy.context.object
        parts = []
        bpy.ops.mesh.primitive_cube_add(size=1, location=(CATA_XP, 0, CATA_ZP + 0.02))
        pl = bpy.context.object
        pl.scale = (2 * CATA_L + 0.5, 0.42, 0.08)
        pl.data.materials.append(chrome)
        parts.append(pl)
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.52, depth=0.04, location=(CATA_X0, 0, CATA_ZP + 0.08))
        bpy.context.object.data.materials.append(gold)
        parts.append(bpy.context.object)
        bpy.ops.mesh.primitive_torus_add(major_radius=CATA_R * 0.95, minor_radius=0.04, location=(CATA_XP + CATA_L, 0, CATA_ZP + 0.09))
        bpy.context.object.data.materials.append(gold)
        parts.append(bpy.context.object)
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.05, depth=0.5, location=(CATA_XP, 0, CATA_ZP), rotation=(math.pi / 2, 0, 0))
        bpy.context.object.data.materials.append(gold)  # axe
        for o in parts:
            o.parent = piv
            o.matrix_parent_inverse = piv.matrix_world.inverted()
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=CATA_R, location=(CATA_XP + CATA_L, 0, 1.0))
        ball = bpy.context.object
        ball.data.materials.append(chrome)
        bpy.ops.object.shade_smooth()
        cglass = bpy.data.materials.new("verre")
        cglass.use_nodes = True
        gb = cglass.node_tree.nodes["Principled BSDF"]
        gb.inputs["Base Color"].default_value = (0.9, 0.97, 1.0, 1)
        gb.inputs["Roughness"].default_value = 0.02
        gb.inputs["Transmission Weight"].default_value = 1.0
        gb.inputs["IOR"].default_value = 1.08
        bx = CATA_XP + CATA_L
        z0t, z1t = 1.4, CATA_BELL + 0.02
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=CATA_TUBE, depth=z1t - z0t, location=(bx, 0, (z0t + z1t) / 2))
        tube = bpy.context.object
        sol = tube.modifiers.new("ep", "SOLIDIFY")
        sol.thickness = 0.025
        tube.data.materials.append(cglass)
        bpy.ops.object.shade_smooth()
        tube.visible_shadow = False
        bm_ = bmesh.new()
        bm_.from_mesh(tube.data)
        caps = [f for f in bm_.faces if abs(f.normal.z) > 0.9]
        bmesh.ops.delete(bm_, geom=caps, context="FACES")
        bm_.to_mesh(tube.data)
        bm_.free()
        zl = CATA_ZP + CATA_L * math.sin(CATA_TH) + 0.08 + CATA_R
        for lv, col in zip(CATA_LIFT[3:0:-1], [(0.2, 0.8, 0.3), (1.0, 0.8, 0.1), (1.0, 0.35, 0.1)]):  # 3 niveaux
            bpy.ops.mesh.primitive_torus_add(major_radius=CATA_TUBE + 0.04, minor_radius=0.035, location=(bx, 0, zl + lv + CATA_R))
            bpy.context.object.data.materials.append(mat(f"niv{lv}", col, 0.3, 0.2, emit=0.6))
            bpy.ops.object.shade_smooth()
        for zr in (z0t, z1t):
            bpy.ops.mesh.primitive_torus_add(major_radius=CATA_TUBE + 0.03, minor_radius=0.045, location=(bx, 0, zr))
            bpy.context.object.data.materials.append(gold)
            bpy.ops.object.shade_smooth()
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.035, depth=CATA_BELL + 0.6, location=(bx + 0.42, 0.1, (CATA_BELL + 0.6) / 2))
        bpy.context.object.data.materials.append(gold)  # potence
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.03, depth=0.42, location=(bx + 0.21, 0.1, CATA_BELL + 0.55), rotation=(0, math.pi / 2, 0))
        bpy.context.object.data.materials.append(gold)
        bpy.ops.object.empty_add(location=(bx, 0, CATA_BELL + 0.55))
        bell_piv = bpy.context.object
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.34, location=(bx, 0, CATA_BELL + 0.2))
        bell = bpy.context.object
        bell.scale = (1, 1, 0.9)
        bmb = bmesh.new()
        bmb.from_mesh(bell.data)
        bmesh.ops.delete(bmb, geom=[v for v in bmb.verts if v.co.z < -0.05], context="VERTS")
        bmb.to_mesh(bell.data)
        bmb.free()
        bsol = bell.modifiers.new("ep", "SOLIDIFY")
        bsol.thickness = 0.03
        bell.data.materials.append(gold)
        bpy.ops.object.shade_smooth()
        bell.parent = bell_piv
        bell.matrix_parent_inverse = bell_piv.matrix_world.inverted()
        CATA.extend([piv, ball, bell_piv])
    if GAME == "pics":  # plaque d'acier sombre percée, forêt de pics dorés, 4 pieds dorés
        steel = mat("acier_sombre", (0.2, 0.2, 0.24), 0.3, 1.0)
        th = 0.16
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1.3, depth=th, location=(0, 0, PICS_Z - th / 2))
        plate = bpy.context.object
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=PICS_GAP, depth=1, location=(0, 0, PICS_Z))
        hc = bpy.context.object
        pm = plate.modifiers.new("trou", "BOOLEAN")
        pm.operation, pm.object = "DIFFERENCE", hc
        bpy.context.view_layer.objects.active = plate
        bpy.ops.object.modifier_apply(modifier="trou")
        bpy.data.objects.remove(hc)
        plate.data.materials.append(steel)
        bpy.ops.mesh.primitive_torus_add(major_radius=1.3, minor_radius=0.05, major_segments=128, location=(0, 0, PICS_Z - th / 2))
        bpy.context.object.data.materials.append(gold)
        bpy.ops.object.shade_smooth()
        bpy.ops.mesh.primitive_torus_add(major_radius=PICS_GAP + 0.01, minor_radius=0.03, major_segments=64, location=(0, 0, PICS_Z))
        bpy.context.object.data.materials.append(gold)
        bpy.ops.object.shade_smooth()
        bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.045, radius2=0.0, depth=PICS_H, location=(0, 0, 0))
        cone = bpy.context.object
        cone.data.materials.append(gold)
        bpy.ops.object.shade_smooth()
        sp_ = 0.16
        n_ = 0
        for i in range(-9, 10):
            for j in range(-9, 10):
                x0 = (i + 0.5 * (j % 2)) * sp_
                y0 = j * sp_ * 0.87
                rr = math.hypot(x0, y0)
                if rr < PICS_GAP + 0.07 or rr > 1.2:
                    continue
                ob = cone if n_ == 0 else bpy.data.objects.new("pic", cone.data)
                if n_:
                    sc.collection.objects.link(ob)
                ob.location = (x0, y0, PICS_Z + PICS_H / 2)
                n_ += 1
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.07, depth=PICS_Z - th,
                                                location=(1.12 * math.cos(a), 1.12 * math.sin(a), (PICS_Z - th) / 2))
            bpy.context.object.data.materials.append(gold)
            bpy.ops.object.shade_smooth()
    if GAME == "entonnoir":  # entonnoir de verre clair (cône + goulot), bord et bague dorés, 3 pieds dorés
        fglass = bpy.data.materials.new("verre")
        fglass.use_nodes = True
        gb = fglass.node_tree.nodes["Principled BSDF"]
        gb.inputs["Base Color"].default_value = (0.9, 0.97, 1.0, 1)
        gb.inputs["Roughness"].default_value = 0.02
        gb.inputs["Transmission Weight"].default_value = 1.0
        gb.inputs["IOR"].default_value = 1.08
        rg = FUN_GAP + 0.02
        zs = np.concatenate([np.linspace(FUN_TOP, FUN_NECK + 0.08, 24), FUN_NECK + 0.08 * (1 - np.sin(np.linspace(0, math.pi / 2, 6)[1:])),
                             np.linspace(FUN_NECK - 0.05, FUN_NECK - 0.7, 8)])
        rs_ = np.where(zs >= FUN_NECK, rg + (zs - FUN_NECK) * FUN_K, rg)
        na_ = 96
        al = np.linspace(0, 2 * math.pi, na_, endpoint=False)
        fv = [(r * math.cos(a), r * math.sin(a), z) for r, z in zip(rs_, zs) for a in al]
        ff = [(i * na_ + j, (i + 1) * na_ + j, (i + 1) * na_ + (j + 1) % na_, i * na_ + (j + 1) % na_)
              for i in range(len(zs) - 1) for j in range(na_)]
        fme = bpy.data.meshes.new("entonnoir")
        fme.from_pydata(fv, [], ff)
        fob = bpy.data.objects.new("entonnoir", fme)
        sc.collection.objects.link(fob)
        fme.materials.append(fglass)
        for poly in fme.polygons:
            poly.use_smooth = True
        fsol = fob.modifiers.new("ep", "SOLIDIFY")
        fsol.thickness = 0.035
        fob.visible_shadow = False  # sans caustiques, un verre qui fait de l'ombre rendrait la pâte noire
        bpy.ops.mesh.primitive_torus_add(major_radius=FUN_RIM + 0.02, minor_radius=0.05, major_segments=128, location=(0, 0, FUN_TOP))
        bpy.context.object.data.materials.append(gold)
        bpy.ops.object.shade_smooth()
        bpy.ops.mesh.primitive_torus_add(major_radius=rg + 0.04, minor_radius=0.045, major_segments=64, location=(0, 0, FUN_NECK - 0.05))
        bpy.context.object.data.materials.append(gold)
        bpy.ops.object.shade_smooth()
        bpy.ops.mesh.primitive_torus_add(major_radius=rg + 0.03, minor_radius=0.035, major_segments=64, location=(0, 0, FUN_NECK - 0.7))
        bpy.context.object.data.materials.append(gold)
        bpy.ops.object.shade_smooth()
        for k in range(4):  # pieds dorés du bord jusqu'au socle, en diagonale (aucun derrière le goulot)
            a = math.pi / 4 + k * math.pi / 2
            x0, y0 = (FUN_RIM + 0.02) * math.cos(a), (FUN_RIM + 0.02) * math.sin(a)
            bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.045, depth=FUN_TOP, location=(x0, y0, FUN_TOP / 2))
            bpy.context.object.data.materials.append(gold)
            bpy.ops.object.shade_smooth()
    TRAMP.clear()
    if GAME == "trampoline":  # toile noire élastique tendue dans un cadre doré, ressorts dorés, 6 pieds dorés
        nr, na_ = 28, 128
        rs_ = TRAMP_HOLE + (TRAMP_R - TRAMP_HOLE) * np.linspace(0, 1, nr) ** 1.3
        al = np.linspace(0, 2 * math.pi, na_, endpoint=False)
        verts = [(r * math.cos(a), r * math.sin(a), PLANE) for r in rs_ for a in al]
        faces = [(i * na_ + j, i * na_ + (j + 1) % na_, (i + 1) * na_ + (j + 1) % na_, (i + 1) * na_ + j)
                 for i in range(nr - 1) for j in range(na_)]
        me = bpy.data.meshes.new("toile")
        me.from_pydata(verts, [], faces)
        tob = bpy.data.objects.new("toile", me)
        sc.collection.objects.link(tob)
        tm = bpy.data.materials.new("toile")
        tm.use_nodes = True
        tnt = tm.node_tree
        tb = tnt.nodes["Principled BSDF"]
        tb.inputs["Roughness"].default_value = 0.55
        tb.inputs["Base Color"].default_value = (0.015, 0.025, 0.07, 1)  # toile bleu nuit
        tb.inputs["Sheen Weight"].default_value = 0.12
        me.materials.append(tm)
        for poly in me.polygons:
            poly.use_smooth = True
        sol = tob.modifiers.new("ep", "SOLIDIFY")
        sol.thickness = 0.03
        bpy.ops.mesh.primitive_torus_add(major_radius=TRAMP_R + 0.17, minor_radius=0.07, major_segments=128, location=(0, 0, PLANE))
        bpy.context.object.data.materials.append(gold)
        bpy.ops.object.shade_smooth()
        bpy.ops.mesh.primitive_torus_add(major_radius=TRAMP_HOLE + 0.015, minor_radius=0.025, major_segments=64, location=(0, 0, PLANE))
        hr = bpy.context.object
        hr.data.materials.append(gold)
        bpy.ops.object.shade_smooth()
        for k in range(32):  # ressorts entre la toile et le cadre
            a = 2 * math.pi * k / 32
            rm = TRAMP_R + 0.08
            bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.018, depth=0.17, location=(rm * math.cos(a), rm * math.sin(a), PLANE),
                                                rotation=(0, math.pi / 2, a))
            bpy.context.object.data.materials.append(chrome)
        for k in range(6):
            a = 2 * math.pi * k / 6 + math.pi / 6
            rl = TRAMP_R + 0.17
            bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.045, depth=PLANE, location=(rl * math.cos(a), rl * math.sin(a), PLANE / 2))
            bpy.context.object.data.materials.append(gold)
            bpy.ops.object.shade_smooth()
        TRAMP.extend([tob, hr, np.array(verts, dtype=np.float64)])
    PRESS.clear()
    if GAME == "presse":  # plaque dorée percée sur 4 colonnes, bâti en acier, tête de presse + tige
        steel = mat("acier", (0.8, 0.82, 0.86), 0.15, 1.0)
        th = 0.2
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1.3, depth=th, location=(0, 0, PRESS_TOP - th / 2))
        plate = bpy.context.object
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=PRESS_HOLE, depth=2, location=(0, 0, PRESS_TOP))
        hc = bpy.context.object
        pm = plate.modifiers.new("trou", "BOOLEAN")
        pm.operation, pm.object = "DIFFERENCE", hc
        bpy.context.view_layer.objects.active = plate
        bpy.ops.object.modifier_apply(modifier="trou")
        bpy.data.objects.remove(hc)
        plate.data.materials.clear()
        plate.data.materials.append(gold)
        bpy.ops.object.shade_smooth()
        for k in range(4):
            ang = math.pi / 4 + k * math.pi / 2
            bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.07, depth=PRESS_TOP - th,
                                                location=(1.12 * math.cos(ang), 1.12 * math.sin(ang), (PRESS_TOP - th) / 2))
            bpy.context.object.data.materials.append(gold)
            bpy.ops.object.shade_smooth()
        ztop = PRESS_TOP + 5.2
        for cx in (-1.25, 1.25):  # montants du bâti
            bpy.ops.mesh.primitive_cube_add(size=1, location=(cx, 0.35, (PRESS_TOP + ztop) / 2), scale=(0.2, 0.2, ztop - PRESS_TOP))
            bpy.context.object.data.materials.append(steel)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.35, ztop), scale=(2.7, 0.3, 0.35))
        bpy.context.object.data.materials.append(steel)
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=0.78, depth=0.32, location=(0, 0, 0))
        head = bpy.context.object
        bv = head.modifiers.new("biseau", "BEVEL")
        bv.width, bv.segments = 0.03, 3
        head.data.materials.append(steel)
        bpy.ops.object.shade_smooth()
        bpy.ops.mesh.primitive_torus_add(major_radius=0.78, minor_radius=0.04, major_segments=96, location=(0, 0, 0))
        ring = bpy.context.object
        ring.data.materials.append(gold)
        bpy.ops.object.shade_smooth()
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.16, depth=8, location=(0, 0, 0))
        rod = bpy.context.object
        rod.data.materials.append(gold)
        bpy.ops.object.shade_smooth()
        PRESS.extend([head, ring, rod])
    VERRE.clear()
    if GAME == "verre":  # verre ballon sur pied, bord doré ; la gelée et le filet sont recalculés à chaque image
        vglass = bpy.data.materials.new("verre")
        vglass.use_nodes = True
        gb = vglass.node_tree.nodes["Principled BSDF"]
        gb.inputs["Base Color"].default_value = (0.9, 0.97, 1.0, 1)
        gb.inputs["Roughness"].default_value = 0.02
        gb.inputs["Transmission Weight"].default_value = 1.0  # verre clair : on voit bien la gelée colorée
        gb.inputs["IOR"].default_value = 1.08
        e = 0.04
        bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=1, location=(0, 0, VERRE_ZC))
        bowl = bpy.context.object
        bowl.scale = (VERRE_RB + e, VERRE_RB + e, VERRE_C + e)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=1, location=(0, 0, VERRE_ZC))
        inner = bpy.context.object
        inner.scale = (VERRE_RB, VERRE_RB, VERRE_C)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, VERRE_TOP + 1), scale=(4, 4, 2))
        lid = bpy.context.object
        for cutter in (inner, lid):
            bm_ = bowl.modifiers.new("creux", "BOOLEAN")
            bm_.operation, bm_.object = "DIFFERENCE", cutter
            bpy.context.view_layer.objects.active = bowl
            bpy.ops.object.modifier_apply(modifier="creux")
            bpy.data.objects.remove(cutter)
        bowl.data.materials.clear()
        bowl.data.materials.append(vglass)
        bpy.ops.object.shade_smooth()
        bowl.visible_shadow = False  # sans caustiques, un verre qui fait de l'ombre rendrait la gelée noire
        zb = VERRE_ZC - VERRE_C - e
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.07, depth=zb, location=(0, 0, zb / 2))
        bpy.context.object.data.materials.append(gold)  # pied doré
        bpy.ops.object.shade_smooth()
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=0.75, depth=0.06, location=(0, 0, 0.03))
        bpy.context.object.data.materials.append(gold)
        bpy.ops.mesh.primitive_torus_add(major_radius=0.75, minor_radius=0.03, major_segments=96, location=(0, 0, 0.04))  # bord du pied
        bpy.context.object.data.materials.append(gold)
        bpy.ops.object.shade_smooth()
        rout = (VERRE_RB + e) * math.sqrt(max(0.0, 1 - ((VERRE_TOP - VERRE_ZC) / (VERRE_C + e)) ** 2))
        bpy.ops.mesh.primitive_torus_add(major_radius=(VERRE_MOUTH + rout) / 2, minor_radius=max(0.025, (rout - VERRE_MOUTH) / 2 + 0.01),
                                         major_segments=96, location=(0, 0, VERRE_TOP))
        bpy.context.object.data.materials.append(gold)
        bpy.ops.object.shade_smooth()
    if GAME == "sablier":  # deux chambres de verre clair, col doré percé, 3 colonnes et plateaux dorés
        sglass = bpy.data.materials.new("verre")
        sglass.use_nodes = True
        gb = sglass.node_tree.nodes["Principled BSDF"]
        gb.inputs["Base Color"].default_value = (0.9, 0.97, 1.0, 1)
        gb.inputs["Roughness"].default_value = 0.02
        gb.inputs["Transmission Weight"].default_value = 1.0
        gb.inputs["IOR"].default_value = 1.08
        e = 0.035
        for z0, z1 in ((SAB_Z0, SAB_NECK - 0.15), (SAB_NECK, SAB_TOP)):
            bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=SAB_R + e, depth=z1 - z0, location=(0, 0, (z0 + z1) / 2))
            cyl = bpy.context.object
            bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=SAB_R, depth=z1 - z0 + 1, location=(0, 0, (z0 + z1) / 2))
            inn = bpy.context.object
            md = cyl.modifiers.new("creux", "BOOLEAN")
            md.operation, md.object = "DIFFERENCE", inn
            bpy.context.view_layer.objects.active = cyl
            bpy.ops.object.modifier_apply(modifier="creux")
            bpy.data.objects.remove(inn)
            cyl.data.materials.clear()
            cyl.data.materials.append(sglass)
            bpy.ops.object.shade_smooth()
            cyl.visible_shadow = False  # sans caustiques, le verre rendrait la gelée noire
        # plateau du bas, col percé, anneau du haut (dorés)
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1.12, depth=SAB_Z0, location=(0, 0, SAB_Z0 / 2))
        bpy.context.object.data.materials.append(gold)
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1.12, depth=0.15, location=(0, 0, SAB_NECK - 0.075))
        neck = bpy.context.object
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=SAB_HOLE, depth=1, location=(0, 0, SAB_NECK))
        hc = bpy.context.object
        md = neck.modifiers.new("trou", "BOOLEAN")
        md.operation, md.object = "DIFFERENCE", hc
        bpy.context.view_layer.objects.active = neck
        bpy.ops.object.modifier_apply(modifier="trou")
        bpy.data.objects.remove(hc)
        neck.data.materials.clear()
        neck.data.materials.append(gold)
        bpy.ops.object.shade_smooth()
        bpy.ops.mesh.primitive_torus_add(major_radius=SAB_R + 0.02, minor_radius=0.05, major_segments=96, location=(0, 0, SAB_TOP))
        bpy.context.object.data.materials.append(gold)
        bpy.ops.object.shade_smooth()
        for k in range(3):
            ang = math.pi / 2 + k * 2 * math.pi / 3
            px, py = 1.0 * math.cos(ang), 1.0 * math.sin(ang)
            bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.055, depth=SAB_TOP, location=(px, py, SAB_TOP / 2))
            bpy.context.object.data.materials.append(gold)
            bpy.ops.object.shade_smooth()
            bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.1, location=(px, py, SAB_TOP))
            bpy.context.object.data.materials.append(gold)
            bpy.ops.object.shade_smooth()
    if GAME in ("tuyaux", "spirale", "escalier", "slalom", "sapin", "saucisses"):  # long tuyau de verre courbé, embouchure dorée, supports dorés
        if GAME == "escalier":  # dalles de marbre blanc flottantes, nez dorés, tiges dorées
            wm = mat("marbre blanc", (0.93, 0.91, 0.88), 0.22)
            for (x0, x1, z) in ESC_A + ESC_B:
                bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, 0, z - 0.08), scale=(x1 - x0, 1.1, 0.16))
                o = bpy.context.object
                bv = o.modifiers.new("biseau", "BEVEL")
                bv.width, bv.segments = 0.02, 3
                o.data.materials.append(wm)
                bpy.ops.object.shade_smooth()
                xn = x1 if (x0, x1, z) in ESC_A else x0
                bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.05, depth=1.14, location=(xn, 0, z - 0.03),
                                                    rotation=(math.pi / 2, 0, 0))
                bpy.context.object.data.materials.append(gold)
                bpy.ops.object.shade_smooth()
                bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.03, depth=z - 0.16, location=((x0 + x1) / 2, 0.6, (z - 0.16) / 2))
                bpy.context.object.data.materials.append(gold)
        elif GAME == "sapin":  # sapin vert flottant, boules rouges et dorées entre les tours de guirlande
            green = mat("sapin", (0.05, 0.32, 0.14), 0.55)
            hgt = SAP_TIP - SAP_BASE
            bpy.ops.mesh.primitive_cone_add(vertices=96, radius1=SAP_R, radius2=0.0, depth=hgt, location=(0, 0, SAP_BASE + hgt / 2))
            bpy.context.object.data.materials.append(green)
            bpy.ops.object.shade_smooth()
            red = mat("boule rouge", (0.75, 0.03, 0.05), 0.15, 0.3)
            for k in range(9):
                t = 0.12 + 0.8 * k / 8
                z = SAP_TIP - 0.05 - t * (SAP_TIP - SAP_BASE - 0.17)
                rc = SAP_R * (SAP_TIP - z) / hgt
                th = 2 * math.pi * SAP_TURNS * t + math.pi * (1.0 if k % 2 else 0.6)
                bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.07 + 0.02 * (k % 3),
                                                     location=((rc + 0.03) * math.sin(th), -(rc + 0.03) * math.cos(th), z))
                bpy.context.object.data.materials.append(red if k % 2 else gold)
                bpy.ops.object.shade_smooth()
        elif GAME == "slalom":  # planche de Galton : fond de marbre, piquets dorés en quinconce
            wm = mat("marbre blanc", (0.93, 0.91, 0.88), 0.22)
            bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.55, 1.6), scale=(2.3, 0.12, 3.2))
            o = bpy.context.object
            bv = o.modifiers.new("biseau", "BEVEL")
            bv.width, bv.segments = 0.03, 3
            o.data.materials.append(wm)
            pegs = [(x, z, 0.11) for x, z, _ in SLALOM]
            pegs += [(sx * 0.85, z, 0.08) for z in (2.95, 2.15, 1.35, 0.55) for sx in (-1, 1)]
            for px, pz, pr in pegs:
                bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=pr, depth=0.55, location=(px, 0.22, pz),
                                                    rotation=(math.pi / 2, 0, 0))
                bpy.context.object.data.materials.append(gold)
                bpy.ops.object.shade_smooth()
                bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=pr * 1.25, location=(px, -0.06, pz))
                bpy.context.object.data.materials.append(gold)
                bpy.ops.object.shade_smooth()
        else:
            glass = bpy.data.materials.new("verre")
            glass.use_nodes = True
            gb = glass.node_tree.nodes["Principled BSDF"]
            gb.inputs["Base Color"].default_value = (0.9, 0.97, 1.0, 1)
            gb.inputs["Roughness"].default_value = 0.02
            gb.inputs["Alpha"].default_value = 0.2
            gb.inputs["Coat Weight"].default_value = 1.0
            S_, P_ = PATH["S"], PATH["P"]
            sel = (S_ >= -0.02) & (S_ <= PATH["end"] + 0.02)
            pp = P_[sel][::4]
            cu = bpy.data.curves.new("tuyau", "CURVE")
            cu.dimensions = "3D"
            cu.bevel_depth = PIPE_R + 0.04
            cu.bevel_resolution = 6
            cu.use_fill_caps = False
            sp = cu.splines.new("POLY")
            sp.points.add(len(pp) - 1)
            for i, q in enumerate(pp):
                sp.points[i].co = (q[0], q[1], q[2], 1)
            tubo = bpy.data.objects.new("tuyau", cu)
            sc.collection.objects.link(tubo)
            cu.materials.append(glass)
            tubo.data.splines[0].use_smooth = True
        if GAME == "saucisses":  # caisson de la machine (émail rouge, liserés dorés, manivelle dorée)
            red = mat("email rouge", (0.62, 0.04, 0.05), 0.25, 0.2)
            cx, cw = (SAU_X - 0.5) / 2, SAU_X + 0.5
            bpy.ops.mesh.primitive_cube_add(size=1, location=(cx, 0, (SAU_Z0 + SAU_Z1) / 2), scale=(cw, 0.8, SAU_Z1 - SAU_Z0))
            o = bpy.context.object
            bv = o.modifiers.new("biseau", "BEVEL")
            bv.width, bv.segments = 0.04, 4
            o.data.materials.append(red)
            for zz in (SAU_Z0 + 0.03, SAU_Z1 - 0.03):
                bpy.ops.mesh.primitive_cube_add(size=1, location=(cx, 0, zz), scale=(cw + 0.04, 0.84, 0.05))
                bpy.context.object.data.materials.append(gold)
            bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=PIPE_R + 0.07, depth=0.12, location=(SAU_X + 0.04, 0, 2.7),
                                                rotation=(0, math.pi / 2, 0))
            bpy.context.object.data.materials.append(gold)
            bpy.ops.object.shade_smooth()
            wz = (SAU_Z0 + SAU_Z1) / 2
            bpy.ops.mesh.primitive_torus_add(major_radius=0.2, minor_radius=0.035, location=(cx - 0.05, -0.43, wz), rotation=(math.pi / 2, 0, 0))
            bpy.context.object.data.materials.append(gold)
            bpy.ops.object.shade_smooth()
            for a in (0.0, math.pi / 3, 2 * math.pi / 3):
                bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.025, depth=0.4, location=(cx - 0.05, -0.43, wz), rotation=(0, a, 0))
                bpy.context.object.data.materials.append(gold)
            bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.06, location=(cx - 0.05 + 0.2, -0.5, wz))
            bpy.context.object.data.materials.append(gold)
            bpy.ops.object.shade_smooth()
            for px in (-1.0, 1.0):  # pieds dorés
                bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.04, depth=SAU_Z0, location=(cx + px * (cw / 2 - 0.1), 0.3, SAU_Z0 / 2))
                bpy.context.object.data.materials.append(gold)
        # embouchure : disque doré percé sur lequel l'objet se pose
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=0.62, depth=0.12, location=(0, 0, PLANE - 0.06))
        collar = bpy.context.object
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=PIPE_R, depth=1, location=(0, 0, PLANE))
        hc = bpy.context.object
        cm = collar.modifiers.new("trou", "BOOLEAN")
        cm.operation, cm.object = "DIFFERENCE", hc
        bpy.context.view_layer.objects.active = collar
        bpy.ops.object.modifier_apply(modifier="trou")
        bpy.data.objects.remove(hc)
        collar.data.materials.clear()
        collar.data.materials.append(gold)
        bpy.ops.object.shade_smooth()
        # bagues dorées le long du tuyau
        for sr in (np.arange(0.9, PATH["end"] - 0.3, 1.25 if GAME == "tuyaux" else 2.2) if GAME not in ("escalier", "slalom", "sapin", "saucisses") else []):
            q, nn, bb = path_frame(np.array([sr]))
            tng = np.cross(nn[0], bb[0])
            bpy.ops.mesh.primitive_torus_add(major_radius=PIPE_R + 0.05, minor_radius=0.035, location=tuple(q[0]))
            o = bpy.context.object
            o.rotation_euler = Vector(tuple(tng)).to_track_quat("Z", "Y").to_euler()
            o.data.materials.append(gold)
            bpy.ops.object.shade_smooth()
        if GAME == "tuyaux":  # mât derrière l'embouchure
            mast = [(0.0, 0.62, PLANE)]
        elif GAME in ("sapin", "saucisses"):
            mast = []
        elif GAME == "slalom":  # potence dorée fixée au fond de marbre
            mast = []
            bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.05, depth=0.5, location=(0, 0.3, PLANE - 0.1), rotation=(math.pi / 2, 0, 0))
            bpy.context.object.data.materials.append(gold)
            bpy.ops.object.shade_smooth()
        elif GAME == "escalier":  # mât à gauche, hors de l'axe du trou
            mast = [(-0.56, 0.25, PLANE - 0.06)]
        else:  # mât central de la spirale, boule dorée au sommet
            mast = [(0.0, PIPE_R * 0 + 0.72, PLANE + 0.35)]
        for mx, my, mz in mast:
            bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.07, depth=mz, location=(mx, my, mz / 2))
            bpy.context.object.data.materials.append(gold)
            bpy.ops.object.shade_smooth()
            bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.13, location=(mx, my, mz))
            bpy.context.object.data.materials.append(gold)
            bpy.ops.object.shade_smooth()
    # 4 scies
    Rb = 0.95
    dpos = (Rb + GAP) / math.sqrt(2)
    teeth = 12
    bm = bmesh.new()
    pts = []
    if GAME != "scies":
        teeth = 0
    step = 2 * math.pi / max(teeth, 1)
    for k in range(teeth):
        a0 = k * step
        pts += [(Rb * math.cos(a0), Rb * math.sin(a0)),
                (Rb * 0.84 * math.cos(a0 + 0.12 * step), Rb * 0.84 * math.sin(a0 + 0.12 * step)),
                (Rb * 0.9 * math.cos(a0 + 0.6 * step), Rb * 0.9 * math.sin(a0 + 0.6 * step))]
    if pts:
        vs = [bm.verts.new((x, y, 0)) for x, y in pts]
        face = bm.faces.new(vs)
        ext = bmesh.ops.extrude_face_region(bm, geom=[face])
        for v in [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]:
            v.co.z += 0.04
    blade_mesh = bpy.data.meshes.new("scie")
    bm.to_mesh(blade_mesh)
    bm.free()
    for k, (sx, sy) in enumerate([] if GAME != "scies" else [(1, 1), (-1, 1), (-1, -1), (1, -1)]):
        o = bpy.data.objects.new(f"scie{k}", blade_mesh)
        sc.collection.objects.link(o)
        o.location = (sx * dpos, sy * dpos, PLANE - 0.04 - (0.045 if k % 2 else 0.0))
        o.data.materials.append(chrome) if k == 0 else None
        blades.append(o)
    if GAME == "anneau":  # anneau doré tenu par deux bras sur deux colonnes chromées, perles qui tournent
        bpy.ops.mesh.primitive_torus_add(major_radius=ANN_GAP + ANN_W, minor_radius=ANN_W, major_segments=96,
                                         minor_segments=24, location=(0, 0, ANN_Z))
        bpy.ops.object.shade_smooth()
        bpy.context.object.data.materials.append(gold)
        bpy.ops.mesh.primitive_torus_add(major_radius=ANN_GAP + 2 * ANN_W + 0.035, minor_radius=0.035,
                                         major_segments=96, minor_segments=12, location=(0, 0, ANN_Z))
        bpy.ops.object.shade_smooth()
        bpy.context.object.data.materials.append(chrome)
        rr = ANN_GAP + 2 * ANN_W + 0.035
        for side in (1, -1):
            x0, x1 = side * (rr + 0.02), side * 1.35
            bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.045, depth=abs(x1 - x0),
                                                location=((x0 + x1) / 2, 0, ANN_Z), rotation=(0, math.pi / 2, 0))
            bpy.context.object.data.materials.append(gold)
            bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.09, depth=ANN_Z + 0.3, location=(x1, 0, (ANN_Z + 0.3) / 2))
            bpy.ops.object.shade_smooth()
            bpy.context.object.data.materials.append(chrome)
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.14, location=(x1, 0, ANN_Z + 0.32))
            bpy.ops.object.shade_smooth()
            bpy.context.object.data.materials.append(gold)
        piv = bpy.data.objects.new("perles", None)
        sc.collection.objects.link(piv)
        piv.location = (0, 0, ANN_Z)
        for k in range(10):
            a_ = k * 2 * math.pi / 10
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.05, location=(rr * math.cos(a_), rr * math.sin(a_), ANN_Z + 0.03))
            bpy.ops.object.shade_smooth()
            o_ = bpy.context.object
            o_.data.materials.append(gold)
            o_.parent = piv
            o_.location = (rr * math.cos(a_), rr * math.sin(a_), 0.03)
        blades.append(piv)
    # capsule
    me = bpy.data.meshes.new("capsule")
    me.from_pydata([(0, 0, 0)] * len(VH), [], FACES)
    me.update()
    cap = bpy.data.objects.new("capsule", me)
    sc.collection.objects.link(cap)
    metal = color in (COLORS["chrome"], COLORS["or"])
    m = mat("capsule", color if metal else tuple(c * 0.75 for c in color), 0.1 if metal else 0.38, 1.0 if metal else 0.0)
    n = m.node_tree.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 40
    bump = m.node_tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    m.node_tree.links.new(n.outputs["Fac"], bump.inputs["Height"])
    m.node_tree.links.new(bump.outputs["Normal"], m.node_tree.nodes["Principled BSDF"].inputs["Normal"])
    me.materials.append(m)
    STRANDS.clear()
    if GAME == "tamis":  # un spaghetti par trou : tube + bout arrondi, même matière que l'objet
        for k, (hx, hy) in enumerate(SIEVE_HOLES):
            bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=SIEVE_R * 0.93, depth=1, location=(hx, hy, 0))
            cyl = bpy.context.object
            bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=SIEVE_R * 0.93, location=(hx, hy, 0))
            tip = bpy.context.object
            for o in (cyl, tip):
                o.data.materials.append(m)
                bpy.context.view_layer.objects.active = o
                bpy.ops.object.shade_smooth()
            STRANDS.append((cyl, tip, 0.85 + 0.3 * ((k * 0.618) % 1.0), hx, hy))
    RIBBONS.clear()
    if GAME in ("barreaux", "fil", "lame"):  # un ruban par fente : cylindre aplati + bout arrondi aplati, même matière que l'objet
        for k, (sy, b) in enumerate(FIL_SLOTS if GAME in FILS else BAR_SLOTS):
            bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=1, depth=1, location=(sy, 0, 0))
            cyl = bpy.context.object
            bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=12, radius=1, location=(sy, 0, 0))
            tip = bpy.context.object
            for o in (cyl, tip):
                o.data.materials.append(m)
                bpy.context.view_layer.objects.active = o
                bpy.ops.object.shade_smooth()
            RIBBONS.append((cyl, tip, b, sy))
    QUARTERS.clear()
    if GAME == "croix":  # un quartier par secteur entre les fils : cylindre + bout arrondi, même matière que l'objet
        for qx, qy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
            bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=1, depth=1)
            cyl = bpy.context.object
            bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=12, radius=1)
            tip = bpy.context.object
            for o in (cyl, tip):
                o.data.materials.append(m)
                bpy.context.view_layer.objects.active = o
                bpy.ops.object.shade_smooth()
            QUARTERS.append((cyl, tip, qx, qy))
    WORM.clear()
    if GAME in ("tuyaux", "spirale", "escalier", "slalom", "sapin", "saucisses"):  # boudin : anneaux (bout arrondi, corps, bout arrondi) + 2 pôles
        nw, kc, mb = 24, 8, 220
        nr = 2 * kc + mb
        wv = [(0, 0, 0)] * (nr * nw + 2)
        wf = []
        ix = lambda r, k: 1 + r * nw + (k % nw)
        for k in range(nw):
            wf.append((0, ix(0, k + 1), ix(0, k)))
            wf.append((ix(nr - 1, k), ix(nr - 1, k + 1), nr * nw + 1))
        for r in range(nr - 1):
            for k in range(nw):
                wf.append((ix(r, k), ix(r, k + 1), ix(r + 1, k + 1), ix(r + 1, k)))
        wme = bpy.data.meshes.new("boudin")
        wme.from_pydata(wv, [], wf)
        wme.update()
        for pl in wme.polygons:
            pl.use_smooth = True
        wme.materials.append(m)
        wo = bpy.data.objects.new("boudin", wme)
        sc.collection.objects.link(wo)
        WORM.append((wo, nw, kc, mb))
    if GAME in ("verre", "sablier"):  # gelée : surface de révolution (fond arrondi qui suit le verre, dessus en ménisque) + filet
        na, nw_, ntop = 48, 24, 10
        nr = nw_ + ntop - 1
        jf = []
        ix = lambda r, k: 1 + r * na + (k % na)
        for k in range(na):
            jf.append((0, ix(0, k), ix(0, k + 1)))
            jf.append((ix(nr - 1, k + 1), ix(nr - 1, k), nr * na + 1))
        for r in range(nr - 1):
            for k in range(na):
                jf.append((ix(r, k + 1), ix(r, k), ix(r + 1, k), ix(r + 1, k + 1)))
        jme = bpy.data.meshes.new("gelee")
        jme.from_pydata([(0, 0, 0)] * (nr * na + 2), [], jf)
        jme.update()
        for pl in jme.polygons:
            pl.use_smooth = True
        jme.materials.append(m)
        jo = bpy.data.objects.new("gelee", jme)
        sc.collection.objects.link(jo)
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=1, depth=1, location=(0, 0, 0))
        stream = bpy.context.object
        stream.data.materials.append(m)
        bpy.ops.object.shade_smooth()
        VERRE.extend([jo, stream, na, nw_, ntop])
    for p in me.polygons:
        p.use_smooth = True
    # fond, lumières, caméra
    w = bpy.data.worlds.new("monde")
    sc.world = w
    w.use_nodes = True
    bg_col, wall_col = ((0.42, 0.26, 0.24), (0.55, 0.36, 0.32)) if STYLE != "marbre" else ((0.6, 0.6, 0.62), (0.78, 0.78, 0.8))
    w.node_tree.nodes["Background"].inputs[0].default_value = (*bg_col, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.7
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 9, 3), rotation=(math.pi / 2, 0, 0))
    bpy.context.object.data.materials.append(mat("mur", wall_col, 0.9))
    for loc, en, size, rot in [((-4, -5, 7), 1600, 6, (math.radians(45), 0, math.radians(-35))),
                               ((5, -3, 4), 700, 5, (math.radians(60), 0, math.radians(55))),
                               ((0, 4, 6), 600, 4, (math.radians(-40), 0, 0))]:
        bpy.ops.object.light_add(type="AREA", location=loc, rotation=rot)
        bpy.context.object.data.energy, bpy.context.object.data.size = en, size
    bpy.ops.object.camera_add(location=(0, -8.2, 4.6) if GAME in ("etoile", "tamis", "barreaux") else (-3.6, -7.4, 4.6) if GAME == "fil" else (-4.4, -6.9, 4.6) if GAME == "lame" else (0, -7.6, 5.4) if GAME == "croix" else (0, -7.0, 6.0) if GAME == "coeur" else (0, -8.4, 5.0) if GAME == "entonnoir" else (0, -7.6, 4.9) if GAME == "pics" else (0, -7.4, 5.6) if GAME == "anneau" else (0, -7.6, 5.2) if GAME == "trampoline" else (0, -8.6, 4.4) if GAME in ("presse", "verre", "sablier") else
                              (0, -7.1, 3.9) if GAME in ("tuyaux", "spirale", "escalier", "slalom", "sapin", "saucisses") else (0, -8.2, 3.1))
    camo = bpy.context.object
    sc.camera = camo
    camo.data.lens = 40
    target = Vector((0, 0, 2.25 if GAME in ("tuyaux", "spirale", "escalier", "slalom", "sapin", "saucisses") else 2.7 if GAME == "presse" else 2.85 if GAME == "verre" else 2.8 if GAME == "sablier" else 1.85 if GAME == "trampoline" else 2.05 if GAME == "coeur" else 2.15 if GAME == "entonnoir" else 1.75 if GAME == "pics" else 1.7 if GAME == "anneau" else 1.75 if GAME in ("tube", "souple", "engrenages", "rouleaux", "etoile", "coeur", "tamis", "barreaux", "fil", "lame", "croix") else 1.45))
    if GAME == "catapulte":  # cadrage décalé pour voir la bascule et toute la hauteur du tube
        camo.location = (0.25, -8.6, 3.0)
        target = Vector((0.25, 0, 2.4))
    if GAME == "rouleaux":  # vue de trois quarts pour voir la longueur des rouleaux
        camo.location = (-3.4, -7.4, 4.3)
        target = Vector((0, 0, 1.55))
    camo.rotation_euler = (target - camo.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 3
    sc.cycles.transmission_bounces = 6 if GAME in ("tube", "tuyaux", "spirale", "escalier", "slalom", "sapin", "saucisses", "verre", "sablier", "entonnoir", "catapulte") else 0
    if GAME in ("tube", "tuyaux", "spirale", "escalier", "slalom", "sapin", "saucisses", "verre", "sablier", "entonnoir", "catapulte"):
        sc.cycles.max_bounces = 8
    sc.cycles.adaptive_threshold = 0.05
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.caustics_reflective = sc.cycles.caustics_refractive = False
    sc.render.use_persistent_data = True
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Punchy"
    except TypeError:
        pass
    return cap, blades


def render_frame(cap, blades, s, t, gt, path):
    import bpy
    from mathutils import Vector
    st = state(s, t)
    co = deform(st).astype(np.float32).ravel()
    if STRANDS:  # longueur des spaghettis = volume passé / section des trous
        f = 0.0 if (st["free"] or not st["hit"]) else st["f"]
        tot = sum(k for _, _, k, _, _ in STRANDS)
        top = PLANE - SIEVE_TH
        for cyl, tip, k, hx, hy in STRANDS:
            L = f * VOL * k / tot / (math.pi * (SIEVE_R * 0.93) ** 2)
            vis = L > 0.01
            cyl.hide_render = tip.hide_render = not vis
            if vis:  # légèrement évasés vers l'extérieur et qui ondulent, comme des spaghettis
                r = math.hypot(hx, hy)
                phi = math.atan2(hy, hx) if r > 1e-6 else 0.0
                tilt = 0.1 * r / 0.36 + 0.03 * math.sin(4.0 * t + 7 * hx + 5 * hy) * min(1.0, L)
                d = Vector((math.sin(tilt) * math.cos(phi), math.sin(tilt) * math.sin(phi), -math.cos(tilt)))
                p0 = Vector((hx, hy, top - st["drop"]))
                cyl.scale.z = L
                cyl.location = p0 + d * (L / 2)
                cyl.rotation_euler = (-d).to_track_quat("Z", "Y").to_euler()
                tip.location = p0 + d * L
    if RIBBONS:  # longueur des rubans = volume passé / section des fentes
        f = 0.0 if (st["free"] or not st["hit"]) else st["f"]
        ra = FIL_A if GAME in FILS else RIB_A
        tot = sum(math.pi * ra * b for _, _, b, _ in RIBBONS)
        top = PLANE - 2 * (FIL_R if GAME in FILS else BAR_R)
        for cyl, tip, b, sy in RIBBONS:
            L = min(f * VOL / tot, top - 0.25)
            vis = L > 0.01
            cyl.hide_render = tip.hide_render = not vis
            if vis:  # rubans qui ondulent un peu, légèrement écartés vers l'extérieur
                w = 1.0 + 0.12 * math.sin(3.0 * t + 4 * sy) * min(1.0, L)
                tilt = (0.3 if GAME in FILS else 0.22) * sy / 0.3 * (min(1.0, L / 0.6) if GAME == "fil" else 1.0) + 0.04 * math.sin(4.0 * t + 6 * sy) * min(1.0, L)
                d = Vector((math.sin(tilt), 0, -math.cos(tilt)))
                p0 = Vector((sy, 0, top - st["drop"]))
                cyl.scale = (ra, b * w, L)
                cyl.location = p0 + d * (L / 2)
                cyl.rotation_euler = (0, -tilt, 0)
                tip.scale = (ra, b * w, min(b, 0.1 if GAME not in FILS else 0.2))
                tip.location = p0 + d * L
                tip.rotation_euler = (0, -tilt, 0)
    if QUARTERS:  # quatre quartiers qui descendent en s'ouvrant comme une fleur
        f = 0.0 if (st["free"] or not st["hit"]) else st["f"]
        top = PLANE - 4 * FIL_R
        for cyl, tip, qx, qy in QUARTERS:
            L = min(f * VOL / (4 * math.pi * CROIX_A ** 2), top - 0.25)
            vis = L > 0.01
            cyl.hide_render = tip.hide_render = not vis
            if vis:
                tilt = 0.22 * min(1.0, L / 0.7) + 0.04 * math.sin(4.0 * t + 3 * qx + 5 * qy) * min(1.0, L)
                d = Vector((math.sin(tilt) * qx, math.sin(tilt) * qy, -math.cos(tilt)))
                p0 = Vector((CROIX_Q * qx, CROIX_Q * qy, top - st["drop"]))
                w = 1.0 + 0.1 * math.sin(3.0 * t + 2 * qx + 3 * qy) * min(1.0, L)
                q = (-d).to_track_quat("Z", "Y").to_euler()
                cyl.scale = (CROIX_A * w, CROIX_A * w, L)
                cyl.location = p0 + d * (L / 2)
                cyl.rotation_euler = q
                tip.scale = (CROIX_A * w, CROIX_A * w, CROIX_A)
                tip.location = p0 + d * L
                tip.rotation_euler = q
    if WORM:  # boudin dans le tuyau : longueur = volume passé / section du tuyau
        wo, nw, kc, mb = WORM[0]
        f = 0.0 if (st["free"] or not st["hit"]) else st["f"]
        Lfull = VOL / (math.pi * PIPE_R ** 2)
        r = PIPE_R * 0.96
        Lw = f * Lfull
        s_tail = -r
        if "slide" in st:  # entièrement passée : le boudin file dans le tuyau en accélérant
            rate, tp = st["slide"]
            s_tail += Lfull * rate * tp + 2.5 * tp * tp
        cap.hide_render = bool(f >= 0.999)
        wo.hide_render = bool(Lw < 0.02 or s_tail > PATH["end"] + 0.5)
        if not wo.hide_render:
            re = min(r, Lw / 2)
            ph = np.linspace(0, math.pi / 2, kc + 1)[1:]
            ws = [re * (1 - np.cos(ph)), np.linspace(re, Lw - re, mb + 2)[1:-1], (Lw - re * (1 - np.cos(ph)))[::-1]]
            rs = [re * np.sin(ph), np.full(mb, re), (re * np.sin(ph))[::-1]]
            w = np.concatenate([[0.0]] + ws + [[Lw]])
            rr = np.concatenate([[0.0]] + rs + [[0.0]])
            if GAME == "saucisses":  # chapelet : la pâte sort du caisson en boules reliées par un fil de pâte
                m = Lw - w
                u = np.mod(m, SAU_P) / SAU_P
                bead = np.sqrt(np.clip(1 - (2 * u - 1) ** 2, 0, 1))
                k = np.clip((s_tail + w - PATH["exit"] + 0.08) / 0.12, 0, 1)
                rr = rr * (1 - k * (1 - (0.3 + 0.7 * bead)))
            q, nn, bb = path_frame(s_tail + w)
            al = np.linspace(0, 2 * math.pi, nw, endpoint=False)
            ring = q[1:-1, None, :] + rr[1:-1, None, None] * (np.cos(al)[None, :, None] * nn[1:-1, None, :]
                                                              + np.sin(al)[None, :, None] * bb[1:-1, None, :])
            V = np.concatenate([q[:1], ring.reshape(-1, 3), q[-1:]])
            wo.data.vertices.foreach_set("co", V.astype(np.float32).ravel())
            wo.data.update()
    if VERRE:  # gelée qui monte dans le verre + filet de pâte qui coule de la bouche
        jo, stream, na, nw_, ntop = VERRE
        f = 0.0 if (st["free"] or not st["hit"]) else st["f"]
        st0 = state(s, max(0.0, t - 0.04))
        f0 = 0.0 if (st0["free"] or not st0["hit"]) else st0["f"]
        flow = max(0.0, (f - f0) / 0.04)
        sab = GAME == "sablier"
        Vf = f * (0.85 * SAB_V if sab else 0.9 * VERRE_V[-1])
        cap.hide_render = bool(f >= 0.999)
        jo.hide_render = bool(Vf < 0.002)
        if sab:
            L = SAB_Z0 + Vf / (math.pi * (SAB_R * 0.985) ** 2)
        else:
            L = float(np.interp(Vf, VERRE_V, _vz))
        if not jo.hide_render:
            if sab:  # chambre cylindrique : fond plat à angle arrondi, parois droites
                u = np.arange(1, nw_ + 1) / nw_
                rc = min(0.08, (L - SAB_Z0) / 2)
                rw = np.where(u < 0.3, SAB_R * 0.985 - rc + rc * np.sin(u / 0.3 * math.pi / 2), SAB_R * 0.985)
                zw = np.where(u < 0.3, SAB_Z0 + rc - rc * np.cos(u / 0.3 * math.pi / 2),
                              SAB_Z0 + rc + (L - SAB_Z0 - rc) * (u - 0.3) / 0.7)
            else:
                phL = math.acos(np.clip((VERRE_ZC - L) / VERRE_C, -1, 1))
                ph = phL * np.arange(1, nw_ + 1) / nw_
                rw = 0.985 * VERRE_RB * np.sin(ph)
                zw = VERRE_ZC - VERRE_C * np.cos(ph) + 0.006
            rho = np.linspace(1, 0, ntop + 1)[1:-1]
            wob = min(1.0, flow / 0.5)
            zt = L + 0.025 * rho ** 4 + 0.015 * wob * np.sin(14 * rho - 11 * t) * (1 - rho) + 0.03 * wob * np.exp(-(rho / 0.18) ** 2)
            rr = np.concatenate([rw, rw[-1] * rho])
            zz = np.concatenate([zw, zt])
            al = np.linspace(0, 2 * math.pi, na, endpoint=False)
            ring = np.stack([rr[:, None] * np.cos(al)[None, :], rr[:, None] * np.sin(al)[None, :],
                             np.repeat(zz[:, None], na, axis=1)], axis=2).reshape(-1, 3)
            zc_top = L + 0.03 * wob
            zbot = SAB_Z0 + 0.002 if sab else VERRE_ZC - VERRE_C + 0.006
            V = np.concatenate([[[0, 0, zbot]], ring, [[0, 0, zc_top]]])
            jo.data.vertices.foreach_set("co", V.astype(np.float32).ravel())
            jo.data.update()
        rs = (0.12 if sab else 0.13) * min(1.0, math.sqrt(flow / 0.35))
        ztop = (PLANE - 0.15 if sab else PLANE - 0.2) - st["drop"]
        stream.hide_render = bool(rs < 0.012 or ztop < L + 0.02 or f <= 0.0)
        if not stream.hide_render:
            stream.scale = (rs, rs, ztop - L + 0.03)
            stream.location = (0, 0, (ztop + L) / 2)
    if TRAMP:  # la toile s'enfonce sous l'objet (choc, puis poids) et l'objet descend avec elle
        tob, hr, base = TRAMP
        D = tramp_dip(s, t, st)
        co = co.reshape(-1, 3)
        co[:, 2] -= D
        co = co.ravel()
        rr = np.hypot(base[:, 0], base[:, 1])
        rc = 0.5 if st["hit"] and not st["free"] else 0.3
        w = np.clip(np.log(TRAMP_R / np.maximum(rr, 1e-3)) / math.log(TRAMP_R / rc), 0, 1)
        w = w * w * (3 - 2 * w)
        V = base.copy()
        V[:, 2] = PLANE - D * w
        tob.data.vertices.foreach_set("co", V.astype(np.float32).ravel())
        tob.data.update()
        hr.location.z = PLANE - D + 0.005
    if HOSE:  # le tuyau épouse la pâte : rayon = max(repos, pâte + jeu), lissé, avec une lèvre évasée en haut
        ho, na, zs = HOSE
        P = np.asarray(co, dtype=np.float64).reshape(-1, 3)
        rr = np.hypot(P[:, 0], P[:, 1])
        r = np.full_like(zs, HOSE_R)
        inside = P[:, 2] < PLANE + 0.02
        if inside.any():  # rayon max de chaque anneau de la pâte, interpolé sur les anneaux du tuyau
            zr = np.round(P[inside, 2], 4)
            uz, inv = np.unique(zr, return_inverse=True)
            ur = np.zeros_like(uz)
            np.maximum.at(ur, inv, rr[inside])
            prof = np.interp(zs, uz, ur, left=0.0, right=0.0)
            k = np.exp(-0.5 * (np.arange(-4, 5) / 1.5) ** 2)
            prof = np.convolve(np.maximum(prof, 0), k / k.sum(), mode="same")
            r = np.maximum(r, prof + 0.02)
        r = r + 0.1 * np.clip((zs - (PLANE - 0.25)) / 0.25, 0, 1) ** 2  # lèvre évasée
        ang = np.linspace(0, 2 * math.pi, na, endpoint=False)
        V = np.empty((len(zs), na, 3))
        V[:, :, 0] = r[:, None] * np.cos(ang)[None, :]
        V[:, :, 1] = r[:, None] * np.sin(ang)[None, :]
        V[:, :, 2] = zs[:, None]
        ho.data.vertices.foreach_set("co", V.astype(np.float32).ravel())
        ho.data.update()
    cap.data.vertices.foreach_set("co", co)
    cap.data.update()
    if CATA:  # bascule, bille et cloche
        piv, ball, bell_piv = CATA
        th = cata_theta(s, t)
        piv.rotation_euler.y = th
        ts_, zs_, ev_ = cata_traj(s)
        ball.location = (CATA_XP + CATA_L * math.cos(th), 0, float(np.interp(t, ts_, zs_)))
        wob = 0.0
        for te, k, is_bell in ev_:
            if is_bell and t >= te:
                d_ = t - te
                wob += 0.35 * k * math.exp(-3.5 * d_) * math.sin(22 * d_)
        bell_piv.rotation_euler.x = wob
    if PRESS:  # la tête de presse suit le haut de la pâte
        head, ring, rod = PRESS
        zb = press_z(t, float(co.reshape(-1, 3)[:, 2].max()))
        head.location.z = zb + 0.16
        ring.location.z = zb + 0.16
        rod.location.z = zb + 0.32 + 4.0
    for k, b in enumerate(blades):
        if GAME in ("engrenages", "rouleaux"):
            b.rotation_euler.y = b["sens"] * gt * 2.2 + (0.2 if b["sens"] > 0 else 0.0)
        else:
            b.rotation_euler.z = (1 if k % 2 else -1) * gt * 9.0
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


# ---------- texte et son ----------
def overlay(frame, s, W=1080, H=1920):
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    img = frame.resize((W, H), Image.BICUBIC).convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    fp = None
    for c in ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]:
        if os.path.exists(c):
            fp = c
            break
    def spaced(text, y, size, spacing):
        f = ImageFont.truetype(fp, size) if fp else ImageFont.load_default(size)
        widths = [d.textlength(ch, font=f) for ch in text]
        total = sum(widths) + spacing * (len(text) - 1)
        x = (W - total) / 2
        for ch, wd in zip(text, widths):
            d.text((x, y), ch, font=f, fill=(255, 255, 255, 235))
            x += wd + spacing
    if STYLE == "marbre":
        # rayons de lumière en diagonale + texte noir « XX% SOFT »
        rays = Image.new("L", (W, H), 0)
        rd = ImageDraw.Draw(rays)
        for k, (x0, wd) in enumerate([(520, 70), (650, 110), (800, 60), (900, 140)]):
            rd.polygon([(x0, 0), (x0 + wd, 0), (x0 + wd - 900, H), (x0 - 900, H)], fill=60 + 15 * (k % 2))
        rays = rays.filter(ImageFilter.GaussianBlur(25))
        img = Image.composite(Image.new("RGBA", (W, H), (255, 255, 255, 255)), img, rays)
        fb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 120)
        txt = f"{int(round(s * 100))}% SOFT"
        tw = d.textlength(txt, font=fb)
        d.text(((W - tw) / 2, 300), txt, font=fb, fill=(15, 12, 12, 255))
        img.alpha_composite(layer)
        return img.convert("RGB")
    spaced("SOFTNESS", 330, 78, 26)
    spaced(f"{int(round(s * 100))} %", 445, 70, 18)
    glow = layer.filter(ImageFilter.GaussianBlur(10))
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.putalpha(layer.getchannel("A").filter(ImageFilter.GaussianBlur(6)).point(lambda v: v // 2))
    img.alpha_composite(shadow, (0, 5))
    img.alpha_composite(glow)
    img.alpha_composite(layer)
    return img.convert("RGB")


def impacts(s):
    """Instants (s) et forces (0..1) des chocs de la capsule pour la softness s, calés sur state()."""
    g = 9.8
    t_hit = math.sqrt(2 * 1.25 / g)
    hits = [(t_hit, 1.0 - 0.55 * s)]
    hard = 0.1 if GAME in ("tube", "souple", "trampoline", "entonnoir") else 0.25
    tr = GAME == "trampoline"
    if s < hard:  # rebonds : un choc à chaque retombée
        h = (hard - s) * (6.0 if tr else 1.9)
        h0, t = h, t_hit
        while h > 0.004:
            t += 2 * math.sqrt(2 * h / g)
            h *= (0.55 if tr else 0.42) ** 2
            if h > 0.004:
                hits.append((t, (1.0 - 0.55 * s) * math.sqrt(h / h0) * 0.8))
    # choc sourd au fond du trou quand la capsule passe entièrement
    if GAME in ("tube", "souple") and s >= 0.95:
        hits.append((t_hit + 1 / 0.9 + 0.12 + 0.55, 0.35))
    elif GAME not in ("tube", "souple") and s >= 0.55:
        hits.append((t_hit + 1 / (0.6 + 2.6 * (s - 0.55)) + 0.12 + 0.45, 0.35))
    return hits


def tok(strength, softness, sr, rng):
    """Rebond « verre » : un « ting » clair et pur, comme un morceau de verre qui tape (aucun son rauque).
    Plus c'est mou, plus le ting est grave, court et étouffé."""
    L = int(1.2 * sr)
    t = np.arange(L) / sr
    f0 = 1250 - 450 * softness
    dec = 4.5 * (1 + 3 * softness)
    beat = 1 + 0.15 * np.cos(2 * np.pi * 3.2 * t)              # léger battement qui fait vivre la résonance
    out = np.sin(2 * np.pi * f0 * t) * np.exp(-t * dec) * beat
    out += 0.22 * np.sin(2 * np.pi * f0 * 2.71 * t) * np.exp(-t * dec * 2.5)   # harmonique de verre, discrète
    out += 0.08 * np.sin(2 * np.pi * f0 * 5.15 * t) * np.exp(-t * dec * 4)
    env_in = np.clip(t / 0.001, 0, 1)                          # attaque nette mais sans clic
    return out * env_in * strength * (1 - 0.35 * softness)


def bubble(f0, dur, amp, sr):
    """Grosse bulle gluante : hauteur qui monte lentement (« glouup »), attaque douce, fin arrondie."""
    L = int(dur * sr)
    t = np.arange(L) / sr
    f = f0 * (1 + 0.9 * (t / dur) ** 1.5)
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.5
    tone = np.sin(2 * np.pi * np.cumsum(f) / sr) + 0.25 * np.sin(4 * np.pi * np.cumsum(f) / sr)
    return tone * env * amp


def goo_sound(s, seconds, sr, rng):
    """Son gluant pendant que la capsule coule : grosses bulles graves et lentes + fond visqueux grave,
    volume selon la vitesse de passage, et un gros « gloup » quand elle tombe dans le trou."""
    n = int(seconds * sr)
    out = np.zeros(n)
    tt = np.linspace(0, seconds, 600)
    st = [state(s, t) for t in tt]
    f = np.array([x["f"] for x in st])
    drop = np.array([x["drop"] for x in st])
    speed = np.clip(np.gradient(f, tt), 0, None)
    if speed.max() < 1e-3:
        return out
    speed_n = speed / speed.max()
    t = 0.0
    while t < seconds:  # bulles espacées, plus nombreuses quand ça coule vite
        v = float(np.interp(t, tt, speed_n))
        t += rng.uniform(0.07, 0.16) / (0.5 + 0.8 * v)
        v = float(np.interp(t, tt, speed_n))
        if v < 0.1 or t >= seconds:
            continue
        f0 = rng.uniform(85, 170) * (1.05 - 0.25 * float(np.interp(t, tt, f)))
        bb = bubble(f0, rng.uniform(0.09, 0.17), 0.35 * (0.4 + 0.6 * v) * rng.uniform(0.7, 1.0), sr)
        k = int(t * sr)
        out[k:k + len(bb)] += bb[:max(0, n - k)]
    # fond visqueux : bruit très grave (< 200 Hz) qui « respire » lentement
    env = np.interp(np.arange(n) / sr, tt, speed_n)
    visc = np.convolve(rng.standard_normal(n), np.ones(220) / 220, mode="same")
    visc = np.convolve(visc, np.ones(220) / 220, mode="same") * 9
    wob = 0.6 + 0.4 * np.sin(2 * np.pi * 5 * np.arange(n) / sr)
    out += visc * env * wob * 0.5
    if f[-1] > 0.999 and (drop > 0.02).any():               # gros « gloup » en tombant dans le trou
        g1 = bubble(70, 0.32, 0.5, sr)
        g2 = bubble(120, 0.18, 0.25, sr)
        g1[:len(g2)] += g2
        k = int(tt[np.argmax(drop > 0.02)] * sr) + int(0.25 * sr)
        out[k:k + len(g1)] += g1[:max(0, n - k)]
    return out


def soundtrack(steps, seconds, sr=44100):
    """Chocs doux (tok / plop), son gluant de passage (gloup), écho léger. Aucun bruit de machine."""
    n = int(len(steps) * seconds * sr) + sr
    out = np.zeros(n)
    rng = np.random.default_rng(3)
    for i, s in enumerate(steps):
        base = int(i * seconds * sr)
        if GAME == "catapulte":  # choc sur la bascule + ting de la bille (clair et fort sur la cloche)
            evs = [(impacts(s)[0][0], impacts(s)[0][1], s)] + [(te, k * (1.3 if b else 0.5), 0.0 if b else 0.3)
                                                            for te, k, b in cata_traj(s)[2]]
            for t_hit, strength, sft in evs:
                snd = tok(0.6 * strength, sft, sr, rng)
                k = base + int(t_hit * sr)
                out[k:k + len(snd)] += snd[:max(0, n - k)]
            continue
        for j, (t_hit, strength) in enumerate(impacts(s)):
            if j and s >= 0.25:   # pas de « toc » au fond du trou : remplacé par le gloup
                continue
            snd = tok(0.6 * strength, s, sr, rng)
            k = base + int(t_hit * sr)
            out[k:k + len(snd)] += snd[:max(0, n - k)]
        g = goo_sound(s, seconds, sr, rng)
        out[base:base + len(g)] += g[:max(0, n - base)]
    L = int(0.5 * sr)                                        # petite pièce (écho discret)
    ir = rng.standard_normal(L) * np.exp(-np.arange(L) / sr * 9)
    ir = np.convolve(ir, np.ones(20) / 20, mode="same")
    wet = np.fft.irfft(np.fft.rfft(out, 2 * n) * np.fft.rfft(ir, 2 * n))[:n]
    out = out + wet / max(1e-9, np.abs(wet).max()) * np.abs(out).max() * 0.1
    out = out - np.convolve(out, np.ones(1200) / 1200, mode="same")   # coupe-bas très léger (< 40 Hz)
    out = out[:int(len(steps) * seconds * sr)]
    out = out / max(1e-6, np.percentile(np.abs(out), 99.95)) * 0.6  # niveau assez fort + limiteur doux
    out = np.tanh(out * 1.2) / np.tanh(1.2) * 0.75
    return (out * 32767).astype(np.int16), sr


def write_audio(steps, seconds, path):
    audio, sr = soundtrack(steps, seconds)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes(audio.tobytes())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="videos/softness/softness.mp4")
    ap.add_argument("--steps", default="0,20,50,75,100")
    ap.add_argument("--game", default="scies", choices=["scies", "tube", "grille", "engrenages", "etoile", "tamis", "tuyaux", "spirale", "escalier", "slalom", "sapin", "saucisses", "presse", "verre", "sablier", "trampoline", "coeur", "entonnoir", "pics", "catapulte", "rouleaux", "anneau", "barreaux", "souple", "fil", "lame", "croix"])
    ap.add_argument("--objet", default="capsule", choices=["capsule", "bille"])
    ap.add_argument("--style", default=None, choices=["rose", "marbre"], help="défaut : marbre pour engrenages, sinon rose")
    ap.add_argument("--color", default="bleu")
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--seconds", type=float, default=2.8)
    ap.add_argument("--samples", type=int, default=8)
    ap.add_argument("--res", default="540x960")
    ap.add_argument("--test", action="store_true", help="rend 3 images de contrôle")
    ap.add_argument("--remux", help="vidéo déjà rendue : remplace seulement son son (mêmes --game/--steps/--seconds)")
    a = ap.parse_args()
    res = tuple(int(v) for v in a.res.split("x"))
    global STYLE
    STYLE = a.style or ("marbre" if a.game == "engrenages" else "rose")
    global NT
    if a.game == "coeur":
        NT = 96  # assez de sommets pour la pointe et le creux du cœur
    elif a.game in ("etoile", "tamis"):
        NT = 60  # multiple de 10 : les 5 pointes de l'étoile tombent sur des sommets
    if a.objet == "bille":
        init_object(0.6, 1.2)
    elif a.game in ("etoile", "tamis", "coeur"):
        init_object(R0, HC)
    set_game(a.game)
    if a.remux:
        tmp = tempfile.mkdtemp()
        apath = os.path.join(tmp, "a.wav")
        write_audio([int(v) / 100 for v in a.steps.split(",")], a.seconds, apath)
        out = a.out if a.out != ap.get_default("out") else a.remux
        tmpv = os.path.join(tmp, "v.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", a.remux, "-i", apath, "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", tmpv], check=True)
        os.replace(tmpv, out)
        print("Son remplacé :", out)
        return
    steps = [int(v) / 100 for v in a.steps.split(",")]
    color = COLORS.get(a.color, COLORS["bleu"])
    cap, blades = build_scene(color, res, a.samples)
    from PIL import Image
    tmp = tempfile.mkdtemp()
    if a.test:
        outdir = os.path.dirname(os.path.abspath(a.out))
        os.makedirs(outdir, exist_ok=True)
        import time
        for s, t in [(0.0, 2.0), (0.5, 2.2), (1.0, 1.2)]:
            p = os.path.join(tmp, "t.png")
            t0 = time.time()
            render_frame(cap, blades, s, t, t, p)
            print(f"  image {int(s * 100)} % : {time.time() - t0:.1f} s", flush=True)
            overlay(Image.open(p), s).save(os.path.join(outdir, f"test_{a.game}_{int(s * 100)}.png"))
        print("images de test :", outdir)
        return
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    silent = os.path.join(tmp, "v.mp4")
    enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920",
                            "-r", str(a.fps), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "19",
                            "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
    per = int(round(a.seconds * a.fps))
    for i, s in enumerate(steps):
        for k in range(per):
            t = k / a.fps
            p = os.path.join(tmp, "f.png")
            render_frame(cap, blades, s, t, i * a.seconds + t, p)
            enc.stdin.write(overlay(Image.open(p), s).tobytes())
        print(f"  {int(s * 100)} % ok", flush=True)
    enc.stdin.close()
    enc.wait()
    apath = os.path.join(tmp, "a.wav")
    write_audio(steps, a.seconds, apath)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", apath, "-c:v", "copy", "-c:a", "aac",
                    "-b:a", "160k", "-shortest", a.out], check=True)
    print("Vidéo prête :", a.out)


if __name__ == "__main__":
    main()
