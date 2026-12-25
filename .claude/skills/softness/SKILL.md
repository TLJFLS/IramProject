---
name: softness
description: Crée GRATUITEMENT une vidéo « satisfying » SOFTNESS 0 % → 100 % (9:16) en un seul script Blender : une capsule tombe sur 4 scies qui tournent au-dessus d'un socle troué ; dure elle reste bloquée, molle elle se faufile dans le trou. Utiliser quand l'utilisateur demande une vidéo softness, satisfying, "de 0 à 100 %", capsule / ballon contre des scies, pour TikTok, Reels ou Facebook.
---

# Softness 0 % → 100 % (satisfying)

Une commande, une vidéo. Tout est calculé (Blender + numpy), rien n'est payant.

```bash
python3 .claude/skills/softness/scripts/softness.py --game scies --color bleu --out videos/softness/scies_bleu.mp4
python3 .claude/skills/softness/scripts/softness.py --game tube --color rouge --out videos/softness/tube_rouge.mp4
```

Options :
- `--game` : `scies` (4 scies au-dessus d'un socle troué), `tube` (tube en verre plus étroit que la capsule :
  0 % reste bloquée dessus, plus c'est mou plus elle s'enfonce, 100 % traverse tout) ou `grille`
  (grille de barreaux avec petite ouverture carrée au centre, même comportement que les scies, sans rotation)
  ou `engrenages` (deux engrenages en marbre qui tournent en sens inverse : molle, la pâte est laminée entre
  les dents puis tombe dans le trou).
- `--objet` : `capsule` (défaut) ou `bille`.
- `--style` : `rose` (socle hexagonal rose, texte « SOFTNESS XX % ») ou `marbre` (marbre gris, bagues dorées,
  rayons de lumière, texte noir « XX% SOFT ») ; défaut `marbre` pour `engrenages`, `rose` sinon.
  **Alterner les jeux** d'une vidéo à l'autre pour varier le contenu.
