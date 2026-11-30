# Bibliothèque d'effets

91 effets prêts à poser sur un Reel face caméra. Le client les voit en vidéo dans sa formation
(module « Templates », chapitre de la bibliothèque d'effets), numérotés famille par famille, et les
demande par numéro ou par nom : « mets l'effet 23 sur "Claude Code" », « un dolly zoom sur le hook »,
« la désintégration à la fin ». Liste dans le terminal : `python3 tools/effets.py liste [mot]`, table
complète en bas de cette fiche.

## Quand

- **Seulement à sa demande**, ou quand ses préférences de montage en nomment un (`montage.preferences`,
  fichier agent). Jamais d'office : les effets sont une option, le montage habituel se suffit à lui-même.
- Au montage ou en review (étapes 4 et 5), jamais pendant le dérush.
- Il nomme l'effet sans dire où : une seule question, « sur quelle phrase ? ».
- Il décrit un effet sans le nommer (« le truc où le décor fonce vers moi ») : `effets.py liste <mot>`,
  propose le numéro trouvé, puis pose-le.

## Poser un effet (toujours ces étapes, dans cet ordre)

1. **Le passage = une section entière** de `tools/sections.py` (des prises entières). La phrase visée
   partage sa section avec d'autres : scinde d'abord la section aux frontières de prises dans `LAYOUT`.
   Bonne durée : 2 à 6 s (le modèle est réglé sur 5,2 s).
2. `python3 tools/effets.py preparer <N> --section <id>` : coupe le passage, calcule ce que l'effet
   demande (personne détourée, pièce vide, suivi de la tête, vidéo stylisée…) et crée le petit projet
   `work/effets/NN-slug/`. Cadrage : la vidéo telle que filmée, comme la galerie (`--cadrage plein` :
   celui des sections plein visage du Reel). Il affiche les mots du passage avec leurs instants.
3. Ouvre `work/effets/NN-slug/index.html`. **Garde sa construction** (calques, timeline, pièges déjà
   évités) et change seulement :
   - les **instants** : ceux du modèle suivent la vidéo témoin de la galerie ; recale-les sur les mots
     affichés (le zoom tombe sur le mot fort, la carte arrive quand on la nomme) ;
   - les **textes** : ceux que dit la vidéo (le mot, le chiffre, le mot-clé du CTA, jamais « lien ») ;
   - les **positions** si la tête du client n'est pas au même endroit que dans la galerie (tête vers
     x=500, haut du crâne vers y=450) : regarde une image du passage avant de déplacer quoi que ce soit.
   Rien d'autre : pas de nouvelle couleur, pas de nouveau calque.
4. `python3 tools/effets.py rendre <N>`, puis **regarde la planche de contrôle** qu'il indique (lis
   l'image). Un défaut : retouche `index.html`, relance `rendre` (il écrit la version suivante).
5. Pose le clip : la ligne affichée remplace celle de la section dans `LAYOUT` (`{"media": …}` : une
   vidéo native du master, comme un b-roll), puis `python3 tools/build_master.py --write`,
   `npm run check` et un snapshot à l'instant de l'effet.
6. Montre-le au client (une image ou le passage), comme toute retouche de review.

## Ce qui se règle tout seul

