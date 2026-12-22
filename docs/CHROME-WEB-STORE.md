<p align="center"><a href="#english">English</a> · <a href="#français">Français</a></p>

<a id="english"></a>

# Publishing Boomsy Clip on the Chrome Web Store

Everything needed for the listing is ready: the zip, the texts in English and French, the images and the permission
justifications. Only the publisher account has to be created by QRN Systems.

## 1. The zip

Each Boomsy Release includes `Boomsy-Clip-<version>.zip` (built by `ci/pack-extension.py`, which also checks the
manifest, icons and translations). To build it yourself: `python ci/pack-extension.py` → `dist/Boomsy-Clip-<version>.zip`.

## 2. Publisher account (once)

1. Go to <https://chrome.google.com/webstore/devconsole>, sign in with the QRN Systems Google account.
2. Accept the developer agreement and pay the one-time **$5** registration fee.
3. In **Account**, set the publisher name to `QRN Systems` and verify the contact email.

Microsoft Edge has its own free store: <https://partner.microsoft.com/dashboard/microsoftedge> (same zip, same texts).

## 3. New item

**New item** → upload the zip. Then fill in:

### Store listing

| Field | Value |
|---|---|
| Name | Boomsy Clip (from the manifest) |
| Summary | from the manifest (English and French) |
| Category | Tools |
| Language | English (add French under *Localization*) |
| Icon | `app/extension/icons/icon128.png` |
| Screenshots (1280×800) | `docs/store/screenshot-en-1.png` … `-3.png` (French: `screenshot-fr-*.png`) |
| Small promo tile (440×280) | `docs/store/promo-tile-en-440x280.png` (French: `promo-tile-fr-440x280.png`) |
| Official URL / Homepage | https://github.com/qrn-systems/Boomsy |
| Support URL | https://github.com/qrn-systems/Boomsy/issues |

**Description (English)**

```
Keep the funny moment, after it happened.

Boomsy Clip is the companion of Boomsy, the free and open source soundboard and voice studio for Windows. It captures the sound of a browser tab (YouTube, TikTok, Twitch…) and sends it straight to your Boomsy board.

• Rewind: open Boomsy Clip on your video and it keeps the last 10, 20, 30 or 60 seconds at all times. Click Keep (Alt+Shift+S) right after the laugh.
• Record: Record / Stop and send, up to 2 minutes (Alt+Shift+R).
• Only the tab's sound: no voice chat voices, no notifications, no music from other apps.
• Right-click → Add to Boomsy on an audio link (MP3, WAV, OGG, FLAC).
• The sound lands by itself in the "Captures" folder of Boomsy, named after the page, silence trimmed, and opens in the editor so you can cut it.
• Download: save the capture as MP3 or WAV, or as OGG, FLAC or M4A with Boomsy open.
• Boomsy closed? The capture is saved in your downloads.
• The tab keeps playing normally, and the extension follows your Boomsy theme color.

Requires the Boomsy app on Windows: https://github.com/qrn-systems/Boomsy
Private by design: the sound goes from your browser to Boomsy on your own PC (127.0.0.1), never over the Internet. No account, no analytics.
```

### Privacy practices

**Single purpose:** Capture the sound of a browser tab chosen by the user and send it to the Boomsy app on the same computer, to use it as a sound in the user's soundboard.

**Permission justifications:**

