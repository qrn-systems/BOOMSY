# Journal des versions de Boomsy (français)

Version française de CHANGELOG.md. Chaque section « ## Boomsy x.y.z » est ajoutée à la Release GitHub
avec la version anglaise : Boomsy affiche dans sa fenêtre de mise à jour celle qui correspond à la langue choisie.

## Boomsy 4.6.0

### Convertisseur
- **Nouvel onglet Convertir** : glisse tes fichiers audio ou vidéo, choisis MP3, WAV, OGG, FLAC ou M4A et la qualité, et Boomsy les enregistre dans ton dossier Musique (ou celui de ton choix). D'une vidéo, il garde seulement le son. Tout se fait sur ton PC, et aucun fichier n'est écrasé.
- Un son converti s'ajoute au board en un clic (10 minutes au plus). Une vidéo ou un M4A déposé sur la fenêtre ouvre directement le convertisseur.
- L'installateur est plus lourd d'environ 30 Mo : il contient maintenant FFmpeg, qui lit les vidéos.

### Boomsy Clip 1.1.0
- **Télécharger** : à côté de Garder, télécharge le rewind ou l'enregistrement en MP3, WAV, OGG, FLAC ou M4A, sous le nom de la page. MP3 et WAV marchent même quand Boomsy est fermé ; les autres formats sont convertis par l'app.
- **Installer Boomsy** : si tu as l'extension mais pas encore l'app, un bouton ouvre la page de téléchargement.
- Quand Boomsy est fermé, la capture est maintenant enregistrée en MP3 au lieu du WAV (sauf si tu as choisi WAV).

## Boomsy 4.5.2

### Nouveau
- **Sons de l'interface** : Boomsy répond maintenant par de petits sons ronds quand tu cliques, actives un interrupteur, ajoutes un son au board, changes de voix ou enregistres. Micro coupé : deux notes qui descendent ; micro réactivé : les mêmes qui remontent, donc tu sais où tu en es sans quitter ton jeu des yeux.
- Ils sortent seulement dans ton casque, jamais dans le chat vocal. Volume et interrupteur dans Réglages → Général → Sons de l'interface.

### Explorer
- **Les sons du monde entier** : les tendances ne se limitent plus à la France, elles mélangent les classements de 18 pays. Les catégories « Tendances FR » et « Memes FR » deviennent **Tendances** et **Memes**.

### Boomsy Clip 1.0.1
- **Plus simple** : ouvrir Boomsy Clip sur une vidéo lance tout de suite le rewind, donc **Garder** et **Enregistrer** sont là en un clic, sans connaître le raccourci Alt+Maj+S. Tu peux le couper avec *Rewind dès l'ouverture*.
- Sur une page du navigateur (nouvel onglet, réglages…), Boomsy Clip explique maintenant quoi faire : va sur ta vidéo YouTube, TikTok ou Twitch et clique sur son icône. Les boutons qu'elle proposera sont affichés.

### Interface
- **Logo net et entier** : le logo Boomsy n'est plus coupé à gauche ni crénelé, dans la barre du haut, la fenêtre À propos, la fenêtre de mise à jour, le mini-lecteur rapide, l'assistant de configuration et les notifications.
- **Communauté plus visible** : le bouton de la barre du haut affiche maintenant le logo Fluxer en couleur et le mot *Communauté*, et la fenêtre À propos a un encart **Rejoindre la communauté**.
- Dans la fenêtre À propos, les textes des boutons du bas ne sont plus coupés : le bouton s'appelle simplement **Mise à jour**.

## Boomsy 4.5.1

### Nouveau
- **Rejoindre la communauté** : un bouton au logo Fluxer dans la barre du haut (à côté de À propos) et dans la fenêtre À propos ouvre le serveur Boomsy Community sur Fluxer, pour l'aide, les presets et les nouveautés. Aucun compte n'est demandé pour utiliser Boomsy.

