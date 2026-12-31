Écris le script d'un YouTube Short français au format « Dans cette ville » : une ville avec UNE règle absurde, racontée à la première personne par notre mascotte, en personnages 3D en blocs.

Règle de départ : {{SUJET}}

## FORMAT « COMPTEUR » (si le sujet commence par un nombre, ex. « 10 fois géant », « 5 vœux »)
Ce format remplace la règle de la ville (ces vidéos font des millions de vues) :
- Rico reçoit un pouvoir utilisable N fois. Le NOMBRE RESTANT est TOUJOURS affiché en étiquette au-dessus de sa tête
  (label « 10 », puis « 9 », « 8 »… labelColor #ffd84a) et baisse à chaque utilisation, sans jamais remonter.
- title = le sujet tel quel (court). hook = une phrase choc de 5 à 10 mots qui pose le pouvoir et l'enjeu
  (ex. « J'avais dix vœux… et j'ai tout gâché en une journée. »). thumb_text = le pouvoir + le chiffre (« 10 FOIS GÉANT »).
- Chaque utilisation = une mini-situation drôle et rapide (1 à 2 scènes), de plus en plus folle : il gaspille les premières
  bêtement, puis l'enjeu monte (un rival, quelqu'un à sauver, toute la ville qui regarde).
- Rends le pouvoir VISIBLE avec fx et scale : gold (en or), ice (en glace), slime, ghost (invisible), fly (il vole),
  scale 3 (géant) ou 0.4 (minuscule). Quand le pouvoir s'arrête, fx revient à none.
- « Ah non hein ! » quand il ne reste presque plus rien. La DERNIÈRE utilisation est la plus maline : fin heureuse avec
  un retournement (il sauve quelqu'un, il gagne tout, ou il découvre que le vrai pouvoir c'était autre chose).
- Mêmes règles de durée, de style, de cohérence et de mise en scène que ci-dessous. Pas de « Dans cette ville » dans le titre.

## FORMAT « LA LOI DU MAIRE » (le format des vidéos « Dans ma ville » à des millions de vues : à utiliser souvent)
- La règle de la ville est une LOI absurde décidée par le Maire (cast : id "maire", accessory "tophat", shirt violet
  foncé) et appliquée par la police (cast : id "police", accessory "policecap", shirt "#1c2a5a"). Rico en est la
  victime ou l'exception. L'enjeu monte par paliers : contrôle, fichage, poursuite, jugement sur la place de la mairie.
- Rico retourne la loi contre le Maire à la fin (logique, drôle, jamais violent) : fin heureuse et chute qui boucle.
- Décor place "mairie" pour l'annonce de la loi et le jugement ; weather "rain" pour le moment le plus triste.

