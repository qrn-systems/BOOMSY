# Contributing to Boomsy

*[Version française plus bas](#contribuer-à-boomsy)*

Thanks for wanting to make Boomsy better! This guide explains how to report a problem and propose a change.
Issues and pull requests are welcome in English or French.

## Reporting a bug or suggesting an idea

- **Bug**: open a [bug report](https://github.com/qrn-systems/Boomsy/issues/new?template=bug.yml).
  If you can, attach your `boomsy.log` file (Settings → Audio quality → **Open error log**):
  it's often what makes the cause clear.
- **Idea**: open a [feature request](https://github.com/qrn-systems/Boomsy/issues/new?template=feature.yml).
- **Security issue**: don't post it in a public issue, follow [SECURITY.md](SECURITY.md).

Before opening an issue, check that it doesn't already exist and that you're on the [latest release](https://github.com/qrn-systems/Boomsy/releases/latest).

## Proposing a change

1. Fork the repository and create a branch from `main`.
2. Set up the development environment: see [docs/BUILDING.md](docs/BUILDING.md).
3. Make your change, then run the tests: `python -m pytest tests`.
4. Open a pull request against `main` and fill in the template.

GitHub Actions automatically builds and tests the pull request on Windows. A pull request is only merged once this check is green.

## Project rules

- **UI text**: write it in French in the code with `_("…")`, and add the English translation to `app/i18n_en.py`.
- **User-facing changes**: add a line to [CHANGELOG.md](CHANGELOG.md) under a `## Boomsy <next version>` section (create it at the top of the file if it doesn't exist), written for users rather than developers, and the same section in French in [CHANGELOG.fr.md](CHANGELOG.fr.md). The app's update window shows the version that matches the user's language.
- **Version number**: don't change it, it is handled at release time.
- **Binaries**: don't commit `rnnoise.dll`, the `build/` and `dist/` folders, or any certificate (`*.pfx`).
- **Secrets**: no passwords, tokens or certificates in code, issues or pull requests.
- **Dependencies**: only add libraries whose license is compatible with the GPL v3 (GPL, LGPL, MIT, BSD, Apache 2.0…), and list them in `app/THIRD-PARTY-NOTICES.txt`.

## License

Boomsy is free and open-source software under the [GNU GPL v3](LICENSE). By contributing, you agree that your contribution is released under this same license; you keep the copyright on it.
The Boomsy name, logo and visual identity belong to QRN Systems and are not covered by the license: a fork you redistribute must use a different name and logo.

Everyone taking part in the project follows the [code of conduct](CODE_OF_CONDUCT.md).

---

# Contribuer à Boomsy

Merci de vouloir améliorer Boomsy ! Ce guide explique comment signaler un problème et proposer une modification.
Les tickets et les pull requests sont les bienvenus en français ou en anglais.

## Signaler un bug ou proposer une idée

- **Bug** : ouvre un [signalement de bug](https://github.com/qrn-systems/Boomsy/issues/new?template=bug.yml).
  Si tu peux, joins ton fichier `boomsy.log` (Réglages → Qualité audio → **Ouvrir le journal d'erreurs**) :
  c'est souvent lui qui donne la cause.
- **Idée** : ouvre une [demande de fonctionnalité](https://github.com/qrn-systems/Boomsy/issues/new?template=feature.yml).
- **Faille de sécurité** : ne la publie pas dans un ticket public, suis [SECURITY.md](SECURITY.md).

Avant d'ouvrir un ticket, vérifie qu'il n'existe pas déjà et que tu as la [dernière version](https://github.com/qrn-systems/Boomsy/releases/latest).

## Proposer une modification

1. Fais un fork du dépôt et crée une branche à partir de `main`.
2. Prépare l'environnement de développement : voir [docs/BUILDING.md](docs/BUILDING.md).
3. Fais ta modification, puis lance les tests : `python -m pytest tests`.
4. Ouvre une pull request vers `main` et remplis le modèle.

GitHub Actions compile et teste automatiquement la pull request sous Windows. Une pull request n'est fusionnée que si cette vérification est verte.

## Règles du projet

- **Textes de l'interface** : écris-les en français dans le code avec `_("…")`, et ajoute la traduction anglaise dans `app/i18n_en.py`.
- **Changements visibles** : ajoute une ligne dans [CHANGELOG.fr.md](CHANGELOG.fr.md) sous une section `## Boomsy <prochaine version>` (crée-la en haut du fichier si elle n'existe pas), écrite pour les utilisateurs plutôt que pour les développeurs, et la même section en anglais dans [CHANGELOG.md](CHANGELOG.md). La fenêtre de mise à jour de l'app affiche la version qui correspond à la langue de l'utilisateur.
- **Numéro de version** : n'y touche pas, il est géré au moment de la sortie.
- **Binaires** : n'envoie pas `rnnoise.dll`, les dossiers `build/` et `dist/`, ni aucun certificat (`*.pfx`).
- **Secrets** : aucun mot de passe, jeton ou certificat dans le code, les tickets ou les pull requests.
- **Dépendances** : n'ajoute que des bibliothèques dont la licence est compatible avec la GPL v3 (GPL, LGPL, MIT, BSD, Apache 2.0…), et indique-les dans `app/THIRD-PARTY-NOTICES.txt`.

## Licence

Boomsy est un logiciel libre et open source sous [GNU GPL v3](LICENSE). En contribuant, tu acceptes que ta contribution soit publiée sous cette même licence ; tu en gardes les droits d'auteur.
Le nom Boomsy, son logo et son identité visuelle appartiennent à QRN Systems et ne sont pas couverts par la licence : un fork que tu redistribues doit porter un autre nom et un autre logo.

Toute personne qui participe au projet suit le [code de conduite](CODE_OF_CONDUCT.md).
