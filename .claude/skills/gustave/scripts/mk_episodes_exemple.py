"""Génère 5 épisodes Mr. Gustave v2 (format : hook, intro, 4 faits, « Gustave a vérifié » au 3e, 4e = le plus choquant)."""
import json, sys

OUT = "/home/user/IramProject/videos/gustave"


def E(typ, at, **kw):
    d = {"type": typ, "at": at}
    d.update(kw)
    return d


def emo(e, at, x, y, size=200, **kw):
    return E("emoji", at, emoji=e, x=x, y=y, size=size, anim=kw.pop("anim", "pop"), float=kw.pop("float", True), **kw)


def stk(text, at, x=540, y=560, color="#ffd23c", fg="#1a1a24", size=74, rot=-3, **kw):
    return E("sticker", at, text=text, x=x, y=y, color=color, fg=fg, size=size, rot=rot, **kw)


def episode(slug, brand, theme, hook, hook_emoji, hook_sticker, facts, caption, intro_emojis=("🤯", "😱")):
    sc = [
        {"bg": "burst", "lead": 0.05, "pad": 0.15,
         "lines": [{"say": hook, "pitch": "+12Hz", "rate": "+10%"}],
         "gustave": {"x": 700, "y": 1560, "scale": 1.25, "enter": "jump"},
         "elements": [emo(hook_emoji, 0.0, 540, 560, 430, sfx="scratch"),
                      stk(hook_sticker[0], hook_sticker[1], 540, 900, "#ffffff", size=66, sfx="pop")],
         "react": [hook_sticker[1]], "punch": [hook_sticker[1]]},
        {"bg": "classroom", "bg_args": {"title": theme.upper()}, "transition": "flash", "pad": 0.15,
         "lines": [f"C'est Mr. Gustave : 4 faits fous sur {theme}…",
                   {"say": "et attention, le 4e va vous choquer !", "pitch": "+8Hz"}],
         "gustave": {"x": 690, "y": 1600, "scale": 1.15, "enter": "none"},
         "elements": [stk("4 FAITS FOUS", "4", 540, 520, size=80, sfx="pop"),
                      emo(intro_emojis[0], "attention", 250, 790, 190, sfx="pop"),
                      emo(intro_emojis[1], "choquer", 830, 790, 190, sfx="boing"),
                      stk("LE 4e VA VOUS CHOQUER", "choquer", 540, 700, "#ff3d7f", "#ffffff", 56, 3)],
         "points": [0.2], "react": ["choquer"]},
    ]
    for i, f in enumerate(facts):
        s = {"bg": f["bg"], "badge": f"FAIT N°{i + 1}", "pad": 0.15,
             "lines": list(f["lines"]),
             "gustave": {"x": f.get("gx", 730), "y": 1580, "scale": 1.15, "enter": ["slide", "jump", "slide", "fall"][i]},
             "elements": list(f["els"]), "punch": f.get("punch", []), "react": f.get("react", []),
             "points": f.get("points", [])}
        if i == 2:  # gimmick
            s["lines"].append("Gustave a vérifié.")
            s["elements"].append(E("stamp", "Gustave", text="✓ VÉRIFIÉ", x=780, y=430, color="#1f9a4a", size=64, rot=-10, anim="stamp", sfx="stamp"))
        if i == 3:
            s["lines"].insert(0, {"say": "Accrochez vos lunettes !", "pitch": "+10Hz"})
            s["elements"].insert(0, emo("👓", "lunettes", 540, 520, 220, until="Numéro", sfx="drumroll", float=False))
        sc.append(s)
    sc.append({"bg": "burst", "bg_args": {"c1": [120, 220, 140], "c2": [70, 180, 100]}, "transition": "flash", "pad": 0.5,
               "lines": ["Et ça, on ne vous l'apprend pas à l'école !", "Lequel t'a le plus choqué ? Dis-le en commentaire !"],
               "gustave": {"x": 640, "y": 1560, "scale": 1.3, "enter": "jump"},
               "elements": [stk("1, 2, 3 ou 4 ? 👇", "choqué", 540, 600, size=84, sfx="pop"),
                            emo("💬", "commentaire", 820, 820, 190, sfx="pop")]})
    ep = {"slug": slug, "brand": brand, "scenes": sc, "caption": caption}
    with open(f"{OUT}/{slug}.json", "w", encoding="utf-8") as fh:
        json.dump(ep, fh, ensure_ascii=False, indent=2)


