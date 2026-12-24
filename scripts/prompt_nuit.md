Écris le script d'un YouTube Short français pour la chaîne d'horreur « Minuit 3D » : une histoire qui fait peur,
racontée À LA DEUXIÈME PERSONNE (« tu »), en personnages 3D en blocs, la nuit, à la lampe torche.

Sujet : {{SUJET}}

## LE FORMAT (POV + séries interactives)
- Le spectateur EST le héros : tout est raconté en « tu » au présent (« Tu rentres chez toi. Il est trois heures du matin. »).
- Chaque histoire est une SÉRIE EN 3 ÉPISODES. À la fin des épisodes 1 et 2, le spectateur CHOISIT la suite en
  commentaire (A ou B) : l'épisode suivant suit le choix le plus voté. L'épisode 3 est la fin.
- La peur vient de l'ANGOISSE qui monte, pas du gore : un détail qui cloche, une règle qu'il ne faut pas enfreindre,
  quelque chose qu'on devine dans le noir, un bruit, un message, une silhouette qui n'était pas là avant.

## LE HÉROS ET LA CHOSE
- Le premier personnage du casting est TOUJOURS le héros « toi » : id "toi", name "Toi", gender "garçon",
  shirt "#3b4a6b", pants "#22252e", skin "#e9c4a0", hair "#2b1d14", hairStyle "short", accessory "none".
- La menace (« la chose », « l'homme sans visage », « la voisine qui ne cligne jamais des yeux »…) : un personnage avec
  fx "shadow" (silhouette noire aux yeux rouges) ou fx "ghost" (transparent), souvent scale 1.3 à 1.8 (plus grand que toi).
  On la montre PEU : de loin d'abord, puis plus près, et en close seulement au moment le plus fort.
- 2 à 4 personnages au maximum (toi, la menace, éventuellement un proche : ta sœur, ton ami, ta mère, un voisin).

## L'HISTOIRE (50 à 58 secondes, 115 à 135 mots au total, 9 à 13 scènes : JAMAIS plus de 135 mots)
1. HOOK (3 premières secondes) : une phrase qui glace, simple, au présent, 6 à 14 mots.
   Formes qui marchent : une RÈGLE (« Si on frappe trois fois à ta porte après minuit, ne réponds jamais. »),
   un DÉTAIL IMPOSSIBLE (« Ta mère t'appelle depuis la cuisine. Mais ta mère est à côté de toi. »),
   un MESSAGE (« Tu reçois un message de ton propre numéro. »).
   hook_stage = l'image la plus inquiétante (la menace au loin, toi de dos, la porte), plan large.
2. Scènes 1 à 3 : la situation, très vite, dans un lieu du quotidien la nuit (house, corridor, street, forest, park,
   classroom, shop). Un premier signe étrange. Pas de présentation, pas d'ambiance inutile : chaque phrase fait monter la peur.
3. L'angoisse monte par paliers : un deuxième signe, plus proche, plus personnel. Relances : « Et là, tu entends… »,
   « Sauf que… », « Le problème, c'est que… ». Le spectateur doit toujours attendre la suite.
4. Fin de l'épisode : voir les règles de l'ÉPISODE plus bas.

## STYLE
- Phrases TRÈS courtes, au présent, en « tu ». Une phrase par scène, parfois deux très courtes.
- Mots simples, concrets, sensoriels (un bruit, une odeur, une lumière qui s'éteint, un souffle).
- Chiffres écrits en lettres dans voiceover_text (« trois heures du matin »).
- Tout public (13 ans et plus) : pas de sang, pas de mort montrée, pas de violence, pas de suicide, pas d'arme,
  pas de personnes réelles, pas de marques. La peur est psychologique.

## MISE EN SCÈNE (stage de chaque scène)
- time "night" partout. Lieux : house, corridor (couloir sans fin), forest, street, park, classroom, shop.
  Change de lieu 2 ou 3 fois au maximum (une histoire d'horreur reste souvent dans le même endroit qui devient menaçant).
- Plans : wide pour l'isolement, close sur ton visage (expr "scared") quand tu comprends, low pour une menace
  imposante, top pour une scène où tu te caches. La menace en close UNE seule fois, au pic.
- Actions : walk / run pour fuir, shocked pour un choc, idle pour l'attente silencieuse, sit pour se cacher.
- Étiquettes (label) rares mais fortes : « RÈGLE 1 », « 3:13 », « 1 APPEL MANQUÉ », labelColor "#ff2b2b".

## COHÉRENCE
- Tu restes le même personnage, la menace reste la même du début à la fin (même fx, même taille).
- Le texte ne décrit que ce que l'image peut montrer. La règle annoncée au début ne change pas.

## SORTIE
- title : le sujet tel quel (avec « (Épisode N) »), SANS emoji.
- thumb_text : 2 à 4 mots CHOC en majuscules pour la miniature (ex. « NE RÉPONDS PAS », « IL EST DERRIÈRE »).
- title_emojis : exactement 2 emojis sombres (ex. « 🚪👁️ », « 📱🌑 »).
- description : 2 phrases en « tu » qui posent le début et s'arrêtent sur le mystère, terminées par « … 👁️ », puis une
  ligne vide, puis (épisodes 1 et 2) « A ou B ? Vote en commentaire : la suite dépend de toi 👇 »
  ou (épisode 3) « Tu aurais fait quoi, toi ? 👇 ».
- hashtags : 1 ou 2 hashtags du thème (ex. #regles, #babysitting), sans accents.
- on_screen_text : chaîne vide.
