<p align="center"><a href="#english">English</a> · <a href="#français">Français</a></p>

<a id="english"></a>

# Boomsy Clip browser extension

Boomsy Clip captures the sound of a browser **tab** (YouTube, TikTok, Twitch…) and sends it straight to your Boomsy board,
in the **Captures** folder. Only the tab is recorded: voice chat voices, notifications and music from other apps are left out.

<p align="center"><img src="images/extension-popup-en.png" width="860" alt="Boomsy Clip: rewind on, rewinding, recording"></p>

Browsers: Chrome, Edge, Brave, Opera (Chromium 116 or newer). Firefox does not have the tab capture API.

## What it does

| | |
|---|---|
| **Rewind** | Starts by itself when you open Boomsy Clip on a video (can be turned off: *Rewind as soon as I open it*). Once on for a tab, it keeps the last 10, 20, 30 or 60 seconds at all times. Click **Keep** (or `Alt+Shift+S`) right after the funny moment. |
| **Record** | Record / Stop and send, like "Capture PC sound" in the app (2 min max). Shortcut `Alt+Shift+R`. |
| **Right-click → Add to Boomsy** | On an audio link or player (MP3, WAV, OGG, FLAC): Boomsy downloads the file. |
| **In the app** | The sound lands in "Captures" with the page title, silence at the start and end is trimmed, then it opens in the editor so you can cut it (can be turned off). |
| **Download** | Saves the rewind or the recording in your downloads (`Boomsy/<page title>.mp3`) as MP3, WAV, OGG, FLAC or M4A. MP3 and WAV are made in the extension; OGG, FLAC and M4A need Boomsy open and connected. |
| **Boomsy closed?** | The capture is saved in your downloads, as an MP3 (or WAV if you picked it). |
| **No Boomsy yet?** | Until the extension has been connected once, **Get Boomsy (Windows)** opens the app's download page. |

Only capture and convert content that is yours or that you have the right to use.

The tab keeps playing normally during the capture. The icon badge shows `REW` (rewind on) or `REC` (recording).

## Install

Once Boomsy Clip is on the Chrome Web Store, **Settings → Browser extension → Install the extension** opens its page. Until then, or for Edge, Brave and Opera:

1. In Boomsy: **Settings → Browser extension → Install the extension**. Boomsy copies the extension to
   `%APPDATA%\Boomsy\extension-navigateur` and copies that path.
2. In your browser, open `chrome://extensions` (or `edge://extensions`) and turn on **Developer mode**.
3. **Load unpacked** → paste the path.
4. Pin Boomsy Clip, click it, then **Connect**. Boomsy asks you to **Allow**: you're done.

Boomsy only listens on `127.0.0.1` (never on the network), and sounds can only be sent after you click **Allow** in Boomsy.
No data leaves your computer.

To publish it on the Chrome Web Store, see [CHROME-WEB-STORE.md](CHROME-WEB-STORE.md).

---

<a id="français"></a>

# Extension navigateur Boomsy Clip

Boomsy Clip capte le son d'un **onglet** (YouTube, TikTok, Twitch…) et l'envoie directement dans le board de Boomsy,
dossier **Captures**. Seul l'onglet est enregistré : les voix du chat vocal, les notifications et la musique d'autres
applications n'y sont pas.

<p align="center"><img src="images/extension-popup-fr.png" width="860" alt="Boomsy Clip : rewind activé, rewind en cours, enregistrement"></p>

Navigateurs : Chrome, Edge, Brave, Opera (Chromium 116 ou plus récent). Firefox n'a pas l'API de capture d'onglet.

## Ce qu'elle fait