- Couleurs et polices : celles de la marque (`brand/` du Reel est copié dans le projet de l'effet).
- Interfaces d'applis (Instagram, iMessage, ChatGPT, X, notifications) : leurs vraies couleurs, leurs
  logos, et l'identité du client (`brand.handle`, `brand.name`, `brand.niche`). Photo de profil :
  `assets/logos/avatar.png` du dossier Monteur IA (ou `--avatar <photo>`), sinon un rond à son initiale ;
  dans ce cas, propose-lui de glisser sa photo de profil.
- Effets Chiffres (compteur, argent, barres, courbe, jauge) : les nombres du modèle sont des exemples.
  Mets ceux que dit la vidéo ; jamais un chiffre inventé présenté comme un vrai résultat.

## Écran scindé

Les effets sont faits pour la vidéo plein cadre : le clip couvre toute la section (visage plein cadre,
effet par-dessus), sous-titre à `Y_MEDIA` (≈ 1100). Le client veut garder l'écran scindé : une idée des
familles Interfaces, Chiffres ou Textes peut aussi se monter dans le panneau du haut de la section, en
reprenant la recette du modèle (construction, rythme) à la taille du panneau. C'est alors du motion
normal (ce skill), sans `effets.py`.

## Retenir ses effets préférés

« Garde cet effet pour mes prochaines vidéos », « mets toujours un zoom punch sur les mots forts » :
propose une phrase de préférence courte (« Effets : zoom punch (1) sur le mot fort de chaque section »),
et après son OK, ajoute-la à `montage.preferences` de `brand.config.json`, puis `node scripts/sync.mjs`
dans le dossier Monteur IA. Elle s'applique alors d'office à chaque montage, comme ses autres préférences.

## Pièges (vus en construisant la bibliothèque)

- Tout changement d'état passe par `tl.set` (texte, display, filtres) : les callbacks ne se jouent pas
  quand le moteur saute dans la timeline.
- Un clipPath SVG fait de `<text>` sort noir au rendu : pochoir en `mix-blend-mode: multiply` (effet 46).
- Ne jamais nommer « Apple Color Emoji » dans `font-family` : le rendu plante (police de 183 Mo).
- Décor qui bouge ou se floute derrière la personne : la plaque de la pièce vide, jamais la vidéo
  entière (sinon une silhouette fantôme dépasse autour de la personne).
- Un élément `class="clip"` peut prendre la taille du cadre : n'y accroche pas d'enfants en `bottom: 0`,
  mets un conteneur sans `clip` dedans (effet 15).
- Un seul sélecteur par tween ; le hasard vient d'une graine fixe (`alea()`), jamais `Math.random`.
- Effet 9 (accéléré ralenti) : les lèvres ne suivent plus la voix pendant la rampe ; à poser sur un
  geste ou un silence, jamais sur une phrase importante.
- Effets détourés : la première fois, le détourage télécharge un modèle de 170 Mo (une à deux minutes) ;
  les calculs d'image installent `.effets-venv/` une fois (numpy, OpenCV, Pillow).

## Les effets

<!-- TABLE DES EFFETS (outils/vers_produit.py de la galerie) -->
| N° | Effet | Famille | Ce qu'on voit | Préparation |
|---|---|---|---|---|
| 1 | Zoom punch | Caméra | Un zoom sec sur ton visage, pile sur le mot fort. | aucune |
| 2 | Zoom lent | Caméra | La caméra s'approche doucement de toi pendant toute la phrase. | aucune |
| 3 | Dolly zoom | Caméra | Le décor fonce vers toi pendant que tu gardes ta taille, effet vertige de cinéma. | detourage, plaque |
| 4 | Fond flou | Caméra | La pièce devient floue, toi tu restes net, comme une mise au point. | detourage, plaque |
| 5 | Caméra à l'épaule | Caméra | Une légère secousse de caméra tenue à la main, qui donne vie au plan. | aucune |
| 6 | Secousse d'impact | Caméra | L'image tremble fort une fraction de seconde, sur le mot qui frappe. | aucune |
| 7 | Balayage rapide | Caméra | L'image part sur le côté dans un flou de vitesse, et le plan suivant arrive. | aucune |
| 8 | Arrêt sur image | Caméra | L'image se fige avec un flash, du scotch et un bord papier, puis repart. | arret |
| 9 | Accéléré ralenti | Caméra | La vidéo accélère puis ralentit d'un coup sur le moment fort. | rampe |
| 10 | Écran filmé | Caméra | Ta vidéo devient l'image d'un écran filmé de biais, avec ses pixels. | aucune |
| 11 | Mot derrière toi | Toi, détouré | Un mot géant apparaît derrière ta tête, toi devant. | detourage |
| 12 | Anneau de texte | Toi, détouré | Un texte tourne autour de ta tête, il passe derrière puis devant. | detourage, suivi |
| 13 | Cadran | Toi, détouré | Un cadran d'horloge imprimé tourne derrière ta tête, les heures défilent. | detourage |
| 14 | Cinq clones | Toi, détouré | Tu apparais cinq fois côte à côte, tous en train de parler. | detourage, plaque |
| 15 | Cartes sur la tête | Toi, détouré | Des étiquettes s'empilent au-dessus de ta tête et suivent tes mouvements. | detourage, suivi |
| 16 | Contour lumineux | Toi, détouré | Un trait de lumière à ta couleur dessine ta silhouette. | detourage |
| 17 | Sortie du cadre | Toi, détouré | Ta vidéo dans un cadre arrondi, et ta tête qui dépasse par-dessus le bord. | detourage |
| 18 | Désintégration | Toi, détouré | Tu pars en poussière, emporté par le vent, et la pièce reste vide. | detourage, plaque, poussiere |
| 19 | Décor remplacé | Toi, détouré | Ta pièce disparaît, tu te retrouves sur le fond de ta marque. | detourage |
| 20 | Calques éclatés | Toi, détouré | L'image se sépare en couches en 3D : le décor, toi, le texte. | detourage, plaque |
| 21 | Page déchirée | Transitions | L'image se déchire comme du papier et laisse voir le plan suivant. | aucune |
| 22 | Coup de sabre | Transitions | Un trait blanc coupe l'image, les deux moitiés glissent, tu continues à parler. | aucune |
| 23 | Zoom dans la lettre | Transitions | On plonge dans une lettre géante pour arriver au plan suivant. | aucune |
| 24 | Flash blanc | Transitions | Un éclair blanc d'appareil photo fait passer au plan suivant. | aucune |
| 25 | Glitch | Transitions | L'image se brouille en pixels et en couleurs décalées, puis change. | aucune |
| 26 | Fuite de lumière | Transitions | Une lueur orangée de pellicule traverse l'image. | aucune |
| 27 | Iris | Transitions | Un cercle s'ouvre depuis un point et révèle le plan suivant. | aucune |
| 28 | Tache d'encre | Transitions | De l'encre se répand sur l'image et la recouvre. | aucune |
| 29 | Trame de points | Transitions | Des points d'imprimerie à ta couleur grossissent et font passer au plan suivant. | aucune |
| 30 | Pixels | Transitions | L'image se découpe en carrés qui disparaissent un à un. | aucune |
| 31 | Gribouillis | Transitions | Des traits de feutre recouvrent l'écran, puis s'effacent sur le plan suivant. | aucune |
| 32 | Mur de mots | Transitions | Un mur du même mot répété couvre l'écran, s'inverse, puis s'efface. | aucune |
| 33 | Zoom traversant | Transitions | La caméra fonce dans l'image avec un flou de vitesse et ressort sur le plan suivant. | aucune |
| 34 | Rideau | Transitions | Deux rideaux de théâtre s'ouvrent sur toi. | aucune |
| 35 | Volet coloré | Transitions | Un aplat à ta couleur balaie l'écran et emporte le plan. | aucune |
| 36 | Écrit à la main | Textes et titres | Un mot s'écrit à la main, trait par trait, comme au feutre. | aucune |
| 37 | Machine à écrire | Textes et titres | Le texte se tape lettre par lettre avec un curseur qui clignote. | aucune |
| 38 | Mot qui claque | Textes et titres | Un seul mot géant tombe sur l'écran et le fait trembler. | aucune |
| 39 | Lettres explosées | Textes et titres | Les lettres flottent en désordre, puis se recollent d'un coup. | aucune |
| 40 | Décodage | Textes et titres | Des caractères défilent façon hacker avant de former le mot. | aucune |
| 41 | Tableau des départs | Textes et titres | Les lettres tournent comme sur un panneau de gare avant de s'arrêter. | aucune |
| 42 | Surligneur | Textes et titres | Un coup de surligneur à ta couleur passe sur le mot important. | aucune |
| 43 | Barré, remplacé | Textes et titres | Un mot se fait barrer, puis le bon mot le remplace. | aucune |
| 44 | Mot qui change | Textes et titres | Dans une phrase fixe, un mot défile entre plusieurs choix et s'arrête sur le bon. | aucune |
| 45 | Reflet | Textes et titres | Un reflet de lumière glisse sur le titre, comme sur du métal. | aucune |
| 46 | Vidéo dans le texte | Textes et titres | Un mot géant découpé dans ta vidéo : on te voit à travers les lettres. | aucune |
| 47 | Texte qui s'inverse | Textes et titres | Le texte passe du blanc au noir selon ce qu'il recouvre, toujours lisible. | aucune |
| 48 | Le curseur de Claude | Interfaces familières | Un curseur nommé Claude te sélectionne dans un cadre et te déplace. | detourage, plaque |
| 49 | Commentaire Instagram | Interfaces familières | Ton mot-clé se tape dans un vrai champ de commentaire, puis part. | avatar |
| 50 | Note vocale | Interfaces familières | Une note vocale de messagerie avec la vraie forme d'onde de ta voix. | onde, avatar |
| 51 | Notification iPhone | Interfaces familières | Une vraie notification iPhone tombe du haut de l'écran. | aucune |
| 52 | Échange ChatGPT | Interfaces familières | Une question se tape dans ChatGPT et la réponse s'écrit. | aucune |
| 53 | Barre de prompt | Interfaces familières | Une demande se tape dans Claude, qui réfléchit puis répond. | aucune |
| 54 | Clavier prédictif | Interfaces familières | Un clavier d'iPhone tape le mot et propose trois suggestions. | aucune |
| 55 | Conversation | Interfaces familières | Des bulles de messages arrivent une à une, avec les trois petits points. | aucune |
| 56 | App Notes | Interfaces familières | Une note se tape dans l'app Notes, ligne par ligne. | aucune |
| 57 | Bouton S'abonner | Interfaces familières | Ta carte de profil Instagram avec le bouton S'abonner qui se fait cliquer. | avatar |
| 58 | Post X | Interfaces familières | Un post X s'affiche avec ses likes qui montent. | avatar |
| 59 | Pluie de notifications | Interfaces familières | Des notifications tombent les unes après les autres et s'empilent. | aucune |
| 60 | Gros curseur | Interfaces familières | Une flèche de souris géante arrive et clique sur un bouton. | aucune |
| 61 | Note 5 étoiles | Interfaces familières | Cinq étoiles se remplissent et la note s'affiche. | aucune |
| 62 | Compteur | Chiffres | Un grand chiffre qui monte jusqu'à sa valeur et se pose. | aucune |
| 63 | Compteur d'argent | Chiffres | Un montant qui grimpe de 0 à sa valeur, éclat vert et billets qui volent. | aucune |
| 64 | Billet de banque | Chiffres | Ton portrait gravé sur un billet, avec ton vrai chiffre dessus. | detourage, gravure |
| 65 | Mur de publications | Chiffres | Une case par jour, qui s'allume à chaque jour où tu as publié. | aucune |
| 66 | Course de barres | Chiffres | Des barres qui grandissent et se doublent, comme une course. | aucune |
| 67 | Courbe qui monte | Chiffres | Une courbe se trace avec ses valeurs qui s'affichent au passage. | aucune |
| 68 | Jauge | Chiffres | Un anneau se remplit jusqu'au pourcentage, le chiffre au centre. | aucune |
| 69 | Barre de progression | Chiffres | Un gros chiffre qui compte et une barre qui se remplit dessous. | aucune |
| 70 | Case de manga | Looks | Ton visage en encre noire et blanche, avec des lignes de vitesse autour. | aucune |
| 71 | Une de journal | Looks | Tu fais la une d'un journal, ta photo imprimée en points. | trame |
| 72 | Toi en code | Looks | Ton image se fait en caractères de code, façon Matrix. | ascii |
| 73 | Deux tons | Looks | L'image passe en deux couleurs d'imprimerie, en petits points. | deux |
| 74 | Caméscope | Looks | REC, batterie, date et compteur : ta vidéo filmée au caméscope. | aucune |
| 75 | Pellicule | Looks | Grain de film et bords sombres, pour un rendu ciné. | aucune |
| 76 | Avant, après | Looks | Une ligne passe sur l'image : d'un côté brute, de l'autre retouchée. | aucune |
| 77 | Cercle dessiné | Annotations | Un cercle se dessine à la main autour d'un détail, avec une légende. | aucune |
| 78 | Flèche dessinée | Annotations | Une flèche au feutre se dessine et pointe un détail. | aucune |
| 79 | Projecteur | Annotations | Tout s'assombrit sauf un cercle de lumière sur ce qui compte. | aucune |
| 80 | Bulle dessinée | Annotations | Une bulle de BD dessinée à la main sort de ta bouche avec le texte. | aucune |
| 81 | Mur de texte | Toi, détouré | Des rangées du même mot défilent derrière toi, sur la pièce assombrie. | detourage, plaque |
| 82 | Pile de cartes | Interfaces familières | Ta vidéo devient une carte en bas, des cartes s'empilent au-dessus. | aucune |
| 83 | Mots en profondeur | Toi, détouré | Les mots que tu dis s'éparpillent autour de toi, devant et derrière. | detourage |
| 84 | Panneaux de verre | Interfaces familières | Des panneaux de verre flottent : miniatures, une demande qui se tape, une coche. | aucune |
| 85 | Toi en sticker | Toi, détouré | L'image se fige, tu deviens un autocollant sur fond de rayons, avec une note. | detourage, sticker |
| 86 | Étiquette collée | Annotations | Une étiquette à ta couleur se colle d'un coup sur le mur, à côté de toi. | aucune |
| 87 | Lumière éteinte | Toi, détouré | La pièce s'éteint, toi tu restes éclairé, un mot géant apparaît dans le noir. | detourage, plaque |
| 88 | Étiquettes pointées | Annotations | Des étiquettes reliées par un trait pointent sur toi et suivent ta tête. | detourage, suivi |
| 89 | Éclats 3D | Looks | L'image se brise en rectangles qui flottent en 3D, puis se recolle. | aucune |
| 90 | Pastilles | Annotations | Des pastilles de verre apparaissent en rang, une par idée. | aucune |
| 91 | Titre élégant | Textes et titres | Une carte plein écran où un titre en serif italique se compose. | aucune |
<!-- FIN DE LA TABLE -->