- `--color` : `bleu` (défaut), `rouge`, `vert`, `jaune`, `rose`, `violet`, `orange`, `chrome`, `or` → varier.
- `--steps` : paliers en %, **toujours `0,20,50,75,100`** (exigence de l'utilisateur : jamais tous les 10 %). ~14 s de vidéo, ~30 min de rendu.
  Ne mettre d'autres paliers que si l'utilisateur le demande.
- `--seconds 2.8` (durée par essai), `--fps 24`, `--samples 8`, `--res 540x960` (agrandi en 1080x1920).
- `--test` : 3 images de contrôle (0 %, 50 %, 100 %) en ~1 min, à faire après toute modification.

Lancer le rendu complet en arrière-plan. Prérequis : `pip install bpy` (Blender 5.x), `ffmpeg`, Pillow, numpy.

## Son

Pensé comme les comptes « satisfying » : doux et propre, **aucun bruit de machine** (choix de l'utilisateur).
- Chocs : **« ting » de verre clair et pur** (~1250 Hz, résonance qui sonne, aucun son rauque ni « boum »), à chaque rebond ;
  plus grave, court et étouffé quand c'est mou.
- Passage : son **gluant** (grosses bulles graves et lentes « glouup » + fond visqueux grave, volume selon la vitesse
  de passage), puis un gros « gloup » quand la capsule tombe dans le trou. Pas de souffle ni de bruit aigu.
- Écho discret, niveau modéré avec limiteur doux. Réglages : `tok()`, `bubble()`, `goo_sound()`, `soundtrack()`.
Pour changer le son d'une vidéo déjà rendue sans refaire la 3D :
`python3 .claude/skills/softness/scripts/softness.py --game <jeu> [--steps …] --remux videos/softness/x.mp4`

## Comportement (jeu `scies`)

- 0–20 % : la capsule rebondit sur les scies puis reste posée en vibrant.
- 30–50 % : elle s'écrase, une partie passe sous les scies et reste coincée (bulle de plus en plus grosse).
- 60–100 % : elle se faufile comme de la pâte entre les scies et tombe dans le trou, de plus en plus vite.

Jeu `tube` : 0 % rebondit et reste posée sur le tube ; 20 % entre à peine ; 50 % à mi-chemin ; 75 % presque en bas ;
100 % traverse entièrement et disparaît dans le socle.

- La déformation est calculée (pas de simulation physique) : résultat toujours identique et fiable.
  Réglages dans `state()` (temps, écrasement, vitesse de passage) et `deform()` (forme).

## Publication automatique sur Facebook (page « Squish lab », id 1530591430128708)

- `scripts/fbpost.py video.mp4 "description" [--at ISO]` : publie en **Reel** (ou programme). Gratuit (API Graph).
  Le token est un secret réseau de l'environnement pour `graph.facebook.com` (jamais affiché) ; le token de la page
  est déduit via `/me/accounts`. Hôte `rupload.facebook.com` autorisé pour l'envoi des fichiers.
  L'accès aux données du token personnel expire le **17/02/2027** : prévenir l'utilisateur avant pour le renouveler.
- `scripts/daily.py` : routine quotidienne (tâche programmée la nuit) → 3 vidéos variées (jeux et couleurs
  différents, jamais une combinaison récente), programmées à **12 h, 17 h, 20 h (Bruxelles)**, descriptions en
  **anglais**, journal dans `videos/softness/posted.json` (à committer). `--dry-run` pour voir le programme.

## Ajouter un nouveau jeu (tâche créative hebdomadaire)

L'utilisateur veut des jeux **variés et créatifs**. Pour en ajouter un :
1. Idée originale et lisible en 1 seconde (obstacle + trou / passage), différente des jeux existants
   (ex. : entonnoir, presse hydraulique, rouleaux, hachoir, tamis, emporte-pièce, escalier, pics, ventilateur…).
2. Dans `softness.py` : géométrie dans `build_scene` (branche `if GAME == "<nom>"`), réglages dans `set_game`
   (PLANE, GAP), comportement dans `state`/`deform` si besoin, et ajouter le nom aux `choices` de `--game`.
3. `--test` sur plusieurs couleurs/objets, **regarder les images** (obstacle lisible, rien de cassé, la capsule
   passe de plus en plus loin de 0 à 100 %), corriger jusqu'à ce que ce soit propre.
4. Ajouter son nom anglais dans `scripts/game_names.json` (ex. `{"entonnoir": "the funnel"}`) et une ligne ici.
   `daily.py` l'intègre automatiquement à la rotation.

Jeux ajoutés :
- `etoile` (22/11) : plaque dorée percée d'une étoile à 5 branches sur 4 colonnes ; molle, la pâte ressort
  en boudin étoilé (façon pâte à modeler) et tombe dans le trou. Caméra plus haute pour voir l'étoile.
- `tamis` (29/11) : passoire, plaque percée de 19 petits trous ; molle, la pâte ressort en dizaines de
  spaghettis légèrement évasés (objets séparés, longueur = volume passé) qui tombent dans le trou.
- `tuyaux` (05/12) : embouchure dorée au-dessus d'un tuyau de verre en zigzag (3 longueurs + demi-tours) ;
  la pâte part en boudin (longueur = volume passé / section) qui va plus loin à chaque palier ; à 100 %
  elle traverse tout le tuyau et tombe dans le trou du socle.
- `spirale` (05/12) : même principe dans un tire-bouchon de verre de 2 tours autour d'un mât doré.
  Le chemin est construit dans `build_path()` (transport parallèle) ; le boudin est un seul maillage
  (bouts arrondis) recalculé à chaque image. `daily.py` sort en priorité les jeux les moins vus.

- `escalier` (06/12) : escalier de marbre blanc flottant (nez et tiges dorés) sous l'embouchure ; la pâte
  sort en boudin, descend la 1re volée, tombe du palier en faisant demi-tour, descend la 2e volée et, à 100 %,
  plonge dans le trou du socle. Chemin plus court que le boudin : `PATH["stop"]` limite les paliers < 100 %.

- `presse` (09/12) : presse hydraulique (bâti acier, tête et tige dorées) au-dessus d'une plaque dorée percée
  d'un trou rond ; la tête descend, bute sur l'objet dur, et pousse l'objet mou à travers le trou (boudin qui
  plonge dans le socle). La tête suit le haut de la pâte (`press_z`), contact calé sur `press_tc`.

- `verre` (10/12) : verre ballon en verre clair (pied et bord dorés) ; l'objet se pose sur la bouche étroite ; mou, il
  coule en filet et remplit le verre comme une gelée (niveau = volume passé, ménisque qui ondule) ; à 100 % le verre
  est plein. Le verre ne fait pas d'ombre (`visible_shadow = False`), sinon la gelée sort noire sans caustiques.

- `sablier` (11/12) : deux chambres cylindriques en verre clair séparées par un col doré percé, 3 colonnes dorées ;
  l'objet tombe dans la chambre du haut ; mou, il coule en filet par le col et remplit la chambre du bas (même code
  de gelée que `verre`, profil cylindrique).

- `barreaux` (18/12) : 7 barreaux dorés serrés (le long de y) sur un cadre doré porté par 4 colonnes chromées ;
  molle, la pâte se divise en 4 rubans plats (`RIBBONS`, longueur = volume passé / section des fentes) qui passent
  entre les barreaux en éventail et tombent dans le trou.

- `souple` (19/12) : tuyau de caoutchouc turquoise opaque, étroit, planté dans le trou du socle ; la pâte molle y entre
  (même progression que `tube`, en plus généreux) et le tuyau gonfle autour d'elle comme un serpent qui avale : à chaque
  image son rayon suit le profil de la pâte (`HOSE`, max par anneau interpolé + lèvre évasée), puis revient au repos.