TAGS = "#lesaviezvous #culturegenerale #apprendresurtiktok #science #fyp #pourtoi"
ABO = "Abonne-toi pour plus de faits fous avec M. Gustave 🤓"

episode("fruits-menteurs", "M. GUSTAVE · LES FRUITS", "les fruits",
        "Ta fraise te ment depuis toujours ! 🤯", "🍓", ("LA FRAISE TE MENT ?!", "ment"),
        [
            {"bg": "market", "lines": ["Numéro 1 : la fraise n'est PAS une baie…", "mais la banane, si !"],
             "els": [emo("🍓", "fraise", 300, 560, 220, sfx="pop"), stk("❌ PAS UNE BAIE", "PAS", 300, 780, "#e8332a", "#ffffff", 54, -5, sfx="boing"),
                     emo("🍌", "banane", 780, 560, 220, sfx="pop"), stk("✅ BAIE", "si", 780, 780, "#2ecc71", "#ffffff", 60, 4, sfx="ding")],
             "punch": ["banane"], "react": ["si"]},
            {"bg": "market", "lines": ["Numéro 2 : les petits grains sur la fraise ?", "Ce sont ses vrais fruits ! Environ deux cents par fraise."],
             "els": [emo("🍓", "grains", 540, 560, 300, sfx="pop"), emo("🔍", "grains+0.3", 760, 470, 170, float=False),
                     stk("≈ 200 VRAIS FRUITS", "deux", 540, 820, size=70, sfx="ding")],
             "punch": ["vrais"], "points": ["grains"]},
            {"bg": "lab", "lines": ["Numéro 3 : la cacahuète n'est pas une noix.", "C'est une légumineuse : la cousine du petit pois !"],
             "els": [emo("🥜", "cacahuète", 300, 560, 220, sfx="pop"), stk("PAS UNE NOIX", "noix", 300, 760, "#e8332a", "#ffffff", 54, -4, sfx="boing"),
                     emo("🫛", "pois", 780, 560, 220, sfx="pop"), stk("COUSINES", "cousine", 780, 760, "#2ecc71", "#ffffff", 56, 4)],
             "punch": ["cousine"]},
            {"bg": "lab", "lines": ["Numéro 4 : la banane est… radioactive !", "À cause de son potassium. Mais pas de panique : il en faudrait des millions d'un coup pour être en danger."],
             "els": [emo("🍌", "banane", 540, 560, 280, sfx="pop"), emo("☢️", "radioactive", 820, 470, 170, sfx="boing"),
                     stk("POTASSIUM 40", "potassium", 540, 800, "#ffd23c", size=66, sfx="pop", until="millions"),
                     stk("des MILLIONS d'un coup", "millions", 540, 800, "#2ecc71", "#ffffff", 60, 3, sfx="ding")],
             "punch": ["radioactive"], "react": ["radioactive"]},
        ],
        "🍓 Ta fraise te ment depuis toujours 🤯\n\n1️⃣ La fraise n'est pas une baie… la banane, si 🍌\n2️⃣ Les grains de la fraise sont ses vrais fruits\n3️⃣ La cacahuète est la cousine du petit pois 🥜\n4️⃣ La banane est radioactive ☢️\n\nLequel t'a le plus choqué ? 1, 2, 3 ou 4 ? 👇\n" + ABO + "\n\n#fruit #fraise #banane #botanique " + TAGS,
        ("🍌", "😱"))