### Open source
- **Boomsy redevient open source**, sous licence GNU GPL v3. Tout le code est maintenant sur GitHub (https://github.com/qrn-systems/Boomsy) : tu peux le lire, compiler Boomsy toi-même et proposer des améliorations avec une pull request. Boomsy reste gratuit, et les installateurs officiels sont toujours signés par QRN Systems.
- L'installateur affiche la nouvelle licence, et la fenêtre À propos et l'écran de chargement la mentionnent, avec un lien vers le code source.
- Nouveaux guides pour participer : comment contribuer (CONTRIBUTING.md) et le code de conduite, en français et en anglais.
- Le module d'anti-bruit s'appelle maintenant **Anti-bruit intelligent**.

### Extension navigateur Boomsy Clip
- **Boomsy Clip est disponible** (Chrome, Edge, Brave, Opera) : Réglages → Télécommande et OBS → Extension navigateur → Installer l'extension. Active le rewind sur un onglet YouTube, TikTok ou Twitch, puis clique sur **Garder** (Alt+Maj+S) juste après le moment drôle : les 10 à 60 dernières secondes arrivent toutes seules dans le dossier **Captures** et s'ouvrent dans l'éditeur. Aussi : Enregistrer / Arrêter et envoyer, et clic droit → Ajouter à Boomsy sur les liens audio.
- Seul le son de l'onglet est capté, jamais ton chat vocal. Le son va de ton navigateur à Boomsy sur ton propre PC, jamais par Internet (voir la politique de confidentialité).
- Chaque version contient maintenant le zip de l'extension (`Boomsy-Clip-<version>.zip`), prêt pour le Chrome Web Store et Edge Add-ons.

### Fluxer d'abord
- Boomsy prend maintenant **Fluxer** comme exemple de chat vocal partout : assistant de configuration, Réglages → Chat vocal, installateur et README. Les réglages voix de Fluxer sont expliqués (Voice processing → Custom, suppression du bruit coupée).
- **Copier pour Discord** devient **Copier pour Fluxer** : colle un son ou ton image de bilan dans Fluxer avec Ctrl+V.
- Le bouton de l'assistant de configuration ouvre maintenant Fluxer.

## Boomsy 4.5.0

**Première version officielle de Boomsy.** Elle est toute neuve, tu peux donc rencontrer quelques bugs ou un peu d'instabilité : dis-le-nous sur le serveur Boomsy Community sur Fluxer (https://fluxer.gg/3VUMqnJb) ou signale un bug sur GitHub. Merci !

### Nouveau look
- **Nouveau logo et nouvelle icône** pour Boomsy : le rond à la vague, désormais identique partout (application, icône Windows, zone de notification, installateur, extension du navigateur).
- **Écran de chargement animé** : une ligne s'étire depuis le centre, Boomsy sort de la ligne vers le haut et le slogan glisse dessous.
- **Nouvelle couleur par défaut : le vert Boomsy**, un vert doux assorti au logo qui ne fatigue pas les yeux (texte foncé sur les boutons verts). Si tu préfères le bleu, il est dans Réglages → Général → Couleur du thème. Boomsy Clip, la télécommande sur téléphone et l'overlay OBS l'utilisent aussi.

### Changements
- **Pour tous les chats vocaux** : Boomsy n'est plus présenté comme réservé à Discord. L'interface, l'assistant de configuration et l'installateur parlent maintenant de ton chat vocal (Discord, Fluxer, TeamSpeak, Steam, jeux…). Réglages → Chat vocal remplace Configurer Discord, et le voyant du haut affiche Vocal. Copier pour Discord et le statut Discord ne changent pas.
- **Nouveau moteur pour les effets** : les effets de voix, les effets de l'éditeur et l'import des sons passent par le code audio de Boomsy. Le rendu est le même qu'avant ; les MP3 importés ne commencent plus par un petit silence.
- **Nouvelle licence** : Boomsy reste gratuit, mais son code n'est plus open source. Voir le contrat de licence affiché à l'installation.
- **Téléchargement vérifiable** : chaque version donne l'empreinte SHA-256 de l'installateur et un lien vers son analyse VirusTotal.
- **Extension navigateur Boomsy Clip : bientôt disponible.** Elle arrivera sur le Chrome Web Store ; en attendant, les Réglages l'affichent comme bientôt disponible.
- **Sécurité** : vérification des mises à jour renforcée, jetons de connexion exclus des sauvegardes et autres améliorations de sécurité. Mets Boomsy à jour.

### Corrections
- Les profils de jeu ne prennent plus Boomsy lui-même pour un jeu quand sa fenêtre est au premier plan.
- L'image « Mon bilan Boomsy » s'enregistre maintenant sous le nom `bilan-boomsy.png` par défaut.
- La visite guidée s'affiche maintenant dès l'arrivée sur l'interface au premier lancement (avant, elle n'apparaissait qu'après l'assistant de configuration).

## Boomsy 4.4.0

### Nouveau
- **Sauvegarde complète** : Réglages → Général → Sauvegarde et transfert (ou menu ⋯ du board). Un seul fichier `.boomsybackup` avec tous tes sons, ton board, tes dossiers, presets, combos, raccourcis et réglages. Pour changer de PC ou tout retrouver après une réinstallation de Windows : **Restaurer une sauvegarde**, ou double-clic sur le fichier. Rien n'est supprimé pendant la restauration.
- **Extension navigateur Boomsy Clip** (Chrome, Edge, Brave, Opera) : active le rewind sur un onglet YouTube, TikTok ou Twitch, puis clique sur Garder (Alt+Maj+S) juste après le moment drôle. Seul le son de l'onglet est capté, jamais tes voix Discord. Le son arrive tout seul dans le dossier Captures et s'ouvre dans l'éditeur. Aussi : Enregistrer / Arrêter et envoyer, et clic droit → Ajouter à Boomsy sur les liens audio. À installer depuis Réglages → Télécommande et OBS → Extension navigateur. Elle suit ton thème de couleurs.