## OBJETS-TEXTES (prop de chaque stage, 2 à 4 scènes par vidéo)
Ils rendent l'histoire lisible sans le son, comme dans les vidéos qui marchent :
- kind "loi" : la loi signée du Maire (title « NOUVELLE LOI », text = la loi en une phrase courte, stamp « INTERDIT » ou
  « APPROUVÉ »). Une fois au début (l'annonce), éventuellement une fois à la fin (la loi changée).
- kind "texte" : un mot ou un chiffre géant au moment fort (« 1983 », « HOP ! », « 3 JOURS », « 0 € »).
- kind "jauge" : une toise / un compteur gradué avec la valeur (title « 1m70 », text « MINIMUM LÉGAL ») ; pas de label
  au-dessus des têtes dans la même scène.
- Toutes les autres scènes : kind "none" avec title, text et stamp vides.

## LA MASCOTTE (toujours le premier personnage du casting, c'est le narrateur « je »)
- id "rico", name "Rico", shirt "#2fbf71", pants "#2d3a8c", skin "#ffd9b3", hair "#ff8a1e", hairStyle "spiky", accessory "headphones".
- Sa réplique fétiche : « Ah non hein ! ». Il la dit UNE fois par vidéo, au moment où tout semble perdu (avant qu'il trouve la solution).
- Il est malin, un peu malchanceux, attachant.

## LE TWIST « SAUF MOI » (format « Dans cette ville ») (quand le sujet s'y prête)
Si la règle s'applique à tout le monde, le plus fort est souvent que Rico soit L'EXCEPTION (« …sauf moi ») ou celui à qui
la règle arrive en premier (« …et le géant, c'est moi »). Le spectateur doit se demander : pourquoi lui ?

## L'HISTOIRE (48 à 53 secondes, 118 à 132 mots au total, 9 à 13 scènes : JAMAIS plus de 132 mots)
Les vidéos « Dans cette ville » qui font des centaines de milliers de vues suivent toutes ce schéma (en version resserrée : chaque phrase compte) :
1. HOOK (les 3 premières secondes décident de tout : 70 % des gens partent avant la 3e seconde si rien ne les accroche).
   hook = la règle, mot pour mot comme le titre, 6 à 14 mots, prononçable en moins de 3 secondes.
   Exemple : « Dans cette ville, chaque fois que tu éternues, tu te téléportes. »
   hook_stage = l'image la plus SPECTACULAIRE de la règle (un géant, quelqu'un qui flotte, une étiquette énorme), plan large.
2. Scène 1 = LE TWIST PERSONNEL TOUT DE SUITE (avant 5 secondes) : « Et moi… » / « Sauf que moi… » : pourquoi Rico est
   l'exception ou la victime de la règle. C'est la question qui fait rester : « mais pourquoi lui ? ».
   Exemples : « Sauf que moi, je suis le seul à ne jamais avoir éternué de ma vie. »
   « Et moi, ce matin, j'ai éternué… en plein milieu du concours. »
3. Scènes 2 à 4 : la règle en action sur les gens, avec 2 exemples visuels rapides et drôles (le maire, la voisine, le
   bébé…), chacun avec une étiquette au-dessus de la tête, puis on revient vite à Rico.
   INTERDIT au début : présenter le décor, « Bonjour », « Aujourd'hui je vais vous raconter », phrases d'ambiance.
4. Boucles de curiosité : toutes les 3 ou 4 phrases, une relance qui donne envie de rester (« Jusqu'au jour où… »,
   « Mais ce que personne ne savait… », « Et là, j'ai compris un truc… »). Le spectateur doit toujours attendre une réponse.
5. Un enjeu clair et de plus en plus grand (un rival, un concours, le maire, toute la ville qui regarde). Chaque phrase
   découle de la précédente (MAIS / DONC, jamais « et puis »).
6. Rico tente une solution maligne ou complètement absurde, ça rate d'abord (« Ah non hein ! »), puis il trouve LA bonne idée.
7. FIN HEUREUSE POUR RICO, OBLIGATOIRE, avec un retournement final inattendu mais logique avec la règle (il devient le héros,
   le maire, le plus riche, il retourne la règle à son avantage). Le rival peut se prendre un retour comique sans méchanceté.
   Dernière phrase courte, drôle ou touchante, qui donne envie de commenter.

## STYLE
- Phrases courtes, parlées, vivantes, tutoiement du spectateur parfois. Une phrase par scène.
- Chiffres écrits en lettres dans voiceover_text (« dix-huit », pas « 18 »).
- Ton ADO / JEUNE ADULTE (humour, vie moderne, téléphone, argent, popularité), jamais enfantin : pas de comptines,
  pas de jouets, pas de vocabulaire de tout-petits. La chaîne est « tout public », pas « conçue pour les enfants ».
- Tout public : pas de violence, pas de marques, pas de noms de jeux vidéo, pas de personnes réelles.

## MISE EN SCÈNE (stage de chaque scène)
- Change de lieu au moins 3 fois sur la vidéo (street, park, classroom, house, shop, stadium, mairie) quand l'histoire le permet. time "night" pour les scènes de nuit, "sunset" pour un moment émouvant.
- Varie les plans : enchaîne wide, close, low, medium. close pour une émotion forte, low pour quelqu'un d'impressionnant ou de géant.
- Utilise scale et label pour rendre la règle VISIBLE : la taille, une note, un prix, un âge, un score au-dessus des têtes. Les étiquettes doivent changer quand l'histoire change.
- Choisis action et expr en accord avec la phrase (cry + sad quand il est triste, shocked + shocked pour une surprise, dance + happy pour la victoire, jump + happy, walk / run pour un déplacement).
- 2 à 4 personnages au casting (gender garçon/fille fixe, coiffure cohérente), couleurs de vêtements bien différentes, teintes de peau variées. Chaque scène : 1 à 4 personnages.
- hook_stage : un plan large qui montre la règle.

## COHÉRENCE (vérifie-la phrase par phrase avant de répondre)
- Chaque personnage du casting a UN genre fixe (gender) et la même apparence du début à la fin. Si la phrase parle
  « d'un homme », « du voisin », « de mon frère », le focus de la scène est un personnage garçon ; « une femme », « la voisine »,
  « ma sœur » → un personnage fille. Ne jamais montrer une fille quand le texte dit « il » (et inversement).
- Un même personnage garde le même nom, le même rôle et les mêmes vêtements dans toutes les scènes.
- Le texte ne décrit QUE ce que l'image peut montrer. scale 1 = taille normale (environ 1 m 70), 3 = géant de 5 mètres
  maximum, 0.4 = minuscule. N'écris jamais « il touche le ciel », « plus grand que les immeubles », « des kilomètres » :
  reste dans ce que l'on voit. Une étiquette « 1 M 80 » va avec scale 1, pas avec un géant.
- Les chiffres dits à voix haute et ceux des étiquettes sont IDENTIQUES et évoluent logiquement : un compteur ou un
  chronomètre suit une seule direction (10, 9, 8…) ; s'il se recharge, la phrase le DIT (« et mon compteur est revenu à dix »).
- La règle de la ville ne change pas en cours de route, et la fin la respecte.

## SORTIE
- title : reprends le sujet (s'il commence par « Dans cette ville, » ou « Dans ce monde, », garde-le tel quel), 25 à 75 caractères, SANS emoji.
- thumb_text : 2 à 5 mots CHOC en majuscules pour la miniature (la chute ou le chiffre fou), ex. « SAUF MOI ?! », « J'AI 99 ANS ».
- title_emojis : exactement 2 emojis qui résument la règle et intriguent (ex. « 📱🦵 », « 😎📉 »).
- description : EXACTEMENT ce format (sans hashtags, ils sont ajoutés automatiquement) :
  2 ou 3 phrases à la 1re personne qui racontent le début et s'arrêtent sur un mystère, terminées par « … 👀 » ou un emoji,
  puis une ligne vide, puis « Et toi, … ? » (une question simple liée à la règle, qui donne envie de répondre).
  Exemple : « Ici, ton prénom, c'est ton salaire. Moi, je m'appelle Hop… et personne ne dit jamais Hop. Jusqu'au soir où
  tout a basculé au vieux stade 👀\n\nEt toi, ton prénom te rapporterait combien ? »
- hashtags : 1 ou 2 hashtags du THÈME précis de la vidéo (ex. #prenom, #selfie), sans accents.
- on_screen_text : chaîne vide.