| | |
|---|---|
| **Rewind** | Démarre tout seul quand tu ouvres Boomsy Clip sur une vidéo (désactivable : *Rewind dès l'ouverture*). Une fois activé sur un onglet, il garde en continu les 10, 20, 30 ou 60 dernières secondes. Clique sur **Garder** (ou `Alt+Maj+S`) juste après le moment drôle. |
| **Enregistrer** | Enregistrer / Arrêter et envoyer, comme « Capturer le son du PC » dans l'app (2 min au plus). Raccourci `Alt+Maj+R`. |
| **Clic droit → Ajouter à Boomsy** | Sur un lien ou un lecteur audio (MP3, WAV, OGG, FLAC) : Boomsy télécharge le fichier. |
| **Arrivée dans l'app** | Le son est rangé dans « Captures » avec le titre de la page, les blancs du début et de la fin sont retirés, puis il s'ouvre dans l'éditeur pour être découpé (désactivable). |
| **Télécharger** | Enregistre le rewind ou l'enregistrement dans les téléchargements (`Boomsy/<titre de la page>.mp3`) en MP3, WAV, OGG, FLAC ou M4A. MP3 et WAV sont faits dans l'extension ; OGG, FLAC et M4A demandent Boomsy ouvert et connecté. |
| **Boomsy fermé ?** | La capture est enregistrée dans les téléchargements, en MP3 (ou WAV si tu l'as choisi). |
| **Pas encore Boomsy ?** | Tant que l'extension n'a jamais été connectée, **Installer Boomsy (Windows)** ouvre la page de téléchargement de l'app. |

Capte et convertis seulement tes contenus, ou ceux que tu as le droit d'utiliser.

L'onglet continue de s'entendre normalement pendant la capture. Le badge de l'icône indique `REW` (rewind actif)
ou `REC` (enregistrement).

## Installer

Une fois Boomsy Clip sur le Chrome Web Store, **Réglages → Extension navigateur → Installer l'extension** ouvre sa page. En attendant, ou pour Edge, Brave et Opera :

1. Dans Boomsy : **Réglages → Extension navigateur → Installer l'extension**. Boomsy copie l'extension dans
   `%APPDATA%\Boomsy\extension-navigateur` et copie ce chemin.
2. Dans le navigateur, ouvre `chrome://extensions` (ou `edge://extensions`) et active le **Mode développeur**.
3. **Charger l'extension non empaquetée** → colle le chemin.
4. Épingle Boomsy Clip, clique dessus puis sur **Connecter**. Boomsy demande « Autoriser » : c'est fait.

## Comment Boomsy et l'extension se parlent

- Boomsy écoute sur `127.0.0.1:8788` (ou 8789 à 8791 si le port est pris), **jamais sur le réseau**.
  Activé par défaut, désactivable dans les réglages. C'est indépendant de la télécommande.
- Seules les requêtes `POST` venant d'une extension (en-tête `Origin: chrome-extension://…`) sont acceptées. Une page
  web ne peut pas forger cet en-tête, et Boomsy n'envoie aucun en-tête CORS : elle ne peut pas lire les réponses.
- L'envoi de sons demande un jeton, donné à l'extension seulement après un clic sur **Autoriser** dans Boomsy.
  **Déconnecter les extensions** change ce jeton.

| Adresse | Corps | Réponse |
|---|---|---|
| `POST /status` | — | `{app, version, folder, paired}` |
| `POST /pair` | `{"browser": "Chrome"}` | `{ok, token}` après « Autoriser » |
| `POST /clip` | WAV ; en-têtes `X-Boomsy-Token`, `X-Boomsy-Name` (encodé URL), `X-Boomsy-Edit: 1` | `{ok, id, seconds}` |
| `POST /convert` | WAV ; en-têtes `X-Boomsy-Token`, `X-Boomsy-Format` (`mp3`, `wav`, `ogg`, `flac`, `m4a`), `X-Boomsy-Name` | le fichier converti (rien n'est gardé dans Boomsy) |
| `POST /url` | `{"url", "name", "edit"}` + `X-Boomsy-Token` | `{ok, id}` |

## Fichiers

`app/extension/` (Manifest V3, embarquée dans Boomsy.exe) :

- `background.js` : service worker (connexion à Boomsy, raccourcis, clic droit, badge) ;
- `offscreen.html/js` : document offscreen qui garde la capture de l'onglet ouverte ;
- `tap-worklet.js` : AudioWorklet qui copie le son vers la mémoire du rewind ;
- `wav.js` : mémoire circulaire et encodage WAV (testés par `node --test tests/extension/wav.test.mjs`) ;
- `formats.js` : encodage MP3 et noms des fichiers (`node --test tests/extension/formats.test.mjs`) ; `vendor/lame.js` : lamejs, non modifié ;
- `popup.*` : la fenêtre de l'extension ; `_locales/` : français et anglais.

Côté app : `app/browserlink.py` (serveur local) et la carte « Extension navigateur » des réglages
(tests : `tests/test_browserlink.py`).

## Publier sur le Chrome Web Store

Tout est dans [CHROME-WEB-STORE.md](CHROME-WEB-STORE.md#français) : le zip joint à chaque Release, la fiche en français
et en anglais, les captures et la justification des permissions.