### Interface plus fluide et plus cohérente
- **Transitions** : fondu enchaîné entre les pages, les sections des Réglages, les dossiers du board, la grille et la liste, et les modes Simple / Avancé du studio.
- Le **soulignement de l'onglet actif glisse** d'un onglet à l'autre ; les sélecteurs (Grille / Liste, Simple / Avancé…) font glisser leur sélection.
- **Survols en douceur** sur les onglets, les boutons de fenêtre, les dossiers, les catégories et les presets.
- Les **effets du studio se déplient** en douceur au lieu d'apparaître d'un coup ; les fenêtres, la palette Ctrl+K et le mini-lecteur s'ouvrent en fondu ; la notification glisse en place.
- Correction : une notification effacée restait invisible devant les sons en bas à droite et **bloquait les clics**.
- Correction : le **contour de la fenêtre** fait maintenant tout le tour (il était caché derrière la barre de titre et la barre de lecture).
- Correction : la bordure des **effets actifs** suit la couleur du thème choisi (elle restait bleue).
- Hauteurs alignées : champ de recherche du board, recherche de l'Explorer, sélecteur Simple / Avancé et champs de texte ont la même hauteur que les boutons voisins ; même largeur de colonne à gauche dans le board, le studio et les Réglages.

### Setup et désinstallation plus soignés
- Le setup **tutoie** comme l'app, avec des phrases plus courtes : plus aucun « Cliquez sur… » ou « Veuillez patienter… » de Windows.
- Quand Boomsy est déjà installé, le setup l'annonce : **« Mise à jour de Boomsy »** (ou « Réinstaller Boomsy » pour la même version), et rappelle que tes sons, ton board et tes réglages sont gardés.
- Le message de fin n'est plus coupé quand VB-Cable manque.
- Setup en anglais : l'image de côté dit **« Soundboard • Voice studio »** au lieu du texte français.
- Désinstallation : l'accueil dit ce qui est gardé, la case « Supprimer aussi mes sons… » ne peut plus recouvrir le texte, et la dernière page dit clairement si tes sons sont **toujours là** ou **supprimés**.
- La désinstallation retire aussi les fichiers temporaires de Boomsy (mises à jour téléchargées, voix lues, installateur VB-Cable) et son journal.
- Dans Paramètres → Applications, Boomsy a maintenant ses liens d'aide et de mises à jour.

## Boomsy 4.3.0

### Nouveau setup
- **Setup sombre** aux couleurs de Boomsy, du premier au dernier écran, avec les mêmes boutons et cases arrondis que l'app.
- **Choix de la langue** au lancement du setup (anglais ou français) : tout le setup, la désinstallation et Boomsy suivent ton choix.
- Boomsy **se ferme proprement** pendant une mise à jour ou une désinstallation : aucun réglage n'est perdu.

### Désinstallation
- Même look sombre, et une case claire **« Supprimer aussi mes sons, mon board et mes réglages »** au lieu d'une fenêtre Windows.
- Un lien **« Dis-nous pourquoi tu pars »** sur la dernière page.

### App
- **Capturer le son du PC** : enregistre ce que tu entends sur ton PC (une vidéo YouTube, un jeu, un pote sur Discord) et garde-le comme un son. Dans Enregistrer → Son du PC, ou Importer → Capturer le son du PC.
- **Statut Discord** : tes amis voient « Joue à Boomsy » sur ton profil Discord, avec un bouton pour le télécharger. Aucun nom de son n'est affiché, et tu peux le couper dans Réglages.
- **Copier pour Discord** : clic droit sur un son → Copier pour Discord, puis Ctrl+V dans n'importe quel salon Discord pour l'envoyer en fichier.
- **Manettes et MIDI** : joue tes sons avec une manette Xbox ou PlayStation, ou un pad MIDI USB. Clic droit sur un son → Associer à une manette ou un pad MIDI.
- **Mon bilan Boomsy** : une image prête à partager avec ton top 3, ton total de sons joués et ton dossier préféré (Importer → Mon bilan Boomsy).
- **Éditeur de son complet** :
  - **Hauteur** de −12 à +12 demi-tons, sans changer la vitesse.
  - **Volume** et **Normaliser** en un clic, avec la forme d'onde qui grandit en direct.
  - **Effets de son** : écho, réverbération, cathédrale, téléphone, vieille radio, bass boost, et un earrape plafonné.
  - **Répéter** le son 2, 3 ou 4 fois, ou le faire **bégayer** (stutter).
  - **Annuler / Rétablir** (Ctrl+Z / Ctrl+Y) et **zoom** sur la forme d'onde à la molette (double-clic pour tout voir).
  - **Nouveau son** : garde ta version comme une variante, sans toucher à l'original.
  - Chaque réglage s'entend **en direct** sur le son qui joue.
- **Télécharger en MP3** depuis l'éditeur de son : enregistre le son exactement comme tu l'as édité (découpe, fondus, vitesse, effet) sur ton ordinateur.
- **Explorer** : une pastille de couleur à côté de chaque son, comme dans Mon board, et le panneau **Packs** se déroule au clic.
- **Studio voix** : la liste des presets se replie, et elle ne bouge plus quand tu règles un effet. Dans l'égaliseur, la molette vers le haut élargit la courbe.
- **Mon board** : changer de dossier remonte en haut de la liste.
- Textes plus clairs dans Explorer et sur l'écran de démarrage (les crédits restent dans À propos).
