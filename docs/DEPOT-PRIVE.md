# Le dépôt de travail et le dépôt public open source

Boomsy est open source (GNU GPL v3). Le code est développé dans un dépôt de travail **privé**, et le dépôt
**public** `qrn-systems/Boomsy` en reçoit une copie à chaque modification de `main`, avec les **Releases** (les Setup).

| Dépôt | Visibilité | Contenu |
|---|---|---|
| dépôt de travail | privé | le code, les workflows de publication, les secrets (certificat de signature, jetons) |
| `qrn-systems/Boomsy` | public | **tout le code**, les tests, l'installateur, les packs, la documentation, les Releases |

Ce qui ne part pas dans le dépôt public est la liste `PRIVE` de `ci/public-sync.py` : quelques notes internes et les
workflows qui ne servent que dans le dépôt de travail (synchronisation, ménage). `windows.yml` est publié pour que
chaque pull request du dépôt public soit compilée et testée ; `release.yml` aussi, mais il ne s'exécute pas hors du
dépôt de travail. Le dépôt public a son propre historique de commits, signés « QRN Systems ».

## Réglages en place

- **Jeton `RELEASES_TOKEN`** (secret du dépôt de travail) : jeton *fine-grained* limité au dépôt
  `qrn-systems/Boomsy`, avec les droits *Contents* et *Workflows* (lecture et écriture) et *Administration*
  (pour la description, le site et les sujets du dépôt public, tirés de `ci/public-repo-about.json`).
  *Workflows* est nécessaire pour publier `.github/workflows/` : sans lui, l'envoi est refusé.
  Pour le recréer ou le modifier : avatar → **Settings** → **Developer settings** → **Personal access tokens** →
  **Fine-grained tokens**, *Repository access* : **Only select repositories** → `qrn-systems/Boomsy`, puis
  **Contents**, **Workflows** et **Administration** en *Read and write*. Colle-le dans le dépôt de travail →
  **Settings** → **Secrets and variables** → **Actions** → secret `RELEASES_TOKEN`.
- **Variable `RELEASES_REPO`** : `qrn-systems/Boomsy`.

## Au quotidien

Pousser un tag `v<version>` (ou **Actions** → **Release** → *Publier*) publie la Release dans le dépôt public,
et chaque push sur `main` y recopie le code (workflow **Dépôt public**).
Si le jeton expire, le workflow s'arrête avec un message clair : recrée-le et remplace le secret.

## Pull requests de la communauté

Les contributeurs ouvrent leurs pull requests sur `qrn-systems/Boomsy`, où `windows.yml` les compile et les teste.
Comme le dépôt public est réécrit à chaque push sur `main` du dépôt de travail, **ne fusionne pas une PR directement
dans le dépôt public** : reprends-la dans le dépôt de travail, en gardant son auteur.

```bash
git fetch https://github.com/qrn-systems/Boomsy.git pull/<numéro>/head:pr-<numéro>
git checkout -b pr-<numéro> main
git merge --squash pr-<numéro>
git commit --author="Nom <adresse>" -m "Titre de la PR (merci @pseudo, qrn-systems/Boomsy#<numéro>)"
```

Ouvre ensuite une PR dans le dépôt de travail. Une fois fusionnée et recopiée, ferme la PR publique avec un mot de
remerciement et le lien du commit.

## Ménage

**Actions** → **Ménage du dépôt** → **Run workflow** supprime les Releases, les tags et les branches du dépôt de
travail (jamais `main` ni une branche qui a une pull request ouverte). Sans le mot `SUPPRIMER` dans la case de
confirmation, il affiche seulement la liste de ce qu'il supprimerait. Il ne touche pas au dépôt public.

## À savoir

- **Licence.** Boomsy est sous GNU GPL v3 (`LICENSE`). Les dépendances doivent être compatibles avec elle :
  GPL, LGPL, BSD, MIT et Apache 2.0 conviennent. Le nom et le logo Boomsy ne sont pas couverts par la licence.
- **Minutes GitHub Actions.** Sur le dépôt public, les minutes Actions sont gratuites. Sur le dépôt de travail
  (privé), elles sont limitées par mois et les machines Windows comptent davantage : surveille **Settings** → **Billing**.
