<p align="center">
  <img src="brand/logo_wave.png" width="120" alt=""><br>
  <img src="brand/wordmark.png" width="340" alt="Boomsy">
</p>

<p align="center"><a href="README.md">English</a> · <b>Français</b></p>

<p align="center"><b>Soundboard et studio voix en temps réel, gratuits et open source, pour le chat vocal</b><br>par <b>QRN Systems</b></p>

> 🎉 **Boomsy est sorti !** **[Télécharge la dernière version](https://github.com/qrn-systems/Boomsy/releases/latest)**, gratuite pour Windows 10/11.
>
> 💚 **Boomsy est maintenant open source** sous [licence GNU GPL v3](LICENSE) : lis le code, compile-le toi-même et [contribue](CONTRIBUTING.md#contribuer-à-boomsy) !
>
> ⚠️ C'est la première version officielle de Boomsy : tu peux rencontrer quelques bugs ou un peu d'instabilité. Dis-le-nous sur **[Boomsy Community sur Fluxer](https://fluxer.gg/3VUMqnJb)** ou **[signale un bug](https://github.com/qrn-systems/Boomsy/issues/new/choose)**, ça nous aide beaucoup.

<p align="center">
  <a href="https://github.com/qrn-systems/Boomsy/releases/latest"><img alt="Dernière version" src="https://img.shields.io/github/v/release/qrn-systems/Boomsy?label=version&color=a3d63a"></a>
  <a href="https://github.com/qrn-systems/Boomsy/actions/workflows/windows.yml"><img alt="Tests Windows" src="https://github.com/qrn-systems/Boomsy/actions/workflows/windows.yml/badge.svg?branch=main"></a>
  <img alt="Windows 10 / 11" src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6">
  <a href="LICENSE"><img alt="Licence : GPL v3" src="https://img.shields.io/badge/licence-GPL%20v3-a3d63a"></a>
  <a href="CONTRIBUTING.md#contribuer-à-boomsy"><img alt="Contributions bienvenues" src="https://img.shields.io/badge/contributions-bienvenues-a3d63a"></a>
</p>

<p align="center">
  <a href="https://github.com/qrn-systems/Boomsy/releases/latest"><b>⬇️ Télécharger</b></a>
  &nbsp;·&nbsp; <a href="#fonctionnalités">Fonctionnalités</a>
  &nbsp;·&nbsp; <a href="CHANGELOG.fr.md">Nouveautés</a>
  &nbsp;·&nbsp; <a href="https://github.com/qrn-systems/Boomsy/issues/new/choose">Signaler un bug</a>
  &nbsp;·&nbsp; <a href="https://fluxer.gg/3VUMqnJb">💬 Communauté</a>
</p>

<p align="center">
  <img src="docs/images/board-fr.png" width="860" alt="Le board de Boomsy : pads avec la vraie forme d'onde de chaque son, dossiers et raccourcis clavier">
</p>

---

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Captures d'écran](#captures-décran)
- [Installation](#installation)
- [Configurer le chat vocal](#configurer-le-chat-vocal)
- [Questions fréquentes](#questions-fréquentes)
- [Compiler depuis les sources](#compiler-depuis-les-sources)
- [Communauté](#communauté)
- [Contribuer](#contribuer)
- [Licence](#licence)

## Fonctionnalités

**🔊 Soundboard**
- **Des milliers de sons** à chercher et jouer en un clic, directement dans ton chat vocal (Fluxer, TeamSpeak, jeux…)
- Ton **board** perso avec dossiers, glisser-déposer de tes MP3 et **raccourcis clavier globaux**, même en jeu
- Un **éditeur de son complet** : découpe, hauteur, vitesse, effets, répétition, entendus en direct
- **Capture du son du PC** : enregistre ce que tu entends (une vidéo, un jeu, un pote) et garde-le comme son
- **Partage de boards** : exporte un fichier `.boomsy`, tes potes l'ouvrent d'un double-clic

**🎙️ Studio voix en temps réel**
- **16 presets de voix** (Démon, Robot, Chipmunk, Radio…) et **auto-tune**, à changer en pleine partie avec un raccourci
- **Anti-bruit intelligent** qui coupe le clavier et le ventilateur, et ton micro quand tu ne parles pas
- **Égaliseur du micro** et une chaîne d'effets complète : réverb, écho, distorsion, compresseur…

**📱 Télécommande et streaming**
- **Télécommande téléphone** : scanne un QR code et ton board s'affiche sur ton téléphone
- **Stream Deck**, **overlay OBS**, manette et **pad MIDI**
- **Mini lecteur** et **roue de sons** qui restent au-dessus du jeu

**✨ Et aussi**
- **Gratuit et open source** (GNU GPL v3) : tout le code est sur GitHub, tu peux compiler Boomsy toi-même et contribuer
- Interface **français / anglais**, assistant d'installation de **VB-Cable** intégré (donationware de VB-Audio, [vb-cable.com](https://www.vb-cable.com))
- **Mises à jour automatiques signées** : le certificat est vérifié avant toute installation

## Captures d'écran

<table>
  <tr>
    <td width="50%"><img src="docs/images/studio-fr.png" alt="Studio voix avec le preset Démon actif"></td>
    <td width="50%"><img src="docs/images/explore-fr.png" alt="Explorer : des milliers de sons et des packs"></td>
  </tr>
  <tr>
    <td align="center"><sub>Studio voix : presets, ta voix en direct, chaîne d'effets</sub></td>
    <td align="center"><sub>Explorer : recherche, catégories et packs</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/equalizer-fr.png" alt="Égaliseur du micro avec courbe et analyseur en direct"></td>
    <td width="50%"><img src="docs/images/editor-fr.png" alt="Éditeur de son avec hauteur, effets, répétition et aperçu du résultat"></td>
  </tr>
  <tr>
    <td align="center"><sub>Égaliseur du micro</sub></td>
    <td align="center"><sub>Éditeur de son</sub></td>
  </tr>
  <tr>
    <td width="50%" align="center"><img src="docs/images/mini-fr.png" width="200" alt="Mini lecteur"></td>
    <td width="50%"><img src="docs/images/splash-fr.png" alt="Écran de démarrage de Boomsy"></td>
  </tr>
  <tr>
    <td align="center"><sub>Mini lecteur, toujours au premier plan</sub></td>
    <td align="center"><sub>Écran de démarrage</sub></td>
  </tr>
  <tr>
    <td colspan="2"><img src="docs/images/extension-popup-fr.png" alt="Extension Boomsy Clip : activer le rewind, garder les dernières secondes, enregistrer"></td>
  </tr>
  <tr>
    <td colspan="2" align="center"><sub>Extension navigateur Boomsy Clip (bientôt disponible) : rewind et enregistrement d'un onglet YouTube, TikTok ou Twitch</sub></td>
  </tr>
</table>

## Installation

1. Télécharge `Boomsy-Setup-x.y.z.exe` depuis la **[dernière version](https://github.com/qrn-systems/Boomsy/releases/latest)** et lance-le. Chaque version donne l'empreinte SHA-256 de l'installateur et un lien vers son analyse **VirusTotal**, dans *Vérifier le téléchargement*.
2. Au premier lancement, Boomsy te propose d'installer **VB-Cable** (gratuit) automatiquement, puis de redémarrer le PC.
3. [Configure ton chat vocal](#configurer-le-chat-vocal), et c'est parti.

**Configuration requise :** Windows 10 ou 11, 64 bits.

Tout ce qui change à chaque version est dans le **[journal des modifications](CHANGELOG.fr.md)**. La [politique de confidentialité](PRIVACY.md) et les [conditions d'utilisation](TERMS.md) de Boomsy sont courtes et écrites simplement.

L'installateur est signé par **QRN Systems**. Une fois installé, Boomsy cherche les mises à jour au démarrage puis toutes les 6 heures. Rien n'est installé sans ton accord, et seuls les fichiers signés par QRN Systems sont acceptés.

## Configurer le chat vocal

Boomsy marche avec toutes les applis et tous les jeux qui ont un chat vocal : Fluxer, TeamSpeak, Steam, Fortnite, etc. Une seule fois (Boomsy rappelle ces étapes dans **Réglages** → **Chat vocal**) :

1. **Windows** → Paramètres son → Plus de paramètres son : mets **CABLE Input** (Lecture) et **CABLE Output** (Enregistrement) en **48000 Hz** (onglet Avancé).
2. **Boomsy** → Réglages → Périphériques audio : « Sortie vers le chat vocal » = **CABLE Input**, et choisis ton vrai micro.
3. **Ton chat vocal** → réglages voix ou audio : choisis **CABLE Output (VB-Audio Virtual Cable)** comme micro (périphérique d'entrée). Par exemple, dans les réglages voix de Fluxer :

| Réglage Fluxer | Valeur |
|---|---|
| Périphérique d'entrée | **CABLE Output (VB-Audio Virtual Cable)** |
| Traitement de la voix (*Voice processing*) | **Personnalisé** (*Custom*), suppression du bruit sur **Aucune** : le mode par défaut *Focused voice* prend les sons pour du bruit |
| Annulation de l'écho, contrôle automatique du gain | **désactivés** |
| Sensibilité d'entrée | réglage automatique désactivé, curseur assez bas (le push-to-talk marche aussi) |

Dans les autres applis, coupe de la même façon la suppression du bruit et le gain automatique. Si ton serveur le permet, monte le **débit binaire** du salon vocal : un débit trop bas, c'est trop peu pour des sons.

## Questions fréquentes

<details>
<summary><b>Mes amis n'entendent rien</b></summary>

Vérifie que ton chat vocal (Fluxer, un jeu…) utilise bien **CABLE Output** comme micro, que Boomsy envoie vers **CABLE Input** (Réglages → Sortie vers le chat vocal) et que la suppression du bruit de l'appli est désactivée. Les voyants **Vocal** et **Micro** en haut de la fenêtre t'indiquent si les deux sont actifs.
</details>

<details>
<summary><b>Le son grésille ou se coupe</b></summary>

Augmente le **tampon audio** dans Réglages → Qualité audio (80 ms, voire 120 ms si le PC est très chargé). Le compteur de micro-coupures, juste en dessous, te dit si ça s'améliore.
</details>

<details>
<summary><b>Windows affiche un avertissement SmartScreen</b></summary>

C'est fréquent pour un logiciel récent, même signé. Clique sur **Informations complémentaires** puis **Exécuter quand même**. Tu peux vérifier dans les propriétés du fichier (onglet *Signatures numériques*) qu'il est bien signé par QRN Systems.
</details>

<details>
<summary><b>Où sont mes sons et mes réglages ?</b></summary>

Dans `%APPDATA%\Boomsy`. Pour garder tes sons en changeant de PC, exporte ton board en fichier `.boomsy` (bouton dossier du board → *Exporter tout le board*).
</details>

<details>
<summary><b>La télécommande ne s'ouvre pas sur mon téléphone</b></summary>

Ton téléphone doit être sur le **même Wi-Fi** que le PC (pas en 4G/5G, pas sur un réseau invité). Si Windows t'a demandé d'autoriser Boomsy et que tu as refusé, ou si ton Wi-Fi est en *Public*, autorise Boomsy dans le pare-feu Windows : Réglages → Télécommande et OBS → **Ça ne s'ouvre pas ?** ouvre la bonne page. Si ton PC a un VPN ou une machine virtuelle, choisis une autre **Adresse du PC** et rescanne.
</details>

<details>
<summary><b>J'ai trouvé un bug</b></summary>

[Ouvre un ticket](https://github.com/qrn-systems/Boomsy/issues/new/choose) et joins le fichier `boomsy.log` (Réglages → Qualité audio → **Ouvrir le journal d'erreurs**).
</details>

## Compiler depuis les sources

Il faut Python 3.12 sous Windows.

```bat
cd app
pip install -r requirements.txt
python get_rnnoise.py
python main.py
```

`get_rnnoise.py` télécharge `rnnoise.dll` (anti-bruit RNNoise), qui n'est pas versionné dans le dépôt, depuis la roue officielle [pyrnnoise](https://pypi.org/project/pyrnnoise/) sur PyPI : version épinglée, empreinte SHA-256 vérifiée. Sous Linux, il récupère `librnnoise.so` pour lancer l'app en développement.

La compilation de l'exécutable (PyInstaller), de l'installateur (NSIS), les tests et la publication des mises à jour sont détaillés dans **[docs/BUILDING.md](docs/BUILDING.md)** (en anglais).

## Communauté

Rejoins **Boomsy Community** sur Fluxer pour suivre les annonces et l'avancée du développement, trouver de l'aide, partager tes sons et tes tableaux, et essayer les nouvelles versions en premier : **[fluxer.gg/3VUMqnJb](https://fluxer.gg/3VUMqnJb)**.
Le serveur a une partie française et une partie anglaise : choisis ta langue en arrivant.

Les bugs et les idées de fonctionnalités se signalent toujours dans les [tickets GitHub](https://github.com/qrn-systems/Boomsy/issues/new/choose), pour que rien ne se perde.

## Contribuer

Les signalements de bugs et les idées sont les bienvenus dans les [tickets](https://github.com/qrn-systems/Boomsy/issues/new/choose). Pour proposer du code, lis **[CONTRIBUTING.md](CONTRIBUTING.md#contribuer-à-boomsy)** et le [code de conduite](CODE_OF_CONDUCT.md#code-de-conduite). Les pull requests sont les bienvenues : GitHub compile et teste chacune sous Windows. Pour une faille de sécurité, suis plutôt **[SECURITY.md](SECURITY.md#politique-de-sécurité)**.

## Licence

© 2026 QRN Systems. Le nom Boomsy, son logo et l'identité visuelle appartiennent à QRN Systems.

Boomsy est un logiciel libre et open source, publié sous **[licence publique générale GNU v3](LICENSE)** (texte officiel en anglais) : tu peux l'utiliser, l'étudier, le modifier et le redistribuer, à condition que les versions modifiées restent sous la même licence. La licence couvre le code, pas la marque : un fork redistribué doit porter un autre nom et un autre logo.
Les composants open source (Qt / PySide6 et libsndfile sous LGPL, RNNoise sous BSD, le binaire pyrnnoise sous Apache 2.0…) gardent leur propre licence : les avis sont dans [`app/THIRD-PARTY-NOTICES.txt`](app/THIRD-PARTY-NOTICES.txt) et [`app/RNNOISE-LICENSE.txt`](app/RNNOISE-LICENSE.txt), livrés avec l'exe.
Sons : myinstants.com (propriété de leurs auteurs). VB-Cable : VB-Audio Software. Boomsy n'est affilié ni à Fluxer, ni à Discord, ni à MyInstants, ni à VB-Audio. L'utilisation de Boomsy est soumise aux [conditions d'utilisation](TERMS.md).