- `fil` (20/12) : un fil d'or tendu entre deux colonnes chromées au-dessus du trou (caméra de biais pour voir le fil) ;
  dure, l'objet repose en équilibre sur le fil ; molle, le fil le tranche en deux moitiés qui s'écartent et tombent dans le trou.
- `lame` (22/12) : une grande lame dorée posée debout sur le socle, tranchant chromé vers le haut, au-dessus du trou ;
  dure, l'objet repose en équilibre sur le tranchant ; molle, il est coupé en deux moitiés qui glissent de chaque côté de la lame.
- `croix` (21/12) : deux fils d'or croisés en X entre quatre colonnes chromées au-dessus du trou ; dure, l'objet repose
  sur la croix ; molle, les fils le tranchent en quatre quartiers qui descendent en s'ouvrant comme une fleur et forment un trèfle dans le trou.

- `trampoline` (12/12) : toile bleu nuit tendue dans un cadre doré (ressorts chromés, 6 pieds dorés), petit trou
  au centre ; la toile s'enfonce à chaque choc (`tramp_dip`) et l'objet descend avec elle ; dur, il rebondit très
  haut ; mou, il s'affaisse dans la toile et passe par le trou vers le socle.

- `coeur` (13/12) : emporte-pièce, même plaque chromée que `etoile` mais percée d'un grand cœur (pointe vers la caméra)
  souligné d'un liseré doré ; mou, la pâte ressort en boudin en forme de cœur. `heart_r()` / `cut_r()` donnent le
  contour, `shape_prof()` le profil de section ; NT = 96 pour la pointe et le creux. Caméra plus haute.

- `entonnoir` (14/12) : grand entonnoir en verre clair (cône + goulot court), bord et bagues dorés, 4 pieds dorés
  en diagonale ; au-dessus du goulot la pâte épouse le cône (`FUN_K`) ; dur, l'objet reste coincé dans le cône ;
  mou, il coule en boudin par le goulot jusqu'au trou du socle. Verre sans ombre (`visible_shadow = False`).

- `pics` (15/12) : planche à clous, plaque d'acier percée hérissée de ~250 pics dorés (un seul maillage partagé),
  4 pieds dorés ; dur, l'objet repose sur les pointes ; mou, il s'enfonce (`st["lift"]`, enveloppe `state()`),
  les clous le transpercent et la pâte passe par le trou central.

- `catapulte` (15/12, idée de l'utilisateur) : bascule chromée sur pivot doré ; l'objet tombe sur le plateau doré
  (décalé en x via `jx`), la bascule claque (dur) ou s'enfonce lentement (mou) et lance une bille d'acier dans un
  tube de verre à 3 anneaux de niveau, cloche dorée en haut (ding si 0 %). Progression inversée : plus c'est mou,
  moins la bille monte. Bille simulée dans `cata_traj()` ; rien ne passe (f = 0) ; son : ting de la cloche/bille.

## Publication manuelle

Format vertical 9:16 compatible Reels Facebook / TikTok / Shorts. Description type :
« 0 % à 100 % de softness 😳 Laquelle est la plus satisfaisante ? #satisfying #blender #3d #asmr #softness »

- `rouleaux` (16/12) : deux rouleaux de pâtissier en marbre blanc veiné (bagues, axes et poignées dorés) qui tournent
  en sens inverse au-dessus du trou ; même mécanique que `engrenages` (la pâte est laminée en x) ; vue de trois quarts.

- `anneau` (17/12) : anneau doré épais (perles chromées qui tournent) tenu par deux bras sur deux colonnes chromées,
  au-dessus du socle ; dure, l'objet reste posé sur l'anneau ; molle, il s'étrangle en sablier à travers et tombe dans
  le trou. Même moteur de passage que `scies` (PLANE = ANN_Z, GAP = ANN_GAP), caméra plus haute pour voir dans l'anneau.
- `slalom` (23/12) : planche de Galton (fond de marbre blanc, piquets dorés en quinconce) sous l'embouchure ;
  la pâte sort en boudin qui serpente entre 3 piquets (droite, gauche, droite) et, à 100 %, plonge dans le trou.
  Chemin dans `build_path()`, `PATH["stop"]` arrête le bout avant la chute finale aux paliers < 100 %.
- `sapin` (24/12) : sapin vert flottant décoré de boules rouges et dorées sous l'embouchure ; la pâte sort en guirlande
  fine (`PIPE_R` = 0,17 pour ce jeu) qui fait 2 tours du sapin en descendant, puis passe dessous et, à 100 %, plonge dans le trou.


- `saucisses` (25/12) : machine à saucisses (caisson émail rouge, liserés et manivelle dorés) sous l'embouchure ; la pâte
  ressort du caisson en chapelet de boules (rayon du boudin pincé tous les `SAU_P`) qui file dans un tuyau de verre en
  S ; à 100 % tout le chapelet plonge dans le trou. Paliers avancés car le début du boudin est caché dans le caisson.