episode("pieuvres-v2", "M. GUSTAVE · LA PIEUVRE", "la pieuvre",
        "Cet animal a trois cœurs… et c'est même pas le plus fou ! 🤯", "🐙", ("3 CŒURS ?!", "cœurs"),
        [
            {"bg": "underwater", "lines": ["Numéro 1 : la pieuvre a trois cœurs !", "Deux pour les branchies, un pour tout le corps."],
             "els": [emo("🫀", "trois", 300, 560, 170, sfx="pop"), emo("🫀", "trois+0.2", 540, 520, 170, sfx="pop"), emo("🫀", "trois+0.4", 780, 560, 170, sfx="pop"),
                     stk("3 CŒURS", "cœurs", 540, 780, "#e8332a", "#ffffff", 80, -3, sfx="ding")],
             "punch": ["cœurs"]},
            {"bg": "underwater", "lines": ["Numéro 2 : son sang est… bleu !", "Il transporte l'oxygène avec du cuivre, pas du fer."],
             "els": [emo("💙", "bleu", 540, 560, 240, sfx="boing"), stk("SANG BLEU", "bleu", 540, 780, "#2e6bff", "#ffffff", 80, 3),
                     stk("CUIVRE 🟠", "cuivre", 300, 960, "#ffffff", size=54, rot=-4, sfx="pop")],
             "punch": ["bleu"], "react": ["bleu"]},
            {"bg": "underwater", "lines": ["Numéro 3 : les deux tiers de ses neurones sont… dans ses bras !"],
             "els": [emo("🐙", "neurones", 540, 560, 280, sfx="pop"), emo("🧠", "bras", 820, 460, 160, sfx="boing"),
                     stk("2/3 DES NEURONES DANS LES BRAS", "bras", 540, 760, size=58, maxw=900)],
             "punch": ["bras"]},
            {"bg": "underwater", "lines": ["Numéro 4 : une maman pieuvre a couvé ses œufs pendant 4 ans et demi…", "sans jamais manger. Un record absolu chez les animaux."],
             "els": [emo("🥚", "couvé", 400, 560, 180, sfx="pop"), emo("🥚", "couvé+0.2", 620, 540, 160),
                     stk("53 MOIS", "ans", 540, 780, "#ff3d7f", "#ffffff", 84, -3, sfx="ding"),
                     stk("SANS MANGER 😳", "manger", 540, 960, "#ffffff", size=62, rot=3, sfx="boing"),
                     emo("🏆", "record", 820, 470, 170, sfx="tada")],
             "punch": ["manger"], "react": ["manger"]},
        ],
        "🐙 Cet animal a 3 cœurs… et c'est même pas le plus fou 🤯\n\n1️⃣ 3 cœurs 🫀\n2️⃣ Du sang bleu 💙\n3️⃣ Ses neurones sont surtout dans ses bras 🧠\n4️⃣ 53 mois à couver ses œufs sans manger 😳\n\nLequel t'a le plus choqué ? 1, 2, 3 ou 4 ? 👇\n" + ABO + "\n\n#pieuvre #animaux #ocean #nature " + TAGS,
        ("🐙", "😱"))

