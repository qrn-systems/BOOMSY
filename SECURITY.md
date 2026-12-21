# Security policy

*[Version française plus bas](#politique-de-sécurité)*

## Supported versions

Only the [latest release](https://github.com/qrn-systems/Boomsy/releases/latest) receives fixes.
Boomsy offers every new version to you: keep "Check automatically" turned on (Settings → Updates).

## Reporting a vulnerability

**Please don't open a public issue for a security vulnerability.**

Use GitHub's private reporting: the repository's **Security** tab → **Report a vulnerability**
([direct link](https://github.com/qrn-systems/Boomsy/security/advisories/new)).

If possible, include:
- the Boomsy and Windows versions affected;
- steps to reproduce the problem;
- the possible impact (for example: code execution, a malicious `.boomsy` file, bypassing update verification).

You'll get an answer as soon as possible. Please allow time for a fix to be released before any public disclosure.

## Signed updates

Official installers are signed with the **QRN Systems** certificate. The app checks this signature
(and the certificate fingerprint) before installing an update, and rejects any file that doesn't carry it.
Since the code is open source, anyone can build their own version, but only the installers published in the
[Releases](https://github.com/qrn-systems/Boomsy/releases) are official. If you come across a Boomsy installer that
isn't signed by QRN Systems, don't run it, and please report it.

---

# Politique de sécurité

## Versions suivies

Seule la [dernière version](https://github.com/qrn-systems/Boomsy/releases/latest) reçoit des correctifs.
Boomsy te propose chaque nouvelle version : garde « Vérifier automatiquement » activé (Réglages → Mises à jour).

## Signaler une faille

**N'ouvre pas de ticket public pour une faille de sécurité.**

Utilise le signalement privé de GitHub : onglet **Security** du dépôt → **Report a vulnerability**
([lien direct](https://github.com/qrn-systems/Boomsy/security/advisories/new)).

Si possible, indique :
- les versions de Boomsy et de Windows concernées ;
- les étapes pour reproduire le problème ;
- l'impact possible (par exemple : exécution de code, fichier `.boomsy` piégé, contournement de la vérification des mises à jour).

Tu auras une réponse dès que possible. Laisse le temps de publier un correctif avant toute divulgation publique.

## Mises à jour signées

Les installateurs officiels sont signés avec le certificat **QRN Systems**. L'app vérifie cette signature
(et l'empreinte du certificat) avant d'installer une mise à jour, et refuse tout fichier qui ne la porte pas.
Le code étant open source, n'importe qui peut compiler sa propre version, mais seuls les installateurs publiés dans
les [Releases](https://github.com/qrn-systems/Boomsy/releases) sont officiels. Si tu tombes sur un installateur Boomsy
qui n'est pas signé par QRN Systems, ne le lance pas et signale-le.
