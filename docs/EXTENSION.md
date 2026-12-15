# Extension navigateur Boomsy Clip

Boomsy Clip capte le son d'un **onglet** (YouTube, TikTok, Twitch…) et l'envoie directement dans le board de Boomsy,
dossier **Captures**. Seul l'onglet est enregistré : les voix Discord, les notifications et la musique d'autres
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
| `POST /clip` | WAV ; en-têtes `X-Soniq-Token`, `X-Soniq-Name` (encodé URL), `X-Soniq-Edit: 1` | `{ok, id, seconds}` |
| `POST /url` | `{"url", "name", "edit"}` + `X-Soniq-Token` | `{ok, id}` |

## Fichiers

`app/extension/` (Manifest V3, embarquée dans Boomsy.exe) :

- `background.js` : service worker (connexion à Boomsy, raccourcis, clic droit, badge) ;
- `offscreen.html/js` : document offscreen qui garde la capture de l'onglet ouverte ;
- `tap-worklet.js` : AudioWorklet qui copie le son vers la mémoire du rewind ;
- `wav.js` : mémoire circulaire et encodage WAV (testés par `node --test tests/extension/wav.test.mjs`) ;
- `popup.*` : la fenêtre de l'extension ; `_locales/` : français et anglais.

Côté app : `app/browserlink.py` (serveur local) et la carte « Extension navigateur » des réglages
(tests : `tests/test_browserlink.py`).

## Publier sur le Chrome Web Store

1. Crée un compte développeur sur <https://chrome.google.com/webstore/devconsole> (5 $, une seule fois).
2. Zippe le **contenu** de `app/extension/` (le `manifest.json` à la racine du zip).
3. Nouvel élément → envoie le zip, ajoute les captures de la fenêtre et une description.
4. Justifications demandées : `tabCapture` (capter l'onglet choisi par l'utilisateur), `offscreen` (garder la capture
   ouverte), `downloads` (enregistrer la capture si Boomsy est fermé), `contextMenus`, `notifications`, `storage`,
   accès à `http://127.0.0.1/*` (envoyer le son à l'app Boomsy sur ce PC). Aucune donnée ne quitte l'ordinateur.
5. Une fois publiée, le bouton « Installer l'extension » de Boomsy pourra ouvrir la page du Store.

Microsoft Edge a sa propre boutique (gratuite) : <https://partner.microsoft.com/dashboard/microsoftedge>.