episode("corps-humain", "M. GUSTAVE · TON CORPS", "ton corps",
        "Tu n'es pas vraiment… humain ! 🤯", "🧍", ("PAS HUMAIN ?!", "humain"),
        [
            {"bg": "body", "lines": ["Numéro 1 : le matin, tu es environ un centimètre plus grand que le soir !", "La nuit, ton dos se détasse."],
             "els": [emo("📏", "centimètre", 300, 560, 220, sfx="pop"), stk("+1 CM", "centimètre", 700, 560, "#ffd23c", size=96, rot=4, sfx="ding"),
                     emo("🌅", "matin", 780, 800, 150), emo("🛏️", "nuit", 300, 820, 170, sfx="pop")],
             "punch": ["centimètre"]},
            {"bg": "body", "lines": ["Numéro 2 : ton cœur bat environ cent mille fois par jour.", "Sans aucune pause !"],
             "els": [emo("🫀", "cœur", 540, 540, 260, sfx="boing"), stk("100 000 / JOUR", "cent", 540, 790, "#e8332a", "#ffffff", 80, -3, sfx="ding")],
             "punch": ["cent"]},
            {"bg": "space", "lines": ["Numéro 3 : ton corps brille dans le noir !", "Mais mille fois trop faiblement pour tes yeux."],
             "els": [emo("✨", "brille", 300, 520, 200, sfx="pop"), emo("🧍", "brille", 540, 560, 260),
                     stk("x1000 TROP FAIBLE", "mille", 540, 760, "#ffd23c", size=70, sfx="ding")],
             "punch": ["brille"], "react": ["brille"]},
            {"bg": "body", "lines": ["Numéro 4 : il y a plus de bactéries dans ton corps…", "que de cellules humaines ! Environ trente-huit mille milliards."],
             "els": [emo("🦠", "bactéries", 300, 560, 200, sfx="pop"), emo("🦠", "bactéries+0.2", 560, 500, 170), emo("🦠", "bactéries+0.4", 800, 580, 190),
                     stk("🦠 > 🧍", "humaines", 540, 760, "#ffffff", size=90, sfx="boing"),
                     stk("38 000 MILLIARDS", "trente", 540, 940, "#ff3d7f", "#ffffff", 66, 3, sfx="ding")],
             "punch": ["humaines"], "react": ["humaines"]},
        ],
        "🧍 Tu n'es pas vraiment… humain 🤯\n\n1️⃣ Tu es 1 cm plus grand le matin 📏\n2️⃣ Ton cœur bat 100 000 fois par jour 🫀\n3️⃣ Ton corps brille dans le noir ✨\n4️⃣ Tu as plus de bactéries que de cellules humaines 🦠\n\nLequel t'a le plus choqué ? 1, 2, 3 ou 4 ? 👇\n" + ABO + "\n\n#corpshumain #biologie #sante " + TAGS,
        ("🧠", "😱"))

episode("egypte", "M. GUSTAVE · L'ÉGYPTE", "l'Égypte",
        "Cléopâtre a vécu plus près de toi… que des pyramides ! 🤯", "👑", ("CLÉOPÂTRE ?!", "Cléopâtre"),
        [
            {"bg": "desert", "lines": ["Numéro 1 : la grande pyramide a été construite environ 2 500 ans avant Cléopâtre.", "Cléopâtre est plus proche de l'iPhone !"],
             "els": [emo("🔺", "pyramide", 300, 560, 220, sfx="pop"), stk("2 500 ANS AVANT", "2", 540, 790, "#ffd23c", size=72, sfx="ding"),
                     emo("👑", "Cléopâtre", 560, 540, 170, sfx="pop"), emo("📱", "iPhone", 800, 560, 200, sfx="boing")],
             "punch": ["iPhone"], "react": ["iPhone"]},
            {"bg": "desert", "lines": ["Numéro 2 : à l'origine, la pyramide était blanche et brillante !", "Couverte de calcaire poli."],
             "els": [emo("✨", "blanche", 540, 540, 240, sfx="ding"), stk("BLANCHE ET BRILLANTE", "blanche", 540, 780, "#ffffff", size=66, rot=3),
                     stk("CALCAIRE POLI", "calcaire", 540, 940, "#ffd23c", size=56, rot=-3, sfx="pop")],
             "punch": ["blanche"]},
            {"bg": "desert", "lines": ["Numéro 3 : elle est restée le plus haut monument du monde pendant plus de 3 800 ans !"],
             "els": [emo("🏆", "haut", 540, 540, 220, sfx="pop"), stk("3 800 ANS", "800", 540, 760, "#e8332a", "#ffffff", 84, -3, sfx="ding")],
             "punch": ["800"]},
            {"bg": "desert", "lines": ["Numéro 4 : en Europe, on a mangé des momies !", "Réduites en poudre, comme médicament, pendant des siècles."],
             "els": [emo("🧟", "momies", 300, 560, 230, sfx="boing"), emo("💊", "médicament", 780, 560, 200, sfx="pop"),
                     stk("POUDRE DE MOMIE", "poudre", 540, 790, "#ff3d7f", "#ffffff", 70, 3, sfx="stamp"),
                     emo("🤢", "siècles", 540, 980, 160, sfx="gasp")],
             "punch": ["momies"], "react": ["momies"]},
        ],
        "🔺 Cléopâtre a vécu plus près de toi que des pyramides 🤯\n\n1️⃣ Cléopâtre est plus proche de l'iPhone que des pyramides 📱\n2️⃣ La pyramide était blanche et brillante ✨\n3️⃣ Plus haut monument du monde pendant 3 800 ans 🏆\n4️⃣ En Europe, on a mangé des momies 🧟\n\nLequel t'a le plus choqué ? 1, 2, 3 ou 4 ? 👇\n" + ABO + "\n\n#egypte #histoire #pyramides #cleopatre " + TAGS,
        ("🐫", "😱"))

