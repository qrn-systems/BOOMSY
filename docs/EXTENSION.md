<p align="center"><a href="#english">English</a> · <a href="#français">Français</a></p>

<a id="english"></a>

# Boomsy Clip browser extension

> **Coming soon.** Boomsy Clip will be available on the Chrome Web Store. In Boomsy 4.5.0 it is shown as coming soon in Settings.

Boomsy Clip captures the sound of a browser **tab** (YouTube, TikTok, Twitch…) and sends it straight to your Boomsy board,
in the **Captures** folder. Only the tab is recorded: voice chat voices, notifications and music from other apps are left out.

<p align="center"><img src="images/extension-popup-en.png" width="860" alt="Boomsy Clip: rewind on, rewinding, recording"></p>

Browsers: Chrome, Edge, Brave, Opera (Chromium 116 or newer). Firefox does not have the tab capture API.

## What it does

| | |
|---|---|
| **Rewind** | Once turned on for a tab, it keeps the last 10, 20, 30 or 60 seconds at all times. Click **Keep** (or `Alt+Shift+S`) right after the funny moment. |
| **Record** | Record / Stop and send, like "Capture PC sound" in the app (2 min max). Shortcut `Alt+Shift+R`. |
| **Right-click → Add to Boomsy** | On an audio link or player (MP3, WAV, OGG, FLAC): Boomsy downloads the file. |
| **In the app** | The sound lands in "Captures" with the page title, silence at the start and end is trimmed, then it opens in the editor so you can cut it (can be turned off). |
| **Boomsy closed?** | The capture is saved as a WAV in your downloads (`Boomsy/capture-….wav`). |

The tab keeps playing normally during the capture. The icon badge shows `REW` (rewind on) or `REC` (recording).

## Install (until it is on the Chrome Web Store)

1. In Boomsy: **Settings → Browser extension → Install the extension**. Boomsy copies the extension to
   `%APPDATA%\Boomsy\extension-navigateur` and copies that path.
2. In your browser, open `chrome://extensions` (or `edge://extensions`) and turn on **Developer mode**.
3. **Load unpacked** → paste the path.
4. Pin Boomsy Clip, click it, then **Connect**. Boomsy asks you to **Allow**: you're done.

Boomsy only listens on `127.0.0.1` (never on the network), and sounds can only be sent after you click **Allow** in Boomsy.
No data leaves your computer.

---

<a id="français"></a>

# Extension navigateur Boomsy Clip

> **Bientôt disponible.** Boomsy Clip arrivera sur le Chrome Web Store. Dans Boomsy 4.5.0, elle est affichée comme bientôt disponible dans les Réglages.

Boomsy Clip capte le son d'un **onglet** (YouTube, TikTok, Twitch…) et l'envoie directement dans le board de Boomsy,
dossier **Captures**. Seul l'onglet est enregistré : les voix du chat vocal, les notifications et la musique d'autres
applications n'y sont pas.

<p align="center"><img src="images/extension-popup-fr.png" width="860" alt="Boomsy Clip : rewind activé, rewind en cours, enregistrement"></p>

Navigateurs : Chrome, Edge, Brave, Opera (Chromium 116 ou plus récent). Firefox n'a pas l'API de capture d'onglet.

## Ce qu'elle fait

| | |
|---|---|
| **Rewind** | Une fois activé sur un onglet, il garde en continu les 10, 20, 30 ou 60 dernières secondes. Clique sur **Garder** (ou `Alt+Maj+S`) juste après le moment drôle. |
| **Enregistrer** | Enregistrer / Arrêter et envoyer, comme « Capturer le son du PC » dans l'app (2 min au plus). Raccourci `Alt+Maj+R`. |
| **Clic droit → Ajouter à Boomsy** | Sur un lien ou un lecteur audio (MP3, WAV, OGG, FLAC) : Boomsy télécharge le fichier. |
| **Arrivée dans l'app** | Le son est rangé dans « Captures » avec le titre de la page, les blancs du début et de la fin sont retirés, puis il s'ouvre dans l'éditeur pour être découpé (désactivable). |
| **Boomsy fermé ?** | La capture est enregistrée en WAV dans les téléchargements (`Boomsy/capture-….wav`). |

L'onglet continue de s'entendre normalement pendant la capture. Le badge de l'icône indique `REW` (rewind actif)
ou `REC` (enregistrement).

## Installer (avant la publication sur le Chrome Web Store)

1. Dans Boomsy : **Réglages → Extension navigateur → Installer l'extension**. Boomsy copie l'extension dans
   `%APPDATA%\Boomsy\extension-navigateur` et copie ce chemin.
2. Dans le navigateur, ouvre `chrome://extensions` (ou `edge://extensions`) et active le **Mode développeur**.
3. **Charger l'extension non empaquetée** → colle le chemin.
4. Épingle Boomsy Clip, clique dessus puis sur **Connecter**. Boomsy demande « Autoriser » : c'est fait.

