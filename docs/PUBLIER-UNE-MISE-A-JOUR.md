# Publier une mise à jour de Boomsy

Les Boomsy installés interrogent `github.com/qrn-systems/Boomsy/releases/latest`
au démarrage puis toutes les 6 heures. Dès qu'une Release plus récente existe, ils proposent la mise à jour.

Le travail se fait dans un dépôt privé ; les Releases et le code open source sont publiés dans le dépôt public `qrn-systems/Boomsy`
(variable `RELEASES_REPO` et secret `RELEASES_TOKEN`) : voir [DEPOT-PRIVE.md](DEPOT-PRIVE.md).

## Règles à respecter (sinon les apps ne verront pas la mise à jour)

| Élément | Format obligatoire | Exemple |
|---|---|---|
| Tag | `v` + version | `v3.3.0` |
| Fichier joint | `Boomsy-Setup-<version>.exe` | `Boomsy-Setup-4.5.0.exe` |
| Signature | signé avec le certificat QRN Systems | (fait automatiquement) |
| Type | Release normale, **pas** « pre-release », **pas** brouillon | |

La version du tag doit être **plus grande** que celle installée (3.2.0 → 3.2.1 → 3.3.0 → 4.0.0 → 4.1.0).
Un Setup non signé par QRN Systems est **refusé** par les apps (protection contre les fichiers piégés).

## Publication automatique (recommandé)

Le workflow `.github/workflows/release.yml` fait tout tout seul dès qu'un tag `v<version>` est poussé sur un commit de `main` :
tests, compilation, installateur, **signature avec le certificat QRN Systems**, vérification que l'empreinte
est bien celle épinglée dans l'app, test d'installation, puis création de la Release avec le Setup et la section
de la version dans `CHANGELOG.md`.

Avant de pousser le tag, il faut que :
- `app/main.py` et `installer/Boomsy.nsi` portent la même version que le tag ;
- `CHANGELOG.md` contienne une section `## Boomsy <version>` ;
- les deux secrets ci-dessous existent.

Sinon le workflow s'arrête avant de publier quoi que ce soit.

Sans pousser de tag : **Actions** → **Release** → **Run workflow** sur `main`.
- case **Publier** décochée : essai complet sans rien publier, le Setup signé est dans les artefacts du run ;
- case **Publier** cochée : le workflow crée lui-même le tag `v<version>` et publie la Release.

### Lien VirusTotal (facultatif, une seule fois)

Chaque Release donne l'empreinte SHA-256 du Setup et un lien vers son analyse VirusTotal (paragraphe
« Vérifier le téléchargement », ajouté par le workflow). Pour que le lien affiche l'analyse dès la sortie,
le workflow envoie le Setup à VirusTotal si le secret `VT_API_KEY` existe :

1. Crée un compte gratuit sur virustotal.com, puis avatar → **API key** → copie la clé.
2. Dans `Boomsy-source` : **Settings** → **Secrets and variables** → **Actions** → **New repository secret**,
   Name : `VT_API_KEY`, Secret : la clé → **Add secret**.

Sans ce secret, le lien est quand même dans la Release : il affiche l'analyse dès que quelqu'un y a déposé le fichier.

### Ajouter le certificat dans GitHub (une seule fois)

Le certificat et son mot de passe ne doivent jamais être copiés dans le code ni dans une conversation.
Ils vont dans les secrets du dépôt, que personne ne peut relire (même pas toi), seulement utiliser.

1. Sur ton PC, ouvre **PowerShell** dans le dossier qui contient `qrn-systems.pfx`
   (en général `installer\cert\` de ta copie de Boomsy : clic droit dans le dossier → *Ouvrir dans le terminal*).
2. Tape cette commande, qui copie le certificat encodé dans le presse-papiers :
   ```
   [Convert]::ToBase64String([IO.File]::ReadAllBytes("$PWD\qrn-systems.pfx")) | Set-Clipboard
   ```
3. Sur GitHub, dans le dépôt Boomsy : **Settings** → **Secrets and variables** → **Actions** → **New repository secret**.
   - Name : `QRN_PFX_BASE64`
   - Secret : colle (Ctrl+V) → **Add secret**
4. Encore **New repository secret** :
   - Name : `QRN_PFX_PASSWORD`
   - Secret : le mot de passe du certificat (celui de `installer\cert\mot-de-passe.txt`) → **Add secret**
5. Vide le presse-papiers par prudence (copie n'importe quel autre texte).

Si le certificat change un jour (renouvellement), il faut d'abord publier une version de l'app qui épingle
la nouvelle empreinte dans `app/updater.py`, signée avec l'ancien certificat, puis remplacer les secrets.

## Publication à la main (si le workflow n'est pas disponible)

1. Sur GitHub : **Releases** → **Draft a new release**
2. **Choose a tag** → tape `v3.3.0` → *Create new tag*
3. Titre : `Boomsy 3.3.0`
4. Description : les nouveautés en Markdown (copie la section de la version dans `CHANGELOG.md`), elles s'affichent dans la fenêtre de mise à jour. Exemple :
   ```
   ## Nouveautés
   - Nouveau preset **Vocodeur**
   ## Corrections
   - Correction d'un craquement avec certains micros USB
   ```
5. Glisse `Boomsy-Setup-4.5.0.exe` dans la zone « Attach binaries »
6. Laisse **Set as the latest release** coché → **Publish release**

C'est tout : les utilisateurs reçoivent la proposition au prochain démarrage ou dans les 6 heures.

## Annonce sur Fluxer

À la publication, le workflow annonce la version dans #announcements / #annonces et #changelog /
#notes-de-version du serveur Boomsy Community. Pour les annonces, ajoute une seule fois le secret **FLUXER_BOT_TOKEN** (jeton du bot Boomsy, portail
développeur de Fluxer) dans Settings → Secrets and variables → Actions. Sans lui, la Release est publiée
mais rien n'est posté sur Fluxer.

Pour annoncer après coup une version déjà publiée (secret ajouté plus tard, salon en panne…) : Actions →
**Annonce Fluxer** → Run workflow, avec le numéro de version. La case *essai* affiche les messages sans les envoyer.

## Annuler une mise à jour ratée
Supprime la Release (ou repasse-la en brouillon). Les apps qui ne l'ont pas encore installée ne la verront plus.
Pour corriger, publie une version plus récente (ex. 3.3.1).