episode("espace", "M. GUSTAVE · L'ESPACE", "l'espace",
        "Sur Vénus, une journée dure plus longtemps qu'une année ! 🤯", "🪐", ("VÉNUS ?!", "Vénus"),
        [
            {"bg": "space", "lines": ["Numéro 1 : sur Vénus, un jour dure 243 jours terrestres…", "et une année, seulement 225 !"],
             "els": [emo("🌕", "Vénus", 300, 540, 200, sfx="pop"), stk("JOUR : 243", "243", 700, 520, "#ffd23c", size=70, rot=4, sfx="ding"),
                     stk("ANNÉE : 225", "225", 700, 700, "#ff3d7f", "#ffffff", 70, -3, sfx="boing")],
             "punch": ["225"], "react": ["225"]},
            {"bg": "space", "lines": ["Numéro 2 : les traces de pas sur la Lune sont toujours là.", "Pas de vent pour les effacer !"],
             "els": [emo("🌙", "Lune", 300, 540, 200, sfx="pop"), emo("👣", "pas", 760, 560, 200, sfx="pop"),
                     stk("PAS DE VENT 🌬️❌", "vent", 540, 790, "#ffffff", size=66)],
             "punch": ["toujours"]},
            {"bg": "space", "lines": ["Numéro 3 : le Soleil pèse 99,8 % de tout le système solaire !"],
             "els": [emo("☀️", "Soleil", 540, 540, 280, sfx="pop"), stk("99,8 %", "99", 540, 790, "#ffd23c", size=100, sfx="ding")],
             "punch": ["99"]},
            {"bg": "space", "lines": ["Numéro 4 : un morceau de sucre d'étoile à neutrons…", "pèserait un milliard de tonnes. Autant qu'une montagne !"],
             "els": [emo("🧊", "sucre", 300, 560, 180, sfx="pop"), emo("⭐", "étoile", 560, 500, 170, sfx="pop"),
                     stk("1 MILLIARD DE TONNES", "milliard", 540, 780, "#e8332a", "#ffffff", 68, -3, sfx="stamp"),
                     emo("🏔️", "montagne", 820, 560, 210, sfx="boing")],
             "punch": ["milliard"], "react": ["milliard"]},
        ],
        "🪐 Sur Vénus, une journée dure plus longtemps qu'une année 🤯\n\n1️⃣ Jour de 243 jours, année de 225 🪐\n2️⃣ Les pas sur la Lune sont toujours là 👣\n3️⃣ Le Soleil = 99,8 % du système solaire ☀️\n4️⃣ Un sucre d'étoile à neutrons pèse 1 milliard de tonnes 🏔️\n\nLequel t'a le plus choqué ? 1, 2, 3 ou 4 ? 👇\n" + ABO + "\n\n#espace #astronomie #univers #venus " + TAGS,
        ("🚀", "😱"))
print("ok")