| Permission | Justification |
|---|---|
| `tabCapture` | Records the sound of the tab the user picks, only after they open the extension on that tab, click Record, or press the shortcut. Opening the extension starts the rewind, and the user can turn this off. |
| `offscreen` | Keeps the tab capture and its rewind memory running in an offscreen document while the popup is closed (a service worker can't play or record audio). |
| `contextMenus` | Adds "Add to Boomsy" to the right-click menu of audio links and players. |
| `storage` | Remembers the connection code to the Boomsy app, the rewind length and the "open in editor" option. |
| `notifications` | Tells the user when a sound has been sent to Boomsy, saved, or could not be captured. |
| `downloads` | Saves the capture in the user's downloads, in the format they picked, when they click Download or when the Boomsy app is not running. |
| Host `http://127.0.0.1/*` (`127.0.0.1`) | Sends the captured sound to the Boomsy app running on the user's own computer. No remote server is contacted. |

**Remote code:** No, I am not using remote code.

**Data usage:** check **Website content** only (the sound of the tab, handled on the user's computer): the Store asks to
disclose data even when it stays on the device. Check the three certifications (no selling,
no unrelated use, no creditworthiness use).

**Privacy policy URL:** https://github.com/qrn-systems/Boomsy/blob/main/PRIVACY.md

### Distribution

Public, all regions, free.

## 4. After publication

Put the listing address in `EXTENSION_STORE_URL` in `app/main.py`: the **Install the extension** button in
Boomsy then opens the Chrome Web Store instead of the developer-mode instructions. For an update of the extension,
raise `version` in `app/extension/manifest.json`, then upload the new zip in **Package** → **Upload new package**.

---

<a id="français"></a>

# Publier Boomsy Clip sur le Chrome Web Store

Tout est prêt pour la fiche : le zip, les textes en anglais et en français, les images et les justifications des
permissions. Il reste seulement à créer le compte éditeur de QRN Systems.

## 1. Le zip

Chaque Release de Boomsy contient `Boomsy-Clip-<version>.zip` (fait par `ci/pack-extension.py`, qui vérifie aussi le
manifeste, les icônes et les traductions). Pour le faire toi-même : `python ci/pack-extension.py` → `dist/Boomsy-Clip-<version>.zip`.

## 2. Compte éditeur (une seule fois)

1. Va sur <https://chrome.google.com/webstore/devconsole> et connecte-toi avec le compte Google de QRN Systems.
2. Accepte le contrat développeur et paie les **5 $** d'inscription (une seule fois).
3. Dans **Compte**, mets le nom d'éditeur `QRN Systems` et vérifie l'adresse e-mail de contact.

Microsoft Edge a sa propre boutique, gratuite : <https://partner.microsoft.com/dashboard/microsoftedge> (même zip, mêmes textes).

## 3. Nouvel élément

**Nouvel élément** → envoie le zip. Puis remplis :

### Fiche du Store

| Champ | Valeur |
|---|---|
| Nom | Boomsy Clip (pris du manifeste) |
| Résumé | pris du manifeste (anglais et français) |
| Catégorie | Outils |
| Langue | anglais (ajoute le français dans *Localisation*) |
| Icône | `app/extension/icons/icon128.png` |
| Captures (1280×800) | `docs/store/screenshot-fr-1.png` … `-3.png` (anglais : `screenshot-en-*.png`) |
| Petite vignette (440×280) | `docs/store/promo-tile-fr-440x280.png` (anglais : `promo-tile-en-440x280.png`) |
| Site officiel | https://github.com/qrn-systems/Boomsy |
| Assistance | https://github.com/qrn-systems/Boomsy/issues |

**Description (français)**

```
Garde le moment drôle, après coup.

Boomsy Clip accompagne Boomsy, le soundboard et studio voix gratuit et open source pour Windows. Elle capte le son d'un onglet du navigateur (YouTube, TikTok, Twitch…) et l'envoie directement dans ton board Boomsy.

• Rewind : ouvre Boomsy Clip sur ta vidéo, elle garde en continu les 10, 20, 30 ou 60 dernières secondes. Clique sur Garder (Alt+Maj+S) juste après le fou rire.
• Enregistrer : Enregistrer / Arrêter et envoyer, jusqu'à 2 minutes (Alt+Maj+R).
• Seulement le son de l'onglet : ni les voix du chat vocal, ni les notifications, ni la musique d'autres applications.
• Clic droit → Ajouter à Boomsy sur un lien audio (MP3, WAV, OGG, FLAC).
• Le son arrive tout seul dans le dossier « Captures » de Boomsy, avec le titre de la page, sans les blancs, et s'ouvre dans l'éditeur pour être découpé.
• Télécharger : enregistre la capture en MP3 ou WAV, ou en OGG, FLAC ou M4A avec Boomsy ouvert.
• Boomsy fermé ? La capture est enregistrée dans tes téléchargements.
• L'onglet continue de s'entendre normalement, et l'extension suit la couleur de ton thème Boomsy.

Nécessite l'app Boomsy pour Windows : https://github.com/qrn-systems/Boomsy
Privée par conception : le son va de ton navigateur à Boomsy sur ton propre PC (127.0.0.1), jamais par Internet. Pas de compte, aucune mesure d'audience.
```

### Pratiques de confidentialité

**Objectif unique :** capter le son d'un onglet choisi par l'utilisateur et l'envoyer à l'app Boomsy sur le même ordinateur, pour s'en servir comme son dans son soundboard.

**Justification des permissions** (le Store les demande en anglais : copie le tableau anglais ci-dessus) :

| Permission | Justification |
|---|---|
| `tabCapture` | Enregistre le son de l'onglet choisi, seulement après l'ouverture de l'extension sur cet onglet, un clic sur Enregistrer, ou le raccourci. Ouvrir l'extension lance le rewind, et ça se désactive. |
| `offscreen` | Garde la capture de l'onglet et la mémoire du rewind dans un document offscreen quand la fenêtre est fermée (un service worker ne peut pas lire ni enregistrer de son). |
| `contextMenus` | Ajoute « Ajouter à Boomsy » au clic droit sur les liens et lecteurs audio. |
| `storage` | Retient le code de connexion à l'app Boomsy, la durée du rewind et l'option « ouvrir dans l'éditeur ». |
| `notifications` | Prévient quand un son a été envoyé à Boomsy, enregistré, ou n'a pas pu être capté. |
| `downloads` | Enregistre la capture dans les téléchargements, au format choisi, quand l'utilisateur clique sur Télécharger ou quand l'app Boomsy n'est pas ouverte. |
| Hôte `http://127.0.0.1/*` (`127.0.0.1`) | Envoie le son capté à l'app Boomsy sur l'ordinateur de l'utilisateur. Aucun serveur distant n'est contacté. |

**Code distant :** Non, je n'utilise pas de code distant.

**Utilisation des données :** coche seulement **Contenu du site Web** (le son de l'onglet, traité sur l'ordinateur de
l'utilisateur) : le Store demande de le déclarer même si les données restent sur l'appareil. Coche les trois attestations
(pas de vente, pas d'usage sans rapport, pas d'évaluation de solvabilité).

**Règles de confidentialité :** https://github.com/qrn-systems/Boomsy/blob/main/PRIVACY.md

### Distribution

Publique, toutes les régions, gratuite.

## 4. Après la publication

Mets l'adresse de la fiche dans `EXTENSION_STORE_URL` dans `app/main.py` : le bouton **Installer l'extension** de
Boomsy ouvrira alors le Chrome Web Store au lieu des explications du mode développeur. Pour une mise à jour de
l'extension, augmente `version` dans `app/extension/manifest.json`, puis envoie le nouveau zip dans **Package** →
**Importer un nouveau package**.
